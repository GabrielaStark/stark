#!/usr/bin/env python3
"""guardia.py — hook PreToolUse del plugin stark: el agente no se aprueba solo.

Claude Code lo ejecuta antes de cada comando de shell (Bash, PowerShell,
Monitor) y de cada Edit/Write (hooks/hooks.json). Casi siempre calla. Cuando la acción es una de las que en stark equivalen a una
FIRMA HUMANA — o a saltarse el candado — responde `ask`: Claude Code detiene
la llamada y le pide confirmación a la persona, con el motivo a la vista.
Ese clic es la aprobación; el agente no puede darlo.

Pide confirmación para:
- sellar un documento o un lote (sello.py sellar-doc / sellar-lote);
- `git push --no-verify` y cambios a core.hooksPath (saltan el candado);
- crear, mover o borrar a mano tags stark-lote-*;
- escribir en docs/.stark/ (receipts, exenciones de secretos, config): es
  el registro de aprobaciones — lo escribe sello.py;
- añadir a mano el marcador stark:no-secreto o un sello visible
  `> Aprobado por`;
- apagar los hooks de Claude Code (`disableAllHooks`) desde un proyecto
  stark: apagaría este guardia.

En el modo que salta permisos nadie vería la pregunta: ahí no pregunta,
NIEGA, y la persona lo hace desde su terminal.

Límites (dichos de frente): es un guardia contra el descuido del agente, no
un muro — un comando ofuscado lo esquiva. La verificación dura sigue siendo
sello.py (hashes, hook pre-push, CI).

Nunca rompe el flujo: ante cualquier entrada inesperada sale en 0 sin opinar.
"""
import json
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
MODO = ""  # permission_mode de la sesión; lo fija main()
SELLO_VISIBLE_RE = re.compile(r"(?m)^> Aprobado por ")
SELLAR_RE = re.compile(
    r"""(?:sello|stark-sello)\.py["']?\s+(sellar-doc|sellar-lote)\b"""
    r"""|\b(?:python[\d.]*|py)\s[^|;&\n]*?\s(sellar-doc|sellar-lote)\b"""
)
REGISTRO_RE = re.compile(r"\.stark[/\\]+(?:receipts|no-secretos\.txt|config\.json)")
ESCRIBE_RE = re.compile(
    r">|\btee\b|\bsed\b[^|;&\n]*\s-i|\brm\b|\bmv\b|\bcp\b|\btruncate\b|\bdd\b|\binstall\b"
    r"|\bpython[\d.]*\b|\bperl\b|\bnode\b"
)
# Lo mismo, dicho en PowerShell (solo se mira cuando la herramienta es PowerShell).
ESCRIBE_PS_RE = re.compile(
    r"\b(?:Set|Add|Clear)-Content\b|\bOut-File\b|\b(?:New|Remove|Move|Copy|Rename)-Item\b"
    r"|\b(?:del|erase|rd|rmdir|move|copy|ren|ni|py|pwsh|powershell)\b|::Write\w+\(",
    re.IGNORECASE,
)
# Lo que parece escritura y no lo es: mandar la salida a /dev/null o a otro
# descriptor, y las verificaciones de sello.py (solo leen). Sin esto, mirar un
# receipt con `2>/dev/null` pedía confirmación.
INOCUO_RE = re.compile(
    r"&?\d*>>?\s*(?:/dev/null|\$null)|\d*>&\d+"
    r"|\b(?:python[\d.]*|py)\s[^|;&\n>]*?\sverificar-(?:doc|push|rango)\b[^|;&\n>]*"
)
SEPARADOR_RE = re.compile(r"&&|\|\||[;|&\n]")
REDIRECCION_RE = re.compile(r"\d*>&\d*-?|&>>?")  # 2>&1, >&2, &>: no separan comandos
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
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny" if sin_humano else "ask",
            "permissionDecisionReason": motivo,
        }
    }, ensure_ascii=False))
    sys.exit(0)


def es_proyecto_stark(cwd: str) -> bool:
    try:
        carpeta = Path(cwd or ".").resolve()
    except OSError:
        return False
    return any((c / "docs" / ".stark").is_dir() for c in (carpeta, *carpeta.parents))


def palabras(texto: str) -> list:
    try:
        return shlex.split(texto)
    except ValueError:  # comillas sin cerrar: partición simple
        return texto.split()


def objetivo(comando: str, sub: str) -> str:
    """El primer argumento posicional tras el subcomando: el documento o el id del lote."""
    resto = palabras(SEPARADOR_RE.split(comando[comando.index(sub) + len(sub):])[0])
    salta = False
    for p in resto:
        if salta:
            salta = False
        elif p in ("--por", "--tests"):
            salta = True
        elif not p.startswith("-"):
            return p
    return ""


def revisa_sellado(comando: str) -> None:
    m = SELLAR_RE.search(comando)
    if not m:
        return
    sub = m.group(1) or m.group(2)
    que = objetivo(comando, sub) or "(sin identificar)"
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


def revisa_git(comando: str, en_stark: bool) -> None:
    for tramo in SEPARADOR_RE.split(REDIRECCION_RE.sub(" ", comando)):
        p = palabras(tramo)
        while p and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", p[0]):  # VAR=valor al inicio
            p = p[1:]
        if not p or p[0].replace("\\", "/").rsplit("/", 1)[-1].lower() not in ("git", "git.exe"):
            continue
        sub, args, i = "", [], 1
        while i < len(p):
            if p[i] in GIT_CON_VALOR:
                if p[i] == "-c" and i + 1 < len(p) and p[i + 1].lower().startswith("core.hookspath") and en_stark:
                    pregunta("stark · cambiar core.hooksPath deja SIN efecto el candado pre-push de este repo. ¿Seguro?")
                i += 2
            elif p[i].startswith("-"):
                i += 1
            else:
                sub, args = p[i], p[i + 1:]
                break
        if sub == "push" and "--no-verify" in args and en_stark:
            pregunta(
                "stark · `git push --no-verify` SALTA el candado: el código llegaría al remoto sin sello "
                "y sin revisar secretos. Acepta solo si es una decisión tuya."
            )
        if sub == "tag" and any("stark-lote-" in a for a in args) and not any(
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
    revisa_git(comando, en_stark)
    comando = INOCUO_RE.sub(" ", comando)
    if ESCRIBE_RE.search(comando) or (powershell and ESCRIBE_PS_RE.search(comando)):
        if en_stark and APAGA_HOOKS in comando:
            pregunta(MOTIVO_HOOKS)
        if REGISTRO_RE.search(comando):
            pregunta(
                "stark · docs/.stark/ es el registro de aprobaciones (receipts, exenciones de secretos, ramas "
                "protegidas): lo escribe sello.py. Tocarlo a mano falsea la evidencia."
            )
        if MARCADOR in comando:
            pregunta(
                f"stark · `{MARCADOR}` exime una línea del candado de secretos. Esa decisión es de una persona: "
                "acepta solo si confirmaste que NO es una credencial real."
            )


def revisa_archivo(entrada: dict, cwd: str) -> None:
    ruta = str(entrada.get("file_path") or entrada.get("notebook_path") or "").replace("\\", "/")
    if "/docs/.stark/" in "/" + ruta:
        pregunta(
            "stark · docs/.stark/ es el registro de aprobaciones (receipts, exenciones de secretos, ramas "
            "protegidas): lo escribe sello.py. Editarlo a mano falsea la evidencia."
        )
    ediciones = entrada.get("edits") if isinstance(entrada.get("edits"), list) else [entrada]
    nuevo = "\n".join(str(e.get("content") or e.get("new_string") or "") for e in ediciones if isinstance(e, dict))
    viejo = "\n".join(str(e.get("old_string") or "") for e in ediciones if isinstance(e, dict))
    if "content" in entrada and ruta:  # Write: lo que había es el archivo entero
        try:
            viejo = Path(ruta).read_text(encoding="utf-8", errors="replace")
        except OSError:
            viejo = ""
    if nuevo.count(MARCADOR) > viejo.count(MARCADOR):
        pregunta(
            f"stark · `{MARCADOR}` exime una línea del candado de secretos. Esa decisión es de una persona: "
            "acepta solo si confirmaste que NO es una credencial real."
        )
    if nuevo.count(APAGA_HOOKS) > viejo.count(APAGA_HOOKS) and (
        es_proyecto_stark(cwd) or (ruta and es_proyecto_stark(str(Path(ruta).parent)))
    ):
        pregunta(MOTIVO_HOOKS)
    if len(SELLO_VISIBLE_RE.findall(nuevo)) > len(SELLO_VISIBLE_RE.findall(viejo)):
        pregunta(
            "stark · la línea `> Aprobado por` es el sello visible de un documento: la estampa `sello.py sellar-doc` "
            "al aprobar. Escrita a mano aparenta una aprobación que no existe."
        )


def main() -> None:
    global MODO
    try:
        datos = json.load(sys.stdin)
        MODO = str(datos.get("permission_mode") or "")
        herramienta = datos.get("tool_name")
        entrada = datos.get("tool_input") or {}
        cwd = str(datos.get("cwd") or "")
        if herramienta in ("Bash", "PowerShell", "Monitor"):  # las tres corren el `command` que reciben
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
