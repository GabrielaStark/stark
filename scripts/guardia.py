#!/usr/bin/env python3
"""guardia.py — hook del plugin stark: el agente no se aprueba solo.

Claude Code lo ejecuta antes de cada comando de shell (Bash, PowerShell,
Monitor) y de cada Edit/Write (hooks/hooks.json). Casi siempre calla. Cuando la acción es una de las que en stark equivalen a una
FIRMA HUMANA — o a saltarse el candado — responde `ask`: Claude Code detiene
la llamada y le pide confirmación a la persona, con el motivo a la vista.
Ese clic es la aprobación; el agente no puede darlo.

Pide confirmación para:
- sellar un documento o un lote (sello.py sellar-doc / sellar-lote);
- `git push --no-verify` (también abreviado, como lo acepta git: --no-verif)
  y cambios a core.hooksPath (saltan el candado);
- crear, mover o borrar a mano tags stark-lote-*;
- escribir, mover, borrar o cambiar permisos en docs/.stark/ (receipts,
  exenciones de secretos, config): es el registro de aprobaciones — lo
  escribe sello.py. Leerlo, o copiarlo hacia afuera, no pregunta;
- lo mismo con el candado, en un proyecto stark: el hook pre-push (esté en
  .git/hooks/, en .husky/ o donde diga core.hooksPath), su copia
  stark-sello.py, y la copia y el workflow de CI (.github/). Los pone y los
  mantiene sello.py (instalar-hook, instalar-ci), y eso no pregunta;
- añadir a mano el marcador stark:no-secreto o un sello visible
  `> Aprobado por`;
- apagar los hooks de Claude Code (`disableAllHooks`) desde un proyecto
  stark: apagaría este guardia.

En el modo que salta permisos nadie vería la pregunta: ahí no pregunta,
NIEGA, y la persona lo hace desde su terminal.

Límites (dichos de frente): es un guardia contra el descuido del agente, no
un muro. Lee el texto de la llamada, sin ejecutar nada. Reconoce el comando
detrás de `env`, `command`, `exec` o `sudo`, entre paréntesis o llaves, en un
`if`, en un `bash -c '…'`, con la ruta en una variable o tras un `cd`; se le
escapa lo que no está escrito ahí: un script propio (`bash cerrar.sh`, `npm
run …`), `$(…)`, `xargs`, `find -exec`, un glob, un enlace simbólico, texto
codificado, un prefijo con opción y valor (`sudo -u otra …`), restaurar el hook
con git, o core.hooksPath puesto por entorno o editando .git/config. De un
intérprete (`python -c`, `node -e`) solo ve la escritura evidente al registro;
el sello visible solo se vigila en Edit/Write; y en PowerShell mira más grueso
(puede preguntar por una lectura). La verificación dura sigue siendo sello.py
(hashes, hook pre-push, CI).

También corre cuando el agente de tareas termina (SubagentStop): si el plan que
acaba de escribir deja un criterio sin tarea o sin tarea de pruebas, se lo dice
una vez para que lo complete antes de que la persona lo lea (`revisa_plan`).

Nunca rompe el flujo: ante cualquier entrada inesperada sale en 0 sin opinar.
"""
import json
import posixpath
import re
import shlex
import sys
from pathlib import Path

MARCADOR = "stark:no-secreto"
APAGA_HOOKS = "disableAllHooks"
MOTIVO_HOOKS = (
    f"stark · `{APAGA_HOOKS}` apaga los hooks de Claude Code, este guardia incluido: el agente podría sellar "
    "sin que nadie confirme. Acepta solo si es una decisión tuya."
)
MOTIVO_CANDADO = (
    "stark · esto toca el candado de sellos (el hook pre-push, su copia stark-sello.py o la verificación de CI), que instala y "
    "mantiene sello.py: cambiado a mano, el push o el pull request pueden quedar SIN verificar. Acepta solo si es una decisión tuya."
)
MODO = ""  # permission_mode de la sesión; lo fija main()
SELLO_VISIBLE_RE = re.compile(r"(?m)^> Aprobado por ")
SELLAR_RE = re.compile(
    r"""(?:sello|stark-sello)\.py["']?\s+(sellar-doc|sellar-lote)\b"""
    r"""|\b(?:python[\d.]*|py)\s[^|;&\n]*?\s(sellar-doc|sellar-lote)\b"""
)
REGISTRO_RE = re.compile(r"\.stark(?:[/\\]+(?:receipts|no-secretos\.txt|config\.json)|/?$)")
# Los archivos del candado, estén donde estén, y la carpeta de hooks entera. Ejecutar la copia no es tocarla.
CANDADO_RE = re.compile(
    r"""(?<![\w.-])(?:pre-push|stark-sello\.py|stark-sellos\.yml)(?![\w./-]|["']?\s+(?:instalar|verificar|sellar)-)"""
    r"""|(?:^|/)(?:\.git/hooks|\.husky|\.githooks)/?$"""
)
# Comandos que cambian cualquiera de sus rutas, y los que solo escriben en la última (copiar hacia afuera es leer).
MODIFICA = {"rm", "rmdir", "unlink", "shred", "truncate", "chmod", "chown", "mv", "tee", "touch", "ln", "dd",
            "git rm", "git mv", "git checkout", "git restore", "set-content", "add-content", "clear-content",
            "out-file", "new-item", "remove-item", "move-item", "rename-item", "del", "erase", "rd", "move", "ren", "ni"}
COPIA = {"cp", "install", "rsync", "scp", "copy-item", "copy"}
# Lo que va delante de un comando sin cambiar cuál es, y los shells que reciben otro comando como texto.
PREFIJOS = {"env", "command", "exec", "sudo", "nohup", "time", "nice", "timeout", "xargs", "builtin", "export",
            "local", "if", "then", "else", "elif", "do", "while", "until", "!", "{"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "eval"}
ESCRIBE_RE = re.compile(
    r">|\btee\b|\bsed\b[^|;&\n]*\s-i|\brm\b|\bmv\b|\bcp\b|\btruncate\b|\bdd\b|\binstall\b"
    r"|\bpython[\d.]*\b|\bperl\b|\bnode\b"
)
# Un intérprete solo cuenta como escritura a lo vigilado si su código, a la vista, escribe.
INTERPRETE_RE = re.compile(r"(?<![\w.])(?:python[\d.]*|py|perl|node|ruby)\b")
ESCRIBE_CODIGO_RE = re.compile(
    r"""write|unlink|\.remove|\.delete|rename|\.rm|shutil|(?:append|copy)File|[,=]\s*['"][wax][b+t]*['"]""")
# Lo mismo, dicho en PowerShell (solo se mira cuando la herramienta es PowerShell).
ESCRIBE_PS_RE = re.compile(
    r"\b(?:Set|Add|Clear)-Content\b|\bOut-File\b|\b(?:New|Remove|Move|Rename)-Item\b"
    r"|\b(?:del|erase|rd|rmdir|move|ren|ni|py|pwsh|powershell)\b|::Write\w+\(",
    re.IGNORECASE,
)
# Lo que parece escritura y no lo es: mandar la salida a /dev/null o a otro
# descriptor, y las verificaciones de sello.py (solo leen). Sin esto, mirar un
# receipt con `2>/dev/null` pedía confirmación.
INOCUO_RE = re.compile(r"&?\d*>>?\s*(?:/dev/null|\$null)|\d*>&\d+")
VERIFICA_RE = re.compile(r"\b(?:python[\d.]*|py)\s[^|;&\n>]*?\sverificar-(?:doc|push|rango)\b[^|;&\n>]*")
GIT_CON_VALOR = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
TAG_SOLO_LECTURA = ("-l", "--list", "-n", "--contains", "--no-contains", "--points-at", "--merged", "--no-merged",
                    "--format", "--sort", "-v", "--verify")


def pregunta(motivo: str) -> None:
    sin_humano = "bypass" in MODO.lower()
    if sin_humano:
        motivo += (
            " — Esta sesión corre en un modo que no pide confirmaciones, así que el agente no puede hacerlo: "
            "hazlo tú desde tu terminal, o cambia de modo y repite."
        )
    sys.stdout.buffer.write(json.dumps({  # en bytes UTF-8: la consola puede tener otra codificación (Windows)
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny" if sin_humano else "ask",
            "permissionDecisionReason": motivo,
        }
    }, ensure_ascii=False).encode("utf-8", errors="replace") + b"\n")
    sys.exit(0)


def es_proyecto_stark(cwd: str) -> bool:
    try:
        carpeta = Path(cwd or ".").resolve()
    except (OSError, ValueError):
        return False
    return any((c / "docs" / ".stark").is_dir() for c in (carpeta, *carpeta.parents))


def tramos(comando: str) -> list:
    """La línea de shell en comandos simples: [(palabras, destinos de sus `>`), …]. Respeta las comillas."""
    texto = comando.replace("\n", " ; ")
    lex = shlex.shlex(texto, posix=True, punctuation_chars=True)
    lex.whitespace_split, lex.commenters = True, ""
    try:
        fichas = list(lex)
    except ValueError:  # comillas sin cerrar: se parte sin mirarlas
        fichas = re.findall(r"[();<>|&]+|[^\s();<>|&]+", texto)
    salida, p, destinos, operador = [], [], [], ""
    for f in fichas + [";"]:
        if not f or f.strip("();<>|&"):  # una palabra: detrás de un `>` es el destino de la redirección
            (destinos if ">" in operador else p).append(f)
            operador = ""
        else:  # puntuación: `>` y `<` siguen dentro del mismo comando; lo demás lo cierra
            operador = f
            if not set("<>") & set(f):
                salida.append((p, destinos))
                p, destinos = [], []
    return salida


def objetivo(resto: str) -> str:
    """El primer argumento posicional tras el subcomando: el documento o el id del lote."""
    salta = False
    for p in tramos(resto)[0][0]:
        if salta:
            salta = False
        elif p in ("--por", "--tests"):
            salta = True
        elif not p.startswith("-"):
            return p
    return ""


def vigilado(ruta: str, candado: str) -> None:
    """Pregunta si `ruta` (o un texto que la nombra) es del registro de aprobaciones, o `candado` del candado."""
    if REGISTRO_RE.search(ruta):
        pregunta(
            "stark · docs/.stark/ es el registro de aprobaciones (receipts, exenciones de secretos, ramas "
            "protegidas): lo escribe sello.py. Tocarlo a mano falsea la evidencia."
        )
    if CANDADO_RE.search(candado):
        pregunta(MOTIVO_CANDADO)


def revisa_sellado(comando: str) -> None:
    m = "sellar-" in comando and SELLAR_RE.search(comando)
    if not m:
        return
    sub = m.group(1) or m.group(2)
    que = objetivo(comando[m.end():]) or "(sin identificar)"
    if sub == "sellar-lote":
        pregunta(
            f"stark · APROBACIÓN — sellar el lote {que} deja constancia de que una PERSONA vio el software "
            "funcionando y lo aprueba. Acepta solo si lo validaste."
        )
    if "--re-sellar" in comando:
        pregunta(
            f"stark · RE-APROBACIÓN — {que} ya estaba aprobado y cambió: sellarlo de nuevo PISA la aprobación "
            "anterior. Acepta solo si revisaste el cambio."
        )
    pregunta(
        f"stark · APROBACIÓN — sellar {que} deja constancia de que una PERSONA lo revisó y lo aprueba. "
        "Acepta solo si ya lo revisaste."
    )


def revisa_tramos(comando: str, donde: str, en_stark: bool, nivel: int = 0) -> None:
    """Comando simple por comando simple: git que salta o falsea el candado, y escrituras a lo vigilado."""
    variables = {}
    for p, destinos in tramos(comando):
        p, destinos = ([re.sub(r"\$\{?(\w+)\}?", lambda m: variables.get(m.group(1), m.group(0)), x) for x in lista]
                       for lista in (p, destinos))
        revisa_sellado(" ".join(p))
        if p[:1] == ["for"] and p[2:3] == ["in"]:  # for f in a b c: $f es cualquiera de ellas
            variables[p[1]] = " ".join(p[3:])[:500]
        while p:  # fuera lo que va delante del comando: VAR=valor, env, exec, sudo, then, {… y sus opciones
            m = re.match(r"([A-Za-z_][A-Za-z0-9_]*)=", p[0])
            if m:  # se recuerda: la ruta o el comando pueden venir después como $VAR
                variables[m.group(1)] = p[0][m.end():][:500]
            elif p[0].rsplit("/", 1)[-1] not in PREFIJOS and p[0][:1] not in "-0123456789":
                break
            p = p[1:]
        nombre = re.sub(r"\.exe$", "", p[0].replace("\\", "/").rsplit("/", 1)[-1].lower()) if p else ""
        if nombre in SHELLS and nivel < 3:  # bash -c '…', sh -lc '…', eval '…': lo de dentro se mira igual
            c = next((i for i, a in enumerate(p) if re.match(r"-\w*c$", a)), len(p))
            revisa_tramos(" ".join(p[1:] if nombre == "eval" else p[c + 1:c + 2]), donde, en_stark, nivel + 1)
        if nombre in ("cd", "pushd", "set-location") and len(p) > 1:  # lo que sigue es relativo a esa carpeta
            donde = posixpath.join(donde, p[1])
        sub, args, i = "", p[1:], 1
        while nombre == "git" and i < len(p):  # el subcomando de git, saltando sus opciones (-C carpeta, -c k=v…)
            if p[i] in GIT_CON_VALOR:
                if p[i] == "-c" and i + 1 < len(p) and p[i + 1].lower().startswith("core.hookspath") and en_stark:
                    pregunta("stark · cambiar core.hooksPath deja SIN efecto el candado pre-push de este repo. ¿Seguro?")
                i += 2
            elif p[i].startswith("-"):
                i += 1
            else:
                sub, args = p[i], p[i + 1:]
                break
        modifica = {nombre, f"{nombre} {sub}"} & MODIFICA or (
            nombre in ("sed", "perl") and any(re.match(r"-\w*i|--in-place", a) for a in p[1:]))
        # Restaurar con git: se vigila el registro, no el candado (una rama puede llamarse fix/pre-push).
        restaura = sub in ("checkout", "restore")
        for ruta in destinos + (args if modifica else p[-1:] if nombre in COPIA else []):
            vigilado(posixpath.normpath(posixpath.join(donde, ruta)), ruta if en_stark and not restaura else "")
        if nombre != "git":
            continue
        if sub == "push" and en_stark and any(len(a) > 5 and "--no-verify".startswith(a) for a in args):
            pregunta(
                "stark · `git push --no-verify` SALTA el candado: el código llegaría al remoto sin sello "
                "y sin revisar secretos. Acepta solo si es una decisión tuya."
            )
        if sub in ("tag", "update-ref") and any("stark-lote-" in a for a in args) and not any(
            a == f or a.startswith(f + "=") for a in args for f in TAG_SOLO_LECTURA
        ):
            pregunta(
                "stark · los tags stark-lote-* son sellos de lote: los crea `sello.py sellar-lote` con aprobación "
                "humana. Crearlos, moverlos o borrarlos a mano falsea o destruye esa evidencia."
            )
        if sub == "config" and en_stark and any(a.lower() == "core.hookspath" for a in args) and not any(
            a in ("--get", "--get-all", "--get-regexp", "--show-origin") for a in args
        ):
            pregunta("stark · cambiar core.hooksPath deja SIN efecto el candado pre-push de este repo. ¿Seguro?")


def revisa_shell(comando: str, cwd: str, powershell: bool = False) -> None:
    if powershell:  # en PowerShell la barra invertida es separador de ruta, nunca escape
        comando = comando.replace("\\", "/")
    en_stark = es_proyecto_stark(cwd)
    revisa_sellado(comando)
    revisa_tramos(comando, cwd.replace("\\", "/"), en_stark)
    comando = INOCUO_RE.sub(" ", VERIFICA_RE.sub(" ", comando) if "verificar-" in comando else comando)
    ps = powershell and ESCRIBE_PS_RE.search(comando)
    if ps or (INTERPRETE_RE.search(comando) and ESCRIBE_CODIGO_RE.search(comando)):
        vigilado(comando, comando if en_stark and ps else "")  # código que escribe, o PowerShell: va el texto entero
    if ps or ESCRIBE_RE.search(comando):
        if en_stark and APAGA_HOOKS in comando:
            pregunta(MOTIVO_HOOKS)
        if MARCADOR in comando:
            pregunta(
                f"stark · `{MARCADOR}` exime una línea del candado de secretos. Esa decisión es de una persona: "
                "acepta solo si confirmaste que NO es una credencial real."
            )


def revisa_archivo(entrada: dict, cwd: str) -> None:
    ruta = str(entrada.get("file_path") or entrada.get("notebook_path") or "").replace("\\", "/")
    rutas = f"/{ruta}\n" + (ruta and posixpath.normpath(posixpath.join(cwd, ruta)))  # como llega, y sin sus `..`
    en_stark = es_proyecto_stark(cwd) or bool(ruta and es_proyecto_stark(str(Path(ruta).parent)))
    if "/docs/.stark/" in rutas:
        pregunta(
            "stark · docs/.stark/ es el registro de aprobaciones (receipts, exenciones de secretos, ramas "
            "protegidas): lo escribe sello.py. Editarlo a mano falsea la evidencia."
        )
    if en_stark and CANDADO_RE.search(rutas):
        pregunta(MOTIVO_CANDADO)
    ediciones = entrada.get("edits") if isinstance(entrada.get("edits"), list) else [entrada]
    nuevo = "\n".join(str(e.get("content") or e.get("new_string") or "") for e in ediciones if isinstance(e, dict))
    viejo = "\n".join(str(e.get("old_string") or "") for e in ediciones if isinstance(e, dict))
    if "content" in entrada and ruta:  # Write: lo que había es el archivo entero
        try:
            viejo = Path(ruta).read_text(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            viejo = ""
    if nuevo.count(MARCADOR) > viejo.count(MARCADOR):
        pregunta(
            f"stark · `{MARCADOR}` exime una línea del candado de secretos. Esa decisión es de una persona: "
            "acepta solo si confirmaste que NO es una credencial real."
        )
    if nuevo.count(APAGA_HOOKS) > viejo.count(APAGA_HOOKS) and en_stark:
        pregunta(MOTIVO_HOOKS)
    if len(SELLO_VISIBLE_RE.findall(nuevo)) > len(SELLO_VISIBLE_RE.findall(viejo)):
        pregunta(
            "stark · la línea `> Aprobado por` es el sello visible de un documento: la estampa `sello.py sellar-doc` "
            "al aprobar. Escrita a mano aparenta una aprobación que no existe."
        )


def revisa_plan(datos: dict, cwd: str) -> None:
    """SubagentStop: el agente de tareas no entrega un plan con requisitos sin cubrir.

    Corre `sello.py cobertura` (solo lee) sobre los tasks.md tocados y pendientes de aprobar. Si falta
    algo se lo dice al agente — una vez: con `stop_hook_active` calla — para que lo complete antes de
    que la persona lo lea. Lo que aun así quede sin cubrir lo frena `sellar-doc`.
    """
    if datos.get("stop_hook_active") or "descompositor" not in str(datos.get("agent_type") or "") or not es_proyecto_stark(cwd):
        return
    import subprocess

    r = subprocess.run([sys.executable, str(Path(__file__).resolve().with_name("sello.py")), "cobertura"],
                       cwd=cwd, capture_output=True, timeout=8)
    salida = r.stdout.decode("utf-8", errors="replace").strip()
    if r.returncode == 1 and "no cubre todo lo aprobado" in salida:
        sys.stdout.buffer.write(json.dumps({"decision": "block", "reason": (
            "stark · antes de terminar: el plan que escribiste deja requisitos sin cubrir.\n" + salida + "\n"
            "Complétalo ahora (la tarea o la cita que falta). `_Sin cubrir:` no lo declares por tu cuenta: solo si la "
            "persona ya decidió dejar eso fuera. Si te detuviste para preguntarle algo, termina con tus preguntas."
        )}, ensure_ascii=False).encode("utf-8", errors="replace") + b"\n")


def main() -> None:
    global MODO
    try:
        datos = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))  # UTF-8, diga lo que diga el locale
        MODO = str(datos.get("permission_mode") or "")
        herramienta = datos.get("tool_name")
        entrada = datos.get("tool_input") or {}
        cwd = str(datos.get("cwd") or "")
        if datos.get("hook_event_name") == "SubagentStop":
            revisa_plan(datos, cwd)
        elif herramienta in ("Bash", "PowerShell", "Monitor"):  # las tres corren el `command` que reciben
            revisa_shell(str(entrada.get("command") or ""), cwd, powershell=herramienta == "PowerShell")
        elif herramienta in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            revisa_archivo(entrada, cwd)
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001 — el guardia nunca tumba la herramienta que vigila
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
