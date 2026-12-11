#!/usr/bin/env python3
"""sello.py — autoridad ejecutable de los sellos RDD de stark (v2).

Los sellos visibles en Markdown son cortesía de lectura; la autoridad es esto:

- Sello de documento: receipt JSON (schema 2) con sha256 del contenido
  aprobado, en docs/.stark/receipts/. La identidad es la ruta canónica
  relativa al repo (symlinks y rutas fuera del repo se rechazan; el nombre
  del receipt lleva digest de la ruta para que no haya colisiones). El hash
  usa canonicalización `checkbox-v2`: ni el ESTADO de los checkboxes
  (`[ ]`/`[x]`) ni el fin de línea (CRLF/LF) cuentan — marcar tareas o
  clonar en Windows no invalida el sello; cualquier otro cambio, sí. Los
  receipts `checkbox-v1` de versiones anteriores se siguen verificando igual.
- Cadena de aprobación: design.md se aprueba SOBRE requirements.md, y
  tasks.md sobre design.md y requirements.md (mismo directorio). El receipt
  guarda el hash aprobado de cada padre (`derived_from`); si un padre se
  re-aprueba después, el hijo deja de verificar hasta que se revise y se
  re-selle. Sellar un hijo con el padre sin aprobar se rechaza.
- Cobertura: un tasks.md no se sella si deja algo de su requirements.md sin
  cubrir. Cada criterio (`N.M`) y cada no funcional numerado (`NFR n`) debe
  citarse en el footer `_Requirements:` de una tarea y de una tarea de
  pruebas (título con Tests, Blindar, Validar o Verificar); cada invariante
  (`I.n`), en un `_Invariants:`. Lo que se deja fuera a propósito se declara
  en el plan (`_Sin cubrir: 3.2_` y el motivo): lo aprueba quien aprueba el
  plan, y el sello lo dice. `cobertura` lo comprueba sin sellar; sin
  artefacto, sobre los planes tocados y pendientes de aprobar (así lo corre
  el plugin cuando el agente de tareas termina). Sin la numeración del
  método (ruta corta, formato propio) no aplica: nunca bloquea por no
  entender. Comprueba lo que los footers DECLARAN, no que el test afirme
  el criterio.
- Evidencia por criterio (`sellar-lote --tests … --tareas 4-7`): cada
  criterio que citan las tareas de pruebas del lote debe tener una prueba
  versionada que lo nombre (`[1.2]` en su nombre o en su línea, sin
  skip) — la suite que la contiene corre sobre el commit y debe pasar —,
  o estar declarado `_Aceptación manual:_` en el plan: la firma de quien
  aprueba el lote es la aceptación. Si falta, nombra el criterio y no
  sella; el tag guarda qué prueba respalda cada uno. Solo para planes
  aprobados con la cobertura (2.6+); sin `--tareas`, avisa y no bloquea.
  Límite: comprueba que la prueba existe, nombra el criterio y pasó, no
  que de verdad lo verifique.
- Firma de origen: el PRIMER sello del repo deja docs/.stark/STARK.md — una
  nota de atribución de una sola vez (qué herramienta elaboró el proyecto)
  para quien lo mantenga. Si el dueño del proyecto la elimina, no se regenera.
- Sello de lote: annotated tag `stark-lote-<id>` sobre el commit validado.
  <id> es libre ([A-Za-z0-9._-]); en mantenimiento usa `<feature>-<n>` para
  que los lotes de features distintas no colisionen. Con `--tests "<cmd>"`
  sello EJECUTA la suite y solo sella si termina en 0 — el tag dice si los
  tests los corrió sello o solo los declaró quien aprueba.
- Quién aprueba: `--por "Nombre"`, o — sin el flag — la identidad de git
  del clon (`user.name`). Una identidad de agente (Claude, un bot) se
  rechaza: el sello registra a la PERSONA que aprueba.
- verificar-push (hook): valida POR COMMIT lo que entra a una rama
  PROTEGIDA del remoto objetivo. Cada commit empujado que toque código debe
  estar cubierto por un tag de lote (ser el commit sellado o ancestro de
  uno sellado dentro del push); el tag que cubre debe viajar en el mismo
  push o existir ya en el remoto (`instalar-hook` activa push.followTags:
  viaja solo); borrar o mover tags stark-lote-* se rechaza; los commits que
  solo tocan documentación (docs/, README, CHANGELOG, LICENSE,
  CONSTITUTION, .gitignore…) pasan. El candado se activa con el primer
  sello (tag local O receipts commiteados — un clon con receipts ya nace
  con el candado puesto; cuentan también los receipts de lo que se empuja
  y de lo que el remoto ya tiene, no solo los del checkout).
- Ramas protegidas: main, master y la rama principal del remoto — más
  cualquier ref que no sea rama (un tag de release). Las demás ramas son
  DE TRABAJO: aceptan código sin sellar, para respaldar y correr CI antes
  de validar; el sello se exige cuando ese código llega a una protegida.
  Se cambia en docs/.stark/config.json: {"ramas_protegidas": ["main",
  "release/*"]} (patrones tipo glob; ["*"] = todas, como antes de 0.5).
  Quitarle el candado a una rama surte efecto cuando ese cambio ya está en
  esa rama del remoto, no en el mismo push; y si main, master o la
  principal del remoto quedan sin candado, cada push a ellas lo avisa.
- verificar-rango / instalar-ci: lo que el hook verifica en cada clon, CI
  lo verifica en el servidor. `instalar-ci` deja un workflow de GitHub
  Actions y una copia de esta herramienta en .github/; en cada pull request
  corre `verificar-rango <base> <head>` — sellos y secretos — con la copia
  de la rama BASE (un pull request no elige el verificador que lo revisa),
  y si el pull request toca esa copia o el workflow, lo anota con un aviso.
  Cubre el descuido que un hook local no puede: un clon sin hook, un
  `--no-verify`.
- Candado de secretos (mismo hook, Principio 2): cada commit empujado —
  por la ref que sea: ramas, tags de lote, otros tags — se escanea: tokens
  con formato de proveedor, private keys, credenciales asignadas (también
  con nombre compuesto: DB_PASSWORD, clientSecret, "apiKey" en JSON),
  claves en .env y archivos de configuración, `export`/`ENV`/`ARG` con
  nombre de credencial, cadenas de conexión (`;Password=`, `;AccountKey=`,
  jdbc `?password=`), URLs con usuario:clave y JWT. Corre SIEMPRE — con o
  sin sellos — y también sobre docs/. El aviso NUNCA imprime el valor: da
  archivo, línea y una huella.
  Falso positivo (decisión humana): marca la línea con `stark:no-secreto`
  o añade su huella a docs/.stark/no-secretos.txt. Límites: el diff propio
  de un merge no se escanea y las heurísticas nuevas se saltan rutas de
  tests; para auditoría profunda de historial usa una herramienta dedicada
  (p. ej. gitleaks).

Límites (dichos de frente): el sello REGISTRA identidad — no la firma
criptográficamente; sin `--tests`, `Tests: PASS` es una declaración, e
`Invariantes: PASS` (`--invariantes`) lo es siempre: sello no las ejecuta. El
hook es por clon y `--no-verify` lo salta: es un candado contra el descuido
y la deriva, no contra la mala fe. `instalar-ci` lleva la verificación al
servidor con ese mismo alcance: solo corre en pull requests (un push directo
a la rama no pasa por ella) y el archivo del workflow lo toma GitHub del
propio pull request — quien lo edita ahí puede apagarla; queda a la vista
en el diff. La garantía contra manipulación requiere que el repo la EXIJA
(regla de rama con ese check obligatorio y revisión de lo que toque
.github/, tags protegidos). La exención de docs/ es política deliberada (specs y
prototipo); si tu docs/ contiene código de producción, ajusta
NO_CODIGO/solo_docs a tu proyecto.

Dónde vive: en el plugin stark (scripts/sello.py, ruta ${CLAUDE_PLUGIN_ROOT} en
los comandos). `instalar-hook` deja además una COPIA autónoma en el directorio
git del clon (.git/hooks/stark-sello.py; nunca en el árbol de trabajo): esa
copia es la que el hook ejecuta, así el candado no depende de tener el plugin
instalado ni de dónde esté. El hook va donde git lo busca: .git/hooks/, la
carpeta de core.hooksPath del repo, o .husky/pre-push si el proyecto usa husky
(ese se commitea como los demás y, mientras sea el de stark sin editar, no pide
sello de lote; en un clon que no tiene la copia avisa y deja pasar). Una
carpeta de hooks global, compartida por todos los repos de la persona, no se
toca. El candado se mantiene solo: cada sellar/verificar corrido desde el
plugin pone al día la copia si quedó atrás y reinstala el hook si el repo ya
tiene sellos y falta. Un hook de stark de otra versión (incluida la v1, que
llamaba a .claude/scripts/sello.py) se actualiza solo; uno de stark editado a
mano no se pisa, y uno ajeno (el de un equipo, el de git-lfs) tampoco:
`instalar-hook` da la línea que hay que pegar en él ANTES de sus propios
comandos — corre el candado y le devuelve al resto del hook las refs que git
le pasa; pegada después de un comando que ya las leyó, no ve nada que
verificar.

Uso:
  python3 sello.py sellar-doc <artefacto.md> [--por "Nombre"] [--re-sellar]
  python3 sello.py verificar-doc <artefacto.md>
  python3 sello.py sellar-lote <id> [--por "Nombre"] [--tests "<cmd>"] [--invariantes]
  python3 sello.py evidencia <id> --tareas <lista>
  python3 sello.py verificar-push [--remoto <nombre>] [--url <url>]
  python3 sello.py verificar-rango <base> <head>
  python3 sello.py instalar-hook
  python3 sello.py instalar-ci

Códigos de salida: 0 = OK, 1 = bloqueado/inválido, 2 = error de uso.
"""

import argparse
import base64
import datetime
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# Sube cuando cambia el CANDADO (lo que verifican el hook pre-push y CI): el número viaja en el hook y en la
# copia de CI, y al subir, los proyectos con hook versionado o copia de CI tienen que ponerlos al día.
# Un cambio que no toca el candado (la cobertura del tasks.md, plugin 2.6) no lo sube: su copia se refresca callada.
VERSION = "0.6.0"
SCHEMA = 2
CANONICALIZACION = "checkbox-v2"
CANONICALIZACIONES = ("checkbox-v1", "checkbox-v2")
RECEIPTS_DIR = "docs/.stark/receipts"
RUTA_FIRMA = "docs/.stark/STARK.md"
RUTA_EXENTOS = "docs/.stark/no-secretos.txt"
RUTA_CONFIG = "docs/.stark/config.json"
# Dónde se exige el sello de lote; el resto de ramas son de trabajo.
RAMAS_PROTEGIDAS = ("main", "master")
# Verificación en el servidor (instalar-ci): la copia y su workflow son parte
# del candado, no del producto — no piden sello de lote.
COPIA_CI = ".github/stark-sello.py"
WORKFLOW_CI = ".github/workflows/stark-sellos.yml"
INFRA_SELLO = {COPIA_CI, WORKFLOW_CI}
# Identidades que no son de una persona: el sello registra a QUIEN aprueba.
AGENTE_RE = re.compile(
    r"(?i)^(?:claude(?: code)?|codex|copilot|cursor(?: agent)?|devin|gemini|chatgpt|agente?|bot|assistant|asistente)$"
)
PREFIJO_TAG = "stark-lote-"
NO_CODIGO = {
    "CONSTITUTION.md", "README.md", "LICENSE", "LICENSE.stark", ".gitignore",
    "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md", "CODE_OF_CONDUCT.md",
}
# Cada artefacto se aprueba SOBRE sus padres (mismo directorio).
CADENA = {"design.md": ("requirements.md",), "tasks.md": ("design.md", "requirements.md")}
CHECKBOX_RE = re.compile(rb"^(\s*[-*] )\[[xX]\]", re.M)
ID_LOTE_RE = re.compile(r"^[A-Za-z0-9._-]+$")
MARCADOR_NO_SECRETO = "stark:no-secreto"
# Alta precisión sobre exhaustividad: un candado que casi nunca se equivoca
# se respeta; uno que grita por todo se aprende a saltar.
PATRONES_SECRETO = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"), "bloque PRIVATE KEY"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key"),
    (re.compile(r"(?i)aws_?secret_?access_?key[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9/+]{40}(?![A-Za-z0-9/+])"), "AWS secret access key"),
    (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b"), "token de GitHub"),
    (re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}"), "token de GitLab"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"), "token de Slack"),
    (re.compile(r"hooks\.slack\.com/services/T[A-Za-z0-9]+/B[A-Za-z0-9]+/[A-Za-z0-9]{20,}"), "webhook de Slack"),
    (re.compile(r"\b[sr]k_live_[A-Za-z0-9]{20,}\b"), "clave live de Stripe"),
    (re.compile(r"\bwhsec_[A-Za-z0-9]{24,}\b"), "secreto de webhook de Stripe"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "API key de Google"),
    (re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{20,}"), "client secret de Google OAuth"),
    (re.compile(r"\bsk-(?:proj|ant)-[A-Za-z0-9_-]{20,}\b"), "API key (OpenAI/Anthropic)"),
    (re.compile(r"\bnpm_[A-Za-z0-9]{36}\b"), "token de npm"),
    (re.compile(r"\bSG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}\b"), "API key de SendGrid"),
    (re.compile(r"\bsb_secret_[A-Za-z0-9_-]{20,}"), "secret key de Supabase"),
]
# Heurísticas (credencial_en_linea): lo que los patrones de arriba no ven —
# credenciales asignadas por nombre (password, DB_PASSWORD, clientSecret,
# "apiKey": en JSON), claves sin comillas en .env/YAML, URLs con usuario:clave
# y JWT. Se saltan rutas de tests (casi siempre credenciales falsas) y líneas
# kilométricas (bundles).
PALABRAS_CRED = {
    "password", "passwd", "pass", "pwd", "contrasena", "contraseña", "secret", "secreto", "token",
    "apikey", "privatekey", "credential", "credentials", "credencial", "credenciales", "pgpassword",
}
# Las elige una persona: pueden no llevar dígitos ("Tr@vieso!"). Al resto
# (tokens, API keys: generados) se le exige letra + dígito.
CLAVES_HUMANAS = {"password", "passwd", "pass", "pwd", "contrasena", "contraseña", "secret", "secreto", "pgpassword"}
SIMBOLOS_CLAVE = "!@#$%^&*+=?~"
# Último segmento del nombre que delata que NO guarda el secreto, sino algo sobre él.
SUFIJOS_NO_CRED = {
    "file", "path", "dir", "name", "field", "type", "url", "uri", "endpoint", "header", "env", "id", "ref",
    "length", "len", "min", "max", "ttl", "timeout", "expiry", "expires", "prefix", "regex", "pattern",
    "label", "hint", "placeholder", "policy", "format", "algorithm", "version", "hash", "digest", "count",
    "limit", "enabled", "required",
}
CLAVES_OBVIAS = {
    "password", "passwd", "secret", "postgres", "mysql", "mariadb", "mongodb", "redis", "rabbitmq", "root",
    "admin", "guest", "testing", "username", "usuario", "contraseña", "contrasena", "123456", "12345678",
}
RELLENOS = (
    "changeme", "example", "ejemplo", "placeholder", "your", "tu-", "tu_", "xxxx", "dummy", "sample", "replace",
    "secret", "password",
)
HOSTS_LOCALES = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "host.docker.internal"}
SUFIJOS_HOST_EJEMPLO = ("example.com", "example.org", "example.net", ".example", ".test", ".localhost", ".local")
EXT_CONFIG = (".yml", ".yaml", ".properties", ".ini", ".cfg", ".conf", ".toml", ".tfvars")
# El nombre solo puede empezar donde empieza su palabra (lookbehind + prefijo
# de dígitos/puntos/guiones): mismas coincidencias que sin ancla, pero una
# línea ancha sin espacios se recorre una vez, no una vez por carácter.
ASIGNA_COMILLAS_RE = re.compile(
    r"""(?<![\w.\-])[\d.\-]*(?P<n>[^\W\d][\w.\-]*)["']?(?:\s*:\s*[A-Za-z_][\w\[\]., |]{0,40}?)?\s*(?::=|=>|[:=])\s*(?P<q>["'])(?P<v>[^"'\s]{8,})(?P=q)"""
)
ASIGNA_CONFIG_RE = re.compile(
    r"""^\s*(?:export\s+|-\s+)?["']?(?P<n>[^\W\d][\w.\-]*)["']?\s*[:=]\s*["']?(?P<v>[^\s"'#]{8,})["']?\s*(?:#.*)?$"""
)
# Sin comillas y fuera de .env: `export NOMBRE=valor` (shell) y `ENV`/`ARG NOMBRE=valor` (Dockerfile).
ASIGNA_ENTORNO_RE = re.compile(r"""^\s*(?:export|ENV|ARG)\s+(?P<n>[A-Za-z_]\w*)=(?P<v>[^\s"'#;&|]{8,})""")
# Cadenas de conexión: `...;Password=...;` / `;Pwd=` (SQL Server, ODBC), `;AccountKey=` (Azure Storage)
# y `?password=` / `&password=` (solo cuenta en una URL jdbc:).
CONEXION_RE = re.compile(
    r"""(?i)(?:;\s*|(?P<url>[?&]))(?P<n>password|pwd|accountkey)=(?P<v>[^;&"'\s()]{8,})(?=[;&"'\s]|$)"""
)
URL_CRED_RE = re.compile(
    r"""\b[a-z][a-z0-9+.\-]{1,20}://(?P<u>[^\s:/@"'<>{}$]*):(?P<p>[^\s@/"'<>{}$,:]{6,})@(?P<h>[^\s/:"'@?#]+)"""
)
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.(eyJ[A-Za-z0-9_-]{8,})\.[A-Za-z0-9_-]{16,}")
RUTA_TEST_RE = re.compile(
    r"(?i)(?:^|/)(?:tests?|__tests__|specs?|fixtures|__mocks__|mocks|e2e|cypress|testdata)/"
    r"|(?:^|/)(?:test_[^/]*|[^/]*_test|[^/]*\.(?:test|spec)|conftest)\.[A-Za-z0-9]+$"
)
HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")
OID_RE = re.compile(r"^[0-9a-f]{40,64}$")  # SHA-1 o SHA-256, como los pasa git al hook
MARCADOR_HOOK = "stark (RDD)"
NOMBRE_COPIA = "stark-sello.py"  # copia autónoma de esta herramienta: <directorio git>/hooks/, nunca en el árbol
# Lo que dice el hook en un clon que no tiene la copia (no bloquea: CI es el respaldo).
AVISO_SIN_COPIA = (
    "stark: el candado de sellos no está instalado en este clon: este push NO se verificó. "
    "Para instalarlo: /stark:init (plugin stark de Claude Code)."
)
# Para un hook pre-push que no es de stark (el de un equipo, uno de husky): una
# sola línea que corre el candado si este clon lo tiene y propaga el rechazo. Guarda
# la entrada (las refs que pasa git) y se la devuelve al resto del hook: el de
# git-lfs, por ejemplo, también la lee.
LINEA_HOOK = (
    'stark_refs="$(mktemp)" || exit 1; cat >"$stark_refs"; '
    f'(s="$(git rev-parse --git-common-dir)/hooks/{NOMBRE_COPIA}"; [ -f "$s" ] || exit 0; '
    'for p in python3 python "py -3"; do $p -c "import sys; sys.exit(sys.version_info[0] != 3)" </dev/null >/dev/null 2>&1 '
    '&& exec $p "$s" verificar-push --remoto "$1" --url "$2"; done; echo "stark: no encuentro Python 3" >&2; exit 1) '
    '<"$stark_refs" || { rm -f "$stark_refs"; exit 1; }; exec <"$stark_refs"; rm -f "$stark_refs" || :'
)
FIRMA = """\
# Elaborado con stark

Este proyecto se construyó con **stark**, herramienta de Spec-Driven Development
de **@iamgabstark_** → https://github.com/GabrielaStark/stark

Guía rápida para quien lo mantiene:

- Las specs de `docs/` (requirements, design, tasks) se aprobaron ANTES del
  código que describen: son la fuente de verdad del sistema.
- Los JSON de `receipts/` registran cada aprobación humana: qué contenido
  exacto (sha256), cuándo y a nombre de quién.
- Los tags `stark-lote-*` del historial git sellan cada lote de código
  validado por un humano.

Con la herramienta se verifica todo — el plugin stark para Claude Code, o la
copia `stark-sello.py` que `instalar-hook` deja en `.git/hooks/`:
`python3 .git/hooks/stark-sello.py verificar-doc <spec>`

---
_Firma generada una sola vez, con el primer sello del repo. Si se elimina, no se regenera._
"""


def fallo(msg: str) -> None:
    print(f"❌ SELLO: {msg}")
    sys.exit(1)


def ok(msg: str) -> None:
    print(f"✅ SELLO: {msg}")


def git(*args: str) -> str:
    # UTF-8 explícito: en Windows el locale es cp1252 y git habla UTF-8
    # (nombres con acentos, rutas, mensajes de tag).
    r = subprocess.run(["git", *args], capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        fallo(f"git {' '.join(args)} falló: {r.stderr.strip()}")
    return r.stdout


def git_rc(*args: str) -> "subprocess.CompletedProcess":
    return subprocess.run(["git", *args], capture_output=True, encoding="utf-8", errors="replace")


def es_sha_cero(sha: str) -> bool:
    # OID nulo por contenido, no por longitud: cubre SHA-1 (40) y SHA-256 (64).
    return bool(sha) and set(sha) <= {"0"}


def raiz_repo() -> Path:
    return Path(git("rev-parse", "--show-toplevel").strip()).resolve()


def valida_nombre(nombre: str) -> str:
    n = (nombre or "").strip()
    if not n or "[" in n or "]" in n or "YYYY" in n or n.lower() == "nombre":
        fallo(f"nombre de aprobador inválido: {nombre!r}. Debe ser una persona real, sin placeholders.")
    return n


def quien_aprueba(por: "str | None") -> str:
    """La persona a cuyo nombre queda el sello: `--por`, o la identidad de git de este clon."""
    if por is not None:
        nombre = valida_nombre(por)
        if AGENTE_RE.match(nombre):
            fallo(f"--por {por!r} es el nombre de un agente, no de una persona. El sello registra a QUIEN aprueba: usa su nombre.")
        return nombre
    nombre = git_rc("config", "--get", "user.name").stdout.strip()
    email = git_rc("config", "--get", "user.email").stdout.strip().lower()
    if not nombre:
        fallo('no sé a nombre de quién sellar: git no tiene user.name en este clon. Pasa --por "Nombre Apellido".')
    if AGENTE_RE.match(nombre) or "[bot]" in nombre or email == "noreply@anthropic.com":
        fallo(
            f"la identidad de git de este entorno ({nombre}) es la de un agente, no la de quien aprueba.\n"
            '   Pasa --por "Nombre Apellido" con el nombre de la persona que da la aprobación.'
        )
    return valida_nombre(nombre)


def valida_fecha(fecha: str) -> bool:
    try:
        datetime.date.fromisoformat(fecha)
        return True
    except (ValueError, TypeError):
        return False


def ruta_canonica(artefacto: str) -> "tuple[str, Path]":
    raiz = raiz_repo()
    ruta = Path(artefacto)
    if ruta.is_symlink():
        fallo(f"{artefacto} es un symlink: los artefactos sellados deben ser archivos reales del repo.")
    absoluta = ruta.resolve() if ruta.is_absolute() else (Path.cwd() / ruta).resolve()
    try:
        rel = absoluta.relative_to(raiz)
    except ValueError:
        fallo(f"{artefacto} resuelve fuera del repo ({raiz}).")
    return rel.as_posix(), absoluta


def contenido_canonico(absoluta: Path, metodo: str = CANONICALIZACION) -> bytes:
    # El ESTADO de los checkboxes no forma parte del contenido aprobado —
    # marcar [x] al cerrar tareas no invalida el sello. checkbox-v2 ignora
    # además el fin de línea: un clon con CRLF (Windows, autocrlf) verifica igual.
    crudo = absoluta.read_bytes()
    if metodo != "checkbox-v1":
        crudo = crudo.replace(b"\r\n", b"\n")
    return CHECKBOX_RE.sub(rb"\1[ ]", crudo)


def hash_canonico(absoluta: Path, metodo: str = CANONICALIZACION) -> str:
    return "sha256:" + hashlib.sha256(contenido_canonico(absoluta, metodo)).hexdigest()


def ruta_receipt(rel: str, raiz: Path) -> Path:
    plano = rel.replace("/", "__")
    sufijo = hashlib.sha256(rel.encode("utf-8")).hexdigest()[:8]
    return raiz / RECEIPTS_DIR / f"{plano}.{sufijo}.json"


def escribe_atomico(destino: Path, texto: str) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".tmp")
    tmp.write_text(texto, encoding="utf-8")
    os.replace(tmp, destino)


def lee_receipt(rel: str, raiz: Path) -> "tuple[dict | None, str | None]":
    """(receipt, None) si el receipt de `rel` existe y está bien formado; (None, motivo) si no."""
    destino = ruta_receipt(rel, raiz)
    nombre = destino.relative_to(raiz)
    if not destino.is_file():
        return None, f"{rel} no tiene receipt ({nombre}). El documento no está aprobado."
    try:
        receipt = json.loads(destino.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None, f"receipt corrupto (JSON inválido): {nombre}"
    if not isinstance(receipt, dict):
        return None, f"receipt malformado (no es un objeto JSON): {nombre}"
    if receipt.get("schema") != SCHEMA:
        return None, f"receipt con schema desconocido ({receipt.get('schema')!r}, esperado {SCHEMA}): re-aprueba y re-sella."
    if receipt.get("artifact") != rel:
        return None, (
            f"el receipt es de OTRO artefacto ({receipt.get('artifact')!r}, no {rel!r}): "
            "un receipt no es transferible entre rutas."
        )
    por = receipt.get("approved_by")
    if not isinstance(por, str) or not por or "[" in por or "YYYY" in por or por.lower() == "nombre":
        return None, f"receipt con aprobador inválido: {por!r}"
    fecha = receipt.get("approved_at")
    if not isinstance(fecha, str) or not valida_fecha(fecha):
        return None, f"receipt con fecha inválida (debe ser una fecha real YYYY-MM-DD): {fecha!r}"
    if receipt.get("canonicalization", "checkbox-v1") not in CANONICALIZACIONES:
        return None, f"receipt con canonicalización desconocida ({receipt.get('canonicalization')!r}): actualiza stark."
    padres = receipt.get("derived_from", [])
    if not isinstance(padres, list) or any(
        not isinstance(p, dict) or not isinstance(p.get("artifact"), str) or not isinstance(p.get("artifact_hash"), str)
        or p["artifact"].startswith("/") or ".." in p["artifact"].split("/")
        for p in padres
    ):
        return None, f"receipt malformado (derived_from inválido): {nombre}"
    return receipt, None


def motivo_invalido(rel: str, raiz: Path, visitados: tuple = ()) -> "str | None":
    """None si `rel` coincide con su receipt y toda su cadena de padres sigue vigente; si no, el motivo."""
    absoluta = raiz / rel
    if not absoluta.is_file():
        return f"no existe el artefacto {rel}"
    receipt, motivo = lee_receipt(rel, raiz)
    if motivo:
        return motivo
    actual = hash_canonico(absoluta, receipt.get("canonicalization", "checkbox-v1"))
    if receipt.get("artifact_hash") != actual:
        return (
            f"{rel} CAMBIÓ después de aprobarse.\n"
            f"   aprobado: {receipt.get('artifact_hash')}\n"
            f"   actual:   {actual}\n"
            "   (Ni el estado de los checkboxes [ ]/[x] ni el fin de línea cuentan.)\n"
            "   La versión aprobada ya no es la versión presente: re-aprueba y re-sella antes de avanzar."
        )
    for padre in receipt.get("derived_from", []):
        p_rel = padre["artifact"]
        if p_rel in visitados:
            continue
        p_receipt, p_motivo = lee_receipt(p_rel, raiz)
        if p_motivo:
            return f"cadena rota: {rel} se aprobó sobre {p_rel}, que ya no tiene una aprobación válida.\n   {p_motivo}"
        if p_receipt.get("artifact_hash") != padre["artifact_hash"]:
            return (
                f"cadena rota: {rel} se aprobó sobre una versión de {p_rel} que ya no es la vigente "
                f"({p_rel} se re-aprobó después).\n"
                f"   Revisa {rel} contra el {p_rel} actual y, con nueva aprobación humana, re-séllalo (--re-sellar)."
            )
        p_motivo = motivo_invalido(p_rel, raiz, visitados + (rel,))
        if p_motivo:
            return p_motivo if p_motivo.startswith("cadena rota") else f"cadena rota en {p_rel}: {p_motivo}"
    return None


# Cobertura: lo que el método ya le pide al tasks.md (ningún criterio huérfano),
# comprobado por máquina. Lee solo lo que los documentos numeran; si no es el
# formato del método no opina (None): nunca bloquea por no entender.
REQUISITO_RE = re.compile(r"Requirement\s+(\d+)\b", re.I)
ZONAS = (("nfr", re.compile(r"Non-Functional Requirements\b", re.I)), ("inv", re.compile(r"Invariantes Preservadas\b", re.I)))
TAREA_RE = re.compile(r"\s*[-*]\s+\[[^\]]?\]\s+(\d+(?:\.\d+)*[a-z]?)[.)]?\s+(.*)")
# Una tarea que verifica, por los títulos que el método les da: `Tests …`, `Blindar …`, `Validar …`, `Verificar …`.
TAREA_PRUEBA_RE = re.compile(r"\b(tests?|pruebas?|blindar|validar|verificar|e2e)\b", re.I)
FOOTER = r"[_*]{{1,2}}{}:[_*]{{0,2}}\s*([^_*|\n]*)"  # `_Requirements: 1.1, 1.2_` (y con asteriscos)
HASTA = r"\s*(?:[-–—]|\.{2,}|\ba\b|\bal\b|\bhasta\b)\s*"
NFR = r"NFR[\s\-_.]?"
MANUAL = "Aceptaci[oó]n manual"  # `_Aceptación manual: 3.2_ — motivo`: lo que se acepta mirándolo, no con una prueba


def lineas_utiles(ruta: Path):
    """Las líneas de un Markdown, sin bloques de código ni comentarios HTML: ahí van ejemplos, no contenido."""
    texto = re.sub(r"<!--.*?-->", "", ruta.read_text(encoding="utf-8", errors="replace"), flags=re.S)
    en_bloque = False
    for linea in texto.splitlines():
        if linea.lstrip().startswith(("```", "~~~")):
            en_bloque = not en_bloque
        elif not en_bloque:
            yield linea


def ids_del_requirements(ruta: Path) -> "tuple[list, list, list]":
    """(criterios `N.M`, no funcionales `NFR n`, invariantes `I.n`) que el requirements numera.

    Una numeración que no se entiende (repetida, desordenada) se deja fuera entera: mejor no opinar.
    """
    por_requisito, nfr, invariantes = {}, [], []
    req = zona = None
    nivel = 0
    for linea in lineas_utiles(ruta):
        h = re.match(r"(#{1,6})\s+(.*)", linea)
        if h:
            m = REQUISITO_RE.match(h.group(2))
            if m:
                req, zona = m.group(1), None
            elif req and re.match(r"Acceptance Criteria\b", h.group(2), re.I):
                zona, nivel = "criterios", len(h.group(1))
            elif len(h.group(1)) <= 2:
                req, zona = None, next((z for z, patron in ZONAS if patron.match(h.group(2))), None)
            elif zona == "criterios" and len(h.group(1)) <= nivel:
                zona = None
            elif zona == "nfr" and re.match(rf"\**{NFR}(\d+)\b", h.group(2), re.I):
                nfr.append(int(re.match(rf"\**{NFR}(\d+)", h.group(2), re.I).group(1)))
        elif zona == "criterios":
            m = re.match(rf" {{0,3}}(?:{req}\.)?(\d+)[.)]\s+\S", linea) or re.match(rf" {{0,3}}{req}\.(\d+)\s+\S", linea)
            if m:
                por_requisito.setdefault(req, []).append(int(m.group(1)))
        elif zona == "nfr":
            m = re.match(r" {0,3}(\d+)[.)]\s+\S", linea) or re.match(rf" {{0,3}}(?:[-*]\s+)?\**{NFR}(\d+)\b", linea, re.I)
            if m:
                nfr.append(int(m.group(1)))
        elif zona == "inv":
            m = re.match(r" {0,3}(?:\d+[.)]\s+|[-*]\s+|\|\s*)?\**I\.?(\d+)\b", linea)
            if m and f"I.{m.group(1)}" not in invariantes:
                invariantes.append(f"I.{m.group(1)}")

    def en_orden(numeros: list) -> bool:
        return all(a < b for a, b in zip(numeros, numeros[1:]))

    criterios = [f"{r}.{n}" for r, numeros in por_requisito.items() if en_orden(numeros) for n in numeros]
    return criterios, [f"NFR {n}" for n in nfr] if en_orden(nfr) else [], invariantes


def tareas_del_plan(ruta: Path) -> "tuple[list, str]":
    """([título, `_Requirements:` | None, `_Invariants:` | None, número] por tarea, lo declarado en `_Sin cubrir:`).
    Lo declarado en `_Aceptación manual:` queda en `tareas_del_plan.manual` (lo lee `cobertura`)."""
    tareas, fuera, manual = [], [], []
    for linea in lineas_utiles(ruta):
        fuera += re.findall(FOOTER.format("Sin cubrir"), linea)
        manual += re.findall(FOOTER.format(MANUAL), linea)
        m = TAREA_RE.match(linea)
        if m:
            tareas.append([m.group(2), None, None, m.group(1)])
        elif tareas:
            for i, clave in ((1, "Requirements"), (2, "Invariants")):
                footer = re.search(FOOTER.format(clave), linea)
                if footer and tareas[-1][i] is None:
                    tareas[-1][i] = footer.group(1)
    tareas_del_plan.manual = ",".join(manual)
    return tareas, ",".join(fuera)


def citas(lista: "str | None", todas: bool = False, estricto: bool = False) -> set:
    """Los ids que cita un footer: `1.2`, `NFR 2`, `I.4`; un rango (`1.2-1.4`, `I.1 a I.5`, `I.1, ..., I.5`);
    un requisito entero (`3` vale por `3.*`). Las notas entre paréntesis no cuentan. Con `todas`, esa palabra
    vale por todo (`*`): así cierra el método su tarea final de invariantes. `estricto`: solo ids sueltos, sin texto."""
    texto = lista or ""
    ids = {"*"} if todas and re.search(r"\btod[ao]s\b", texto, re.I) else set()
    texto = re.sub(r"\([^)]*\)", "", texto).replace("…", "...")
    for parte in re.sub(r"\s*,\s*(\.{2,})\s*,\s*", r" \1 ", texto).split(","):
        parte = parte.strip().rstrip(".").strip()
        rango = re.fullmatch(rf"(\d+\.)(\d+){HASTA}(?:\1)?(\d+)", parte) or re.fullmatch(
            rf"({NFR}|I\.?)(\d+){HASTA}(?:{NFR}|I\.?)?(\d+)", parte, re.I)
        if rango and 0 <= int(rango.group(3)) - int(rango.group(2)) < 200:
            familia = rango.group(1) if rango.group(1)[0].isdigit() else "I." if rango.group(1)[0] in "Ii" else "NFR "
            ids |= {f"{familia}{k}" for k in range(int(rango.group(2)), int(rango.group(3)) + 1)}
        elif re.fullmatch(r"(?:Requirement\s+)?\d+", parte, re.I):
            ids.add(parte.split()[-1] + ".*")
        else:
            busca = re.fullmatch if estricto else re.findall
            for patron, forma in ((r"(?<![\d.])(\d+\.\d+)(?!\.?\d)", "{}"), (rf"{NFR}(\d+)", "NFR {}"), (r"\bI\.?(\d+)\b", "I.{}")):
                hallado = busca(patron, parte, re.I if "NFR" in forma else 0)
                ids |= {forma.format(n) for n in ((hallado.groups() if hallado else ()) if estricto else hallado)}
    return ids


def cobertura(tasks: Path) -> "tuple[str, list] | None":
    """(resumen, huecos) de un tasks.md frente al requirements.md de su carpeta.

    None si no aplica: no es un tasks.md, o alguno de los dos no trae la numeración
    del método (ruta corta, un formato propio). Huecos: criterios o no funcionales que
    ninguna tarea cita, los que solo citan tareas de implementación, invariantes sin
    tarea y citas a lo que el requirements no numera. Lo que el plan declara
    `_Sin cubrir: …_` no es hueco: es una decisión escrita, y el resumen la dice.
    """
    requirements = tasks.parent / "requirements.md"
    if tasks.name != "tasks.md" or not requirements.is_file():
        return None
    criterios, nfr, invariantes = ids_del_requirements(requirements)
    tareas, fuera = tareas_del_plan(tasks)
    if not criterios or all(t[1] is None for t in tareas):
        return None

    def citados(footer: int, solo_pruebas: bool = False) -> set:
        return set().union(*(citas(t[footer], todas=footer == 2) for t in tareas if not solo_pruebas or TAREA_PRUEBA_RE.search(t[0])))

    def falta(c: str, ids: set) -> bool:
        return c not in ids and f"{c.split('.')[0]}.*" not in ids and "*" not in ids

    def cuenta(n: int, uno: str, varios: str) -> str:
        return f"{n} {uno if n == 1 else varios}"

    todos, probados = citados(1), citados(1, solo_pruebas=True)
    manuales = citas(tareas_del_plan.manual, estricto=True)
    probados |= manuales
    con_invariantes = bool(invariantes) and any(t[2] is not None for t in tareas)
    de_invariantes = citados(2) if con_invariantes else set()
    excluidos = citas(fuera, estricto=True)
    exigibles = [c for c in criterios + nfr if falta(c, excluidos)]
    numerados = {c.split(".")[0] for c in criterios}
    fantasmas = (
        {c for c in todos if re.fullmatch(r"\d+\.\d+", c) and c.split(".")[0] in numerados and c not in criterios}
        | ({c for c in todos if c.startswith("NFR") and c not in nfr} if nfr else set())
        | {c for c in de_invariantes if c.startswith("I.") and c not in invariantes}
    )
    huecos = [
        ("sin ninguna tarea", [c for c in exigibles if falta(c, todos)]),
        ("sin tarea de pruebas (solo los citan tareas de implementación)",
         [c for c in exigibles if not falta(c, todos) and falta(c, probados)]),
        ("invariantes sin tarea", [i for i in invariantes if con_invariantes and falta(i, de_invariantes | excluidos)]),
        ("citas a lo que el requirements no numera",
         sorted(fantasmas, key=lambda c: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", c)])),
    ]
    resumen = cuenta(len(criterios), "criterio", "criterios")
    if nfr:
        resumen += " y " + cuenta(len(nfr), "no funcional", "no funcionales")
    resumen += ", cada uno con su tarea y su tarea de pruebas"
    if con_invariantes:
        resumen += "; " + cuenta(len(invariantes), "invariante", "invariantes") + ", cada una con tarea"
    a_mano = [c for c in criterios + nfr if c in manuales]
    if a_mano:
        resumen += f" (de aceptación manual: {', '.join(a_mano)})"
    declarados = [c for c in criterios + nfr + invariantes if not falta(c, excluidos)]
    if declarados:
        resumen += f" — salvo lo que el plan declara sin cubrir: {', '.join(declarados)}"
    return resumen, [f"{que}: {', '.join(ids)}" for que, ids in huecos if ids]


# Evidencia por criterio al cerrar un lote: cada criterio que prueban las tareas del lote tiene una
# prueba que lo nombra — `[1.2]` en su nombre o en su línea — y la suite que la contiene pasó sobre
# ese commit; o el plan lo declaró de aceptación manual y quien aprueba el lote lo acepta con su firma.
# Solo para planes aprobados con la cobertura (2.6+): lo anterior no se toca. Ante la duda, no opina.
MARCA_RE = re.compile(r"\[((?:\d+\.\d+|NFR ?\d+)(?:\s*,\s*(?:\d+\.\d+|NFR ?\d+))*)\]")
OMITIDA_RE = re.compile(r"\.skip\b|\bx(?:it|describe|test)\b|\.todo\b|@Disabled|@Ignore|mark\.skip|\bt\.Skip|\bskip\s*:\s*true")
ARCHIVO_PRUEBA_RE = re.compile(
    r"(^|/)(tests?|specs?|__tests__|e2e)/|[._-](test|spec)s?\.[A-Za-z0-9]+$|(^|/)test_[^/]*$|Tests?\.[A-Za-z0-9]+$"
)


def plan_del_lote(lote_id: str, raiz: Path) -> "Path | None":
    """El tasks.md del lote: el de la feature (`<feature>-<n>`) si existe; si no, docs/tasks.md."""
    partes = lote_id.split("-")
    for i in range(len(partes) - 1, 0, -1):
        plan = raiz / "docs" / "features" / "-".join(partes[:i]) / "tasks.md"
        if plan.is_file():
            return plan
    plan = raiz / "docs" / "tasks.md"
    return plan if plan.is_file() else None


def tareas_elegidas(texto: str, tareas: list) -> list:
    """Las tareas que nombra `--tareas`: `4-7` (con 4a, 5b…), `3, 4a`, `3 a 6`."""
    def clave(n: str) -> tuple:
        m = re.match(r"(\d+)(.*)", n)
        return int(m.group(1)), m.group(2)

    def dentro(n: str, tope: str) -> bool:  # `7` como tope incluye 7a, 7b…
        return clave(n) <= clave(tope) or (tope.isdigit() and clave(n)[0] == int(tope))

    elegidas = []
    for parte in re.split(r"\s*,\s*", texto.strip()):
        rango = re.fullmatch(rf"(\d+[a-z]?(?:\.\d+)*){HASTA}(\d+[a-z]?(?:\.\d+)*)", parte)
        for t in tareas:
            if (rango and clave(rango.group(1)) <= clave(t[3]) and dentro(t[3], rango.group(2))) or (
                    re.fullmatch(r"\d+[a-z]?(?:\.\d+)*", parte) and dentro(t[3], parte) and clave(parte) <= clave(t[3])):
                if t not in elegidas:
                    elegidas.append(t)
    return elegidas


def marcas_de_prueba(raiz: Path) -> dict:
    """{criterio: archivo} de las pruebas versionadas que lo nombran (`[1.2]`, `[1.2, NFR 1]`), sin las omitidas."""
    marcas = {}
    for rel in git("ls-files").splitlines():
        if not ARCHIVO_PRUEBA_RE.search(rel):
            continue
        ruta = raiz / rel
        try:
            if ruta.stat().st_size > 2_000_000:
                continue
            lineas = ruta.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, linea in enumerate(lineas):
            if OMITIDA_RE.search(linea) or (i and OMITIDA_RE.search(lineas[i - 1]) and lineas[i - 1].lstrip().startswith("@")):
                continue
            for grupo in MARCA_RE.findall(linea):
                for c in re.split(r"\s*,\s*", grupo):
                    c = re.sub(r"NFR ?", "NFR ", c)
                    marcas.setdefault(c, rel)
    return marcas


def evidencia_del_lote(lote_id: str, texto_tareas: "str | None") -> "tuple[list, list, str]":
    """(evidencia "1.2 → test/x.test.js", criterios sin evidencia, nota). Con nota, no se comprobó: no bloquea."""
    raiz = raiz_repo()
    plan = plan_del_lote(lote_id, raiz)
    if not plan or not (plan.parent / "requirements.md").is_file():
        return [], [], ""  # ruta corta o sin plan: no aplica, y no hay nada que decir
    rel = plan.relative_to(raiz).as_posix()
    receipt = lee_receipt(rel, raiz)[0]
    if not receipt or "coverage" not in receipt:
        return [], [], ""  # plan aprobado antes de la 2.6: no se le exige lo que no se le pidió
    if not texto_tareas:
        return [], [], f"evidencia por criterio NO comprobada: falta `--tareas` (las tareas del lote en {rel})"
    tareas, _ = tareas_del_plan(plan)
    elegidas = tareas_elegidas(texto_tareas, tareas)
    if not elegidas:
        return [], [], f"evidencia por criterio NO comprobada: `--tareas {texto_tareas}` no nombra tareas de {rel}"
    criterios, nfr, _ = ids_del_requirements(plan.parent / "requirements.md")
    validos = criterios + nfr
    manuales = citas(tareas_del_plan.manual, estricto=True)

    def expande(ids: set) -> list:
        return [c for c in validos if c in ids or f"{c.split('.')[0]}.*" in ids]

    del_lote = expande(set().union(*(citas(t[1]) for t in elegidas if TAREA_PRUEBA_RE.search(t[0]))))
    del_lote += [c for c in expande(set().union(*(citas(t[1]) for t in elegidas))) if c in manuales and c not in del_lote]
    if not del_lote:
        return [], [], ""
    marcas = marcas_de_prueba(raiz)
    evidencia = [f"{c} → {marcas[c]}" if c in marcas else f"{c} → aceptación manual" for c in del_lote if c in marcas or c in manuales]
    faltan = [c for c in del_lote if c not in marcas and c not in manuales]
    return evidencia, faltan, ""


def exige_evidencia(lote_id: str, texto_tareas: "str | None") -> "list | None":
    evidencia, faltan, nota = evidencia_del_lote(lote_id, texto_tareas)
    if nota:
        print(f"ℹ️  SELLO: {nota}.")
        return None
    if faltan:
        fallo(
            f"lote {lote_id}: criterios sin una prueba que los nombre: {', '.join(faltan)}\n"
            "   Cada criterio que prueban las tareas del lote lleva su número en el nombre de la prueba que lo\n"
            "   demuestra — `[1.2]`, o en un comentario en su misma línea si el lenguaje no deja —, y la suite pasa.\n"
            "   Lo que no se puede probar en automático lo declara el plan: `_Aceptación manual: 1.2_` y el motivo.\n"
            "   El lote queda pendiente de sello: agrega o nombra la prueba y comprueba con `sello.py evidencia`."
        )
    return evidencia or None


def comprobar_evidencia(lote_id: str, texto_tareas: "str | None") -> None:
    evidencia = exige_evidencia(lote_id, texto_tareas)
    if evidencia:
        ok(f"lote {lote_id}: cada criterio con evidencia — " + "; ".join(evidencia) + ".")
        print("   Al sellar, la suite corre sobre el commit: estas pruebas tienen que pasar.")
    elif not evidencia_del_lote(lote_id, texto_tareas)[2]:
        ok(f"lote {lote_id}: sin criterios que comprobar (aplica a las tareas de pruebas de un plan aprobado desde stark 2.6).")


def exige_cobertura(rel: str, absoluta: Path) -> "str | None":
    """El resumen de cobertura de `rel`, o None si no aplica. Con huecos, falla y los lista."""
    resultado = cobertura(absoluta)
    if not resultado:
        return None
    resumen, huecos = resultado
    if huecos:
        fallo(
            f"{rel} no cubre todo lo aprobado en {(Path(rel).parent / 'requirements.md').as_posix()}:\n"
            + "\n".join(f"   - {h}" for h in huecos) + "\n"
            "   Cada criterio se cita en el footer `_Requirements:` de la tarea que lo cumple y de la que lo prueba\n"
            "   (título con `Tests`, `Blindar`, `Validar` o `Verificar`); cada invariante, en un `_Invariants:`.\n"
            "   Lo que se deja fuera a propósito se declara en el plan, a la vista de quien lo aprueba:\n"
            "   `_Sin cubrir: 3.2_` seguido del motivo. Se corrige en el tasks.md, no en el requirements."
        )
    return resumen


def comprobar_cobertura(artefacto: "str | None") -> None:
    if not artefacto:
        # Sin artefacto: cada tasks.md tocado y pendiente de aprobar (nunca sellado, o cambiado después).
        # Es lo que corre el plugin cuando el agente de tareas termina; con todo cubierto, calla.
        raiz = raiz_repo()
        for plan in sorted([raiz / "docs" / "tasks.md", *raiz.glob("docs/features/*/tasks.md")]):
            rel = plan.relative_to(raiz).as_posix()
            if plan.is_file() and git("status", "--porcelain", "--", rel).strip() and motivo_invalido(rel, raiz):
                exige_cobertura(rel, plan)
        return
    rel, absoluta = ruta_canonica(artefacto)
    if not absoluta.is_file():
        fallo(f"no existe el artefacto {artefacto}")
    resumen = exige_cobertura(rel, absoluta)
    if resumen:
        ok(f"{rel}: {resumen}.")
    else:
        ok(f"{rel}: sin cobertura que comprobar (aplica a un tasks.md con footers `_Requirements:` y su requirements.md numerado).")


def sellar_doc(artefacto: str, por: "str | None" = None, re_sellar: bool = False) -> None:
    por = quien_aprueba(por)
    rel, absoluta = ruta_canonica(artefacto)
    if not absoluta.is_file():
        fallo(f"no existe el artefacto {artefacto}")
    if not (rel.startswith("docs/") or rel in NO_CODIGO):
        fallo(
            f"sellar-doc es para artefactos de documentación (docs/ o {', '.join(sorted(NO_CODIGO))}): "
            f"{rel} es código. El código se valida por lote y se sella con sellar-lote."
        )
    raiz = raiz_repo()
    destino = ruta_receipt(rel, raiz)
    if destino.is_file() and not re_sellar:
        try:
            r = json.loads(destino.read_text(encoding="utf-8"))
            quien = f"{r.get('approved_by')} el {r.get('approved_at')}"
        except (json.JSONDecodeError, AttributeError):
            quien = "(receipt ilegible)"
        fallo(
            f"{rel} ya tiene receipt (aprobado por {quien}). Re-sellar PISA esa aprobación:\n"
            "   hazlo solo tras una NUEVA aprobación humana explícita, con --re-sellar."
        )
    # Cadena: no se aprueba un hijo sobre un padre sin aprobar o cambiado.
    derivado = []
    for nombre in CADENA.get(Path(rel).name, ()):
        p_rel = (Path(rel).parent / nombre).as_posix()
        if not (raiz / p_rel).is_file():
            continue
        motivo = motivo_invalido(p_rel, raiz)
        if motivo:
            fallo(
                f"{rel} se aprueba SOBRE {p_rel}, y ese no tiene una aprobación vigente:\n   {motivo}\n"
                f"   Aprueba y sella primero {p_rel}."
            )
        derivado.append({"artifact": p_rel, "artifact_hash": lee_receipt(p_rel, raiz)[0]["artifact_hash"]})
    cubre = exige_cobertura(rel, absoluta)  # antes de estampar: un plan con huecos no se toca
    hoy = datetime.date.today().isoformat()
    sello = f"> Aprobado por {por} — {hoy}"
    crudo = absoluta.read_bytes()
    salto = "\r\n" if b"\r\n" in crudo else "\n"  # se respeta el fin de línea del archivo
    lineas = crudo.decode("utf-8").splitlines()
    reemplazada = False
    for i, linea in enumerate(lineas):
        if linea.startswith("> Estado: PENDIENTE") or linea.startswith("> Aprobado por "):
            lineas[i] = sello
            reemplazada = True
            break
    if not reemplazada:
        for i, linea in enumerate(lineas):
            if linea.startswith("# "):
                lineas[i + 1 : i + 1] = ["", sello]
                break
        else:
            fallo(f"{rel} no tiene título H1 donde estampar el sello")
    absoluta.write_bytes((salto.join(lineas) + salto).encode("utf-8"))

    receipt = {
        "schema": SCHEMA,
        "sello_version": VERSION,
        "artifact": rel,
        "artifact_hash": hash_canonico(absoluta),
        "canonicalization": CANONICALIZACION,
        "approved_by": por,
        "approved_at": hoy,
    }
    if derivado:
        receipt["derived_from"] = derivado
    if cubre:
        receipt["coverage"] = cubre  # lo que se comprobó al aprobar el plan, excepciones declaradas incluidas
    primera_vez = not (raiz / RECEIPTS_DIR).is_dir()
    escribe_atomico(destino, json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    ok(f"{rel} sellado por {por} ({hoy}). Receipt: {destino.relative_to(raiz)}")
    if derivado:
        print("   Aprobado sobre: " + ", ".join(d["artifact"] for d in derivado) + " (si alguno se re-aprueba, este se revisa).")
    if cubre:
        print(f"   Cobertura: {cubre}.")
    # La firma va atada al NACIMIENTO de docs/.stark/, no a la ausencia del
    # archivo: una sola vez por repo. Borrarla es decisión del dueño — no vuelve.
    firma = raiz / RUTA_FIRMA
    if primera_vez and not firma.is_file():
        escribe_atomico(firma, FIRMA)
        print(f"   Primer sello del repo: firma de origen en {RUTA_FIRMA} (una sola vez; si se elimina, no se regenera).")


def verificar_doc(artefacto: str) -> None:
    rel, absoluta = ruta_canonica(artefacto)
    if not absoluta.is_file():
        fallo(f"no existe el artefacto {artefacto}")
    raiz = raiz_repo()
    motivo = motivo_invalido(rel, raiz)
    if motivo:
        fallo(motivo)
    receipt = lee_receipt(rel, raiz)[0]
    padres = [p["artifact"] for p in receipt.get("derived_from", [])]
    cadena = f" Cadena vigente: {', '.join(padres)}." if padres else ""
    ok(f"{rel} coincide con lo aprobado por {receipt['approved_by']} el {receipt['approved_at']}.{cadena}")


def exige_tree_limpio(untracked: bool = True) -> None:
    # Al SELLAR cuenta todo, untracked incluido: la suite corre sobre el árbol
    # de trabajo y debe ser exactamente el commit. Al EMPUJAR solo cuentan los
    # archivos versionados: un untracked no viaja ni altera lo ya sellado.
    modo = "all" if untracked else "no"
    porcelain = git("status", "--porcelain", f"--untracked-files={modo}", "--ignore-submodules=none").strip()
    if porcelain:
        que = "archivos modificados, staged o untracked" if untracked else "cambios sin commitear en archivos versionados"
        fallo(
            f"working tree sucio ({que}):\n"
            + porcelain
            + "\n   Lo validado debe ser exactamente lo commiteado: commitea o descarta antes de sellar/pushear."
        )


def sellar_lote(lote_id: str, por: "str | None", invariantes: bool, tests: "str | None" = None,
                tareas: "str | None" = None) -> None:
    por = quien_aprueba(por)
    if not ID_LOTE_RE.match(lote_id):
        fallo(f"id de lote inválido: {lote_id!r} (usa [A-Za-z0-9._-]; en mantenimiento: <feature>-<n>).")
    exige_tree_limpio()
    tag = f"{PREFIJO_TAG}{lote_id}"
    if git("tag", "-l", tag).strip():
        sellado = git_rc("rev-list", "-n", "1", f"refs/tags/{tag}").stdout.strip()
        head = git("rev-parse", "HEAD").strip()
        if sellado == head:
            fallo(f"el tag {tag} ya existe y sella este mismo commit: no hay nada que volver a sellar.")
        if sellado and git_rc("merge-base", "--is-ancestor", sellado, head).returncode == 0:
            fallo(
                f"el tag {tag} ya existe y sella un commit anterior ({sellado[:12]}). Un lote se sella una sola vez:\n"
                "   los commits posteriores son otro lote — séllalos con otro id (¿features distintas? usa <feature>-<n>)."
            )
        fallo(
            f"el tag {tag} ya existe, pero el commit que selló ({sellado[:12]}) ya no está en esta rama\n"
            "   (¿amend o rebase después de sellar?). El sello vale para el commit exacto y no se mueve:\n"
            f"   revalida el commit actual y séllalo con otro id (p. ej. {lote_id}b)."
        )
    por_criterio = exige_evidencia(lote_id, tareas) if tests else None  # antes de correr la suite: falla rápido
    if tests:
        # Evidencia en vez de declaración: la suite corre sobre el commit exacto
        # que se va a sellar (el tree ya está limpio) y un rojo no se sella.
        print(f"   Ejecutando la suite sobre el commit a sellar: {tests}", flush=True)
        rc = subprocess.run(tests, shell=True, cwd=raiz_repo()).returncode
        if rc != 0:
            fallo(f"la suite terminó en rojo (exit {rc}): `{tests}`. Un lote con tests fallando no se sella.")
        evidencia = f"Tests: PASS (ejecutado por sello: `{' '.join(tests.split())}` → exit 0)"
    else:
        evidencia = "Tests: PASS (declarado por quien aprueba; sello no ejecutó la suite)"
    hoy = datetime.date.today().isoformat()
    if invariantes:
        # --invariantes no ejecuta nada: el tag lo dice. Los tags anteriores traen "Invariantes: PASS" a secas.
        evidencia += "\nInvariantes: PASS (declarado por quien aprueba; sello no las verificó)"
    if por_criterio:
        evidencia += "\nEvidencia por criterio: " + "; ".join(por_criterio)
    msg = f"{evidencia}\nAprobado por: {por}\nFecha: {hoy}\nSello: v{VERSION}"
    git("tag", "-a", tag, "-m", msg)
    head = git("rev-parse", "HEAD").strip()
    ok(f"lote {lote_id} sellado: tag {tag} → commit {head} (por {por}, {hoy}).")
    print("   " + evidencia.replace("\n", "\n   "))
    print(
        "   Empuja con `git push`: el tag viaja con su rama (push.followTags, lo activa instalar-hook).\n"
        f"   Sin esa opción: git push <remoto> <rama> refs/tags/{tag}"
    )


def tag_valido_en(sha: str) -> "str | None":
    tags = [t for t in git("tag", "--points-at", sha).splitlines() if t.startswith(PREFIJO_TAG)]
    for tag in tags:
        if git_rc("cat-file", "-t", f"refs/tags/{tag}").stdout.strip() != "tag":
            continue  # lightweight: el mensaje sería el del commit, no una aprobación
        contenido = git("tag", "-l", "--format=%(contents)", tag)
        m = re.search(r"Aprobado por: (.+)", contenido)
        f = re.search(r"Fecha: (\S+)", contenido)
        if (
            "Tests: PASS" in contenido
            and m and "[" not in m.group(1) and "YYYY" not in m.group(1)
            and f and valida_fecha(f.group(1))
        ):
            return tag
    return None


def solo_docs(archivos: list) -> bool:
    return all(a in NO_CODIGO or a in INFRA_SELLO or a.startswith("docs/") for a in archivos)


def hook_versionado(sha: str, ruta: str) -> bool:
    """¿`ruta` es, en ese commit, el hook pre-push de stark tal cual lo escribe sello.py?

    Con husky o .githooks el hook se commitea: es parte del candado, no del producto, y
    no pide sello de lote. Editado, borrado o con otro contenido, es código como cualquiera.
    """
    if ruta.rsplit("/", 1)[-1] != "pre-push":
        return False
    r = subprocess.run(["git", "show", f"{sha}:{ruta}"], capture_output=True)
    return r.returncode == 0 and hook_es_de_stark(r.stdout.decode("utf-8", errors="replace"))


def ramas_principales(remoto: "str | None") -> list:
    """main, master y la rama principal del remoto: las protegidas si nadie configura otra cosa."""
    patrones = list(RAMAS_PROTEGIDAS)
    if remoto:
        r = git_rc("symbolic-ref", "--quiet", "--short", f"refs/remotes/{remoto}/HEAD")
        principal = r.stdout.strip()[len(remoto) + 1:] if r.returncode == 0 else ""
        if principal and principal not in patrones:
            patrones.append(principal)
    return patrones


def ramas_protegidas(raiz: Path, remoto: "str | None", en: "str | None" = None) -> list:
    """Patrones (glob) de las ramas donde se exige sello de lote. El resto son de trabajo.

    Con `en` (un commit), los del config de ESE commit en vez del árbol de trabajo:
    lo que una rama tiene hoy en el remoto. Ahí un config ilegible no se puede
    corregir desde este clon: vale como si no existiera.
    """
    if en:
        r = subprocess.run(["git", "show", f"{en}:{RUTA_CONFIG}"], capture_output=True)
        crudo = r.stdout if r.returncode == 0 else None
    else:
        cfg = raiz / RUTA_CONFIG
        crudo = cfg.read_bytes() if cfg.is_file() else None
    if crudo is not None:
        try:
            datos = json.loads(crudo.decode("utf-8"))
        except ValueError:  # JSON o UTF-8 inválidos
            datos = None
        lista = datos.get("ramas_protegidas") if isinstance(datos, dict) else None
        valida = isinstance(lista, list) and all(isinstance(x, str) and x for x in lista)
        if not en and not isinstance(datos, dict):
            fallo(f"{RUTA_CONFIG} no es un objeto JSON válido: corrígelo o bórralo (sin él se protegen main y master).")
        if not en and lista is not None and not valida:
            fallo(f'{RUTA_CONFIG}: "ramas_protegidas" debe ser una lista de ramas o patrones, p. ej. ["main", "release/*"].')
        if valida:
            return lista
    return ramas_principales(remoto)


def ref_protegida(ref: str, patrones: list) -> bool:
    # Solo una rama puede ser "de trabajo": un tag de release o cualquier otra ref lleva candado siempre.
    if not ref.startswith("refs/heads/"):
        return True
    rama = ref[len("refs/heads/"):]
    return any(fnmatch.fnmatchcase(rama, p) for p in patrones)


def archivos_de_commit(sha: str) -> list:
    # --no-renames: un rename código→docs/ aparece como borrado + alta y se
    # clasifica por AMBAS rutas. -c cubre merges con cambios propios; --root,
    # el commit inicial.
    salida = git("diff-tree", "-r", "-c", "--root", "--no-commit-id", "--name-only", "--no-renames", "-z", sha)
    return [a for a in salida.split("\0") if a]


_REFS_REMOTO: dict = {}


def refs_del_remoto(remoto: "str | None") -> list:
    """(sha, ref) de las ramas y tags que el remoto reporta AHORA: una sola consulta por ejecución.

    El `--` impide que un nombre de remoto con forma de opción se lea como tal.
    Si la consulta falla, la lista queda vacía: nada se excusa (fail-closed).
    """
    if not remoto:
        return []
    if remoto not in _REFS_REMOTO:
        r = git_rc("ls-remote", "--heads", "--tags", "--", remoto)
        lineas = [l.split() for l in r.stdout.splitlines()] if r.returncode == 0 else []
        _REFS_REMOTO[remoto] = [(p[0], p[1]) for p in lineas if len(p) >= 2]
    return _REFS_REMOTO[remoto]


_ANCLAS: dict = {}


def anclas_del_remoto(remoto: "str | None", sellos: bool) -> list:
    """`^sha` de lo que el remoto ya tiene, y por eso una ref NUEVA no vuelve a entregar. Una vez por ejecución.

    Sale de lo que el remoto reporta AHORA (ls-remote), no de la caché local de
    remote-tracking, que puede estar obsoleta o manipulada. Para secretos cuenta
    todo. Para sellos (`sellos`) solo las ramas PROTEGIDAS según el config que cada
    una tiene allá —no el de este clon, que puede estar sin commitear—: en una rama
    de trabajo puede vivir código sin sellar, y un tag lo puede sembrar cualquiera
    (también uno stark-lote-* hecho a mano). Un sha que no existe en este clon no
    se puede excluir: se enumera de más, nunca de menos (fail-closed).
    """
    clave = (remoto, sellos)
    if clave not in _ANCLAS:
        anclas = []
        for sha, ref in refs_del_remoto(remoto):
            if sellos and not ref.startswith("refs/heads/"):
                continue
            if git_rc("cat-file", "-e", f"{sha}^{{commit}}").returncode != 0:
                continue
            if not sellos or ref_protegida(ref, ramas_protegidas(Path("."), remoto, en=sha)):
                anclas.append(f"^{sha}")
        _ANCLAS[clave] = anclas
    return _ANCLAS[clave]


def commits_introducidos(local_sha: str, remote_sha: str, remoto: "str | None", sellos: bool = False) -> list:
    if es_sha_cero(remote_sha):
        return [c for c in git("rev-list", local_sha, *anclas_del_remoto(remoto, sellos)).splitlines() if c]
    r = git_rc("rev-list", f"{remote_sha}..{local_sha}")
    if r.returncode != 0:
        fallo(
            f"no puedo enumerar los commits del push ({remote_sha[:12]}..{local_sha[:12]}): "
            f"{r.stderr.strip()}\n   Corre `git fetch` del remoto y reintenta."
        )
    return [c for c in r.stdout.splitlines() if c]


_DE_COMMIT: dict = {}


def de_commit(que, sha: str):
    """`que(sha)`, una vez por ejecución: las refs nuevas de un mismo push (muchos
    tags, varias ramas) comparten casi todos sus commits."""
    if (que, sha) not in _DE_COMMIT:
        _DE_COMMIT[que, sha] = que(sha)
    return _DE_COMMIT[que, sha]


def trae_codigo(sha: str) -> bool:
    return not solo_docs([a for a in archivos_de_commit(sha) if not hook_versionado(sha, a)])


def cobertura_de(commits: list) -> "tuple[str | None, set, bool]":
    """(primer commit de código SIN sello | None, tags que cubren, ¿hay código?) de una lista de commits."""
    sellados = {c: de_commit(tag_valido_en, c) for c in commits}
    sellados = {c: t for c, t in sellados.items() if t}
    tags_usados, hay_codigo = set(), False
    for c in commits:
        if not de_commit(trae_codigo, c):
            continue
        hay_codigo = True
        cobertura = next(
            (t for s, t in sellados.items() if c == s or git_rc("merge-base", "--is-ancestor", c, s).returncode == 0),
            None,
        )
        if not cobertura:
            return c, tags_usados, True
        tags_usados.add(cobertura)
    return None, tags_usados, hay_codigo


def tag_en_remoto(tag: str, tags_del_push: set, remoto: "str | None") -> str:
    """'llega' | 'falta' | 'distinto' — distinto: el remoto ya tiene un tag con
    ese nombre sobre OTRO objeto (el mismo id sellado en dos clones). Un nombre
    igual no es la misma evidencia."""
    if tag in tags_del_push:
        return "llega"
    en_remoto = {sha for sha, ref in refs_del_remoto(remoto) if ref == f"refs/tags/{tag}"}
    if not en_remoto:
        return "falta"
    local = git_rc("rev-parse", f"refs/tags/{tag}").stdout.strip()
    return "llega" if local in en_remoto else "distinto"


def candado_activo(raiz: Path, puntas: "tuple | list" = ()) -> bool:
    """¿Hay sellos? Tags de lote locales, receipts en el checkout, o receipts en el
    árbol de alguna de `puntas` (lo que se empuja y lo que el remoto ya tiene): el
    checkout puede ser una rama vieja, anterior al primer sello."""
    if git("tag", "-l", f"{PREFIJO_TAG}*").strip():
        return True
    receipts = raiz / RECEIPTS_DIR
    if receipts.is_dir() and any(receipts.glob("*.json")):
        return True
    for p in puntas:
        r = subprocess.run(["git", "ls-tree", "-z", "--name-only", f"{p}:{RECEIPTS_DIR}"], capture_output=True)
        if r.returncode == 0 and any(n.endswith(b".json") for n in r.stdout.split(b"\0")):
            return True
    return False


def segmentos(nombre: str) -> list:
    return [p for p in re.split(r"[^0-9a-zñ]+", re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", nombre).lower()) if p]


def nombre_de_credencial(nombre: str) -> bool:
    # password, DB_PASSWORD, clientSecret, STRIPE_API_KEY → sí; tokenizer, max_tokens, secretName, token_url → no.
    seg = segmentos(nombre)
    if not seg or seg[-1] in SUFIJOS_NO_CRED:
        return False
    # "clave" solo como última palabra: en español también es la llave de un dict (clave_cache, clave_primaria).
    return seg[-1] == "clave" or bool(PALABRAS_CRED & (set(seg) | {a + b for a, b in zip(seg, seg[1:])}))


def parece_secreto(valor: str, exige: "str | None" = "digito") -> bool:
    """`exige`: "digito" (letra + dígito), "digito-o-simbolo" (clave elegida por una persona) o None."""
    bajo = valor.lower()
    if valor[0] in "$<{%!" or valor.startswith(("http://", "https://", "/", "./", "../")):
        return False  # interpolación, placeholder, tag YAML, URL o ruta
    if bajo in CLAVES_OBVIAS or any(r in bajo for r in RELLENOS) or len(set(valor)) < 4:
        return False
    if exige is None:
        return True
    if not re.search(r"[A-Za-z]", valor):
        return False
    return bool(re.search(r"\d", valor)) or (exige == "digito-o-simbolo" and any(s in valor for s in SIMBOLOS_CLAVE))


def jwt_publico(payload: str) -> bool:
    # La anon key de Supabase es un JWT público por diseño: no es una fuga.
    try:
        datos = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except ValueError:
        return False
    return isinstance(datos, dict) and datos.get("role") == "anon"


def credencial_en_linea(texto: str, ruta: str) -> "str | None":
    if len(texto) > 1000 or RUTA_TEST_RE.search(ruta):
        return None
    for m in ASIGNA_COMILLAS_RE.finditer(texto):
        nombre = m.group("n")
        if not nombre_de_credencial(nombre):
            continue
        ultima, valor = segmentos(nombre)[-1], m.group("v")
        if ultima in valor.lower():
            continue  # el valor repite el nombre ('pwd': 'pwd#module-pwd'): es una referencia, no una clave
        if parece_secreto(valor, "digito-o-simbolo" if ultima in CLAVES_HUMANAS else "digito"):
            return "credencial literal asignada"
    base = ruta.rsplit("/", 1)[-1].lower()
    es_env = base == ".env" or base.startswith(".env.") or base.endswith(".env")
    es_ejemplo = any(p in base for p in ("example", "sample", "template", ".dist"))
    if not es_ejemplo and (es_env or base.endswith(EXT_CONFIG)):
        m = ASIGNA_CONFIG_RE.match(texto)
        # En un .env real toda variable con nombre de credencial lo es: no se exige mezcla.
        if m and nombre_de_credencial(m.group("n")) and parece_secreto(m.group("v"), None if es_env else "digito"):
            return "credencial en archivo de configuración"
    m = ASIGNA_ENTORNO_RE.match(texto)
    if m and nombre_de_credencial(m.group("n")):
        humana = segmentos(m.group("n"))[-1] in CLAVES_HUMANAS
        if parece_secreto(m.group("v"), "digito-o-simbolo" if humana else "digito"):
            return "credencial en variable de entorno"
    bajo = texto.lower()
    # Como en las URL: lo local y la cuenta pública de desarrollo de Azure (Azurite) no son secretos.
    if not ("devstoreaccount1" in bajo or any(h in bajo for h in HOSTS_LOCALES)):
        for m in CONEXION_RE.finditer(texto):
            if m.group("url") and "jdbc:" not in bajo:
                continue
            if parece_secreto(m.group("v"), "digito" if m.group("n").lower() == "accountkey" else "digito-o-simbolo"):
                return "credencial en cadena de conexión"
    for m in URL_CRED_RE.finditer(texto):
        clave, host = m.group("p"), m.group("h").lower()
        local = host in HOSTS_LOCALES or host.endswith(SUFIJOS_HOST_EJEMPLO)
        if clave != m.group("u") and not local and parece_secreto(clave, None):
            return "URL con usuario:clave"
    for m in JWT_RE.finditer(texto):
        if not jwt_publico(m.group(1)):
            return "JWT (token firmado)"
    return None


def huellas_exentas(raiz: Path) -> set:
    archivo = raiz / RUTA_EXENTOS
    if not archivo.is_file():
        return set()
    lineas = archivo.read_text(encoding="utf-8", errors="replace").splitlines()
    return {l.split()[0] for l in lineas if l.strip() and not l.lstrip().startswith("#")}


def secretos_en_commit(sha: str, exentas: set) -> list:
    # --unified=0: solo líneas añadidas, sin contexto. Sin -c/-m: el diff
    # propio de un merge no se escanea (límite documentado). Bytes + replace:
    # archivos legacy no-UTF8 no revientan el hook. Devuelve (ruta, línea,
    # tipo, huella) — NUNCA el contenido: el aviso acaba en terminales, logs
    # de CI y transcripciones de agentes.
    # core.quotePath=false: las rutas con acentos llegan tal cual, no escapadas.
    r = subprocess.run(
        ["git", "-c", "core.quotePath=false", "diff-tree", "-r", "-p", "--root", "--no-commit-id",
         "--unified=0", "--no-renames", sha],
        capture_output=True,
    )
    if r.returncode != 0:
        fallo(f"no pude obtener el diff del commit {sha[:12]}: {r.stderr.decode(errors='replace').strip()}")
    hallazgos = []
    ruta, n, en_hunk = "?", 0, False
    for linea in r.stdout.decode("utf-8", errors="replace").splitlines():
        if linea.startswith("diff --git "):
            en_hunk = False
            continue
        if linea.startswith("@@"):
            m = HUNK_RE.match(linea)
            n, en_hunk = (int(m.group(1)) - 1 if m else n), True
            continue
        if not en_hunk:
            if linea.startswith("+++ "):
                # git añade un TAB tras la ruta si lleva espacios, y la pone entre
                # comillas si lleva comillas o caracteres de control: sin quitarlos,
                # "mi app/.env" no se reconocería como .env.
                ruta = linea[4:].rstrip("\t")
                if len(ruta) > 1 and ruta[0] == ruta[-1] == '"':
                    ruta = ruta[1:-1]
                ruta = (ruta[2:] if ruta.startswith("b/") else ruta).strip()
            continue
        if not linea.startswith("+"):
            continue
        n += 1
        contenido = linea[1:]
        if MARCADOR_NO_SECRETO in contenido:
            continue
        tipo = next((nombre for patron, nombre in PATRONES_SECRETO if patron.search(contenido)), None)
        tipo = tipo or credencial_en_linea(contenido, ruta)
        if not tipo:
            continue
        huella = hashlib.sha256(contenido.strip().encode("utf-8")).hexdigest()[:16]
        if huella not in exentas:
            hallazgos.append((ruta, n, tipo, huella))
    return hallazgos


def exige_sin_secretos(refs: list, remoto: "str | None", raiz: Path) -> None:
    # Primero las refs que el remoto ya tiene (rango exacto, sin consultarlo). Lo
    # alcanzable desde una ref ya vista está revisado o ya estaba en el remoto: la
    # ref nueva que no añade nada más (el tag de lote que viaja con su rama) no
    # cuesta una consulta al remoto.
    commits, vistas = [], []
    for local_sha, _remote_ref, remote_sha in sorted(refs, key=lambda r: es_sha_cero(r[2])):
        if es_sha_cero(local_sha):
            continue
        if es_sha_cero(remote_sha) and vistas and not git("rev-list", "-n", "1", local_sha, *vistas).strip():
            continue
        commits += [c for c in commits_introducidos(local_sha, remote_sha, remoto) if c not in commits]
        vistas.append(f"^{local_sha}")
    falla_si_hay_secretos(commits, raiz, "el push")


def falla_si_hay_secretos(commits: list, raiz: Path, que: str) -> None:
    exentas = huellas_exentas(raiz)
    hallazgos = []
    for c in commits:
        for ruta, n, tipo, huella in secretos_en_commit(c, exentas):
            hallazgos.append(f"commit {c[:12]} · {ruta}:{n} · {tipo} · huella {huella}")
    if hallazgos:
        muestra = "\n".join(f"   - {h}" for h in hallazgos[:10])
        extra = f"\n   … y {len(hallazgos) - 10} más." if len(hallazgos) > 10 else ""
        fallo(
            f"{que} contiene posibles CREDENCIALES (Principio 2: secretos fuera del código):\n"
            + muestra + extra + "\n"
            "   No imprimo el valor: está en ese archivo y línea, en ese commit.\n"
            "   Si es real: sácala del historial y RÓTALA — git no olvida; un secreto empujado se invalida, no se borra.\n"
            f"   Si es falso positivo (lo decide una persona, nunca el agente): marca la línea con `{MARCADOR_NO_SECRETO}`,\n"
            f"   o añade su huella a {RUTA_EXENTOS} (una por línea) — sirve para JSON y para commits ya hechos."
        )


def verificar_push(remoto: "str | None" = None, url: "str | None" = None) -> None:
    raiz = raiz_repo()
    updates = []
    if not sys.stdin.isatty():
        for linea in sys.stdin.read().splitlines():
            # «<ref local> <sha> <ref remota> <sha>», partida desde la derecha: la
            # ref local puede llevar espacios (`main@{1 hour ago}`). Una línea que
            # no se entiende bloquea: descartarla dejaría pasar esa ref sin mirar.
            partes = linea.rsplit(None, 3)
            if len(partes) == 4 and OID_RE.match(partes[1]) and OID_RE.match(partes[3]):
                updates.append(partes)
            elif linea.strip():
                fallo(f"no entiendo esta línea de refs: {linea!r} (espero las de git: <ref local> <sha> <ref remota> <sha>).")

    tags_del_push = set()
    ramas = []
    for _local_ref, local_sha, remote_ref, remote_sha in updates:
        if remote_ref.startswith("refs/tags/" + PREFIJO_TAG):
            tag = remote_ref[len("refs/tags/"):]
            if es_sha_cero(local_sha):
                fallo(f"borrar el tag remoto {tag} está prohibido: los sellos de lote son inmutables.")
            if not es_sha_cero(remote_sha):
                fallo(f"mover/actualizar el tag remoto {tag} está prohibido: los sellos de lote son inmutables.")
            tags_del_push.add(tag)
        else:
            ramas.append((local_sha, remote_ref, remote_sha))

    # El candado de secretos corre SIEMPRE que se empujan refs, por la ref que
    # sea (ramas, tags de lote, otros tags): un secreto no espera al primer
    # sello ni goza de la exención de docs/.
    exige_sin_secretos([(u[1], u[2], u[3]) for u in updates], remoto, raiz)

    # Activo también si lo que se empuja, o lo que el remoto ya tiene en esas
    # refs, trae receipts: no depende de qué rama esté en el checkout.
    if not candado_activo(raiz, [sha for u in updates for sha in (u[1], u[3]) if not es_sha_cero(sha)]):
        ok("aún no hay sellos en este repo — el candado se activa con el primer sello. Push permitido.")
        return

    if not updates and remoto is not None:
        # git llama al hook aunque no haya nada que empujar (stdin vacío):
        # no se entrega contenido, así que no hay nada que exigir.
        ok("nada nuevo que empujar.")
        return

    if not updates:
        # Invocación manual (sin refs ni remoto): pre-vuelo sobre HEAD.
        exige_tree_limpio(untracked=False)
        head = git("rev-parse", "HEAD").strip()
        tag = tag_valido_en(head)
        if not tag:
            fallo(
                f"HEAD ({head[:12]}) no está sellado: ningún tag {PREFIJO_TAG}* válido apunta a este commit.\n"
                "   Valida el lote con el humano y séllalo (sellar-lote) antes de pushear código."
            )
        ok(f"HEAD {head[:12]} está sellado ({tag}). Pre-vuelo OK — el hook validará las refs del push real.")
        return

    patrones = ramas_protegidas(raiz, remoto)
    principales = ramas_principales(remoto)
    hay_codigo = False
    detalle = []
    for local_sha, remote_ref, remote_sha in ramas:
        if es_sha_cero(local_sha):  # borrado de rama: no entrega contenido
            continue
        vigentes = patrones
        if not ref_protegida(remote_ref, patrones) and not es_sha_cero(remote_sha):
            # Quitar la protección no surte efecto en el mismo push que la quita:
            # cuenta también el config que esa rama tiene HOY en el remoto.
            vigentes = ramas_protegidas(raiz, remoto, en=remote_sha)
        if not ref_protegida(remote_ref, vigentes):
            if remote_ref[len("refs/heads/"):] in principales:
                # Es decisión de la persona y el push pasa, pero no callado.
                detalle.append(f"{remote_ref}: rama principal SIN candado de sellos ({RUTA_CONFIG} no la protege: no se exigió sello)")
                continue
            # Rama de trabajo: respaldo y CI antes de validar. El sello se
            # exige cuando ese código llegue a una rama protegida.
            detalle.append(f"{remote_ref}: rama de trabajo (sin candado de sellos)")
            continue
        commits = commits_introducidos(local_sha, remote_sha, remoto, sellos=True)
        sin_sello, tags_usados, con_codigo = cobertura_de(commits)
        if sin_sello:
            fallo(
                f"el push a {remote_ref} entrega CÓDIGO sin sellar (commit {sin_sello[:12]}):\n"
                f"   no es un commit sellado ni ancestro de un lote sellado dentro del push.\n"
                "   Lo validado debe ser exactamente lo entregado: valida el lote y séllalo (sellar-lote).\n"
                + (
                    "   ¿Es trabajo en curso? Empújalo a una rama de trabajo: ahí no se exige sello "
                    f"(protegidas: {', '.join(patrones) or 'ninguna'})."
                    if vigentes is patrones else
                    f"   Esta rama sigue protegida: quitarle el candado en {RUTA_CONFIG} surte efecto cuando ese cambio\n"
                    "   ya está en esa rama del remoto, no antes ni en el mismo push que lo trae."
                )
            )
        hay_codigo = hay_codigo or con_codigo
        for t in sorted(tags_usados):
            destino = remoto or "el remoto"
            estado = tag_en_remoto(t, tags_del_push, remoto)
            if estado == "distinto":
                fallo(
                    f"el código de {remote_ref} está sellado por {t}, pero {destino} ya tiene otro sello con ese nombre:\n"
                    "   ese id de lote ya se usó (¿otra persona, u otro clon?) y el sello del remoto no se mueve.\n"
                    f"   Tu tag nunca se entregó: bórralo (git tag -d {t}), trae el del remoto (git fetch --tags)\n"
                    "   y sella tu lote con otro id."
                )
            if estado == "falta":
                fallo(
                    f"el código de {remote_ref} está sellado por {t}, pero ese tag NO viaja en este push "
                    f"ni existe en {destino}.\n"
                    "   La evidencia debe llegar con el código. Con push.followTags (lo activa instalar-hook)\n"
                    f"   viaja sola; si no: git push {destino} <rama> refs/tags/{t}"
                )
        etiqueta = f"sellado ({', '.join(sorted(tags_usados))})" if con_codigo else "solo docs"
        detalle.append(f"{remote_ref}: {etiqueta}")
    if hay_codigo:
        exige_tree_limpio(untracked=False)
    ok("push verificado — " + ("; ".join(detalle) if detalle else "sin contenido nuevo") + ".")


def verificar_rango(base: str, head: str) -> None:
    """Lo que el hook verifica en un push, sobre un rango ya empujado: para CI (pull requests)."""
    if base.startswith("-") or head.startswith("-"):
        fallo("verificar-rango espera dos commits o refs: <base> <head>.")
    raiz = raiz_repo()
    r = git_rc("rev-list", f"{base}..{head}")
    if r.returncode != 0:
        fallo(
            f"no puedo enumerar los commits de {base}..{head}: {r.stderr.strip()}\n"
            "   En CI hace falta el historial completo (actions/checkout con fetch-depth: 0)."
        )
    commits = [c for c in r.stdout.splitlines() if c]
    falla_si_hay_secretos(commits, raiz, "el rango")
    if not candado_activo(raiz, (head, base)):
        ok(f"{len(commits)} commit(s) sin credenciales; aún no hay sellos en este repo.")
        return
    sin_sello, tags_usados, con_codigo = cobertura_de(commits)
    if sin_sello:
        fallo(
            f"el rango trae CÓDIGO sin sellar (commit {sin_sello[:12]}): ningún tag {PREFIJO_TAG}* válido lo cubre.\n"
            "   Valida el lote con el humano, séllalo (sellar-lote) y empuja: el tag viaja con `git push`."
        )
    etiqueta = f"código sellado ({', '.join(sorted(tags_usados))})" if con_codigo else "solo docs"
    ok(f"rango verificado — {len(commits)} commit(s), sin credenciales, {etiqueta}.")


def contenido_hook(version: str = VERSION) -> str:
    return (
        "#!/bin/sh\n"
        f"# {MARCADOR_HOOK}: bloquea el push de código no sellado. Instalado por sello.py v{version}.\n"
        "# No editar: la instalación verifica el contenido exacto. Para encadenar tus\n"
        "# propios checks, crea tu hook aparte y llama a este script desde ahí.\n"
        f"# Corre la copia {NOMBRE_COPIA} del directorio git de este clon (hooks/, fuera del\n"
        "# árbol de trabajo): el candado no depende de tener el plugin stark instalado.\n"
        'cd "$(git rev-parse --show-toplevel)" || exit 1\n'
        'HOOKS="$(git rev-parse --git-common-dir)/hooks"\n'
        f'if [ ! -f "$HOOKS/{NOMBRE_COPIA}" ]; then\n'
        "  # Este hook puede venir commiteado (husky, .githooks): un clon sin stark no se bloquea.\n"
        f'  echo "{AVISO_SIN_COPIA}" >&2\n'
        "  exit 0\n"
        "fi\n"
        "# Python 3 no se llama igual en todos los sistemas (en Windows suele ser\n"
        "# `python` o `py -3`): se usa el primero que de verdad arranca.\n"
        'for PY in python3 python "py -3"; do\n'
        '  if $PY -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" </dev/null >/dev/null 2>&1; then\n'
        f'    exec $PY "$HOOKS/{NOMBRE_COPIA}" verificar-push --remoto "$1" --url "$2"\n'
        "  fi\n"
        "done\n"
        'echo "stark: no encuentro Python 3 (probé python3, python y py -3); sin él no puedo verificar este push." >&2\n'
        "exit 1\n"
    )


def contenido_hook_v3(version: str) -> str:
    # sello.py 0.5.1–0.5.3: la copia vivía junto al hook (también dentro del árbol, con core.hooksPath).
    return (
        "#!/bin/sh\n"
        f"# {MARCADOR_HOOK}: bloquea el push de código no sellado. Instalado por sello.py v{version}.\n"
        "# No editar: la instalación verifica el contenido exacto. Para encadenar tus\n"
        "# propios checks, crea tu hook aparte y llama a este script desde ahí.\n"
        f"# Corre la copia {NOMBRE_COPIA} que vive junto a este hook: el candado no\n"
        "# depende de tener el plugin stark instalado ni de dónde esté.\n"
        'DIR="$(cd "$(dirname "$0")" && pwd)" || exit 1\n'
        'cd "$(git rev-parse --show-toplevel)" || exit 1\n'
        "# Python 3 no se llama igual en todos los sistemas (en Windows suele ser\n"
        "# `python` o `py -3`): se usa el primero que de verdad arranca.\n"
        'for PY in python3 python "py -3"; do\n'
        '  if $PY -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" </dev/null >/dev/null 2>&1; then\n'
        f'    exec $PY "$DIR/{NOMBRE_COPIA}" verificar-push --remoto "$1" --url "$2"\n'
        "  fi\n"
        "done\n"
        'echo "stark: no encuentro Python 3 (probé python3, python y py -3); sin él no puedo verificar este push." >&2\n'
        "exit 1\n"
    )


def contenido_hook_v2(version: str) -> str:
    # sello.py 0.3–0.5.0: el hook llamaba a `python3` con nombre fijo.
    return (
        "#!/bin/sh\n"
        f"# {MARCADOR_HOOK}: bloquea el push de código no sellado. Instalado por sello.py v{version}.\n"
        "# No editar: la instalación verifica el contenido exacto. Para encadenar tus\n"
        "# propios checks, crea tu hook aparte y llama a este script desde ahí.\n"
        f"# Corre la copia {NOMBRE_COPIA} que vive junto a este hook: el candado no\n"
        "# depende de tener el plugin stark instalado ni de dónde esté.\n"
        'DIR="$(cd "$(dirname "$0")" && pwd)" || exit 1\n'
        'cd "$(git rev-parse --show-toplevel)" || exit 1\n'
        f'exec python3 "$DIR/{NOMBRE_COPIA}" verificar-push --remoto "$1" --url "$2"\n'
    )


def contenido_hook_v1(version: str) -> str:
    # stark ≤ 1.x: la herramienta vivía dentro del repo del proyecto.
    return (
        "#!/bin/sh\n"
        f"# {MARCADOR_HOOK}: bloquea el push de código no sellado. Instalado por sello.py v{version}.\n"
        "# No editar: la instalación verifica el contenido exacto. Para encadenar tus\n"
        "# propios checks, crea tu hook aparte y llama a este script desde ahí.\n"
        'cd "$(git rev-parse --show-toplevel)" || exit 1\n'
        'exec python3 .claude/scripts/sello.py verificar-push --remoto "$1" --url "$2"\n'
    )


def hook_es_de_stark(texto: str, plantillas: tuple = ()) -> bool:
    """¿Este hook lo escribió sello.py (cualquier versión, v1 incluida) y nadie lo editó?

    Con `plantillas`, solo esas (la vigente: el mismo hook, cambie o no el número de versión).
    """
    comodin = "\x00VERSION\x00"
    texto = texto.replace("\r\n", "\n")  # un checkout con autocrlf (Windows) no lo vuelve ajeno
    for plantilla in plantillas or (contenido_hook, contenido_hook_v3, contenido_hook_v2, contenido_hook_v1):
        patron = re.escape(plantilla(comodin)).replace(re.escape(comodin), r"[0-9A-Za-z._-]+")
        if re.fullmatch(patron, texto):
            return True
    return False


def llama_al_candado(texto: str) -> bool:
    """¿Un hook que no es de stark ya corre la copia? (LINEA_HOOK pegada, o una integración a mano)."""
    return NOMBRE_COPIA in texto and "verificar-push" in texto


def lee_hook(hook: Path) -> "str | None":
    return hook.read_bytes().decode("utf-8", errors="replace") if hook.is_file() else None


def lugar_del_candado(raiz: Path) -> "tuple[Path, Path, str | None]":
    """(hook, copia, compartida): el archivo pre-push donde va el candado, la copia de esta
    herramienta y —si core.hooksPath NO es de este repo (configuración global o de
    sistema)— esa carpeta, que comparten todos los repos de la persona: ahí no se escribe.

    La copia vive SIEMPRE en el directorio git real (<git-common-dir>/hooks/, el mismo
    para todos los worktrees), nunca en el árbol de trabajo. El hook, donde git lo
    busca: ese directorio, la carpeta de core.hooksPath o —con husky 9, cuyo
    .husky/_/pre-push solo despacha— .husky/pre-push, el archivo que se commitea.
    """
    comun = Path(git("-C", str(raiz), "rev-parse", "--git-common-dir").strip())
    hooks = (comun if comun.is_absolute() else raiz / comun).resolve() / "hooks"
    r = git_rc("config", "--show-scope", "--type=path", "--get", "core.hooksPath")
    ambito, _, cfg = r.stdout.strip().partition("\t")
    if not cfg:
        return hooks / "pre-push", hooks / NOMBRE_COPIA, None
    base = Path(cfg) if Path(cfg).is_absolute() else raiz / cfg
    if base.name == "_" and (base.parent.name == ".husky" or (base / "h").is_file()):
        base = base.parent
    de_quien = {"global": "global", "system": "de sistema"}.get(ambito, ambito)
    compartida = None if ambito in ("local", "worktree") else f"{cfg}, configuración {de_quien} de git"
    return base / "pre-push", hooks / NOMBRE_COPIA, compartida


def en_el_arbol(ruta: Path, raiz: Path) -> "str | None":
    """Ruta relativa al repo si `ruta` vive en el árbol de trabajo (un hook versionado); None si no."""
    try:
        rel = ruta.resolve().relative_to(raiz)
    except ValueError:
        return None
    return None if rel.parts[:1] == (".git",) else rel.as_posix()


def pone_hook(raiz: Path, hook: Path, copia: Path, actual: "str | None") -> "tuple[bool, list]":
    """Escribe el hook de stark si falta o es de otra plantilla, y retira la copia que las
    versiones anteriores dejaban junto a él. Devuelve (¿lo escribió?, pendientes): lo que
    queda por hacer A MANO porque está en el árbol de la persona."""
    esperado = contenido_hook()
    rel = en_el_arbol(hook, raiz)
    # Un hook versionado no se reescribe solo por el número de versión: ensuciaría
    # el árbol de cada persona del equipo con cada actualización del plugin.
    al_dia = actual == esperado or bool(rel and actual and hook_es_de_stark(actual, (contenido_hook,)))
    if not al_dia:
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_bytes(esperado.encode("utf-8"))  # bytes: fin de línea LF también en Windows
    if not os.access(hook, os.X_OK):
        hook.chmod(0o755)
    pendientes = []
    if rel and git_rc("-C", str(raiz), "status", "--porcelain", "--", rel).stdout.strip():
        de = "de husky" if (hook.parent / "_").is_dir() else "versionados"
        pendientes.append(f"commitea {rel} como tus demás hooks {de}")
    vieja = hook.parent / NOMBRE_COPIA
    if vieja.is_file() and copia.is_file() and not vieja.samefile(copia):
        rel_v = en_el_arbol(vieja, raiz)
        if rel_v and git_rc("-C", str(raiz), "ls-files", "--error-unmatch", "--", rel_v).returncode == 0:
            pendientes.append(f"retira la copia anterior, que ya no se usa: git rm {rel_v}")
        else:
            vieja.unlink()
    return not al_dia, pendientes


def pone_copia(copia: Path, fuente: bytes) -> bool:
    if copia.is_file() and copia.read_bytes() == fuente:
        return False
    copia.parent.mkdir(parents=True, exist_ok=True)
    copia.write_bytes(fuente)
    return True


def asegura_follow_tags() -> None:
    # El hook exige que el tag de lote viaje con el código: que viaje solo.
    # Solo se fija si el repo no tiene ya un valor propio.
    if git_rc("config", "--local", "--get", "push.followTags").returncode != 0:
        git_rc("config", "--local", "push.followTags", "true")


def version_de(texto: str) -> tuple:
    m = re.search(r'^VERSION = "(\d+(?:\.\d+)*)"', texto, re.M)
    return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)


def instalar_hook() -> None:
    raiz = raiz_repo()
    hook, copia, compartida = lugar_del_candado(raiz)
    fuente = Path(__file__).resolve().read_bytes()
    actual = lee_hook(hook)
    ajeno = actual is not None and not hook_es_de_stark(actual)
    if ajeno and MARCADOR_HOOK not in actual and llama_al_candado(actual):
        pone_copia(copia, fuente)
        asegura_follow_tags()
        ok(f"tu hook pre-push ({hook}) ya llama al candado de stark; su copia {NOMBRE_COPIA} está al día en {copia.parent}.")
        return
    if compartida:
        fallo(
            f"aquí git toma los hooks de una carpeta COMPARTIDA por todos tus repos (core.hooksPath = {compartida},\n"
            "   no de este repo): un candado puesto ahí correría en todos ellos, así que no lo instalo.\n"
            "   Para que este repo use los suyos (los de esa carpeta dejarán de correr aquí), corre tú esto y repite instalar-hook:  "
            f'git config --local core.hooksPath "{copia.parent.as_posix()}"'
            + (
                "\n   (Una versión anterior de stark dejó su hook y su copia en esa carpeta: bórralos tú si no los quieres ahí.)"
                if actual is not None and not ajeno else ""
            )
        )
    if ajeno and MARCADOR_HOOK in actual:
        fallo(
            f"el hook en {hook} tiene el marcador stark pero fue modificado (o lo dejó una versión más nueva). No lo piso:\n"
            "   bórralo tú y reinstala, o intégralo a mano."
        )
    if ajeno:
        # La copia y push.followTags sí se dejan listos: con pegar la línea basta.
        pone_copia(copia, fuente)
        asegura_follow_tags()
        fallo(
            f"ya existe un hook pre-push ajeno en {hook} — no lo piso. Para que también corra el candado de stark,\n"
            "   pega en él esta línea, antes de sus propios comandos (con eso basta: la copia que ejecuta ya está en este clon):\n"
            f"   {LINEA_HOOK}"
        )
    copia_escrita = pone_copia(copia, fuente)
    hook_escrito, pendientes = pone_hook(raiz, hook, copia, actual)
    # Self-test: la ruta escrita debe ser la que git va a ejecutar, y su copia debe existir.
    if not hook.is_file() or not os.access(hook, os.X_OK):
        fallo(f"no pude dejar ejecutable el hook en {hook}")
    if not copia.is_file():
        fallo(f"no pude dejar la copia de la herramienta en {copia}")
    asegura_follow_tags()
    if not (copia_escrita or hook_escrito):
        ok(f"hook pre-push ya instalado y exacto: {hook} (copia {NOMBRE_COPIA} al día).")
    else:
        accion = "actualizado" if actual is not None else "instalado"
        ok(
            f"hook pre-push {accion} en {hook}; su copia {NOMBRE_COPIA} vive en {copia.parent}, fuera de tu árbol:\n"
            "   git bloqueará el push de código no sellado aunque el plugin no esté. Los tags de lote viajan solos con `git push`."
        )
    for pendiente in pendientes:
        print(f"   Falta un paso tuyo: {pendiente}.")


def contenido_workflow(version: str = VERSION) -> str:
    return (
        f"# {MARCADOR_HOOK}: verifica en el servidor lo que el hook pre-push verifica en cada clon —\n"
        "# que el código del pull request esté sellado y no traiga credenciales.\n"
        f"# Instalado por sello.py v{version} (instalar-ci). Corre la copia {COPIA_CI} de la rama BASE:\n"
        "# un pull request no elige el verificador que lo revisa (solo si la base aún no la tiene, la suya).\n"
        "name: stark-sellos\n"
        "on:\n"
        "  pull_request:\n"
        "permissions:\n"
        "  contents: read\n"
        "jobs:\n"
        "  sellos:\n"
        "    runs-on: ubuntu-latest\n"
        "    timeout-minutes: 10\n"
        "    steps:\n"
        "      - uses: actions/checkout@v7\n"
        "        with:\n"
        "          fetch-depth: 0\n"
        "      - name: Sellos y secretos del pull request\n"
        "        env:\n"
        "          BASE_SHA: ${{ github.event.pull_request.base.sha }}\n"
        "          HEAD_SHA: ${{ github.event.pull_request.head.sha }}\n"
        "        run: |\n"
        "          git fetch --quiet --tags origin\n"
        '          SELLO="$RUNNER_TEMP/stark-sello.py"\n'
        f'          git show "$BASE_SHA:{COPIA_CI}" > "$SELLO" 2>/dev/null || cp {COPIA_CI} "$SELLO"\n'
        f'          if ! git diff --quiet "$BASE_SHA...$HEAD_SHA" -- {COPIA_CI} {WORKFLOW_CI}; then\n'
        '            echo "::warning title=stark-sellos::este pull request modifica la verificación de sellos '
        f'({COPIA_CI} o su workflow): revísalo a mano."\n'
        "          fi\n"
        '          python3 "$SELLO" verificar-rango "$BASE_SHA" "$HEAD_SHA"\n'
    )


def instalar_ci() -> None:
    raiz = raiz_repo()
    fuente = Path(__file__).resolve().read_bytes()
    copia, flujo = raiz / COPIA_CI, raiz / WORKFLOW_CI
    esperado = contenido_workflow()
    actual = flujo.read_text(encoding="utf-8") if flujo.is_file() else None
    if actual is not None and actual != esperado and MARCADOR_HOOK not in actual:
        fallo(f"ya existe {WORKFLOW_CI} y no es de stark. Intégralo a mano — no lo piso.")
    previa = copia.read_bytes() if copia.is_file() else None
    if previa is not None and version_de(previa.decode("utf-8", errors="replace")) > version_de(fuente.decode("utf-8")):
        fallo(f"{COPIA_CI} es de una versión más nueva que esta herramienta: actualiza stark en vez de retroceder la copia.")
    if previa == fuente and actual == esperado:
        ok(f"verificación en el servidor ya instalada y al día ({WORKFLOW_CI}).")
        return
    flujo.parent.mkdir(parents=True, exist_ok=True)
    copia.write_bytes(fuente)
    flujo.write_text(esperado, encoding="utf-8")
    ok(
        f"verificación en el servidor lista: {WORKFLOW_CI} + {COPIA_CI}.\n"
        "   Commitea los dos archivos (no piden sello de lote). En cada pull request, GitHub Actions comprobará\n"
        "   que el código esté sellado y no traiga credenciales — también si alguien empujó sin el hook —, con la\n"
        "   copia de la rama base; si un pull request toca estos dos archivos, lo anota con un aviso.\n"
        "   Para que sea obligatorio: en GitHub, regla de rama sobre main que exija el check `sellos`."
    )


def mantiene_hook() -> None:
    """Mantiene, sin preguntar, el candado de este repo: pone al día el hook y su copia y,
    si el repo ya tiene sellos y el hook falta, lo reinstala. No toca un hook ajeno, una
    carpeta de hooks compartida ni nada del árbol de trabajo (un hook versionado: ahí solo
    avisa). A lo sumo UNA línea de aviso por ejecución.

    Corre con cada sellar/verificar lanzado desde el plugin: así una corrección
    de seguridad del plugin llega a los repos ya iniciados sin que nadie se acuerde.
    """
    if Path(__file__).name == NOMBRE_COPIA:
        return
    try:
        raiz = raiz_repo()
        hook, copia, compartida = lugar_del_candado(raiz)
        fuente = Path(__file__).resolve().read_bytes()
        v_fuente = version_de(fuente.decode("utf-8"))
        actual = lee_hook(hook)
        propio = actual is not None and hook_es_de_stark(actual)
        integrado = actual is not None and not propio and llama_al_candado(actual)
        con_sellos = any((raiz / RECEIPTS_DIR).glob("*.json"))
        falta = actual is None and not compartida and con_sellos
        avisos, novedad = [], False
        # Un hook versionado no se toca solo (igual que la copia de CI): ensuciaría el árbol justo antes de sellar.
        rel = None if integrado else en_el_arbol(hook, raiz)
        atrasado = bool(rel) and (falta or (propio and not hook_es_de_stark(actual, (contenido_hook,))))
        if integrado or falta or (propio and not compartida):
            # La copia anterior puede estar junto a un hook versionado: ahí la dejaban las versiones ≤ 0.5.3.
            anterior = copia if copia.is_file() else hook.parent / NOMBRE_COPIA
            previa = anterior.read_bytes() if anterior.is_file() else None
            v_previa = version_de(previa.decode("utf-8", errors="replace")) if previa is not None else (0,)
            if not copia.is_file() or (previa != fuente and v_previa <= v_fuente):
                pone_copia(copia, fuente)
                if previa is not None and not atrasado:
                    if v_previa < v_fuente:  # misma versión con otro contenido: nada que anunciar
                        avisos.append(f"candado de este repo actualizado a sello.py v{VERSION}")
                        novedad = v_previa < (0, 5)
                elif not falta and not atrasado:
                    avisos.append(f"candado instalado en este clon (sello.py v{VERSION})")
            if atrasado:
                estado = "falta" if falta else "es de una versión anterior"
                avisos.append(f"el hook versionado {rel} {estado}: ponlo al día con `instalar-hook` y commitea")
            elif not integrado and not rel and (falta or copia.read_bytes() == fuente):
                avisos += pone_hook(raiz, hook, copia, actual)[1]
                if falta:
                    avisos.append(f"este repo tiene sellos y le faltaba el candado pre-push: reinstalado en {hook}")
            asegura_follow_tags()
        elif con_sellos and not propio:
            avisos.append(
                "este clon está SIN candado pre-push (hay un hook ajeno o una carpeta de hooks compartida): "
                "`instalar-hook` dice cómo ponerlo"
            )
        # La copia de CI es un archivo versionado: no se toca sola (ensuciaría el
        # árbol justo antes de sellar) — se avisa.
        ci = raiz / COPIA_CI
        if ci.is_file() and version_de(ci.read_text(encoding="utf-8", errors="replace")) < v_fuente:
            avisos.append(f"la copia de CI ({COPIA_CI}) quedó atrás: ponla al día con `instalar-ci` y commitea")
        if avisos:
            print("ℹ️  SELLO: " + "; ".join(avisos) + ".")
        if novedad:
            print(
                "   Novedad: el sello de lote se exige en main/master (y la rama principal del remoto); las demás\n"
                "   ramas aceptan trabajo en curso. Para exigirlo en todas: "
                f'{{"ramas_protegidas": ["*"]}} en {RUTA_CONFIG}.'
            )
    except OSError:
        pass  # el mantenimiento nunca tumba el comando que lo disparó


def consola_utf8() -> None:
    """Entrada y salida en UTF-8, diga lo que diga el locale.

    En Windows, con la salida redirigida (así corren el script git y Claude Code), Python
    usa la página de códigos local: un ✅ tumbaba el comando DESPUÉS de haber sellado.
    """
    for flujo in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")


class _Ayuda(argparse.RawDescriptionHelpFormatter):
    """La ayuda de argparse, con sus rótulos en español."""

    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, "uso: " if prefix is None else prefix)

    def start_section(self, heading):
        rotulos = {"positional arguments": "argumentos", "options": "opciones", "optional arguments": "opciones"}
        super().start_section(rotulos.get(heading, heading))


def main() -> None:
    consola_utf8()
    ayuda = dict(action="help", help="muestra esta ayuda y termina")
    p = argparse.ArgumentParser(
        prog="sello.py", add_help=False, formatter_class=_Ayuda,
        description=(
            "Sellos de aprobación de stark (RDD): la evidencia de lo que una persona aprobó, verificable sin el chat.\n"
            "  de documento   receipt con el sha256 del contenido aprobado, en docs/.stark/receipts/\n"
            "  de lote        annotated tag stark-lote-<id> sobre el commit validado\n"
            "El hook pre-push y la verificación de pull requests exigen que a una rama protegida (main, master…)\n"
            "solo llegue código sellado, y que ningún push traiga credenciales."
        ),
        epilog=(
            "Ayuda de un comando: sello.py <comando> --help\n"
            "Códigos de salida: 0 = OK, 1 = bloqueado/inválido, 2 = error de uso.\n"
            "Cómo funciona cada pieza, y sus límites: el encabezado de este archivo."
        ),
    )
    p.add_argument("-h", "--help", **ayuda)
    p.add_argument("--version", action="version", version=f"sello.py {VERSION}", help="muestra la versión y termina")
    sub = p.add_subparsers(dest="cmd", required=True, title="comandos", metavar="<comando>")

    def comando(nombre: str, resumen: str, detalle: str) -> argparse.ArgumentParser:
        c = sub.add_parser(nombre, help=resumen, description=f"{resumen[0].upper()}{resumen[1:]}.\n{detalle}",
                           add_help=False, formatter_class=_Ayuda)
        c.add_argument("-h", "--help", **ayuda)
        return c

    por = "quién aprueba: una persona, nunca un agente (por defecto: git config user.name)"
    s1 = comando("sellar-doc", "sella un artefacto aprobado (línea visible + receipt sha256)",
                 "Un design.md se aprueba sobre su requirements.md; un tasks.md, sobre ambos.")
    s1.add_argument("artefacto", help="el documento aprobado: docs/… o README.md, CONSTITUTION.md…")
    s1.add_argument("--por", default=None, metavar="NOMBRE", help=por)
    s1.add_argument("--re-sellar", action="store_true", dest="re_sellar",
                    help="pisa un receipt existente (solo tras nueva aprobación humana)")

    s2 = comando("verificar-doc", "verifica que el artefacto coincide con su receipt",
                 "Falla si el documento cambió después de aprobarse o si se re-aprobó uno de sus padres.")
    s2.add_argument("artefacto", help="el documento a verificar")

    s6 = comando("cobertura", "comprueba que el tasks.md cubre cada criterio de su requirements.md",
                 "Solo lee. Es lo que sellar-doc exige de un tasks.md: cada criterio y no funcional con su tarea y su\n"
                 "tarea de pruebas, y cada invariante con tarea — o declarado en el plan con `_Sin cubrir: …_`.\n"
                 "Si los documentos no traen la numeración del método (ruta corta, formato propio), no aplica.")
    s6.add_argument("artefacto", nargs="?", help="el tasks.md a comprobar; sin él, los que estén tocados y pendientes de aprobar")

    s3 = comando("sellar-lote", "sella el commit validado con un annotated tag",
                 "Exige el árbol de trabajo limpio: lo validado es exactamente lo commiteado.")
    s3.add_argument("id", help="id del lote ([A-Za-z0-9._-]): <n>, o <feature>-<n> en mantenimiento")
    s3.add_argument("--por", default=None, metavar="NOMBRE", help=por)
    s3.add_argument("--invariantes", action="store_true",
                    help="anota en el tag que quien aprueba validó las invariantes (declarativo: sello no las ejecuta)")
    s3.add_argument("--tests", default=None, metavar="CMD",
                    help="comando de la suite: sello lo ejecuta y solo sella si termina en 0")
    s3.add_argument("--tareas", default=None, metavar="LISTA",
                    help="las tareas del lote en el tasks.md (`4-7`, `3, 4a`): con --tests, cada criterio que prueban\n"
                         "debe tener una prueba que lo nombre (`[1.2]`) o estar declarado de aceptación manual")

    s7 = comando("evidencia", "comprueba que cada criterio del lote tiene una prueba que lo nombra",
                 "Solo lee. Es lo que sellar-lote --tareas exige: cada criterio que citan las tareas de pruebas del lote,\n"
                 "con una prueba versionada que lleve su número (`[1.2]`), o declarado `_Aceptación manual:_` en el plan.")
    s7.add_argument("id", help="id del lote, como en sellar-lote")
    s7.add_argument("--tareas", required=True, metavar="LISTA", help="las tareas del lote (`4-7`, `3, 4a`)")

    s4 = comando("verificar-push", "comprobación determinista pre-push (por commit y por ref)",
                 "Es lo que corre el hook: lee de la entrada las refs que git le pasa.\n"
                 "A mano y sin opciones: pre-vuelo sobre HEAD.")
    s4.add_argument("--remoto", default=None, metavar="NOMBRE", help="remoto al que se empuja (lo pasa git al hook)")
    s4.add_argument("--url", default=None, help="URL de ese remoto (la pasa git al hook; no se usa para decidir)")

    s5 = comando("verificar-rango", "sellos y secretos de un rango ya empujado (CI de pull requests)",
                 "Revisa los commits de <head> que no están en <base>.")
    s5.add_argument("base", help="commit o ref de la rama destino")
    s5.add_argument("head", help="commit o ref de lo que se quiere integrar")

    comando("instalar-hook", "cablea verificar-push al hook pre-push efectivo de git",
            "Respeta core.hooksPath del repo, husky y worktrees. No pisa un hook ajeno (da la línea para\n"
            "integrarlo) ni escribe en una carpeta de hooks global. La copia que el hook ejecuta queda en\n"
            ".git/hooks/, fuera del árbol de trabajo.")
    comando("instalar-ci", "deja en .github/ el workflow y la copia que verifican cada pull request",
            "Para GitHub Actions. Los dos archivos se commitean; no piden sello de lote.")

    args = p.parse_args()
    if args.cmd in ("sellar-doc", "verificar-doc", "sellar-lote"):
        mantiene_hook()
    if args.cmd == "sellar-doc":
        sellar_doc(args.artefacto, args.por, args.re_sellar)
    elif args.cmd == "verificar-doc":
        verificar_doc(args.artefacto)
    elif args.cmd == "cobertura":
        comprobar_cobertura(args.artefacto)
    elif args.cmd == "sellar-lote":
        sellar_lote(args.id, args.por, args.invariantes, args.tests, args.tareas)
    elif args.cmd == "evidencia":
        comprobar_evidencia(args.id, args.tareas)
    elif args.cmd == "verificar-push":
        verificar_push(args.remoto, args.url)
    elif args.cmd == "verificar-rango":
        verificar_rango(args.base, args.head)
    elif args.cmd == "instalar-hook":
        instalar_hook()
    elif args.cmd == "instalar-ci":
        instalar_ci()


if __name__ == "__main__":
    main()
