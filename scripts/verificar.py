#!/usr/bin/env python3 
"""Auto-verificación de stark — el Regression Shield del propio framework.

Valida todo lo verificable por máquina en el repo:
  1. Frontmatters YAML de agentes, skills y comandos (parsean; name = archivo;
     skills declaradas existen; argument-hint es string).
  2. Fences de código balanceados en todos los .md.
  3. Links internos de markdown resuelven (archivo y ancla).
  4. Nombres de agentes/skills/comandos citados en prosa existen en disco.
  5. Los scripts Python del framework (sello.py incluido) compilan.
  6. El empaquetado como plugin de Claude Code: plugin.json y
     marketplace.json parsean, los nombres coinciden, cada componente
     está donde el layout estándar lo espera, y el contenido que Claude
     Code carga no arrastra rutas de la era "clonar" (.claude/, /stark-*).
  7. El hook del plugin (hooks/hooks.json): parsea, vigila lo que corre
     comandos (Bash, PowerShell, Monitor) y Edit/Write, y cada comando
     apunta a un script que existe, con la ruta entre comillas.
  8. Los casos de `claude plugin eval` (evals/): case.yaml, prompt.md y cada
     grader parsean. Un frontmatter roto deja el caso fuera de la corrida
     sin que nada más lo note.
  9. Solo con `--contra <ref>`, la disciplina de versión: si desde <ref>
     cambió algo de lo que el plugin entrega (FUNCIONAL, abajo), la
     "version" de plugin.json tiene que haber cambiado. Claude Code solo le
     lleva una copia nueva a quien ya instaló cuando cambia ese número.

Uso: python3 scripts/verificar.py [--contra <ref>]   →   exit 0 = verde.
"""
import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("Falta pyyaml: pip install pyyaml")
    sys.exit(2)

RAIZ = Path(__file__).resolve().parent.parent
ERRORES = []
# Lo que el plugin entrega a quien lo instala: si cambia, cambia la versión.
FUNCIONAL = (
    "commands", "agents", "skills", "hooks", "templates", ".claude-plugin",
    "scripts/sello.py", "scripts/guardia.py", "docs/documentacion/PRINCIPIOS.md",
)


def error(msg):
    ERRORES.append(msg)


def archivos_md():
    return [p for p in RAIZ.rglob("*.md") if ".git" not in p.parts]


def verifica_frontmatter():
    agentes = sorted((RAIZ / "agents").glob("*.md"))
    skills = sorted((RAIZ / "skills").glob("*/SKILL.md"))
    comandos = sorted((RAIZ / "commands").glob("*.md"))
    skills_en_disco = {p.parent.name for p in skills}

    for p in agentes + skills + comandos:
        rel = p.relative_to(RAIZ)
        texto = p.read_text(encoding="utf-8")
        if not texto.startswith("---"):
            error(f"{rel}: sin frontmatter YAML")
            continue
        try:
            fm = yaml.safe_load(texto.split("---")[1])
        except yaml.YAMLError as e:
            error(f"{rel}: YAML inválido — {str(e).splitlines()[0]}")
            continue
        if not isinstance(fm, dict) or "description" not in fm:
            error(f"{rel}: frontmatter sin description")
            continue
        hint = fm.get("argument-hint")
        if hint is not None and not isinstance(hint, str):
            error(f"{rel}: argument-hint parsea como {type(hint).__name__} — va entre comillas")
        if p in skills and fm.get("name") != p.parent.name:
            # Los agentes del plugin preloadean skills por nombre pelado: Claude
            # Code lo resuelve contra este `name`, no contra la carpeta.
            error(f"{rel}: name '{fm.get('name')}' debe ser el nombre de la carpeta '{p.parent.name}'")
        if p in agentes:
            if fm.get("name") != p.stem:
                error(f"{rel}: name '{fm.get('name')}' no coincide con el archivo '{p.stem}'")
            for s in fm.get("skills") or []:
                if s not in skills_en_disco:
                    error(f"{rel}: skill declarada '{s}' no existe en skills/")


def verifica_fences():
    for p in archivos_md():
        n3 = n4 = 0
        for linea in p.read_text(encoding="utf-8").splitlines():
            if linea.startswith("````"):
                n4 += 1
            elif linea.startswith("```"):
                n3 += 1
        if n3 % 2 or n4 % 2:
            error(f"{p.relative_to(RAIZ)}: fences sin pareja (```={n3}, ````={n4})")


def slug(titulo):
    # Estilo GitHub: minúsculas, fuera puntuación, cada espacio → guión.
    t = re.sub(r"[^\w\s-]", "", titulo.strip().lower())
    return t.replace(" ", "-")


def anclas_de(path):
    anclas = set()
    en_fence = False
    for linea in path.read_text(encoding="utf-8").splitlines():
        if linea.startswith("```"):
            en_fence = not en_fence
            continue
        m = re.match(r"#{1,6}\s+(.*)", linea)
        if m and not en_fence:
            anclas.add(slug(m.group(1)))
    return anclas


def verifica_links():
    for p in archivos_md():
        for m in re.finditer(r"\[[^\]]*\]\(([^)\s]+)\)", p.read_text(encoding="utf-8")):
            destino = m.group(1)
            if destino.startswith(("http://", "https://", "mailto:")):
                continue
            ruta, _, ancla = destino.partition("#")
            objetivo = (p.parent / ruta).resolve() if ruta else p
            if ruta and not objetivo.exists():
                error(f"{p.relative_to(RAIZ)}: link roto → {destino}")
                continue
            if ancla and objetivo.suffix == ".md" and ancla not in anclas_de(objetivo):
                error(f"{p.relative_to(RAIZ)}: ancla inexistente → {destino}")


def verifica_nombres():
    comandos = {p.stem for p in (RAIZ / "commands").glob("*.md")}
    # Skills que la persona puede invocar como /stark:<skill> (las que no se marcan user-invocable: false).
    invocables = {
        p.parent.name for p in (RAIZ / "skills").glob("*/SKILL.md")
        if not re.search(r"^user-invocable:\s*false\s*$", p.read_text(encoding="utf-8"), re.M)
    }
    validos = (
        {p.stem for p in (RAIZ / "agents").glob("*.md")}
        | {p.parent.name for p in (RAIZ / "skills").glob("*/SKILL.md")}
        | {"stark-lote", "stark-sello", "stark-sellos"}  # tags RDD, copia del hook y workflow de CI: no son comandos
    )
    patron = re.compile(
        r"\b((?:analista|arqueologo|disenador|descompositor|prototipador|sdd|stark)-[a-z-]+)"
    )
    # Comandos del plugin: /stark:<comando> (namespace del plugin).
    patron_cmd = re.compile(r"/stark:([a-z-]+)")
    # Nombres de la era clonar (/stark-init…): solo valen en las notas de
    # migración (TROUBLESHOOTING) y el changelog, donde se citan como el nombre VIEJO.
    historicos = {f"stark-{c}" for c in comandos}
    for p in archivos_md():
        texto = p.read_text(encoding="utf-8")
        for m in patron_cmd.finditer(texto):
            if m.group(1) not in comandos | invocables:
                error(f"{p.relative_to(RAIZ)}: comando citado inexistente → '/stark:{m.group(1)}'")
        for m in patron.finditer(texto):
            token = m.group(1).rstrip("-")
            if token in historicos and p.name in ("README.md", "CHANGELOG.md", "TROUBLESHOOTING.md"):
                continue
            # Tolera nombres partidos en diagramas ASCII: solo un token que es
            # PREFIJO de un nombre válido (texto truncado por el diagrama).
            # La dirección inversa NO se tolera: 'sdd-design-typo' es error.
            if token in validos:
                continue
            if any(v.startswith(token) for v in validos):
                continue
            error(f"{p.relative_to(RAIZ)}: nombre citado inexistente → '{token}'")


def verifica_scripts():
    for p in (RAIZ / "scripts").glob("*.py"):
        try:
            ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        except SyntaxError as e:
            error(f"{p.relative_to(RAIZ)}: no compila — línea {e.lineno}: {e.msg}")


def verifica_plugin():
    manifiesto = RAIZ / ".claude-plugin/plugin.json"
    catalogo = RAIZ / ".claude-plugin/marketplace.json"
    try:
        plugin = json.loads(manifiesto.read_text(encoding="utf-8"))
        market = json.loads(catalogo.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        error(f".claude-plugin/: manifiesto o marketplace ilegible — {e}")
        return
    if plugin.get("name") != "stark":
        error(f"plugin.json: name debe ser 'stark' (es el prefijo /stark:*), no {plugin.get('name')!r}")
    for campo in ("version", "description", "author", "license"):
        if not plugin.get(campo):
            error(f"plugin.json: falta '{campo}'")
    entradas = market.get("plugins") or []
    if len(entradas) != 1 or entradas[0].get("name") != plugin.get("name"):
        error("marketplace.json: debe listar exactamente el plugin 'stark' (mismo name que plugin.json)")
    elif entradas[0].get("source") != "./":
        error("marketplace.json: el plugin vive en la raíz del repo — source debe ser './'")
    if "version" in (entradas[0] if entradas else {}):
        error("marketplace.json: no declares version en la entrada — plugin.json manda y el validador avisa")
    for carpeta in ("commands", "agents", "skills", "scripts", "templates", "docs/documentacion"):
        if not (RAIZ / carpeta).is_dir():
            error(f"falta la carpeta {carpeta}/ que el plugin y sus comandos esperan")
    if (RAIZ / "bin").exists():
        error("bin/ en la raíz: claude.ai y Cowork rechazan plugins con esa carpeta — usa scripts/")
    if (RAIZ / "CLAUDE.md").exists():
        error("CLAUDE.md en la raíz del plugin no se carga como contexto y el validador avisa")
    # Lo que Claude Code carga no puede arrastrar rutas de la era 'clonar':
    # ${CLAUDE_PLUGIN_ROOT} se sustituye en comandos/agentes/skills; los
    # templates se copian al repo del cliente y ahí la variable NO se resuelve.
    runtime = [p for c in ("commands", "agents", "skills") for p in (RAIZ / c).rglob("*.md")]
    viejo = re.compile(r"\.claude/|/stark-(?:init|requirements|prototype|design|tasks|build|review|audit)\b")
    suelto = re.compile(r"(?<![$\w/{])(?:docs/documentacion/|templates/)[A-Za-z_.-]+\.md")
    for p in runtime:
        texto = p.read_text(encoding="utf-8")
        if viejo.search(texto):
            error(f"{p.relative_to(RAIZ)}: referencia de la era clonar (.claude/ o /stark-<cmd>) — usa ${{CLAUDE_PLUGIN_ROOT}} y /stark:<cmd>")
        for m in suelto.finditer(texto):
            error(f"{p.relative_to(RAIZ)}: ruta de la herramienta sin ${{CLAUDE_PLUGIN_ROOT}} → '{m.group(0)}'")
    for p in (RAIZ / "templates").glob("*.md"):
        if "CLAUDE_PLUGIN_ROOT" in p.read_text(encoding="utf-8"):
            error(f"{p.relative_to(RAIZ)}: los templates se copian al repo del cliente — ahí ${{CLAUDE_PLUGIN_ROOT}} no se sustituye")


def verifica_hooks():
    ruta = RAIZ / "hooks/hooks.json"
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        grupos = datos["hooks"]["PreToolUse"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as e:
        error(f"hooks/hooks.json: ilegible o sin hooks.PreToolUse — {e}")
        return
    vigilados = {h for g in grupos for h in str(g.get("matcher", "")).split("|")}
    if not {"Bash", "PowerShell", "Monitor", "Edit", "Write"} <= vigilados:
        error("hooks/hooks.json: el guardia debe vigilar Bash, PowerShell, Monitor, Edit y Write (matcher)")
    for g in grupos:
        for h in g.get("hooks", []):
            comando = h.get("command", "")
            scripts = re.findall(r'"\$\{CLAUDE_PLUGIN_ROOT\}/([^"]+)"', comando)
            if h.get("type") != "command" or not scripts:
                error('hooks/hooks.json: cada hook es type "command" y cita su script como "${CLAUDE_PLUGIN_ROOT}/…" entre comillas')
            for s in scripts:
                if not (RAIZ / s).is_file():
                    error(f"hooks/hooks.json: el script '{s}' no existe")


def verifica_evals():
    def frontmatter(p, clave):
        rel = p.relative_to(RAIZ)
        m = re.match(r"---\n(.*?)\n---(\n|$)", p.read_text(encoding="utf-8"), re.S)
        if not m:
            error(f"{rel}: sin frontmatter YAML")
            return
        try:
            fm = yaml.safe_load(m.group(1))
        except yaml.YAMLError as e:
            error(f"{rel}: YAML inválido — {str(e).splitlines()[0]} (¿un «: » sin comillas?)")
            return
        if not isinstance(fm, dict) or clave not in fm:
            error(f"{rel}: frontmatter sin {clave}")

    for caso in sorted(p.parent for p in (RAIZ / "evals").glob("*/prompt.md")):
        frontmatter(caso / "prompt.md", "description")
        for grader in sorted((caso / "graders").glob("*.md")):
            frontmatter(grader, "type")
        yml = caso / "case.yaml"
        if yml.is_file():
            try:
                nombre = (yaml.safe_load(yml.read_text(encoding="utf-8")) or {}).get("name")
            except yaml.YAMLError as e:
                error(f"{yml.relative_to(RAIZ)}: YAML inválido — {str(e).splitlines()[0]}")
                continue
            if nombre != caso.name:
                error(f"{yml.relative_to(RAIZ)}: name '{nombre}' no coincide con la carpeta '{caso.name}'")


def verifica_version(ref):
    """Compara <ref> con lo que hay ahora en el árbol (en CI, el commit que se prueba)."""
    def git(*args):
        return subprocess.run(
            ["git", "-C", str(RAIZ), "-c", "core.quotePath=false"] + list(args),
            capture_output=True, encoding="utf-8", errors="replace",
        )

    if git("rev-parse", "--verify", "--quiet", ref + "^{commit}").returncode != 0:
        error(f"--contra {ref}: ese commit no existe en este clon (¿falta historial? hace falta el clon completo)")
        return
    cambiados = sorted(set(
        git("diff", "--name-only", ref, "--", *FUNCIONAL).stdout.splitlines()
        + git("ls-files", "--others", "--exclude-standard", "--", *FUNCIONAL).stdout.splitlines()
    ))
    try:
        antes = json.loads(git("show", f"{ref}:.claude-plugin/plugin.json").stdout).get("version")
        ahora = json.loads((RAIZ / ".claude-plugin/plugin.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        return  # sin manifiesto legible en una de las dos puntas no hay qué comparar (verifica_plugin ya avisa)
    if cambiados and antes == ahora:
        muestra = ", ".join(cambiados[:3]) + ("…" if len(cambiados) > 3 else "")
        error(
            f"versión sin subir: plugin.json sigue en {ahora} y desde {ref} cambió lo que el plugin entrega "
            f"({len(cambiados)} archivo(s): {muestra}) — quien ya instaló stark solo recibe una copia nueva "
            'cuando cambia "version": súbela.'
        )


def main():
    parser = argparse.ArgumentParser(description="Auto-verificación de stark. Sin opciones: las comprobaciones de siempre.")
    parser.add_argument(
        "--contra", metavar="REF",
        help='además, falla si desde REF cambió lo que el plugin entrega y la "version" de plugin.json sigue igual',
    )
    args = parser.parse_args()
    verifica_frontmatter()
    verifica_fences()
    verifica_links()
    verifica_nombres()
    verifica_scripts()
    verifica_plugin()
    verifica_hooks()
    verifica_evals()
    if args.contra:
        verifica_version(args.contra)
    if ERRORES:
        print(f"❌ verificar.py: {len(ERRORES)} problema(s)")
        for e in ERRORES:
            print(f"  - {e}")
        sys.exit(1)
    print("✅ stark verificado: frontmatters, fences, links, nombres, scripts, manifiesto, hook del plugin y casos de evals en orden.")


if __name__ == "__main__":
    main()
