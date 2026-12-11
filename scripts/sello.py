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
  con el candado puesto).
- Ramas protegidas: main, master y la rama principal del remoto — más
  cualquier ref que no sea rama (un tag de release). Las demás ramas son
  DE TRABAJO: aceptan código sin sellar, para respaldar y correr CI antes
  de validar; el sello se exige cuando ese código llega a una protegida.
  Se cambia en docs/.stark/config.json: {"ramas_protegidas": ["main",
  "release/*"]} (patrones tipo glob; ["*"] = todas, como antes de 0.5).
- verificar-rango / instalar-ci: lo que el hook verifica en cada clon, CI
  lo verifica en el servidor. `instalar-ci` deja un workflow de GitHub
  Actions y una copia de esta herramienta en .github/; en cada pull request
  corre `verificar-rango <base> <head>` — sellos y secretos — y así cubre
  lo que un hook local no puede: un clon sin hook, un `--no-verify`, un
  merge hecho desde la web.
- Candado de secretos (mismo hook, Principio 2): cada commit empujado se
  escanea — tokens con formato de proveedor, private keys, credenciales
  asignadas (también con nombre compuesto: DB_PASSWORD, clientSecret,
  "apiKey" en JSON), claves en .env y archivos de configuración, URLs con
  usuario:clave y JWT. Corre SIEMPRE — con o sin sellos — y también sobre
  docs/. El aviso NUNCA imprime el valor: da archivo, línea y una huella.
  Falso positivo (decisión humana): marca la línea con `stark:no-secreto`
  o añade su huella a docs/.stark/no-secretos.txt. Límites: el diff propio
  de un merge no se escanea y las heurísticas nuevas se saltan rutas de
  tests; para auditoría profunda de historial usa una herramienta dedicada
  (p. ej. gitleaks).

Límites (dichos de frente): el sello REGISTRA identidad — no la firma
criptográficamente; sin `--tests`, `Tests: PASS` es una declaración. El
hook es por clon y `--no-verify` lo salta: es un candado contra el descuido
y la deriva, no contra la mala fe. `instalar-ci` lleva la verificación al
servidor; la garantía definitiva contra manipulación requiere además que
el repo la EXIJA (regla de rama con ese check obligatorio, tags
protegidos). La exención de docs/ es política deliberada (specs y
prototipo); si tu docs/ contiene código de producción, ajusta
NO_CODIGO/solo_docs a tu proyecto.

Dónde vive: en el plugin stark (scripts/sello.py, ruta ${CLAUDE_PLUGIN_ROOT} en
los comandos). `instalar-hook` deja además una COPIA autónoma junto al hook
pre-push (stark-sello.py, por defecto en .git/hooks/): esa copia es la que git
ejecuta, así el candado no depende de tener el plugin instalado ni de dónde
esté. La copia se mantiene sola: cada sellar/verificar corrido desde el plugin
la pone al día si quedó atrás. Un hook de stark de otra versión (incluida la
v1, que llamaba a .claude/scripts/sello.py) se actualiza al reinstalar; uno
editado a mano o ajeno no se pisa.

Uso:
  python3 sello.py sellar-doc <artefacto.md> [--por "Nombre"] [--re-sellar]
  python3 sello.py verificar-doc <artefacto.md>
  python3 sello.py sellar-lote <id> [--por "Nombre"] [--tests "<cmd>"] [--invariantes]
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

VERSION = "0.5.3"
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
    "apikey", "privatekey", "credential", "credentials", "credencial", "credenciales",
}
# Las elige una persona: pueden no llevar dígitos ("Tr@vieso!"). Al resto
# (tokens, API keys: generados) se le exige letra + dígito.
CLAVES_HUMANAS = {"password", "passwd", "pass", "pwd", "contrasena", "contraseña", "secret", "secreto"}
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
ASIGNA_COMILLAS_RE = re.compile(
    r"""(?P<n>[^\W\d][\w.\-]*)["']?(?:\s*:\s*[A-Za-z_][\w\[\]., |]{0,40}?)?\s*(?::=|=>|[:=])\s*(?P<q>["'])(?P<v>[^"'\s]{8,})(?P=q)"""
)
ASIGNA_CONFIG_RE = re.compile(
    r"""^\s*(?:export\s+|-\s+)?["']?(?P<n>[^\W\d][\w.\-]*)["']?\s*[:=]\s*["']?(?P<v>[^\s"'#]{8,})["']?\s*(?:#.*)?$"""
)
URL_CRED_RE = re.compile(
    r"""\b[a-z][a-z0-9+.\-]{1,20}://(?P<u>[^\s:/@"'<>{}$]+):(?P<p>[^\s@/"'<>{}$,:]{6,})@(?P<h>[^\s/:"'@?#]+)"""
)
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.(eyJ[A-Za-z0-9_-]{8,})\.[A-Za-z0-9_-]{16,}")
RUTA_TEST_RE = re.compile(
    r"(?i)(?:^|/)(?:tests?|__tests__|specs?|fixtures|__mocks__|mocks|e2e|cypress|testdata)/"
    r"|(?:^|/)(?:test_[^/]*|[^/]*_test|[^/]*\.(?:test|spec)|conftest)\.[A-Za-z0-9]+$"
)
HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")
MARCADOR_HOOK = "stark (RDD)"
NOMBRE_COPIA = "stark-sello.py"  # copia autónoma de esta herramienta, junto al hook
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
copia `stark-sello.py` que `instalar-hook` deja junto al hook pre-push (por
defecto en `.git/hooks/`):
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
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    if r.returncode != 0:
        fallo(f"git {' '.join(args)} falló: {r.stderr.strip()}")
    return r.stdout


def git_rc(*args: str) -> "subprocess.CompletedProcess":
    return subprocess.run(["git", *args], capture_output=True, text=True)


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
    primera_vez = not (raiz / RECEIPTS_DIR).is_dir()
    escribe_atomico(destino, json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    ok(f"{rel} sellado por {por} ({hoy}). Receipt: {destino.relative_to(raiz)}")
    if derivado:
        print("   Aprobado sobre: " + ", ".join(d["artifact"] for d in derivado) + " (si alguno se re-aprueba, este se revisa).")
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


def sellar_lote(lote_id: str, por: "str | None", invariantes: bool, tests: "str | None" = None) -> None:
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
    msg = evidencia + "\n"
    if invariantes:
        msg += "Invariantes: PASS\n"
    msg += f"Aprobado por: {por}\nFecha: {hoy}\nSello: v{VERSION}"
    git("tag", "-a", tag, "-m", msg)
    head = git("rev-parse", "HEAD").strip()
    ok(f"lote {lote_id} sellado: tag {tag} → commit {head} (por {por}, {hoy}).")
    print("   " + evidencia)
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


def ramas_protegidas(raiz: Path, remoto: "str | None") -> list:
    """Patrones (glob) de las ramas donde se exige sello de lote. El resto son de trabajo."""
    cfg = raiz / RUTA_CONFIG
    if cfg.is_file():
        try:
            datos = json.loads(cfg.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            datos = None
        if not isinstance(datos, dict):
            fallo(f"{RUTA_CONFIG} no es un objeto JSON válido: corrígelo o bórralo (sin él se protegen main y master).")
        lista = datos.get("ramas_protegidas")
        if lista is not None:
            if not isinstance(lista, list) or not all(isinstance(x, str) and x for x in lista):
                fallo(f'{RUTA_CONFIG}: "ramas_protegidas" debe ser una lista de ramas o patrones, p. ej. ["main", "release/*"].')
            return lista
    patrones = list(RAMAS_PROTEGIDAS)
    if remoto:
        r = git_rc("symbolic-ref", "--quiet", "--short", f"refs/remotes/{remoto}/HEAD")
        principal = r.stdout.strip()[len(remoto) + 1:] if r.returncode == 0 else ""
        if principal and principal not in patrones:
            patrones.append(principal)
    return patrones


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


def commits_introducidos(local_sha: str, remote_sha: str, remoto: "str | None", patrones: "list | None" = None) -> list:
    if es_sha_cero(remote_sha):
        # Ref nueva: excluye SOLO lo alcanzable desde los SHAs que el remoto
        # objetivo reporta AHORA (ls-remote), no la caché local de
        # remote-tracking — esa puede estar obsoleta (rama borrada en el
        # servidor) o manipulada, y excusaría código sin sellar. Un SHA del
        # remoto que no exista localmente no se puede excluir: se enumera de
        # más, nunca de menos (fail-closed). Con `patrones` (verificación de
        # sellos), una rama de TRABAJO del remoto tampoco excusa nada: ahí
        # puede vivir código sin sellar.
        exclusiones = []
        if remoto:
            r = git_rc("ls-remote", "--heads", "--tags", remoto)
            if r.returncode == 0:
                for linea in r.stdout.splitlines():
                    partes = linea.split()
                    if len(partes) < 2 or (patrones is not None and not ref_protegida(partes[1], patrones)):
                        continue
                    if git_rc("cat-file", "-e", f"{partes[0]}^{{commit}}").returncode == 0:
                        exclusiones.append(f"^{partes[0]}")
        return [c for c in git("rev-list", local_sha, *exclusiones).splitlines() if c]
    r = git_rc("rev-list", f"{remote_sha}..{local_sha}")
    if r.returncode != 0:
        fallo(
            f"no puedo enumerar los commits del push ({remote_sha[:12]}..{local_sha[:12]}): "
            f"{r.stderr.strip()}\n   Corre `git fetch` del remoto y reintenta."
        )
    return [c for c in r.stdout.splitlines() if c]


def cobertura_de(commits: list) -> "tuple[str | None, set, bool]":
    """(primer commit de código SIN sello | None, tags que cubren, ¿hay código?) de una lista de commits."""
    sellados = {c: tag_valido_en(c) for c in commits}
    sellados = {c: t for c, t in sellados.items() if t}
    tags_usados, hay_codigo = set(), False
    for c in commits:
        if solo_docs(archivos_de_commit(c)):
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
    if not remoto:
        return "falta"
    r = git_rc("ls-remote", "--tags", remoto, f"refs/tags/{tag}")
    if r.returncode != 0:
        return "falta"
    en_remoto = {l.split()[0] for l in r.stdout.splitlines() if l.split()[1:] == [f"refs/tags/{tag}"]}
    if not en_remoto:
        return "falta"
    local = git_rc("rev-parse", f"refs/tags/{tag}").stdout.strip()
    return "llega" if local in en_remoto else "distinto"


def candado_activo(raiz: Path) -> bool:
    if git("tag", "-l", f"{PREFIJO_TAG}*").strip():
        return True
    receipts = raiz / RECEIPTS_DIR
    return receipts.is_dir() and any(receipts.glob("*.json"))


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
    r = subprocess.run(
        ["git", "diff-tree", "-r", "-p", "--root", "--no-commit-id", "--unified=0", "--no-renames", sha],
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
            if linea.startswith('+++ "b/'):
                ruta = linea[7:-1]
            elif linea.startswith("+++ b/"):
                ruta = linea[6:]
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


def exige_sin_secretos(ramas: list, remoto: "str | None", raiz: Path) -> None:
    commits = []
    for local_sha, _remote_ref, remote_sha in ramas:
        if es_sha_cero(local_sha):
            continue
        commits += [c for c in commits_introducidos(local_sha, remote_sha, remoto) if c not in commits]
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
            partes = linea.split()
            if len(partes) == 4:
                updates.append(partes)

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

    # El candado de secretos corre SIEMPRE que se empujan refs: un secreto
    # no espera al primer sello ni goza de la exención de docs/.
    exige_sin_secretos(ramas, remoto, raiz)

    if not candado_activo(raiz):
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
    hay_codigo = False
    detalle = []
    for local_sha, remote_ref, remote_sha in ramas:
        if es_sha_cero(local_sha):  # borrado de rama: no entrega contenido
            continue
        if not ref_protegida(remote_ref, patrones):
            # Rama de trabajo: respaldo y CI antes de validar. El sello se
            # exige cuando ese código llegue a una rama protegida.
            detalle.append(f"{remote_ref}: rama de trabajo (sin candado de sellos)")
            continue
        commits = commits_introducidos(local_sha, remote_sha, remoto, patrones)
        sin_sello, tags_usados, con_codigo = cobertura_de(commits)
        if sin_sello:
            fallo(
                f"el push a {remote_ref} entrega CÓDIGO sin sellar (commit {sin_sello[:12]}):\n"
                f"   no es un commit sellado ni ancestro de un lote sellado dentro del push.\n"
                "   Lo validado debe ser exactamente lo entregado: valida el lote y séllalo (sellar-lote).\n"
                "   ¿Es trabajo en curso? Empújalo a una rama de trabajo: ahí no se exige sello "
                f"(protegidas: {', '.join(patrones) or 'ninguna'})."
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
    if not candado_activo(raiz):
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


def hook_es_de_stark(texto: str) -> bool:
    """¿Este hook lo escribió sello.py (cualquier versión, v1 incluida) y nadie lo editó?"""
    comodin = "\x00VERSION\x00"
    for plantilla in (contenido_hook(comodin), contenido_hook_v2(comodin), contenido_hook_v1(comodin)):
        patron = re.escape(plantilla).replace(re.escape(comodin), r"[0-9A-Za-z._-]+")
        if re.fullmatch(patron, texto):
            return True
    return False


def ruta_hook_efectiva(raiz: Path) -> Path:
    # core.hooksPath manda sobre <git-dir>/hooks; --git-path resuelve
    # worktrees (los hooks viven en el directorio común).
    cfg = git_rc("config", "--get", "core.hooksPath").stdout.strip()
    if cfg:
        base = Path(cfg)
        if not base.is_absolute():
            base = raiz / base
        return base / "pre-push"
    ruta = Path(git("rev-parse", "--git-path", "hooks/pre-push").strip())
    if not ruta.is_absolute():
        ruta = (Path.cwd() / ruta).resolve()
    return ruta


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
    hook = ruta_hook_efectiva(raiz)
    copia = hook.parent / NOMBRE_COPIA
    esperado = contenido_hook()
    fuente = Path(__file__).resolve().read_bytes()
    actual = hook.read_text(encoding="utf-8") if hook.exists() else None
    if actual is not None and actual != esperado:
        if MARCADOR_HOOK not in actual:
            fallo(f"ya existe un hook pre-push ajeno en {hook}. Intégralo a mano — no lo piso.")
        if not hook_es_de_stark(actual):
            fallo(
                f"el hook en {hook} tiene el marcador stark pero fue modificado. No lo piso:\n"
                "   bórralo tú y reinstala, o intégralo a mano."
            )
        # Hook de stark de otra versión (v1 incluida), sin editar: es nuestro, se actualiza.
    hook.parent.mkdir(parents=True, exist_ok=True)
    copia_al_dia = copia.is_file() and copia.read_bytes() == fuente
    if not copia_al_dia:
        copia.write_bytes(fuente)
    if actual != esperado:
        hook.write_text(esperado, encoding="utf-8")
        hook.chmod(0o755)
    # Self-test: la ruta escrita debe ser la que git va a ejecutar, con su copia al lado.
    if not hook.is_file() or not os.access(hook, os.X_OK):
        fallo(f"no pude dejar ejecutable el hook en {hook}")
    if not copia.is_file():
        fallo(f"no pude dejar la copia de la herramienta en {copia}")
    asegura_follow_tags()
    if actual == esperado and copia_al_dia:
        ok(f"hook pre-push ya instalado y exacto: {hook} (copia {NOMBRE_COPIA} al día).")
        return
    accion = "actualizado" if actual is not None else "instalado"
    ok(
        f"hook pre-push {accion} en {hook} (respeta core.hooksPath y worktrees), con su copia "
        f"autónoma {copia.name} al lado: git bloqueará el push de código no sellado aunque el plugin no esté.\n"
        "   push.followTags activado en este repo: los tags de lote viajan solos con `git push`."
    )


def contenido_workflow(version: str = VERSION) -> str:
    return (
        f"# {MARCADOR_HOOK}: verifica en el servidor lo que el hook pre-push verifica en cada clon —\n"
        "# que el código del pull request esté sellado y no traiga credenciales.\n"
        f"# Instalado por sello.py v{version} (instalar-ci). Corre la copia {COPIA_CI}.\n"
        "name: stark-sellos\n"
        "on:\n"
        "  pull_request:\n"
        "permissions:\n"
        "  contents: read\n"
        "jobs:\n"
        "  sellos:\n"
        "    runs-on: ubuntu-latest\n"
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
        f'          python3 {COPIA_CI} verificar-rango "$BASE_SHA" "$HEAD_SHA"\n'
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
        "   que el código esté sellado y no traiga credenciales — también si alguien empujó sin el hook.\n"
        "   Para que sea obligatorio: en GitHub, regla de rama sobre main que exija el check `sellos`."
    )


def mantiene_hook() -> None:
    """Pone al día, sin preguntar, un candado stark YA instalado (nunca instala uno nuevo).

    Corre con cada sellar/verificar lanzado desde el plugin: así una corrección
    de seguridad del plugin llega a los repos ya iniciados sin que nadie se acuerde.
    """
    if Path(__file__).name == NOMBRE_COPIA:
        return
    try:
        hook = ruta_hook_efectiva(raiz_repo())
        if not hook.is_file():
            return
        actual = hook.read_text(encoding="utf-8")
        if not hook_es_de_stark(actual):
            return  # ajeno o editado a mano: no se toca
        copia = hook.parent / NOMBRE_COPIA
        fuente = Path(__file__).resolve().read_bytes()
        if copia.is_file():
            previa = copia.read_bytes()
            v_previa = version_de(previa.decode("utf-8", errors="replace"))
            if previa != fuente and v_previa <= version_de(fuente.decode("utf-8")):
                copia.write_bytes(fuente)
                print(f"ℹ️  SELLO: candado de este repo actualizado a sello.py v{VERSION}.")
                if v_previa < (0, 5):
                    print(
                        "   Novedad: el sello de lote se exige en main/master (y la rama principal del remoto); las demás\n"
                        "   ramas aceptan trabajo en curso. Para exigirlo en todas: "
                        f'{{"ramas_protegidas": ["*"]}} en {RUTA_CONFIG}.'
                    )
        else:
            copia.write_bytes(fuente)
        if actual != contenido_hook() and copia.read_bytes() == fuente:
            hook.write_text(contenido_hook(), encoding="utf-8")
            hook.chmod(0o755)
        asegura_follow_tags()
        # La copia de CI es un archivo versionado: no se toca sola (ensuciaría el
        # árbol justo antes de sellar) — se avisa.
        ci = raiz_repo() / COPIA_CI
        if ci.is_file() and version_de(ci.read_text(encoding="utf-8", errors="replace")) < version_de(fuente.decode("utf-8")):
            print(f"ℹ️  SELLO: la copia de CI ({COPIA_CI}) quedó atrás: ponla al día con `instalar-ci` y commitea.")
    except OSError:
        pass  # el mantenimiento nunca tumba el comando que lo disparó


def main() -> None:
    p = argparse.ArgumentParser(prog="sello.py", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    s1 = sub.add_parser("sellar-doc", help="sella un artefacto aprobado (línea visible + receipt sha256)")
    s1.add_argument("artefacto")
    s1.add_argument("--por", default=None, help="quién aprueba (por defecto: git config user.name)")
    s1.add_argument("--re-sellar", action="store_true", dest="re_sellar",
                    help="pisa un receipt existente (solo tras nueva aprobación humana)")

    s2 = sub.add_parser("verificar-doc", help="verifica que el artefacto coincide con su receipt")
    s2.add_argument("artefacto")

    s3 = sub.add_parser("sellar-lote", help="sella el commit validado con un annotated tag")
    s3.add_argument("id")
    s3.add_argument("--por", default=None, help="quién aprueba (por defecto: git config user.name)")
    s3.add_argument("--invariantes", action="store_true")
    s3.add_argument("--tests", default=None, metavar="CMD",
                    help="comando de la suite: sello lo ejecuta y solo sella si termina en 0")

    s4 = sub.add_parser("verificar-push", help="comprobación determinista pre-push (por commit y por ref)")
    s4.add_argument("--remoto", default=None)
    s4.add_argument("--url", default=None)

    s5 = sub.add_parser("verificar-rango", help="sellos y secretos de un rango ya empujado (CI de pull requests)")
    s5.add_argument("base")
    s5.add_argument("head")

    sub.add_parser("instalar-hook", help="cablea verificar-push al hook pre-push efectivo de git")
    sub.add_parser("instalar-ci", help="deja en .github/ el workflow y la copia que verifican cada pull request")

    args = p.parse_args()
    if args.cmd in ("sellar-doc", "verificar-doc", "sellar-lote"):
        mantiene_hook()
    if args.cmd == "sellar-doc":
        sellar_doc(args.artefacto, args.por, args.re_sellar)
    elif args.cmd == "verificar-doc":
        verificar_doc(args.artefacto)
    elif args.cmd == "sellar-lote":
        sellar_lote(args.id, args.por, args.invariantes, args.tests)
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
