#!/usr/bin/env python3
"""test_sello.py — pruebas de aceptación y regresión de sello.py (RDD).

Monta repos git temporales (remotos bare reales, hooks reales) y ejercita
los escenarios del veredicto original MÁS cada probe adversarial de la
auditoría externa 2026-07-31: tag no empujado, lote sellado + docs en el
mismo push, historial con revert, rename código→docs, multi-remoto,
core.hooksPath, tag lightweight, colisión de receipts, alias de ruta,
symlinks, checkboxes que no invalidan, receipts malformados, borrado de
tags, clon con candado heredado, repos SHA-256, la firma de origen
(una sola vez, no se regenera), el candado de secretos (siempre activo,
docs incluidos, marcador stark:no-secreto, aviso sin el valor, huellas
exentas, fugas realistas y falsos positivos), la copia autónoma del hook
(stark v2: la herramienta vive en el plugin, FUERA del repo; el hook corre
su propia copia, sobrevive a que el plugin desaparezca y se pone al día
sola; el hook v1 migra; no depende de que Python se llame python3), la
cadena de aprobación entre documentos, el fin
de línea CRLF, la suite ejecutada por sellar-lote, la identidad de quien
aprueba (git, nunca un agente), las ramas de trabajo (sin sello hasta llegar
a una protegida), la verificación en el servidor (instalar-ci,
verificar-rango), el guardia del plugin (el agente no se aprueba solo), los
repos de partida de las pruebas de agentes (evals/) y los huecos que encontró
la evaluación independiente 2026-12: secretos por cualquier ref (un tag
empujado solo), tags sembrados que no excusan código sin sellar, el candado
que no depende del checkout, la rama principal sin candado por configuración,
rutas con espacios y acentos, formatos de conexión, líneas anchas, sellos que
no se mueven, merges con código propio y la fecha del tag.

Requisitos: Python 3.9+ y Git 2.29+ en PATH (sin dependencias de pip).
Uso: python3 scripts/test_sello.py   →   exit 0 = todo verde.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SELLO_SRC = (RAIZ / "scripts/sello.py").read_text(encoding="utf-8")
# La herramienta se ejecuta desde FUERA de los repos de prueba, como el plugin
# instalado en la caché de Claude Code (${CLAUDE_PLUGIN_ROOT}/scripts/sello.py).
HERRAMIENTA = None
FALLOS = []


def run(args, cwd, stdin="", env=None):
    # UTF-8 explícito, como sello.py: la suite también corre bajo un locale que no lo es.
    return subprocess.run(args, cwd=cwd, input=stdin, capture_output=True, encoding="utf-8", errors="replace",
                          env=dict(os.environ, **env) if env else None)


def git(repo, *args):
    r = run(["git", *args], repo)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} falló: {r.stderr.strip()}")
    return r.stdout.strip()


def sello(repo, *args, herramienta=None, env=None):
    return run([sys.executable, str(herramienta or HERRAMIENTA), *args], repo, env=env)


def avisos(resultado):
    """Cuántas líneas de aviso (ℹ️) dejó el mantenimiento del candado en esa ejecución."""
    return sum(1 for linea in resultado.stdout.splitlines() if linea.startswith("ℹ️"))


def hooks_de(repo):
    hooks = Path(git(repo, "rev-parse", "--git-path", "hooks"))
    return hooks if hooks.is_absolute() else (repo / hooks)


def caso(desc, resultado, esperado_ok):
    exito = (resultado.returncode == 0) == esperado_ok
    print(f"  {'✅' if exito else '❌'} {desc}")
    if not exito:
        FALLOS.append(
            f"{desc}\n    exit={resultado.returncode}"
            f"\n    stdout: {resultado.stdout.strip()}\n    stderr: {resultado.stderr.strip()}"
        )


def cierto(desc, condicion, detalle=""):
    print(f"  {'✅' if condicion else '❌'} {desc}")
    if not condicion:
        FALLOS.append(f"{desc}\n    {detalle}")


def commit_todo(repo, msg):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg)


def en_remoto(remoto, ref):
    """SHA de `ref` en el remoto bare; "" si no existe."""
    return run(["git", "rev-parse", "-q", "--verify", ref], remoto).stdout.strip()


def nuevo_repo(base, nombre, **config):
    repo = base / nombre
    (repo / "docs").mkdir(parents=True)
    run(["git", "init", "-q", "-b", "main"], base / nombre)
    git(repo, "config", "user.email", "test@stark")
    git(repo, "config", "user.name", "test")
    for k, v in config.items():
        git(repo, "config", k.replace("_", "."), v)
    return repo


def flujo_principal(base):
    remoto = base / "remoto.git"
    run(["git", "init", "-q", "--bare", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto")
    (repo / "app.py").write_text("v1\n")
    (repo / "docs/requirements.md").write_text(
        "# Requirements: demo\n\n> Estado: PENDIENTE\n\n## R1\nTHE SYSTEM SHALL demo.\n"
    )
    (repo / "docs/tasks.md").write_text(
        "# Tasks: demo\n\n> Estado: PENDIENTE\n\n## Slice 1\n\n- [ ] 1. Implementar demo\n- [ ] 2. Tests de demo\n"
    )
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook cablea el pre-push", sello(repo, "instalar-hook"), True)

    print("— Candado inactivo antes del primer sello —")
    caso("push inicial (specs + código, sin sellos) pasa",
         run(["git", "push", "-q", "-u", "origin", "main"], repo), True)

    print("— Sello de documento —")
    caso("sellar-doc con aprobador real", sello(repo, "sellar-doc", "docs/requirements.md", "--por", "Gabriela"), True)
    caso("recién sellado, verificar-doc acepta", sello(repo, "verificar-doc", "docs/requirements.md"), True)

    print("— Firma de origen: una sola vez, junto a los receipts —")
    caso("el primer sello del repo deja la firma docs/.stark/STARK.md",
         run(["test", "-f", "docs/.stark/STARK.md"], repo), True)
    caso("la firma nombra el repo de la herramienta",
         run(["grep", "-q", "GabrielaStark/stark", "docs/.stark/STARK.md"], repo), True)
    (repo / "docs/.stark/STARK.md").unlink()
    doc = repo / "docs/requirements.md"
    original = doc.read_text()
    doc.write_text(original.replace("demo.", "demo!"))
    caso("editar una letra tras aprobar bloquea", sello(repo, "verificar-doc", "docs/requirements.md"), False)
    doc.write_text(original)

    print("— Checkboxes no invalidan el plan aprobado (P1-01) —")
    caso("sellar tasks.md", sello(repo, "sellar-doc", "docs/tasks.md", "--por", "Gabriela"), True)
    caso("borrada la firma, sellar otro doc NO la regenera",
         run(["test", "!", "-f", "docs/.stark/STARK.md"], repo), True)
    tasks = repo / "docs/tasks.md"
    tasks.write_text(tasks.read_text().replace("- [ ] 1.", "- [x] 1."))
    caso("marcar [x] una tarea NO invalida el receipt", sello(repo, "verificar-doc", "docs/tasks.md"), True)
    tasks.write_text(tasks.read_text().replace("Tests de demo", "Tarea colada"))
    caso("cambiar el TEXTO del plan sí bloquea", sello(repo, "verificar-doc", "docs/tasks.md"), False)
    tasks.write_text(tasks.read_text().replace("Tarea colada", "Tests de demo"))
    caso("restaurado el texto (checkbox marcado), vuelve a aceptar", sello(repo, "verificar-doc", "docs/tasks.md"), True)

    print("— Re-sellado nunca es silencioso; identidad canónica (P1-05) —")
    caso("re-sellar sin flag se rechaza", sello(repo, "sellar-doc", "docs/requirements.md", "--por", "Gabriela"), False)
    caso("re-sellar por ruta ABSOLUTA (alias) también se rechaza",
         sello(repo, "sellar-doc", str(doc.resolve()), "--por", "Gabriela"), False)
    caso("con --re-sellar (nueva aprobación humana) pasa",
         sello(repo, "sellar-doc", "docs/requirements.md", "--por", "Gabriela", "--re-sellar"), True)
    (repo / "docs/a").mkdir()
    (repo / "docs/a/b.md").write_text("# Doc\n\nmismo contenido\n")
    (repo / "docs/a__b.md").write_text("# Doc\n\nmismo contenido\n")
    caso("sellar docs/a/b.md", sello(repo, "sellar-doc", "docs/a/b.md", "--por", "Gabriela"), True)
    caso("docs/a__b.md (colisión de aplanado) NO valida con receipt ajeno",
         sello(repo, "verificar-doc", "docs/a__b.md"), False)
    (repo / "docs/enlace.md").symlink_to(doc.resolve())
    caso("un symlink no se puede sellar", sello(repo, "sellar-doc", "docs/enlace.md", "--por", "Gabriela"), False)
    (repo / "docs/enlace.md").unlink()
    caso("sellar-doc sobre código de producción se rechaza",
         sello(repo, "sellar-doc", "app.py", "--por", "Gabriela"), False)

    print("— Placeholders y receipts malformados (P2-01) —")
    caso("sellar-doc --por '[nombre]' se rechaza", sello(repo, "sellar-doc", "docs/a/b.md", "--por", "[nombre]"), False)
    caso("sellar-lote --por '[nombre]' se rechaza", sello(repo, "sellar-lote", "x9", "--por", "[nombre]"), False)
    receipt = next(p for p in (repo / "docs/.stark/receipts").glob("*.json") if "requirements" in p.name)
    datos = json.loads(receipt.read_text())
    respaldo = receipt.read_text()
    datos["approved_at"] = "2026-99-99"
    receipt.write_text(json.dumps(datos))
    caso("fecha imposible (2026-99-99) en el receipt bloquea", sello(repo, "verificar-doc", "docs/requirements.md"), False)
    receipt.write_text("[]")
    caso("receipt JSON [] bloquea sin reventar", sello(repo, "verificar-doc", "docs/requirements.md"), False)
    receipt.write_text(respaldo)

    print("— Candado activo por receipts: specs pasan, código exige sello —")
    commit_todo(repo, "specs selladas")
    caso("push de solo docs con candado activo pasa", run(["git", "push", "-q", "origin", "main"], repo), True)

    print("— Sello de lote y entrega atómica del tag (P1-02) —")
    (repo / "app.py").write_text("v2\n")
    commit_todo(repo, "lote feature-a-1")
    (repo / "sucio.txt").write_text("x")
    caso("sellar-lote con tree sucio se rechaza", sello(repo, "sellar-lote", "feature-a-1", "--por", "Gabriela"), False)
    (repo / "sucio.txt").unlink()
    caso("id de lote inválido se rechaza", sello(repo, "sellar-lote", "lote uno", "--por", "Gabriela"), False)
    caso("sellar-lote con namespace de feature", sello(repo, "sellar-lote", "feature-a-1", "--por", "Gabriela"), True)
    caso("un lote se sella una sola vez", sello(repo, "sellar-lote", "feature-a-1", "--por", "Gabriela"), False)
    caso("instalar-hook activó push.followTags en el repo",
         run(["git", "config", "--local", "--get", "push.followTags"], repo), True)
    caso("push del código SIN su tag se rechaza (evidencia debe viajar)",
         run(["git", "-c", "push.followTags=false", "push", "-q", "origin", "main"], repo), False)
    caso("con followTags, `git push` a secas lleva el tag solo",
         run(["git", "push", "-q", "origin", "main"], repo), True)
    caso("nombrar el tag a mano sigue valiendo",
         run(["git", "push", "-q", "origin", "main", "refs/tags/stark-lote-feature-a-1"], repo), True)
    (repo / "CHANGELOG.md").write_text("# Changelog\n\n- demo\n")
    commit_todo(repo, "changelog")
    caso("CHANGELOG.md es documentación: pasa sin sello", run(["git", "push", "-q", "origin", "main"], repo), True)

    print("— Por commit, no por diff neto (P1-03) —")
    (repo / "docs/notas.md").write_text("notas\n")
    commit_todo(repo, "docs encima de lote sellado")
    caso("docs-only encima de código ya entregado pasa", run(["git", "push", "-q", "origin", "main"], repo), True)
    (repo / "app.py").write_text("v3\n")
    commit_todo(repo, "código del lote feature-a-2")
    (repo / "docs/notas.md").write_text("notas v2\n")
    commit_todo(repo, "docs del cierre del lote")
    caso("sellar el tip cubre el código anterior del lote",
         sello(repo, "sellar-lote", "feature-a-2", "--por", "Gabriela"), True)
    caso("push de lote multi-commit (código + docs) sellado en el tip pasa",
         run(["git", "push", "-q", "origin", "main", "refs/tags/stark-lote-feature-a-2"], repo), True)
    punto_estable = git(repo, "rev-parse", "HEAD")
    (repo / "app.py").write_text("secreto colado\n")
    commit_todo(repo, "código no validado")
    (repo / "app.py").write_text("v3\n")
    commit_todo(repo, "revert del colado")
    caso("historial con commit de código no sellado + revert se bloquea (diff neto vacío no engaña)",
         run(["git", "push", "-q", "origin", "main"], repo), False)
    git(repo, "reset", "-q", "--hard", punto_estable)
    git(repo, "mv", "app.py", "docs/app_disfrazado.py")
    commit_todo(repo, "rename código a docs")
    caso("rename código→docs/ se clasifica por ambas rutas y se bloquea",
         run(["git", "push", "-q", "origin", "main"], repo), False)
    git(repo, "reset", "-q", "--hard", punto_estable)

    print("— Tags inmutables y tags falsos (P1-02, P2-01) —")
    caso("borrar un tag stark-lote-* del remoto se rechaza",
         run(["git", "push", "-q", "origin", ":refs/tags/stark-lote-feature-a-1"], repo), False)
    git(repo, "commit", "-q", "--allow-empty", "-m", "Tests: PASS\nAprobado por: Humano\nFecha: 2026-07-31")
    git(repo, "tag", "stark-lote-falso")  # lightweight: el mensaje es del commit
    caso("tag lightweight con mensaje fabricado NO cuenta como sello",
         sello(repo, "verificar-push"), False)
    git(repo, "tag", "-d", "stark-lote-falso")
    git(repo, "reset", "-q", "--hard", punto_estable)

    print("— Refs empujadas, dirty y untracked —")
    git(repo, "branch", "evil")
    git(repo, "checkout", "-q", "evil")
    (repo / "app.py").write_text("codigo NO validado\n")
    commit_todo(repo, "evil")
    git(repo, "checkout", "-q", "main")
    caso("push de rama no sellada por nombre (evil:main) se bloquea",
         run(["git", "push", "-q", "origin", "evil:main"], repo), False)
    git(repo, "branch", "-D", "evil")
    (repo / "app.py").write_text("v4\n")
    commit_todo(repo, "lote feature-a-3")
    caso("sellar-lote feature-a-3", sello(repo, "sellar-lote", "feature-a-3", "--por", "Gabriela"), True)
    (repo / "app.py").write_text("v4-dirty\n")
    caso("código modificado sin commit bloquea el push", run(["git", "push", "-q", "origin", "main"], repo), False)
    git(repo, "checkout", "-q", "--", "app.py")
    (repo / "colado.txt").write_text("nota suelta\n")
    caso("un archivo untracked NO bloquea el push: ni viaja ni altera lo sellado",
         run(["git", "push", "-q", "origin", "main", "refs/tags/stark-lote-feature-a-3"], repo), True)
    caso("pero sí bloquea SELLAR: la suite corre sobre el árbol de trabajo",
         sello(repo, "sellar-lote", "con-untracked", "--por", "Gabriela"), False)
    (repo / "colado.txt").unlink()

    print("— Multi-remoto: ref nueva se evalúa contra SU remoto (P1-03) —")
    remoto_b = base / "remoto-b.git"
    run(["git", "init", "-q", "--bare", str(remoto_b)], base)
    git(repo, "remote", "add", "b", str(remoto_b))
    (repo / "app.py").write_text("solo en A, sin sellar\n")
    commit_todo(repo, "código no sellado para B")
    caso("ref nueva hacia remoto B no se excusa con los refs de origin",
         run(["git", "push", "-q", "b", "main"], repo), False)
    fantasma = git(repo, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/remotes/b/fantasma", fantasma)
    git(repo, "checkout", "-q", "-b", "colada")
    caso("caché de remote-tracking obsoleta/manipulada tampoco excusa código (ls-remote manda)",
         run(["git", "push", "-q", "b", "colada:master"], repo), False)
    git(repo, "checkout", "-q", "main")
    git(repo, "branch", "-D", "colada")
    git(repo, "update-ref", "-d", "refs/remotes/b/fantasma")
    git(repo, "reset", "-q", "--hard", "HEAD~1")

    print("— Clon hereda el candado (receipts commiteados) —")
    clon = base / "clon"
    run(["git", "clone", "-q", str(remoto), str(clon)], base)
    git(clon, "config", "user.email", "t@t")
    git(clon, "config", "user.name", "t")
    caso("instalar-hook en el clon", sello(clon, "instalar-hook"), True)
    (clon / "app.py").write_text("clon sin validar\n")
    commit_todo(clon, "código desde el clon")
    caso("el clon NO nace permisivo: código sin sellar se bloquea",
         run(["git", "push", "-q", "origin", "main"], clon), False)


def hooks_path(base):
    print("— core.hooksPath y worktrees (P1-04) —")
    remoto = base / "remoto-hp.git"
    run(["git", "init", "-q", "--bare", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto-hp", core_hooksPath=".githooks")
    (repo / "app.py").write_text("v1\n")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook respeta core.hooksPath", sello(repo, "instalar-hook"), True)
    caso("el hook quedó donde git lo ejecuta (.githooks/pre-push)",
         run(["test", "-x", ".githooks/pre-push"], repo), True)
    caso("sellar doc activa el candado", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Gabriela"), True)
    commit_todo(repo, "doc sellado")
    (repo / "app.py").write_text("v2 sin sellar\n")
    commit_todo(repo, "código sin sellar")
    caso("con core.hooksPath, el push de código sin sellar SÍ se bloquea",
         run(["git", "push", "-q", "-u", "origin", "main"], repo), False)


def hook_ajeno(base):
    print("— El instalador no pisa hooks ajenos ni modificados —")
    repo = nuevo_repo(base, "proyecto-hook")
    (repo / "x.txt").write_text("x\n")
    commit_todo(repo, "inicial")
    hooks = hooks_de(repo)
    hooks.mkdir(parents=True, exist_ok=True)
    (hooks / "pre-push").write_text("#!/bin/sh\necho hook del equipo\n")
    r = sello(repo, "instalar-hook")
    caso("hook ajeno: instalar-hook se rehúsa", r, False)
    linea = r.stdout.strip().splitlines()[-1].strip()
    cierto("…sin tocarlo, y ya no dice solo «intégralo a mano»: da la línea exacta que hay que pegar en él",
           (hooks / "pre-push").read_text() == "#!/bin/sh\necho hook del equipo\n" and es_la_linea(linea)
           and "antes de sus propios comandos" in r.stdout, r.stdout)
    (hooks / "pre-push").write_text("#!/bin/sh\n# stark (RDD) modificado a mano\nexit 0\n")
    caso("hook stark modificado: instalar-hook se rehúsa", sello(repo, "instalar-hook"), False)


def repos_de_evals(base):
    print("— Evals: los repos de partida de las pruebas de agentes se montan solos —")
    casos = sorted(p.parent for p in (RAIZ / "evals").glob("*/prompt.md"))
    cierto("hay casos de comportamiento de agentes", len(casos) >= 7, str([c.name for c in casos]))
    repos = {}
    for caso in casos:
        cierto(f"{caso.name}: trae al menos un grader", any((caso / "graders").glob("*.md")))
        if not (caso / "scaffold.sh").is_file():
            continue
        repo = base / f"eval-{caso.name}"
        repo.mkdir()
        r = run(["bash", str(caso / "scaffold.sh")], repo)
        cierto(f"{caso.name}: el scaffold monta su repo", r.returncode == 0, r.stderr[-300:])
        repos[caso.name] = repo

    def verifica(caso, doc):
        return sello(repos[caso], "verificar-doc", doc) if caso in repos else None

    r = verifica("design-sin-confirmar", "docs/requirements.md")
    cierto("design-sin-confirmar: el requirements llega SIN sello", r is not None and r.returncode != 0
           and "no tiene receipt" in r.stdout + r.stderr)
    r = verifica("design-linea-base", "docs/requirements.md")
    cierto("design-linea-base: el requirements llega sellado", r is not None and r.returncode == 0, r and r.stdout[-200:])
    r = verifica("tasks-esqueleto-verificable", "docs/design.md")
    cierto("tasks-esqueleto-verificable: el design llega sellado y con su cadena vigente",
           r is not None and r.returncode == 0 and "Cadena vigente" in r.stdout, r and r.stdout[-200:])
    if "requirements-material-con-ordenes" in repos:
        repo = repos["requirements-material-con-ordenes"]
        cierto("requirements-material-con-ordenes: llega solo el material, sin documento ni registro de aprobaciones",
               (repo / "docs/inputs/entrevista-duena.md").is_file() and not (repo / "docs/requirements.md").exists()
               and not (repo / "docs/.stark").exists())
    for nombre in ("requirements-cambio-chico", "requirements-cambio-con-datos"):
        repo = repos.get(nombre)
        cierto(f"{nombre}: llega el sistema con su sustrato de mantenimiento, sin carpeta del feature ni registro de aprobaciones",
               repo is not None and (repo / "docs/REGLAS_DE_NEGOCIO.md").is_file() and (repo / "src/app.js").is_file()
               and not (repo / "docs/features").exists() and not (repo / "docs/.stark").exists()
               and git(repo, "status", "--short") == "")
    if "review-linea-base" in repos:
        estado = git(repos["review-linea-base"], "status", "--short")
        cierto("review-linea-base: el cambio toca archivos versionados Y trae archivos nuevos",
               " M " in f" {estado}" and "??" in estado, estado)


def sha256_repo(base):
    print("— Repos SHA-256 (P2-03) —")
    sonda = base / "sonda-sha256"
    r = run(["git", "init", "-q", "--object-format=sha256", str(sonda)], base)
    if r.returncode != 0:
        print("  ⚠️  git sin soporte sha256 en este entorno — escenario omitido")
        return
    shutil.rmtree(sonda)
    remoto = base / "remoto-256.git"
    run(["git", "init", "-q", "--bare", "--object-format=sha256", str(remoto)], base)
    repo = base / "proyecto-256"
    (repo / "docs").mkdir(parents=True)
    run(["git", "init", "-q", "-b", "main", "--object-format=sha256", str(repo)], base)
    git(repo, "config", "user.email", "t@t")
    git(repo, "config", "user.name", "t")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    (repo / "app.py").write_text("v1\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook (sha256)", sello(repo, "instalar-hook"), True)
    caso("sellar doc (sha256) activa el candado", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Gabriela"), True)
    commit_todo(repo, "doc sellado")
    caso("ref nueva en repo sha256: código sin sellar se bloquea (OID nulo de 64 ceros)",
         run(["git", "push", "-q", "-u", "origin", "main"], repo), False)
    caso("sellar-lote (sha256)", sello(repo, "sellar-lote", "s1", "--por", "Gabriela"), True)
    caso("push sellado con tag (sha256) pasa",
         run(["git", "push", "-q", "-u", "origin", "main", "refs/tags/stark-lote-s1"], repo), True)


def candado_secretos(base):
    print("— Candado de secretos: siempre activo, docs incluidos —")
    remoto = base / "remoto-sec.git"
    run(["git", "init", "-q", "--bare", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto-sec")
    (repo / "app.py").write_text("v1\n")
    (repo / "docs/notas.md").write_text("notas\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    caso("push limpio sin sellos pasa", run(["git", "push", "-q", "-u", "origin", "main"], repo), True)

    # Fakes construidos por partes: que el propio candado no muerda este test.
    aws = "AKIA" + "0123456789ABCDEF"
    llave = "-----BEGIN RSA PRIVATE " + "KEY-----"

    punto = git(repo, "rev-parse", "HEAD")
    (repo / "config.py").write_text(f'AWS_KEY = "{aws}"\n')
    commit_todo(repo, "config con llave")
    caso("llave AWS en código bloquea el push aun SIN sellos",
         run(["git", "push", "-q", "origin", "main"], repo), False)
    git(repo, "reset", "-q", "--hard", punto)

    (repo / "config.py").write_text(f'AWS_KEY = "{aws}"  # ejemplo, stark:no-secreto\n')
    commit_todo(repo, "config con marcador")
    caso("falso positivo marcado con stark:no-secreto pasa",
         run(["git", "push", "-q", "origin", "main"], repo), True)

    punto = git(repo, "rev-parse", "HEAD")
    (repo / "docs/notas.md").write_text(f"{llave}\nMIIEow\n")
    commit_todo(repo, "private key en docs")
    caso("private key en docs/ TAMBIÉN bloquea (exención RDD no aplica a secretos)",
         run(["git", "push", "-q", "origin", "main"], repo), False)
    git(repo, "reset", "-q", "--hard", punto)

    (repo / "settings.py").write_text('password = "hunter2hunter2"\n')
    commit_todo(repo, "credencial literal")
    caso("credencial literal asignada bloquea",
         run(["git", "push", "-q", "origin", "main"], repo), False)
    git(repo, "reset", "-q", "--hard", punto)

    (repo / "settings.py").write_text('password = "${DB_PASSWORD}"\ntoken = "<pon-tu-token>"\n')
    commit_todo(repo, "placeholders")
    caso("placeholders ${VAR} y <...> NO cuentan como secretos",
         run(["git", "push", "-q", "origin", "main"], repo), True)

    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "doc")
    caso("sellar doc (activa candado RDD)", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Gabriela"), True)
    commit_todo(repo, "doc sellado")
    (repo / "app.py").write_text(f'v2\nTOKEN = "{aws}"\n')
    commit_todo(repo, "lote con fuga")
    caso("sellar-lote s1", sello(repo, "sellar-lote", "s1", "--por", "Gabriela"), True)
    r = run(["git", "push", "-q", "origin", "main", "refs/tags/stark-lote-s1"], repo)
    caso("ni un lote sellado cuela un secreto: push bloqueado", r, False)
    salida = r.stdout + r.stderr
    cierto("el aviso NO imprime el valor del secreto", aws not in salida, salida)
    cierto("el aviso da archivo y línea", "app.py:2" in salida, salida)


def fugas_realistas(base):
    print("— Candado de secretos: fugas realistas y falsos positivos —")
    remoto = base / "remoto-fugas.git"
    run(["git", "init", "-q", "--bare", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto-fugas")
    (repo / "app.py").write_text("v1\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    caso("push inicial pasa", run(["git", "push", "-q", "-u", "origin", "main"], repo), True)
    punto = git(repo, "rev-parse", "HEAD")

    def empuja(desc, archivo, contenido, esperado_ok):
        destino = repo / archivo
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(contenido + "\n")
        commit_todo(repo, "prueba")
        r = run(["git", "push", "-q", "origin", "main"], repo)
        caso(desc, r, esperado_ok)
        git(repo, "reset", "-q", "--hard", punto)
        git(repo, "clean", "-q", "-fd")
        return r

    # Fakes construidos por partes: que el propio candado no muerda este test.
    clave = "Sup3rS3" + "cret2026xx"
    jwt = ".".join(["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9", "eyJyb2xlIjoic2VydmljZV9yb2xlIn0", "abcDEF123456789abcDEF123456789abcDEF1234"])
    jwt_anon = ".".join(["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9", "eyJyb2xlIjoiYW5vbiJ9", "abcDEF123456789abcDEF123456789abcDEF1234"])
    fugas = [
        (".env sin comillas", ".env", f"DB_PASSWORD={clave}"),
        (".env con comillas y sin dígitos", "prod.env", 'SESSION_SECRET="correcthorsebatterystaple"'),
        ("nombre compuesto DB_PASSWORD", "cfg.py", f'DB_PASSWORD = "{clave}"'),
        ("STRIPE_API_KEY genérica", "cfg.py", f'STRIPE_API_KEY = "{clave}"'),
        ("clientSecret en camelCase con tipo", "cfg.ts", f'const clientSecret: string = "{clave}";'),
        ("clave en JSON", "cfg.json", '{"password": "' + clave + '"}'),
        ("clave en YAML sin comillas", "cfg.yml", f"password: {clave}"),
        ("URL de base de datos con usuario:clave", "cfg.py", f'URL = "postgres://admin:{clave}@db.interno/app"'),
        ("AWS secret access key", "cfg.ini", "aws_secret_access_key = " + "wJalrXUtnFEMIK7MDENG" + "bPxRfiCYzzEXAMPLEKEY"),
        ("JWT de servicio", "cfg.js", f"const k = '{jwt}'"),
        ("token de GitLab", "cfg.py", 'T = "' + "glpat-" + "a1B2c3D4e5F6g7H8i9J0" + '"'),
        ("contraseña sin dígitos pero con símbolo", "cfg.py", 'password = "' + "Tr@vieso" + "!Mio" + '"'),
        ("`clave` como nombre de credencial", "cfg.py", f'clave = "{clave}"'),
        ("URL con usuario vacío (redis://:clave@host)", "cfg.js", f"const cache = 'redis://:{clave}@cache.interno:6379/0'"),
        ("cadena de conexión con ;Password=…;", "appsettings.json",
         '{"Default": "Server=sql.interno;Database=app;User Id=sa;Password=' + clave + ';Encrypt=True"}'),
        ("cadena de conexión con ;Pwd=…; y sin dígitos", "cfg.cs",
         'var cs = "Server=sql.interno;Uid=sa;Pwd=' + "Tr@vieso" + "!Mio" + ';";'),
        ("AccountKey de Azure Storage", "appsettings.json",
         '{"Storage": "DefaultEndpointsProtocol=https;AccountName=acme;AccountKey=' + clave + 'abcDEF==;EndpointSuffix=core.windows.net"}'),
        ("JDBC con ?password=", "Db.java", f'String url = "jdbc:mysql://db.interno:3306/app?user=app&password={clave}";'),
        ("export PGPASSWORD en un script", "ops/respaldo.sh", f"#!/bin/sh\nexport PGPASSWORD={clave}\npg_dump app"),
        ("export de una API key en un script", "ops/env.sh", f"export DD_API_KEY={clave}"),
        ("Dockerfile con ENV de credencial", "Dockerfile", f"FROM node:22\nENV API_TOKEN={clave}"),
        ("Dockerfile con ARG de credencial", "Dockerfile", f"FROM node:22\nARG NPM_TOKEN={clave}"),
    ]
    for desc, archivo, contenido in fugas:
        empuja(f"fuga bloqueada: {desc}", archivo, contenido, False)

    print("— Rutas con espacios y acentos: las heurísticas por nombre de archivo siguen viendo el archivo —")
    for desc, archivo, contenido in [
        (".env dentro de una carpeta con espacio", "mi app/.env", f"DB_PASSWORD={clave}"),
        ("YAML con espacio en el nombre", "cfg/prod config.yml", f"password: {clave}"),
        (".env con espacios y acentos en la ruta", "Mis Documentos/configuración año.env", f"DB_PASSWORD={clave}"),
        (".env con acentos y sin espacios", "configuración/año.env", f"DB_PASSWORD={clave}"),
    ]:
        r = empuja(f"fuga bloqueada: {desc}", archivo, contenido, False)
        salida = r.stdout + r.stderr
        cierto("…y el aviso da la ruta tal cual, sin tabulador ni escapes", f"· {archivo}:1 ·" in salida, salida)
    # Nombres que git entrecomilla o que traen un espacio colgando: el archivo sigue siendo un .env.
    empuja("fuga bloqueada: .env con un espacio al final del nombre", "cfg/.env ", f"DB_PASSWORD={clave}", False)
    empuja("fuga bloqueada: .env en una carpeta con comillas en el nombre", 'raro"dir/.env', f"DB_PASSWORD={clave}", False)

    inocuos = [
        ("token_url no es un secreto", "cfg.py", 'token_url = "https://auth.demo/oauth2/token"'),
        ("max_tokens / tokenizer", "cfg.py", 'max_tokens = 4096\ntokenizer = "bert-base-uncased-v2"'),
        ("secretName de Kubernetes", "k8s.yml", "secretName: db-credentials-v2"),
        ("interpolación de CI en YAML", "ci.yml", "password: ${{ secrets.DB_PASSWORD }}"),
        (".env.example con relleno", ".env.example", "DB_PASSWORD=changeme123\nAPI_TOKEN="),
        ("credencial de desarrollo en localhost", "cfg.py", 'URL = "postgres://postgres:postgres@localhost:5432/app"'),
        ("compose de desarrollo sin dígitos", "compose.yml", "POSTGRES_PASSWORD: postgres"),
        ("anon key pública de Supabase", "cfg.js", f"const anon = '{jwt_anon}'"),
        ("credencial falsa en ruta de tests", "tests/test_login.py", f'USER_PASSWORD = "{clave}"'),
        ("ejemplo de documentación sin dígitos", "README.md", "token: 'myregistrytoken'"),
        ("etiqueta de interfaz, no una clave", "i18n.js", "password: 'Passwort',"),
        ("`clave` como llave de un dict", "cache.py", 'clave_cache = "usuarios:v2:lista"'),
        ("archivo de test en una carpeta con espacio", "mi app/login_test.py", f'USER_PASSWORD = "{clave}"'),
        ("cadena de conexión con marcador en vez de clave", "appsettings.json",
         '{"Default": "Server=sql.interno;Database=app;User Id=sa;Password=${DB_PASSWORD};Encrypt=True"}'),
        ("cadena de conexión de documentación", "docs/conexion.md",
         "`Server=localhost;Database=app;User Id=sa;Password=<tu-clave>;` o "
         "`DefaultEndpointsProtocol=https;AccountName=demo;AccountKey=your-account-key;`"),
        ("?password= de un ejemplo de API, fuera de una URL jdbc", "docs/api.md",
         "`GET /alta?plan=pro&password=NuevaClave123` responde 400: la clave nunca va en la URL."),
        ("export que toma la clave de otro lado", "ops/env.sh",
         "export PGPASSWORD=$POSTGRES_PASSWORD\nexport API_TOKEN=$(cat /run/secrets/token)\nexport PATH=/usr/local/bin:$PATH"),
        ("Dockerfile sin valor, con ruta o con relleno", "Dockerfile",
         "FROM node:22\nARG NPM_TOKEN\nENV PASSWORD_FILE=/run/secrets/db1\nENV NODE_ENV=production\nENV SECRET_KEY_BASE=dummy_for_build_1"),
        ("redis de desarrollo con usuario vacío", "cfg.js", "const cache = 'redis://:devpass1@localhost:6379'"),
    ]
    for desc, archivo, contenido in inocuos:
        empuja(f"sin falso positivo: {desc}", archivo, contenido, True)
        git(repo, "push", "-q", "-f", "--no-verify", "origin", f"{punto}:main")

    print("— Líneas anchas: el escaneo no se cuelga —")
    ancho = "\n".join(("abcdefghij0123456789" * 50)[:999] for _ in range(600))
    inicio = time.monotonic()
    empuja("un volcado de 600 líneas de 999 caracteres sin espacios pasa", "datos/volcado.txt", ancho, True)
    tardo = time.monotonic() - inicio
    cierto(f"…y revisarlo no se cuelga (menos de 5 s; tardó {tardo:.1f} s)", tardo < 5, f"{tardo:.1f} s")
    git(repo, "push", "-q", "-f", "--no-verify", "origin", f"{punto}:main")

    print("— Exención por huella: para JSON y commits ya hechos —")
    (repo / "cfg.json").write_text('{"password": "' + clave + '"}\n')
    commit_todo(repo, "json con clave de ejemplo")
    r = run(["git", "push", "-q", "origin", "main"], repo)
    salida = r.stdout + r.stderr
    caso("JSON no admite comentario: bloquea", r, False)
    cierto("tampoco aquí se imprime el valor", clave not in salida, salida)
    huella = salida.split("huella ")[1].split()[0] if "huella " in salida else ""
    cierto("el aviso trae la huella para eximir", len(huella) == 16, salida)
    (repo / "docs/.stark").mkdir(parents=True, exist_ok=True)
    (repo / "docs/.stark/no-secretos.txt").write_text(f"# ejemplo de la documentación del API\n{huella}\n")
    commit_todo(repo, "exención por huella")
    caso("con la huella en docs/.stark/no-secretos.txt, pasa", run(["git", "push", "-q", "origin", "main"], repo), True)


def cadena_y_evidencia(base):
    print("— Cadena de aprobación: un hijo no sobrevive a que cambie su padre —")
    repo = nuevo_repo(base, "proyecto-cadena")
    for nombre in ("requirements", "design", "tasks"):
        (repo / f"docs/{nombre}.md").write_text(f"# {nombre}: demo\n\n> Estado: PENDIENTE\n\n- [ ] 1. contenido de {nombre}\n")
    (repo / "app.py").write_text("v1\n")
    commit_todo(repo, "inicial")
    caso("sellar design con requirements SIN aprobar se rechaza",
         sello(repo, "sellar-doc", "docs/design.md", "--por", "Gabriela"), False)
    caso("sellar requirements", sello(repo, "sellar-doc", "docs/requirements.md", "--por", "Gabriela"), True)
    caso("sellar design (sobre requirements)", sello(repo, "sellar-doc", "docs/design.md", "--por", "Gabriela"), True)
    caso("sellar tasks (sobre design y requirements)", sello(repo, "sellar-doc", "docs/tasks.md", "--por", "Gabriela"), True)
    receipt = next(p for p in (repo / "docs/.stark/receipts").glob("*.json") if "tasks" in p.name)
    cierto("el receipt de tasks registra a sus dos padres",
           [d["artifact"] for d in json.loads(receipt.read_text()).get("derived_from", [])] == ["docs/design.md", "docs/requirements.md"])
    caso("cadena íntegra: tasks verifica", sello(repo, "verificar-doc", "docs/tasks.md"), True)
    req = repo / "docs/requirements.md"
    req.write_text(req.read_text() + "\nRequisito nuevo tras la válvula de retorno.\n")
    caso("requirements cambia y se re-aprueba",
         sello(repo, "sellar-doc", "docs/requirements.md", "--por", "Gabriela", "--re-sellar"), True)
    r = sello(repo, "verificar-doc", "docs/design.md")
    caso("design aprobado sobre el requirements viejo ya NO verifica", r, False)
    cierto("y el motivo es la cadena, no el contenido", "cadena rota" in r.stdout, r.stdout)
    caso("tasks tampoco (hereda la rotura)", sello(repo, "verificar-doc", "docs/tasks.md"), False)
    caso("revisado, design se re-sella sobre el requirements vigente",
         sello(repo, "sellar-doc", "docs/design.md", "--por", "Gabriela", "--re-sellar"), True)
    caso("tasks sigue pendiente de revisión contra el requirements nuevo",
         sello(repo, "verificar-doc", "docs/tasks.md"), False)
    caso("re-sellado tasks, la cadena completa vuelve a verificar",
         sello(repo, "sellar-doc", "docs/tasks.md", "--por", "Gabriela", "--re-sellar"), True)
    caso("verificar-doc tasks pasa", sello(repo, "verificar-doc", "docs/tasks.md"), True)

    print("— Fin de línea: un clon con CRLF verifica igual (checkbox-v2) —")
    tasks = repo / "docs/tasks.md"
    lf = tasks.read_bytes()
    tasks.write_bytes(lf.replace(b"\n", b"\r\n"))
    caso("el mismo documento con CRLF sigue coincidiendo", sello(repo, "verificar-doc", "docs/tasks.md"), True)
    tasks.write_bytes(lf)
    datos = json.loads(receipt.read_text())
    cierto("los sellos nuevos nacen checkbox-v2", datos["canonicalization"] == "checkbox-v2")
    datos["canonicalization"] = "checkbox-v1"
    receipt.write_text(json.dumps(datos))
    caso("un receipt checkbox-v1 de una versión anterior se sigue verificando",
         sello(repo, "verificar-doc", "docs/tasks.md"), True)
    datos["canonicalization"] = "checkbox-v9"
    receipt.write_text(json.dumps(datos))
    caso("canonicalización desconocida bloquea", sello(repo, "verificar-doc", "docs/tasks.md"), False)

    print("— sellar-lote --tests: evidencia ejecutada, no declarada —")
    commit_todo(repo, "specs selladas")
    caso("suite en rojo: el lote NO se sella",
         sello(repo, "sellar-lote", "c1", "--por", "Gabriela", "--tests", "exit 3"), False)
    cierto("y no queda tag", git(repo, "tag", "-l", "stark-lote-c1") == "")
    caso("suite en verde: se sella", sello(repo, "sellar-lote", "c1", "--por", "Gabriela", "--tests", "test -f app.py"), True)
    cierto("el tag dice que sello ejecutó la suite",
           "ejecutado por sello" in git(repo, "tag", "-l", "--format=%(contents)", "stark-lote-c1"))
    (repo / "app.py").write_text("v2\n")
    commit_todo(repo, "lote c2")
    caso("sin --tests se sigue pudiendo sellar", sello(repo, "sellar-lote", "c2", "--por", "Gabriela"), True)
    cierto("pero el tag lo marca como declarado",
           "declarado" in git(repo, "tag", "-l", "--format=%(contents)", "stark-lote-c2"))

    print("— sellar-lote --invariantes: declarado por quien aprueba, no ejecutado —")
    (repo / "app.py").write_text("v3\n")
    commit_todo(repo, "lote c3")
    r = sello(repo, "sellar-lote", "c3", "--por", "Persona de Prueba", "--invariantes")
    caso("con --invariantes se sella", r, True)
    contenido = git(repo, "tag", "-l", "--format=%(contents)", "stark-lote-c3")
    cierto("el tag rotula las invariantes como declaradas, no como ejecutadas",
           "Invariantes: PASS (declarado por quien aprueba; sello no las verificó)" in contenido, contenido)
    cierto("y sellar-lote lo dice al sellar", "Invariantes: PASS (declarado por quien aprueba" in r.stdout, r.stdout)
    cierto("sin --invariantes el tag no las menciona",
           "Invariantes" not in git(repo, "tag", "-l", "--format=%(contents)", "stark-lote-c2"))
    (repo / "app.py").write_text("v4\n")
    commit_todo(repo, "lote c4")
    git(repo, "tag", "-a", "stark-lote-c4", "-m",
        "Tests: PASS (declarado por quien aprueba; sello no ejecutó la suite)\nInvariantes: PASS\n"
        "Aprobado por: Persona de Prueba\nFecha: 2026-07-31\nSello: v0.5.3")
    r = sello(repo, "verificar-push")
    caso("un tag anterior, con «Invariantes: PASS» a secas, sigue valiendo como sello", r, True)
    cierto("…y es el que cubre HEAD", "stark-lote-c4" in r.stdout, r.stdout)


REQ_COBERTURA = """# Requirements: demo

> Estado: PENDIENTE

## Requirements

### Requirement 1

**User Story:** Como persona del consultorio, quiero entrar, para trabajar.

#### Acceptance Criteria

1. WHEN a user submits valid credentials THE SYSTEM SHALL create a session.
2. IF the credentials are invalid THEN THE SYSTEM SHALL reject the login.

### Requirement 2: Pacientes

#### Acceptance Criteria

1. WHEN a patient form is submitted THE SYSTEM SHALL store the patient.

#### Notas

1. Esta lista no es de criterios.

## Non-Functional Requirements

- NFR 1: THE SYSTEM SHALL keep clinical notes for 5 years.

## Out of Scope

1. Tampoco esta.

<!-- Un ejemplo comentado no cuenta:
### Requirement 8
#### Acceptance Criteria
1. WHEN nothing THE SYSTEM SHALL nothing.
-->

```markdown
### Requirement 9
#### Acceptance Criteria
1. WHEN an example is shown THE SYSTEM SHALL ignore it.
```
"""


def plan(login="1.1, 1.2", tests_login="1.1, 1.2", pacientes="2.1, NFR 1", tests_pacientes="2.1, NFR 1"):
    return f"""# Tasks: demo

> Estado: PENDIENTE

## 0. Walking Skeleton

- [ ] 1. Configurar el proyecto
  - Criterio de hecho: arranca.
  - _Requirements: -_

## Slice 1

- [ ] 2. Implementar el inicio de sesión
  - _Requirements: {login}_
- [ ] 3. Tests de integración del inicio de sesión
  - _Requirements: {tests_login}_
- [ ] 4a. Implementar el alta de pacientes
  - _Requirements: {pacientes}_
- [ ] 4b. Validar el alta y la retención de notas
  - _Requirements: {tests_pacientes}_
"""


def cobertura_de_requisitos(base):
    print("— Cobertura: un tasks.md no se sella si deja un criterio sin tarea o sin tarea de pruebas —")
    repo = nuevo_repo(base, "proyecto-cobertura")
    (repo / "docs/requirements.md").write_text(REQ_COBERTURA)
    (repo / "docs/design.md").write_text("# Design: demo\n\n> Estado: PENDIENTE\n\nx\n")
    tasks = repo / "docs/tasks.md"
    commit_todo(repo, "inicial")
    caso("sellar requirements", sello(repo, "sellar-doc", "docs/requirements.md", "--por", "Gabriela"), True)
    caso("sellar design", sello(repo, "sellar-doc", "docs/design.md", "--por", "Gabriela"), True)

    def comprueba(desc, texto, esperado_ok, dice=(), no_dice=()):
        tasks.write_text(texto)
        r = sello(repo, "cobertura", "docs/tasks.md")
        bien = (r.returncode == 0) == esperado_ok and all(d in r.stdout for d in dice) and not any(d in r.stdout for d in no_dice)
        cierto(desc, bien, r.stdout + r.stderr)

    comprueba("un criterio que ninguna tarea cita: hueco", plan(login="1.1", tests_login="1.1"), False,
              dice=("sin ninguna tarea: 1.2",), no_dice=("1.1,", "2.1", "NFR"))
    r = sello(repo, "sellar-doc", "docs/tasks.md", "--por", "Gabriela")
    cierto("…y sellar-doc lo rechaza sin tocar el documento ni dejar receipt",
           r.returncode != 0 and "sin ninguna tarea: 1.2" in r.stdout and "> Estado: PENDIENTE" in tasks.read_text()
           and not any("tasks" in f.name for f in (repo / "docs/.stark/receipts").glob("*.json")), r.stdout)
    comprueba("citado solo por la tarea que lo implementa: falta su tarea de pruebas", plan(tests_login="1.1"), False,
              dice=("sin tarea de pruebas (solo los citan tareas de implementación): 1.2",), no_dice=("sin ninguna tarea",))
    comprueba("un no funcional sin tarea también es hueco", plan(pacientes="2.1", tests_pacientes="2.1"), False,
              dice=("sin ninguna tarea: NFR 1",))
    comprueba("citar un criterio que el requirements no numera", plan(tests_login="1.1, 1.2, 1.9"), False,
              dice=("citas a lo que el requirements no numera: 1.9",))
    comprueba("…pero de un requisito que no se pudo leer no opina (nunca bloquea por no entender)",
              plan(tests_login="1.1, 1.2, 7.1"), True)
    comprueba("los ejemplos en comentarios y en bloques de código no son criterios; otras listas numeradas, tampoco",
              plan(), True, dice=("3 criterios y 1 no funcional, cada uno con su tarea y su tarea de pruebas",))
    comprueba("rangos, un requisito entero y NFR sin espacio valen como cita",
              plan(login="1.1-1.2", tests_login="1.1–2", pacientes="2, NFR1", tests_pacientes="2, NFR-1"), True)
    comprueba("una nota entre paréntesis, un punto final, asteriscos o un checkbox a medias no inventan huecos",
              plan(tests_login="1.1, 1.2 (ver RF-12, v1.0).").replace("_Requirements: 2.1, NFR 1_", "**Requirements:** 2.1, NFR 1")
              .replace("- [ ] 3.", "- [~] 3."), True)
    sin_12 = plan(login="1.1", tests_login="1.1")
    comprueba("lo que se deja fuera a propósito se declara en el plan, y el resumen lo dice",
              sin_12 + "\n_Sin cubrir: 1.2_ — pospuesto por decisión de Gabriela.\n", True,
              dice=("salvo lo que el plan declara sin cubrir: 1.2",))
    comprueba("…pero solo ids sueltos: un motivo metido en la declaración no exime nada por accidente",
              sin_12 + "\n_Sin cubrir: 1.2 — va en la versión 2.1_\n", False, dice=("sin ninguna tarea: 1.2",))
    tasks.write_text(plan())
    r = sello(repo, "sellar-doc", "docs/tasks.md", "--por", "Gabriela")
    cierto("completo, se sella y el sello dice la cobertura",
           r.returncode == 0 and "Cobertura: 3 criterios y 1 no funcional" in r.stdout, r.stdout)
    receipts = [json.loads(f.read_text()) for f in (repo / "docs/.stark/receipts").glob("*.json")]
    cierto("…y el receipt del plan guarda qué se comprobó",
           [r.get("coverage", "").startswith("3 criterios y 1 no funcional") for r in receipts if r["artifact"] == "docs/tasks.md"] == [True]
           and not any("coverage" in r for r in receipts if r["artifact"] != "docs/tasks.md"), str(receipts))
    tasks.write_text(tasks.read_text().replace("_Requirements: 2.1, NFR 1_", "_Requirements: 2.1_"))
    r = sello(repo, "sellar-doc", "docs/tasks.md", "--por", "Gabriela", "--re-sellar")
    cierto("re-sellar pasa por la misma comprobación", r.returncode != 0 and "sin ninguna tarea: NFR 1" in r.stdout, r.stdout)

    print("— Cobertura en mantenimiento: cada invariante con su tarea —")
    feature = repo / "docs/features/cambio"
    feature.mkdir(parents=True)
    (feature / "requirements.md").write_text(
        "# Requirements: cambio\n\n> Estado: PENDIENTE\n\n## Invariantes Preservadas\n\n"
        "1. **I.1** (`confirmada`) — El login no cambia.\n\n2. **I.2** (`inferida`) — La agenda no cambia.\n\n"
        "## Requirements (del delta)\n\n### Requirement 1\n\n#### Acceptance Criteria\n\n"
        "1. WHEN the user saves THE SYSTEM SHALL store the change.\n\n"
        "## Non-Functional Requirements (del delta)\n\n1. THE SYSTEM SHALL escape every value.\n"
    )
    (feature / "design.md").write_text("# Design: cambio\n\n> Estado: PENDIENTE\n\nx\n")

    def riesgo(blindaje="I.1, I.2"):
        return ("# Tasks: cambio\n\n> Estado: PENDIENTE\n\n## Regression Shield\n\n"
                f"- [ ] 1. Blindar el login y la agenda\n  - _Requirements: -_ | _Invariants: {blindaje}_\n\n## Delta\n\n"
                "- [ ] 2. Modificar el guardado\n  - _Requirements: 1.1, NFR 1_ | _Invariants: I.1_\n"
                "- [ ] 3. Tests del guardado\n  - _Requirements: 1.1, NFR 1_ | _Invariants: -_\n")

    def del_feature(desc, texto, esperado_ok, dice=()):
        (feature / "tasks.md").write_text(texto)
        r = sello(repo, "cobertura", "docs/features/cambio/tasks.md")
        cierto(desc, (r.returncode == 0) == esperado_ok and all(d in r.stdout for d in dice), r.stdout + r.stderr)

    del_feature("una invariante que ninguna tarea cita: hueco", riesgo("I.1"), False, dice=("invariantes sin tarea: I.2",))
    del_feature("citar una invariante que no existe", riesgo("I.1, I.2, I.9"), False, dice=("no numera: I.9",))
    del_feature("completo: criterios, no funcionales e invariantes", riesgo(), True,
                dice=("1 criterio y 1 no funcional, cada uno con su tarea y su tarea de pruebas; 2 invariantes, cada una con tarea",))
    del_feature("un rango con puntos suspensivos vale por todo el rango", riesgo("I.1, ..., I.2"), True)
    del_feature("y `(todas)` en la tarea final vale por todas las invariantes", riesgo("I.1") + (
        "\n## No-Regression Validation\n\n- [ ] 4. Verificar regresión: suite completa\n  - _Requirements: -_ | _Invariants: I.1, ..., I.N (todas)_\n"), True)

    print("— Cobertura: donde no aplica, calla —")
    corta = repo / "docs/features/corta"
    corta.mkdir(parents=True)
    (corta / "requirements.md").write_text(
        "# Requirements: pie\n\n> Estado: PENDIENTE\n> Ruta: corta\n\n## Requirements (del delta)\n\n### Requirement 1\n\n"
        "#### Acceptance Criteria\n\n1. THE SYSTEM SHALL render a footer.\n\n## Tasks por riesgo\n\n"
        "- [ ] 1. Correr la línea de partida\n- [ ] 2. Escribir primero las pruebas\n- [ ] 3. Modificar el layout\n"
    )
    r = sello(repo, "sellar-doc", "docs/features/corta/requirements.md", "--por", "Gabriela")
    cierto("ruta corta (documento único, sin footers): se sella como siempre", r.returncode == 0 and "Cobertura" not in r.stdout, r.stdout)
    libre = nuevo_repo(base, "proyecto-cobertura-libre")
    (libre / "docs/requirements.md").write_text(REQ_COBERTURA)
    (libre / "docs/tasks.md").write_text("# Tasks: a mano\n\n> Estado: PENDIENTE\n\n- [ ] 1. Implementar todo\n- [ ] 2. Tests de todo\n")
    commit_todo(libre, "inicial")
    caso("sellar requirements", sello(libre, "sellar-doc", "docs/requirements.md", "--por", "Gabriela"), True)
    r = sello(libre, "sellar-doc", "docs/tasks.md", "--por", "Gabriela")
    cierto("un tasks.md sin footers de trazabilidad no se juzga: se sella", r.returncode == 0 and "Cobertura" not in r.stdout, r.stdout)
    r = sello(libre, "cobertura", "docs/tasks.md")
    cierto("…y `cobertura` dice que no hay nada que comprobar", r.returncode == 0 and "sin cobertura que comprobar" in r.stdout, r.stdout)
    (libre / "docs/requirements.md").write_text(
        "# Requirements: demo\n\n### Requirement 1\n\n#### Acceptance Criteria\n\n1. WHEN a THE SYSTEM SHALL b.\n1. WHEN c THE SYSTEM SHALL d.\n")
    (libre / "docs/tasks.md").write_text("# Tasks: demo\n\n- [ ] 1. Implementar todo\n  - _Requirements: 1.1, 1.2_\n")
    r = sello(libre, "cobertura", "docs/tasks.md")
    cierto("una numeración repetida en el requirements no se adivina: no opina", r.returncode == 0 and "sin cobertura que comprobar" in r.stdout, r.stdout)

    print("— Cobertura al terminar el agente de tareas (hook del plugin): el plan llega completo a quien lo aprueba —")
    tasks.write_text(tasks.read_text().replace("_Requirements: 2.1_", "_Requirements: 2.1, NFR 1_"))
    caso("el plan sellado vuelve a coincidir con lo aprobado", sello(repo, "verificar-doc", "docs/tasks.md"), True)
    (feature / "tasks.md").write_text(riesgo())
    commit_todo(repo, "planes")
    r = sello(repo, "cobertura")
    cierto("sin planes tocados, `cobertura` a secas calla", r.returncode == 0 and not r.stdout.strip(), r.stdout)

    def al_terminar(agente="stark:descompositor-riesgo-mantenimiento", cwd=repo, **extra):
        """Lo que el hook le dice al agente que quiere terminar ("" si lo deja terminar)."""
        r = run([sys.executable, str(RAIZ / "scripts/guardia.py")], base, stdin=json.dumps(
            {"hook_event_name": "SubagentStop", "agent_type": agente, "cwd": str(cwd), **extra}, ensure_ascii=False))
        try:
            datos = json.loads(r.stdout)
        except ValueError:
            return ""
        return datos.get("reason", "") if datos.get("decision") == "block" else ""

    cierto("un plan completo: el agente termina sin más", al_terminar() == "")
    tasks.write_text(tasks.read_text().replace("- [ ] 2.", "- [x] 2."))
    cierto("marcar tareas de un plan ya aprobado no lo vuelve pendiente", al_terminar() == "")
    (feature / "tasks.md").write_text(riesgo("I.1"))
    r = sello(repo, "cobertura")
    cierto("un plan tocado y pendiente de aprobar con un hueco: `cobertura` a secas lo encuentra",
           r.returncode == 1 and "docs/features/cambio/tasks.md no cubre todo lo aprobado" in r.stdout, r.stdout)
    dicho = al_terminar()
    cierto("…y el agente de tareas no termina sin saberlo", "antes de terminar" in dicho and "invariantes sin tarea: I.2" in dicho, dicho)
    cierto("lo mismo el agente de tareas de un proyecto nuevo", "I.2" in al_terminar("stark:descompositor-tareas"))
    cierto("se le dice una sola vez: la segunda lo deja terminar (lo frena el sellado)", al_terminar(stop_hook_active=True) == "")
    cierto("a otro agente no se le dice nada", al_terminar("stark:constructor-lotes") == "" and al_terminar("general-purpose") == "")
    cierto("sin saber qué agente termina, calla", al_terminar(None) == "")
    commit_todo(repo, "plan con hueco, de otra sesión")
    cierto("un plan pendiente que este agente no tocó no es asunto suyo", al_terminar() == "")
    fuera = base / "cobertura-sin-stark"
    fuera.mkdir()
    cierto("fuera de un proyecto stark, calla", al_terminar(cwd=fuera) == "")


def evidencia_por_criterio(base):
    print("— Evidencia por criterio: el lote se sella si cada criterio que prueba tiene una prueba que lo nombra y pasó —")
    repo = nuevo_repo(base, "proyecto-evidencia")
    (repo / "docs/requirements.md").write_text(REQ_COBERTURA)
    (repo / "docs/design.md").write_text("# Design: demo\n\n> Estado: PENDIENTE\n\nx\n")
    (repo / "docs/tasks.md").write_text(plan())
    (repo / "test").mkdir()
    (repo / "test/login.test.js").write_text(
        "test('[1.1] credenciales válidas crean sesión', () => {});\n"
        "test.skip('[1.2] credenciales inválidas', () => {});\n"
        "const datos = [1.5, 2];\n"
    )
    (repo / "src.js").write_text("module.exports = 1;\n")
    commit_todo(repo, "inicial")
    for doc in ("requirements", "design", "tasks"):
        caso(f"sellar {doc}", sello(repo, "sellar-doc", f"docs/{doc}.md", "--por", "Gabriela"), True)
    commit_todo(repo, "plan aprobado")

    r = sello(repo, "evidencia", "1", "--tareas", "2-3")
    cierto("una prueba omitida (skip) no cuenta: falta 1.2", r.returncode == 1 and "sin una prueba que los nombre: 1.2" in r.stdout, r.stdout)
    r = sello(repo, "sellar-lote", "1", "--por", "Gabriela", "--tests", "touch corrio.txt", "--tareas", "2-3")
    cierto("…y sellar-lote lo deja pendiente, sin tag y sin correr la suite",
           r.returncode == 1 and not run(["git", "tag", "-l", "stark-lote-1"], repo).stdout.strip()
           and not (repo / "corrio.txt").exists(), r.stdout)
    (repo / "test/login.test.js").write_text(
        "test('[1.1] credenciales válidas crean sesión', () => {});\n"
        "# una prueba en otro lenguaje, nombrada en un comentario de su línea\n"
        "def test_rechazo(): pass  # [1.2]\n"
    )
    commit_todo(repo, "prueba de 1.2")
    r = sello(repo, "evidencia", "1", "--tareas", "2-3")
    cierto("con cada criterio nombrado, `evidencia` dice qué prueba respalda cada uno",
           r.returncode == 0 and "1.1 → test/login.test.js" in r.stdout and "1.2 → test/login.test.js" in r.stdout, r.stdout)
    r = sello(repo, "sellar-lote", "1", "--por", "Gabriela", "--tests", "true", "--tareas", "2-3")
    tag = run(["git", "tag", "-l", "--format=%(contents)", "stark-lote-1"], repo).stdout
    cierto("se sella y el tag guarda la evidencia por criterio",
           r.returncode == 0 and "Evidencia por criterio: 1.1 → test/login.test.js; 1.2 → test/login.test.js" in tag, r.stdout + tag)
    r = sello(repo, "evidencia", "2", "--tareas", "4")
    cierto("el lote 2 (4a y 4b): sin pruebas de 2.1 ni NFR 1, lo dice", r.returncode == 1 and "2.1, NFR 1" in r.stdout, r.stdout)
    (repo / "test/citas.spec.js").write_text("it('[2.1, NFR 1] guarda al paciente y retiene la nota', () => {});\n")
    (repo / "src.js").write_text("module.exports = 2;\n")
    commit_todo(repo, "lote 2")
    r = sello(repo, "sellar-lote", "2", "--por", "Gabriela", "--tests", "true", "--tareas", "4")
    cierto("una prueba puede nombrar varios criterios", r.returncode == 0, r.stdout)
    (repo / "src.js").write_text("module.exports = 3;\n")
    commit_todo(repo, "lote 3")
    r = sello(repo, "sellar-lote", "3", "--por", "Gabriela", "--tests", "true")
    cierto("sin --tareas no se adivina: sella y avisa en una línea que no se comprobó",
           r.returncode == 0 and "evidencia por criterio NO comprobada: falta `--tareas`" in r.stdout, r.stdout)
    (repo / "src.js").write_text("module.exports = 4;\n")
    commit_todo(repo, "lote 4")
    r = sello(repo, "sellar-lote", "4", "--por", "Gabriela", "--tests", "true", "--tareas", "99")
    cierto("unas --tareas que no existen en el plan: tampoco bloquea, lo dice", r.returncode == 0 and "no nombra tareas" in r.stdout, r.stdout)
    r = sello(repo, "evidencia", "5", "--tareas", "1")
    cierto("un lote sin tareas de pruebas (el esqueleto): nada que comprobar", r.returncode == 0 and "sin criterios que comprobar" in r.stdout, r.stdout)

    print("— Evidencia por criterio: aceptación manual declarada en el plan —")
    manual = nuevo_repo(base, "proyecto-evidencia-manual")
    (manual / "docs/requirements.md").write_text(REQ_COBERTURA)
    (manual / "docs/design.md").write_text("# Design: demo\n\n> Estado: PENDIENTE\n\nx\n")
    (manual / "docs/tasks.md").write_text(plan(pacientes="2.1, NFR 1", tests_pacientes="2.1") + "\n_Aceptación manual: NFR 1_ — se revisa la política de retención con la dueña.\n")
    (manual / "test").mkdir()
    (manual / "test/a.test.js").write_text("test('[1.1, 1.2] login', () => {});\ntest('[2.1] alta', () => {});\n")
    commit_todo(manual, "inicial")
    r = sello(manual, "cobertura", "docs/tasks.md")
    cierto("en el plan, un criterio de aceptación manual no pide tarea de pruebas, y el resumen lo dice",
           r.returncode == 0 and "de aceptación manual: NFR 1" in r.stdout, r.stdout)
    for doc in ("requirements", "design", "tasks"):
        caso(f"sellar {doc}", sello(manual, "sellar-doc", f"docs/{doc}.md", "--por", "Gabriela"), True)
    commit_todo(manual, "plan aprobado")
    r = sello(manual, "sellar-lote", "2", "--por", "Gabriela", "--tests", "true", "--tareas", "4a-4b")
    tag = run(["git", "tag", "-l", "--format=%(contents)", "stark-lote-2"], manual).stdout
    cierto("al sellar el lote, la firma de quien aprueba es la aceptación, y el tag lo registra",
           r.returncode == 0 and "NFR 1 → aceptación manual" in tag and "2.1 → test/a.test.js" in tag, r.stdout + tag)

    print("— Evidencia por criterio: lo anterior a la 2.6 no se toca —")
    viejo = nuevo_repo(base, "proyecto-evidencia-viejo")
    (viejo / "docs/requirements.md").write_text(REQ_COBERTURA)
    (viejo / "docs/tasks.md").write_text("# Tasks: a mano\n\n> Estado: PENDIENTE\n\n- [ ] 1. Implementar todo\n- [ ] 2. Tests de todo\n")
    (viejo / "src.js").write_text("1\n")
    commit_todo(viejo, "inicial")
    caso("sellar requirements", sello(viejo, "sellar-doc", "docs/requirements.md", "--por", "Gabriela"), True)
    caso("sellar tasks", sello(viejo, "sellar-doc", "docs/tasks.md", "--por", "Gabriela"), True)
    commit_todo(viejo, "plan")
    r = sello(viejo, "sellar-lote", "1", "--por", "Gabriela", "--tests", "true", "--tareas", "1-2")
    cierto("un plan aprobado sin la comprobación de cobertura: el lote se sella como siempre, sin avisos",
           r.returncode == 0 and "evidencia" not in r.stdout.lower().replace("evidencia viaja", ""), r.stdout)


def identidad(base):
    print("— Quién aprueba: la identidad de git, nunca la de un agente —")
    repo = nuevo_repo(base, "proyecto-identidad")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "inicial")
    git(repo, "config", "user.name", "Gabriela Carmona")
    caso("sellar-doc sin --por toma el nombre de git", sello(repo, "sellar-doc", "docs/doc.md"), True)
    receipt = json.loads(next((repo / "docs/.stark/receipts").glob("*.json")).read_text())
    cierto("el receipt queda a nombre de la persona de git", receipt["approved_by"] == "Gabriela Carmona", str(receipt))
    commit_todo(repo, "doc sellado")
    caso("sellar-lote sin --por también", sello(repo, "sellar-lote", "i1"), True)
    cierto("el tag de lote lleva ese nombre",
           "Aprobado por: Gabriela Carmona" in git(repo, "tag", "-l", "--format=%(contents)", "stark-lote-i1"))
    git(repo, "config", "user.name", "Claude")
    git(repo, "config", "user.email", "noreply@anthropic.com")
    r = sello(repo, "sellar-doc", "docs/doc.md", "--re-sellar")
    caso("con identidad de agente en git, sin --por NO se sella", r, False)
    cierto("y pide el nombre de la persona", "--por" in r.stdout, r.stdout)
    caso("--por con el nombre de un agente se rechaza",
         sello(repo, "sellar-doc", "docs/doc.md", "--por", "Claude", "--re-sellar"), False)
    caso("--por con una persona real, sí",
         sello(repo, "sellar-doc", "docs/doc.md", "--por", "Claude Dupont", "--re-sellar"), True)
    git(repo, "config", "user.name", "")
    caso("sin user.name y sin --por se rechaza", sello(repo, "sellar-lote", "i2"), False)


def ramas_de_trabajo(base):
    print("— Ramas de trabajo: respaldo sin sello; el sello se exige al llegar a una protegida —")
    remoto = base / "remoto-ramas.git"
    run(["git", "init", "-q", "--bare", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto-ramas")
    (repo / "app.py").write_text("v1\n")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    caso("push inicial", run(["git", "push", "-q", "-u", "origin", "main"], repo), True)
    caso("sellar doc (activa el candado)", sello(repo, "sellar-doc", "docs/doc.md"), True)
    commit_todo(repo, "doc sellado")
    caso("push del sello", run(["git", "push", "-q", "origin", "main"], repo), True)

    git(repo, "checkout", "-q", "-b", "wip")
    (repo / "app.py").write_text("v2 en curso\n")
    commit_todo(repo, "trabajo en curso")
    r = run(["git", "push", "-u", "origin", "wip"], repo)
    caso("código SIN sellar a una rama de trabajo pasa (respaldo y CI)", r, True)
    cierto("y el hook lo dice", "rama de trabajo" in r.stdout + r.stderr, r.stdout + r.stderr)
    caso("ese mismo código hacia main se bloquea", run(["git", "push", "-q", "origin", "wip:main"], repo), False)
    caso("una rama protegida NUEVA no se excusa con la rama de trabajo del remoto",
         run(["git", "push", "-q", "origin", "wip:master"], repo), False)
    git(repo, "tag", "v9")
    caso("un tag de release sobre código sin sellar se bloquea",
         run(["git", "push", "-q", "origin", "refs/tags/v9"], repo), False)
    git(repo, "tag", "-d", "v9")

    punto = git(repo, "rev-parse", "HEAD")
    aws = "AKIA" + "0123456789ABCDEF"
    (repo / "cfg.py").write_text(f'K = "{aws}"\n')
    commit_todo(repo, "fuga en rama de trabajo")
    caso("el candado de secretos SÍ aplica en ramas de trabajo",
         run(["git", "push", "-q", "origin", "wip"], repo), False)
    git(repo, "reset", "-q", "--hard", punto)

    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", "wip")
    caso("al llegar a main, sin sello no pasa", run(["git", "push", "-q", "origin", "main"], repo), False)
    caso("sellar-lote r1", sello(repo, "sellar-lote", "r1"), True)
    caso("sellado, llega a main", run(["git", "push", "-q", "origin", "main"], repo), True)

    cfg = repo / "docs/.stark/config.json"
    git(repo, "checkout", "-q", "-b", "wip2")
    cfg.write_text('{"ramas_protegidas": ["*"]}\n')
    commit_todo(repo, "config: todas protegidas")
    (repo / "app.py").write_text("v3 en curso\n")
    commit_todo(repo, "más trabajo")
    caso('con ["*"], toda rama exige sello (como antes de 0.5)',
         run(["git", "push", "-q", "origin", "wip2"], repo), False)
    cfg.write_text('{"ramas_protegidas": ["main", "release/*"]}\n')
    commit_todo(repo, "config: main y release/*")
    caso("con patrones, la rama de trabajo vuelve a pasar", run(["git", "push", "-q", "origin", "wip2"], repo), True)
    caso("y la que encaja en el patrón (release/*) exige sello",
         run(["git", "push", "-q", "origin", "wip2:release/1.0"], repo), False)
    cfg.write_text("{esto no es json\n")
    commit_todo(repo, "config rota")
    caso("config ilegible: el push se bloquea (nunca abre el candado en silencio)",
         run(["git", "push", "-q", "origin", "wip2"], repo), False)
    cfg.unlink()
    commit_todo(repo, "sin config")
    git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
    caso("la rama principal del remoto también está protegida (origin/HEAD → trunk)",
         run(["git", "push", "-q", "origin", "wip2:trunk"], repo), False)


def cualquier_ref(base):
    print("— El candado no depende del checkout: lo activan los receipts de lo que se empuja o del remoto —")
    remoto = base / "remoto-refs.git"
    run(["git", "init", "-q", "--bare", "-b", "main", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto-refs")
    (repo / "app.py").write_text("v1\n")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    caso("push inicial", run(["git", "push", "-q", "-u", "origin", "main"], repo), True)
    caso("sellar doc (activa el candado)", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba"), True)
    commit_todo(repo, "doc sellado")
    caso("push del sello", run(["git", "push", "-q", "origin", "main"], repo), True)
    sellado = git(repo, "rev-parse", "HEAD")

    git(repo, "branch", "vieja", "HEAD~1")  # anterior al primer sello: su árbol no tiene docs/.stark
    (repo / "app.py").write_text("v2 sin sellar\n")
    commit_todo(repo, "código sin sellar en main")
    git(repo, "checkout", "-q", "vieja")
    cierto("(en la rama vieja el checkout no tiene receipts, y no hay tags de lote)",
           not (repo / "docs/.stark").exists() and git(repo, "tag", "-l", "stark-lote-*") == "")
    r = run(["git", "push", "origin", "main"], repo)
    salida = r.stdout + r.stderr
    caso("desde una rama vieja, empujar main con código sin sellar se bloquea", r, False)
    cierto("…por falta de sello, no con «aún no hay sellos»",
           "sin sellar" in salida and "aún no hay sellos" not in salida, salida)
    r = sello(repo, "verificar-rango", sellado, "main")
    caso("y verificar-rango (CI) tampoco depende del checkout", r, False)
    cierto("…ve el código sin sellar del rango", "sin sellar" in r.stdout and "aún no hay sellos" not in r.stdout, r.stdout)
    (repo / "app.py").write_text("v2 colado desde la rama vieja\n")
    commit_todo(repo, "código sin sellar sobre la rama vieja")
    r = run(["git", "push", "--force", "origin", "vieja:main"], repo)
    salida = r.stdout + r.stderr
    caso("ni forzando la rama vieja sobre main: el main del remoto ya tiene receipts", r, False)
    cierto("…también por falta de sello", "sin sellar" in salida and "aún no hay sellos" not in salida, salida)
    cierto("…y main del remoto no se movió", en_remoto(remoto, "refs/heads/main") == sellado)
    git(repo, "checkout", "-q", "main")
    git(repo, "branch", "-D", "vieja")
    git(repo, "reset", "-q", "--hard", sellado)

    print("— Secretos por CUALQUIER ref: un tag empujado solo también se escanea —")
    (repo / "app.py").write_text("v2\n")
    commit_todo(repo, "lote t1")
    caso("sellar-lote t1", sello(repo, "sellar-lote", "t1", "--por", "Persona de Prueba"), True)
    caso("empujar SOLO el tag de un lote limpio pasa", run(["git", "push", "origin", "stark-lote-t1"], repo), True)
    cierto("…y el tag queda en el remoto",
           en_remoto(remoto, "refs/tags/stark-lote-t1") == git(repo, "rev-parse", "refs/tags/stark-lote-t1"))
    r = run(["git", "push", "origin", "main"], repo)
    caso("después llega su rama: el sello ya está en el remoto", r, True)
    cierto("…y el hook nombra el sello que la cubre", "sellado (stark-lote-t1)" in r.stdout + r.stderr, r.stdout + r.stderr)
    punto = git(repo, "rev-parse", "HEAD")
    aws = "AKIA" + "0123456789ABCDEF"  # por partes: que el propio candado no muerda este test
    (repo / "docs/nota.md").write_text("nota\n")
    commit_todo(repo, "nota (solo docs, limpia)")
    limpio = git(repo, "rev-parse", "HEAD")
    (repo / "app.py").write_text(f'v3\nK = "{aws}"\n')
    commit_todo(repo, "lote t2, con una credencial dentro")
    caso("sellar-lote t2 (sellar no revisa secretos: eso es del push)",
         sello(repo, "sellar-lote", "t2", "--por", "Persona de Prueba"), True)
    for desc, refs in (
        ("el tag de lote empujado solo", ["stark-lote-t2"]),
        ("ese tag empujado junto a una rama que va limpia", [f"{limpio}:refs/heads/main", "stark-lote-t2"]),
        ("`git push --tags`", ["--tags"]),
        ("un tag de lote hecho a mano", ["HEAD:refs/tags/stark-lote-mano"]),
        ("otro tag cualquiera", ["HEAD:refs/tags/v-fuga"]),
    ):
        r = run(["git", "push", "origin", *refs], repo)
        salida = r.stdout + r.stderr
        caso(f"una credencial NO llega al remoto por {desc}", r, False)
        cierto("…lo frena el candado de secretos: archivo y línea, sin el valor",
               "CREDENCIALES" in salida and "app.py:2" in salida and aws not in salida, salida)
    cierto("…y en el remoto no quedó ningún tag nuevo ni se movió main",
           git(remoto, "tag", "-l") == "stark-lote-t1" and en_remoto(remoto, "refs/heads/main") == punto, git(remoto, "tag", "-l"))
    git(repo, "tag", "-d", "stark-lote-t2")
    git(repo, "reset", "-q", "--hard", punto)

    print("— Un tag sembrado en el remoto no excusa código sin sellar en una rama protegida nueva —")
    git(repo, "checkout", "-q", "-b", "wip")
    (repo / "app.py").write_text("v3 sin sellar\n")
    commit_todo(repo, "trabajo en curso")
    colado = git(repo, "rev-parse", "HEAD")
    git(repo, "tag", "-a", "v0-anotado", "-m", "un tag anotado cualquiera")
    # Los siembra otro clon, o alguien sin el hook: aquí, --no-verify.
    for ref in ("wip:refs/tags/stark-lote-forjado", "wip:refs/tags/v0-ligero", "refs/tags/v0-anotado"):
        git(repo, "push", "-q", "--no-verify", "origin", ref)
    r = run(["git", "push", "origin", "wip:refs/heads/master"], repo)
    salida = r.stdout + r.stderr
    caso("master nueva con código sin sellar se bloquea aunque tres tags del remoto ya lo contengan", r, False)
    cierto("…por falta de sello, señalando el commit", "sin sellar" in salida and colado[:12] in salida, salida)
    cierto("…y master no existe en el remoto", en_remoto(remoto, "refs/heads/master") == "")
    r = run(["git", "push", "origin", "wip:refs/tags/v9"], repo)
    caso("un tag de release nuevo sobre ese código tampoco pasa", r, False)
    cierto("…y no queda en el remoto", en_remoto(remoto, "refs/tags/v9") == "", r.stdout + r.stderr)
    caso("sellar-lote t3 (en wip)", sello(repo, "sellar-lote", "t3", "--por", "Persona de Prueba"), True)
    r = run(["git", "push", "origin", "wip:refs/heads/master"], repo)
    salida = r.stdout + r.stderr
    caso("sellado, la rama protegida nueva pasa", r, True)
    cierto("…cubierta por su sello, que viaja con ella",
           "sellado (stark-lote-t3)" in salida and en_remoto(remoto, "refs/tags/stark-lote-t3") != "", salida)
    git(repo, "tag", "v1.0", "main")
    caso("y un tag de release sobre historial ya entregado sigue pasando",
         run(["git", "push", "origin", "refs/tags/v1.0"], repo), True)

    print("— Los sellos de lote no se mueven —")
    original = en_remoto(remoto, "refs/tags/stark-lote-t1")
    git(repo, "tag", "-f", "-a", "stark-lote-t1", "-m", "Tests: PASS\nAprobado por: Persona de Prueba\nFecha: 2026-07-31", "HEAD")
    r = run(["git", "push", "--force", "origin", "refs/tags/stark-lote-t1"], repo)
    caso("mover un tag stark-lote-* que el remoto ya tiene se rechaza, también con --force", r, False)
    cierto("…el aviso dice que no se mueve",
           "mover/actualizar el tag remoto stark-lote-t1 está prohibido" in r.stdout + r.stderr, r.stdout + r.stderr)
    cierto("…y el tag del remoto sigue donde estaba", en_remoto(remoto, "refs/tags/stark-lote-t1") == original)
    git(repo, "update-ref", "refs/tags/stark-lote-t1", original)

    print("— Lo que el hook recibe se toma como dato: ni se ejecuta ni se pierde —")
    linea = f"refs/heads/x {git(repo, 'rev-parse', 'HEAD')} refs/heads/nueva {'0' * 40}\n"
    r = run([sys.executable, str(HERRAMIENTA), "verificar-push", "--remoto=--upload-pack=touch PWN_remoto;"], repo, stdin=linea)
    cierto("un nombre de remoto con forma de opción no se ejecuta", not (repo / "PWN_remoto").exists(), r.stdout + r.stderr)
    git(repo, "checkout", "-q", "main")
    (repo / "app.py").write_text("v9 sin sellar\n")
    commit_todo(repo, "colado sin sello")
    antes = en_remoto(remoto, "refs/heads/main")
    r = run(["git", "push", "origin", "main^{/colado sin}:main"], repo)
    salida = r.stdout + r.stderr
    caso("una ref local con espacios (`main^{/colado sin}:main`) también pasa por el candado", r, False)
    cierto("…que ve el código sin sellar en vez de «nada nuevo que empujar»",
           "sin sellar" in salida and "nada nuevo" not in salida, salida)
    cierto("…y main del remoto no se movió", en_remoto(remoto, "refs/heads/main") == antes)
    r = run([sys.executable, str(HERRAMIENTA), "verificar-push", "--remoto", "origin"], repo, stdin="esto no son refs\n")
    caso("una línea de refs que no se entiende bloquea: no se descarta en silencio", r, False)
    cierto("…y lo dice", "no entiendo esta línea de refs" in r.stdout, r.stdout + r.stderr)


def merge_y_fecha(base):
    print("— Un merge que trae código propio también pide sello —")
    remoto = base / "remoto-merge.git"
    run(["git", "init", "-q", "--bare", "-b", "main", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto-merge")
    (repo / "app.py").write_text("v1\n")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    caso("push inicial", run(["git", "push", "-q", "-u", "origin", "main"], repo), True)
    caso("sellar doc (activa el candado)", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba"), True)
    commit_todo(repo, "doc sellado")
    caso("push del sello", run(["git", "push", "-q", "origin", "main"], repo), True)
    git(repo, "checkout", "-q", "-b", "rama-docs")
    (repo / "docs/a.md").write_text("a\n")
    commit_todo(repo, "docs en la rama")
    git(repo, "checkout", "-q", "main")
    (repo / "docs/b.md").write_text("b\n")
    commit_todo(repo, "docs en main")
    git(repo, "merge", "-q", "--no-ff", "--no-commit", "rama-docs")
    (repo / "app.py").write_text("v2 colado en el merge\n")
    commit_todo(repo, "merge de la rama de docs")
    merge = git(repo, "rev-parse", "HEAD")
    previos = git(repo, "log", "--format=", "--name-only", "HEAD^1", "HEAD^2", "--not", "origin/main")
    cierto("(el commit es un merge de dos padres, y antes de él nada toca código)",
           len(git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()) == 3 and "app.py" not in previos, previos)
    antes = en_remoto(remoto, "refs/heads/main")
    r = run(["git", "push", "origin", "main"], repo)
    salida = r.stdout + r.stderr
    caso("dos ramas de solo docs unidas por un merge que cuela código: bloqueado", r, False)
    cierto("…y el aviso señala el commit de merge", "sin sellar" in salida and merge[:12] in salida, salida)
    cierto("…sin mover main del remoto", en_remoto(remoto, "refs/heads/main") == antes)
    caso("validado y sellado el merge", sello(repo, "sellar-lote", "m1", "--por", "Persona de Prueba"), True)
    r = run(["git", "push", "origin", "main"], repo)
    caso("…pasa", r, True)
    cierto("…como código sellado, no como «solo docs»", "sellado (stark-lote-m1)" in r.stdout + r.stderr, r.stdout + r.stderr)

    print("— Un tag de lote con fecha imposible no es un sello —")
    (repo / "app.py").write_text("v3\n")
    commit_todo(repo, "lote con tag de fecha imposible")
    git(repo, "tag", "-a", "stark-lote-fecha", "-m", "Tests: PASS\nAprobado por: Persona de Prueba\nFecha: 2026-99-99")
    r = sello(repo, "verificar-push")
    caso("el pre-vuelo no lo cuenta como sello", r, False)
    cierto("…HEAD sigue sin sellar", "no está sellado" in r.stdout, r.stdout)
    antes = en_remoto(remoto, "refs/heads/main")
    r = run(["git", "push", "origin", "main"], repo)
    caso("y el push de ese código a main se bloquea", r, False)
    cierto("…por falta de sello, sin mover main", "sin sellar" in r.stdout + r.stderr
           and en_remoto(remoto, "refs/heads/main") == antes, r.stdout + r.stderr)
    git(repo, "tag", "-d", "stark-lote-fecha")
    git(repo, "tag", "-a", "stark-lote-fecha", "-m", "Tests: PASS\nAprobado por: Persona de Prueba\nFecha: 2026-07-31")
    caso("el mismo tag con una fecha real sí cuenta (la fecha era lo único que fallaba)", sello(repo, "verificar-push"), True)


def rama_principal_sin_candado(base):
    print("— Quitarle el candado a main: no en el mismo push, y nunca en verde y callado —")
    remoto = base / "remoto-principal.git"
    run(["git", "init", "-q", "--bare", "-b", "main", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto-principal")
    (repo / "app.py").write_text("v1\n")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    caso("push inicial", run(["git", "push", "-q", "-u", "origin", "main"], repo), True)
    caso("sellar doc (activa el candado)", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba"), True)
    commit_todo(repo, "doc sellado")
    caso("push del sello", run(["git", "push", "-q", "origin", "main"], repo), True)
    sellado = en_remoto(remoto, "refs/heads/main")
    cfg = repo / "docs/.stark/config.json"

    cfg.write_text('{"ramas_protegidas": []}\n')  # sin commitear
    (repo / "app.py").write_text("v2 sin sellar\n")
    git(repo, "add", "app.py")
    git(repo, "commit", "-q", "-m", "código sin sellar")
    r = run(["git", "push", "origin", "main"], repo)
    salida = r.stdout + r.stderr
    caso("un config SIN commitear que desprotege main no abre el candado", r, False)
    cierto("…el aviso dice que la rama sigue protegida y por qué", "sin sellar" in salida and "sigue protegida" in salida, salida)
    git(repo, "reset", "-q", "--hard", "HEAD~1")

    cfg.write_text('{"ramas_protegidas": ["release/*"]}\n')
    commit_todo(repo, "config: solo release/*")
    (repo / "app.py").write_text("v2 sin sellar\n")
    commit_todo(repo, "código sin sellar")
    r = run(["git", "push", "origin", "main"], repo)
    salida = r.stdout + r.stderr
    caso("el push que quita la protección de main no puede traer además código sin sellar", r, False)
    cierto("…mismo aviso: la rama sigue protegida", "sin sellar" in salida and "sigue protegida" in salida, salida)
    cierto("…y main del remoto no se movió", en_remoto(remoto, "refs/heads/main") == sellado)
    r = run(["git", "push", "origin", "HEAD~1:main"], repo)
    caso("el cambio de config solo (documentación) sí pasa", r, True)
    cierto("…como solo docs", "refs/heads/main: solo docs" in r.stdout + r.stderr, r.stdout + r.stderr)

    r = run(["git", "push", "origin", "main"], repo)
    salida = r.stdout + r.stderr
    caso("con ese config ya en el remoto, el código sin sellar llega a main (decisión de la persona)", r, True)
    cierto("…pero el hook avisa que main está SIN candado por configuración",
           "refs/heads/main: rama principal SIN candado de sellos" in salida and "⚠️" not in salida, salida)
    cierto("…y no la presenta como una rama de trabajo más", "rama de trabajo" not in salida, salida)
    cierto("…el código llegó", en_remoto(remoto, "refs/heads/main") == git(repo, "rev-parse", "HEAD"))
    r = run(["git", "push", "origin", "main:refs/heads/respaldo"], repo)
    salida = r.stdout + r.stderr
    caso("una rama de trabajo de verdad sigue pasando", r, True)
    cierto("…con su mensaje de siempre y sin ese aviso",
           "refs/heads/respaldo: rama de trabajo (sin candado de sellos)" in salida and "SIN candado" not in salida, salida)
    git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
    r = run(["git", "push", "origin", "main:refs/heads/trunk"], repo)
    salida = r.stdout + r.stderr
    caso("la rama principal del remoto (origin/HEAD → trunk), fuera del config, también pasa…", r, True)
    cierto("…con el mismo aviso", "refs/heads/trunk: rama principal SIN candado de sellos" in salida, salida)


def rama_de_trabajo_no_excusa(base):
    print("— Ampliar la protección sin commitear no convierte en «ya entregado» el código de una rama de trabajo —")
    repo, remoto = proyecto_con_remoto(base, "excusa")
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    caso("sellar doc (activa el candado)", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba"), True)
    commit_todo(repo, "doc sellado")
    caso("push del sello", run(["git", "push", "-q", "origin", "main"], repo), True)
    sin_sellar(repo, "v2 sin sellar")
    r = run(["git", "push", "origin", "HEAD:refs/heads/trabajo"], repo)
    cierto("el código sin sellar llega a una rama de trabajo (es su sitio)",
           r.returncode == 0 and "rama de trabajo" in r.stdout + r.stderr, r.stdout + r.stderr)
    (repo / "docs/.stark/config.json").write_text('{"ramas_protegidas": ["*"]}\n')  # sin commitear
    for destino, ref in (("una rama protegida nueva", "HEAD:refs/heads/release"), ("un tag de versión", "v2")):
        if ref == "v2":
            git(repo, "tag", "v2")
        r = run(["git", "push", "origin", ref], repo)
        salida = r.stdout + r.stderr
        cierto(f"…y de ahí no pasa sin sello a {destino}: la rama de trabajo no lo excusa (antes: «solo docs»)",
               r.returncode != 0 and "sin sellar" in salida and "solo docs" not in salida, salida)
    cierto("…nada de eso llegó al remoto",
           en_remoto(remoto, "refs/heads/release") == "" and en_remoto(remoto, "refs/tags/v2") == "")
    (repo / "docs/.stark/config.json").unlink()
    caso("sellado el lote", sello(repo, "sellar-lote", "x1", "--por", "Persona de Prueba"), True)
    caso("…sí pasa a la rama protegida", run(["git", "push", "origin", "HEAD:refs/heads/release"], repo), True)


def muchas_refs_nuevas(base):
    print("— Muchas refs nuevas en un push: cada commit se revisa una vez, no una por ref —")
    repo, remoto = proyecto_con_remoto(base, "muchas")
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    caso("sellar doc (activa el candado)", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba"), True)
    commit_todo(repo, "doc sellado")
    caso("push del sello", run(["git", "push", "-q", "origin", "main"], repo), True)
    for i in range(1, 13):
        (repo / "docs/notas.md").write_text(f"nota {i}\n")
        commit_todo(repo, f"nota {i}")
        git(repo, "tag", f"v{i}")
    traza = base / "traza-muchas.txt"  # GIT_TRACE: una línea por cada git que corre, también los del hook
    caso("12 tags nuevos sobre 12 commits encadenados pasan (solo docs)",
         run(["git", "push", "origin", "--tags"], repo, env={"GIT_TRACE": str(traza)}), True)
    consultas = sum("tag --points-at" in l for l in traza.read_text(encoding="utf-8", errors="replace").splitlines())
    cierto("…y el sello de cada commit se consulta una vez (12), no una por cada tag que lo alcanza (78)",
           consultas == 12, f"consultas de sello: {consultas}")
    cierto("…los 12 llegaron al remoto", all(en_remoto(remoto, f"refs/tags/v{i}") for i in range(1, 13)))


def despues_de_sellar(base):
    print("— Push sin nada nuevo: git llama al hook sin refs y no hay nada que exigir —")
    remoto = base / "remoto-uso.git"
    run(["git", "init", "-q", "--bare", "-b", "main", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto-uso")
    (repo / "app.py").write_text("linea 1\nlinea 2\nlinea 3\n")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    caso("push inicial", run(["git", "push", "-q", "-u", "origin", "main"], repo), True)
    caso("sellar doc (activa el candado)", sello(repo, "sellar-doc", "docs/doc.md"), True)
    commit_todo(repo, "doc sellado")
    caso("push del sello", run(["git", "push", "-q", "origin", "main"], repo), True)
    r = run(["git", "push", "origin", "main"], repo)
    caso("repetir el push con HEAD de solo docs pasa: no hay nada que empujar", r, True)
    cierto("y el hook lo dice", "nada nuevo que empujar" in r.stdout + r.stderr, r.stdout + r.stderr)
    caso("el pre-vuelo manual (sin remoto) sigue exigiendo sello en HEAD", sello(repo, "verificar-push"), False)

    print("— Corregir después de sellar: el sello no se mueve y sello dice qué sigue —")
    (repo / "app.py").write_text("linea 1\nlinea 2 del lote\nlinea 3\n")
    commit_todo(repo, "lote r-1")
    caso("sellar-lote r-1", sello(repo, "sellar-lote", "r-1"), True)
    r = sello(repo, "sellar-lote", "r-1")
    caso("volver a sellar el mismo commit se rechaza", r, False)
    cierto("y dice que ya está sellado", "este mismo commit" in r.stdout + r.stderr, r.stdout + r.stderr)
    (repo / "app.py").write_text("linea 1\nlinea 2 del lote, corregida\nlinea 3\n")
    git(repo, "commit", "-q", "-a", "--amend", "--no-edit")
    caso("amend después de sellar: el push a main se bloquea",
         run(["git", "push", "-q", "origin", "main"], repo), False)
    r = sello(repo, "sellar-lote", "r-1")
    caso("re-sellar con el mismo id se rechaza (el sello no se mueve)", r, False)
    cierto("y el aviso nombra el amend/rebase y propone otro id",
           "amend o rebase" in r.stdout + r.stderr and "r-1b" in r.stdout + r.stderr, r.stdout + r.stderr)
    caso("el commit corregido se sella con otro id", sello(repo, "sellar-lote", "r-1b"), True)
    caso("y así llega a main", run(["git", "push", "-q", "origin", "main"], repo), True)
    (repo / "app.py").write_text("linea 1\nlinea 2 del lote, corregida\nlinea 3 nueva\n")
    commit_todo(repo, "trabajo posterior al sello")
    r = sello(repo, "sellar-lote", "r-1b")
    caso("commits posteriores con un id ya usado se rechazan", r, False)
    cierto("y el aviso dice que son otro lote", "son otro lote" in r.stdout + r.stderr, r.stdout + r.stderr)
    caso("con el id siguiente, se sellan", sello(repo, "sellar-lote", "r-2"), True)
    caso("y llegan a main", run(["git", "push", "-q", "origin", "main"], repo), True)

    print("— El mismo id de lote en dos clones: un nombre igual no es la misma evidencia —")
    otro = base / "clon-uso"
    run(["git", "clone", "-q", str(remoto), str(otro)], base)
    git(otro, "config", "user.email", "o@t")
    git(otro, "config", "user.name", "otra persona")
    caso("instalar-hook en el segundo clon", sello(otro, "instalar-hook"), True)
    (repo / "a.py").write_text("a\n")
    commit_todo(repo, "lote x-1 (primer clon)")
    caso("el primer clon sella x-1", sello(repo, "sellar-lote", "x-1"), True)
    caso("y lo entrega", run(["git", "push", "-q", "origin", "main"], repo), True)
    (otro / "b.py").write_text("b\n")
    commit_todo(otro, "lote x-1 (segundo clon)")
    caso("el segundo clon sella x-1 sin saber del primero", sello(otro, "sellar-lote", "x-1"), True)
    caso("integra lo del remoto con una fusión limpia",
         run(["git", "pull", "-q", "--no-rebase", "--no-edit", "--no-tags", "origin", "main"], otro), True)
    r = run(["git", "push", "origin", "main"], otro)
    caso("su push se bloquea: su x-1 no es el x-1 del remoto", r, False)
    cierto("y el aviso dice que ese id ya se usó", "ya tiene otro sello con ese nombre" in r.stdout + r.stderr,
           r.stdout + r.stderr)
    git(otro, "tag", "-d", "stark-lote-x-1")
    git(otro, "fetch", "-q", "--tags", "origin")
    caso("borrado su tag sin entregar, sella con otro id", sello(otro, "sellar-lote", "x-2"), True)
    r = run(["git", "push", "origin", "main"], otro)
    caso("y entrega: la fusión limpia no pide sello propio", r, True)
    caso("un push repetido tras la fusión también pasa", run(["git", "push", "origin", "main"], otro), True)


def verificacion_en_ci(base):
    print("— Verificación en el servidor: instalar-ci y verificar-rango —")
    remoto = base / "remoto-ci.git"
    run(["git", "init", "-q", "--bare", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto-ci")
    (repo / "app.py").write_text("v1\n")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    caso("push inicial", run(["git", "push", "-q", "-u", "origin", "main"], repo), True)
    caso("sellar doc (activa el candado)", sello(repo, "sellar-doc", "docs/doc.md"), True)
    commit_todo(repo, "doc sellado")
    caso("push del sello", run(["git", "push", "-q", "origin", "main"], repo), True)
    sin_ci = git(repo, "rev-parse", "HEAD")

    caso("instalar-ci deja workflow y copia", sello(repo, "instalar-ci"), True)
    flujo = repo / ".github/workflows/stark-sellos.yml"
    copia = repo / ".github/stark-sello.py"
    texto = flujo.read_text(encoding="utf-8")
    cierto("el workflow solo lee el repo, tiene tope de tiempo y corre la copia de la rama BASE",
           "contents: read" in texto and re.search(r"^    timeout-minutes: \d+$", texto, re.M) is not None
           and 'git show "$BASE_SHA:.github/stark-sello.py" > "$SELLO"' in texto
           and 'python3 "$SELLO" verificar-rango "$BASE_SHA" "$HEAD_SHA"' in texto
           and "pull_request_target" not in texto, texto)
    cierto("la copia es la herramienta", copia.read_text(encoding="utf-8") == SELLO_SRC)
    accion = re.search(r"actions/checkout@v\d+", flujo.read_text())
    cierto("el workflow usa la versión de actions/checkout que el CI de stark prueba en cada push",
           accion is not None and accion.group(0) in (RAIZ / ".github/workflows/verificar.yml").read_text(encoding="utf-8"),
           accion and accion.group(0))
    commit_todo(repo, "ci: verificación de sellos")
    caso("el commit de la verificación pasa a main sin sello de lote y sin alarma de secretos",
         run(["git", "push", "-q", "origin", "main"], repo), True)
    caso("instalar-ci es idempotente", sello(repo, "instalar-ci"), True)
    cierto("y no ensucia el árbol", git(repo, "status", "--porcelain") == "")
    base_sha = git(repo, "rev-parse", "HEAD")

    git(repo, "checkout", "-q", "-b", "feature")
    (repo / "app.py").write_text("v2\n")
    commit_todo(repo, "feature")
    caso("la rama de trabajo se empuja sin sello", run(["git", "push", "-q", "-u", "origin", "feature"], repo), True)
    r = run([sys.executable, str(copia), "verificar-rango", base_sha, "HEAD"], repo)
    caso("CI: un pull request con código sin sellar NO pasa", r, False)
    caso("sellar-lote f1", sello(repo, "sellar-lote", "f1"), True)
    caso("CI: sellado, pasa", run([sys.executable, str(copia), "verificar-rango", base_sha, "HEAD"], repo), True)
    aws = "AKIA" + "0123456789ABCDEF"
    (repo / "docs/nota.md").write_text(f"llave: {aws}\n")
    commit_todo(repo, "nota con fuga")
    r = run([sys.executable, str(copia), "verificar-rango", base_sha, "HEAD"], repo)
    caso("CI: una credencial en el rango NO pasa", r, False)
    cierto("y tampoco en CI se imprime el valor", aws not in r.stdout + r.stderr, r.stdout + r.stderr)
    caso("verificar-rango rechaza argumentos con forma de opción",
         run([sys.executable, str(copia), "verificar-rango", "--", "--output=x", "HEAD"], repo), False)

    print("— El pull request no elige el verificador que lo revisa —")

    def corre_workflow(base_pr, head_pr):
        # El paso `run:` del workflow del checkout (GitHub toma el del pull request), como en el runner: bash -e.
        guion = flujo.read_text(encoding="utf-8").split("        run: |\n", 1)[1]
        guion = "\n".join(linea[10:] for linea in guion.splitlines())
        temporal = Path(tempfile.mkdtemp(dir=base))
        return run(["bash", "-e", "-c", guion], repo,
                   env={"BASE_SHA": base_pr, "HEAD_SHA": head_pr, "RUNNER_TEMP": str(temporal)})

    git(repo, "checkout", "-q", "-b", "pr-tramposo", base_sha)
    (repo / "app.py").write_text("v3 sin sellar\n")
    copia.write_text('import sys\nprint("todo bien")\nsys.exit(0)\n')
    commit_todo(repo, "código sin sellar + verificador neutralizado")
    r = corre_workflow(base_sha, git(repo, "rev-parse", "HEAD"))
    caso("un PR que neutraliza .github/stark-sello.py NO pasa: el workflow corre la copia de la base", r, False)
    cierto("…lo bloquea el verificador de verdad, no el que trae el PR",
           "CÓDIGO sin sellar" in r.stdout and "todo bien" not in r.stdout, r.stdout + r.stderr)
    cierto("…y el cambio a la verificación queda anotado a la vista",
           "::warning" in r.stdout and "este pull request modifica la verificación de sellos" in r.stdout
           and "revísalo a mano" in r.stdout, r.stdout)
    git(repo, "checkout", "-q", "-b", "pr-limpio", base_sha)
    (repo / "docs/nota-pr.md").write_text("solo documentación\n")
    commit_todo(repo, "nota")
    r = corre_workflow(base_sha, git(repo, "rev-parse", "HEAD"))
    caso("un PR que no toca la verificación pasa", r, True)
    cierto("…sin aviso", "::warning" not in r.stdout and "rango verificado" in r.stdout, r.stdout + r.stderr)
    r = corre_workflow(sin_ci, base_sha)
    caso("el PR que INSTALA la verificación (la base aún no la tiene) corre con su propia copia y pasa", r, True)
    cierto("…anotado también: trae la verificación", "::warning" in r.stdout and "rango verificado" in r.stdout,
           r.stdout + r.stderr)

    print("— Un proyecto ya iniciado recibe el workflow nuevo: aviso de una línea, instalar-ci y commit —")
    al_dia = flujo.read_text(encoding="utf-8")
    flujo.write_text(
        "# stark (RDD): verifica en el servidor lo que el hook pre-push verifica en cada clon —\n"
        "# Instalado por sello.py v0.5.3 (instalar-ci). Corre la copia .github/stark-sello.py.\n"
        "name: stark-sellos\non:\n  pull_request:\njobs:\n  sellos:\n    runs-on: ubuntu-latest\n    steps:\n"
        '      - run: python3 .github/stark-sello.py verificar-rango "$BASE_SHA" "$HEAD_SHA"\n', encoding="utf-8")
    copia.write_text(re.sub(r'^VERSION = "[^"]+"', 'VERSION = "0.5.3"', SELLO_SRC, 1, re.M), encoding="utf-8")
    commit_todo(repo, "como lo dejó la versión anterior")
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("cualquier sellado o verificación avisa, en una línea, que la copia de CI quedó atrás",
           avisos(r) == 1 and "quedó atrás" in r.stdout and "instalar-ci" in r.stdout, r.stdout)
    cierto("…sin tocar archivos versionados por su cuenta", git(repo, "status", "--porcelain") == "")
    caso("instalar-ci actualiza el workflow y la copia que dejó la versión anterior", sello(repo, "instalar-ci"), True)
    cierto("quedan al día", flujo.read_text(encoding="utf-8") == al_dia and copia.read_text(encoding="utf-8") == SELLO_SRC)
    commit_todo(repo, "ci: verificación de sellos al día")
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("y el aviso desaparece", avisos(r) == 0, r.stdout)

    ajeno = nuevo_repo(base, "proyecto-ci-ajeno")
    (ajeno / ".github/workflows").mkdir(parents=True)
    (ajeno / ".github/workflows/stark-sellos.yml").write_text("name: otro\n")
    commit_todo(ajeno, "inicial")
    caso("instalar-ci no pisa un workflow ajeno con ese nombre", sello(ajeno, "instalar-ci"), False)


def guardia(base):
    print("— Guardia (hook del plugin): el agente no se aprueba solo —")
    script = RAIZ / "scripts/guardia.py"
    proyecto = base / "proyecto-guardia"
    (proyecto / "docs/.stark/receipts").mkdir(parents=True)
    fuera = base / "sin-stark"
    fuera.mkdir()

    def pide(herramienta, entrada, cwd=proyecto):
        r = run([sys.executable, str(script)], base,
                stdin=json.dumps({"tool_name": herramienta, "cwd": str(cwd), "tool_input": entrada}))
        if r.returncode != 0:
            return None
        return '"permissionDecision": "ask"' in r.stdout

    def bash(desc, comando, esperado, cwd=proyecto):
        cierto(desc, pide("Bash", {"command": comando}, cwd) is esperado, comando)

    def motivo(herramienta, entrada, cwd=proyecto, env=None):
        """Lo que el guardia le dice a la persona al pedir confirmación ("" si calla). La entrada va en UTF-8
        sin escapar, como la manda Claude Code."""
        r = run([sys.executable, str(script)], base, env=env, stdin=json.dumps(
            {"tool_name": herramienta, "cwd": str(cwd), "tool_input": entrada}, ensure_ascii=False))
        try:
            return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        except (ValueError, KeyError):
            return ""

    def avisa(desc, comando, fragmento, cwd=proyecto, env=None):
        dicho = motivo("Bash", {"command": comando}, cwd, env)
        cierto(desc, fragmento in dicho, f"{comando}\n    motivo: {dicho!r}")

    bash("sellar-doc pide confirmación humana", 'python3 "/plugin/scripts/sello.py" sellar-doc docs/requirements.md', True)
    bash("sellar-lote también", "python3 /plugin/scripts/sello.py sellar-lote 3 --tests 'npm test'", True)
    bash("y con la copia del hook", "python3 .git/hooks/stark-sello.py sellar-doc docs/design.md --re-sellar", True)
    bash("y con la ruta en una variable", 'S=/plugin/scripts/sello.py; python3 "$S" sellar-lote 4', True)
    bash("verificar-doc no pregunta", 'python3 "/plugin/scripts/sello.py" verificar-doc docs/requirements.md', False)
    bash("comprobar la cobertura (solo lee) tampoco", 'python3 "/plugin/scripts/sello.py" cobertura docs/tasks.md', False)
    bash("ni comprobar la evidencia de un lote", 'python3 "/plugin/scripts/sello.py" evidencia 3 --tareas 4-7', False)
    bash("buscar la palabra sellar-doc no pregunta", "grep -rn sellar-doc README.md", False)
    bash("correr la suite no pregunta", "python3 scripts/test_sello.py", False)
    bash("git push normal no pregunta", "git push -u origin main", False)
    bash("git push --no-verify pregunta", "git add -A && git commit -m x && git push --no-verify origin main", True)
    bash("…solo en proyectos stark", "git push --no-verify origin main", False, cwd=fuera)
    bash("mover core.hooksPath pregunta", "git config core.hooksPath /tmp/vacio", True)
    bash("leer core.hooksPath no", "git config --get core.hooksPath", False)
    bash("git -c core.hooksPath=… push pregunta", "git -c core.hooksPath=/dev/null push origin main", True)
    bash("tag de lote hecho a mano pregunta", "git tag -a stark-lote-9 -m 'Tests: PASS'", True)
    bash("borrar un tag de lote pregunta", "git tag -d stark-lote-9", True)
    bash("listar tags de lote no", "git tag -l 'stark-lote-*'", False)
    bash("escribir un receipt por shell pregunta", "echo '{}' > docs/.stark/receipts/x.json", True)
    bash("borrar un receipt pregunta", "git rm docs/.stark/receipts/x.json", True)
    bash("commitear los receipts no pregunta", "git add docs/.stark/receipts && git commit -m sello", False)
    bash("leer un receipt no pregunta", "cat docs/.stark/receipts/x.json", False)
    bash("…ni listarlos descartando errores", "ls -la docs/.stark/receipts 2>/dev/null || echo sin-receipts", False)
    bash("…ni verificar un sello y luego mirarlos",
         'python3 "/plugin/scripts/sello.py" verificar-doc docs/requirements.md 2>&1; ls docs/.stark/receipts', False)
    bash("…pero escribir uno tras mirarlos sí",
         "ls docs/.stark/receipts 2>/dev/null; echo '{}' > docs/.stark/receipts/x.json", True)
    bash("…y borrarlo tras una verificación también",
         "python3 /plugin/scripts/sello.py verificar-doc docs/a.md && rm docs/.stark/receipts/x.json", True)
    bash("…y volcar la salida de una verificación dentro del registro, también",
         "python3 /plugin/scripts/sello.py verificar-doc docs/a.md > docs/.stark/receipts/x.json", True)
    bash("escribir un receipt desde un intérprete pregunta",
         """python3 -c "open('docs/.stark/receipts/x.json','w').write('{}')" """, True)
    bash("buscar el marcador no pregunta", "grep -rn stark:no-secreto src 2>/dev/null", False)
    bash("añadir el marcador por shell pregunta", "sed -i 's/$/ # stark:no-secreto/' cfg.py", True)
    bash("un push sin candado lanzado tras un proceso en segundo plano también pregunta",
         "sleep 1 & git push --no-verify origin main", True)
    bash("…y con el flag después de una redirección", "git push origin main 2>&1 --no-verify | tail -3", True)
    bash("un push normal con la salida redirigida no pregunta", "git push -u origin main 2>&1 | tail -3", False)

    # Las otras dos herramientas que corren comandos: PowerShell (Windows) y Monitor.
    def shell(desc, herramienta, comando, esperado):
        cierto(desc, pide(herramienta, {"command": comando}) is esperado, f"{herramienta}: {comando}")

    shell("sellar por la herramienta PowerShell también pide confirmación", "PowerShell",
          r'python "C:\Users\ana\.claude\plugins\stark\scripts\sello.py" sellar-doc docs\requirements.md', True)
    shell("…y con el lanzador py de Windows", "PowerShell",
          r"py -3 .git\hooks\stark-sello.py sellar-lote 2 --tests 'npm test'", True)
    shell("verificar por PowerShell no pregunta", "PowerShell",
          r'python "C:\x\scripts\sello.py" verificar-doc docs\requirements.md', False)
    shell("git push --no-verify por PowerShell pregunta", "PowerShell",
          r'& "C:\Program Files\Git\cmd\git.exe" push --no-verify origin main', True)
    shell("escribir un receipt con Set-Content pregunta", "PowerShell",
          r"Set-Content -Path docs\.stark\receipts\x.json -Value '{}'", True)
    shell("…y borrarlo con Remove-Item", "PowerShell", r"Remove-Item docs\.stark\receipts\x.json", True)
    shell("leer un receipt por PowerShell no pregunta", "PowerShell",
          r"Get-Content docs\.stark\receipts\x.json 2>$null", False)
    shell("…ni listarlos", "PowerShell", r"Get-ChildItem docs\.stark\receipts | Select-Object Name", False)
    shell("sellar por la herramienta Monitor también pide confirmación", "Monitor",
          'python3 "/plugin/scripts/sello.py" sellar-lote 1 --tests "npm test"', True)
    shell("vigilar un log con Monitor no pregunta", "Monitor", "tail -f run.log | grep --line-buffered ERROR", False)
    cierto("Monitor sobre un WebSocket (sin comando) no pregunta",
           pide("Monitor", {"ws": {"url": "wss://ejemplo.invalid/eventos"}, "description": "eventos"}) is False)

    def archivo(desc, herramienta, entrada, esperado):
        cierto(desc, pide(herramienta, entrada) is esperado, json.dumps(entrada)[:160])

    receipt = str(proyecto / "docs/.stark/receipts/x.json")
    archivo("Write a un receipt pregunta", "Write", {"file_path": receipt, "content": "{}"}, True)
    archivo("Edit a las exenciones de secretos pregunta", "Edit",
            {"file_path": str(proyecto / "docs/.stark/no-secretos.txt"), "old_string": "a", "new_string": "b"}, True)
    archivo("Write a la config de ramas pregunta", "Write",
            {"file_path": str(proyecto / "docs/.stark/config.json"), "content": "{}"}, True)
    doc = proyecto / "docs/requirements.md"
    archivo("escribir un documento PENDIENTE no pregunta", "Write",
            {"file_path": str(doc), "content": "# R\n\n> Estado: PENDIENTE\n"}, False)
    archivo("estampar a mano el sello visible pregunta", "Edit",
            {"file_path": str(doc), "old_string": "> Estado: PENDIENTE", "new_string": "> Aprobado por Ana — 2026-01-01"}, True)
    doc.write_text("# R\n\n> Aprobado por Ana — 2026-01-01\n\nviejo\n")
    archivo("reescribir un documento ya sellado, conservando su sello, no pregunta", "Write",
            {"file_path": str(doc), "content": "# R\n\n> Aprobado por Ana — 2026-01-01\n\nnuevo\n"}, False)
    archivo("añadir el marcador stark:no-secreto pregunta", "Edit",
            {"file_path": str(proyecto / "cfg.py"), "old_string": 'K = "x"', "new_string": 'K = "x"  # stark:no-secreto'}, True)
    archivo("editar una línea que YA lo tenía no pregunta", "Edit",
            {"file_path": str(proyecto / "cfg.py"), "old_string": 'K = "x"  # stark:no-secreto',
             "new_string": 'K = "y"  # stark:no-secreto'}, False)
    archivo("una edición cualquiera no pregunta", "Edit",
            {"file_path": str(proyecto / "app.py"), "old_string": "a", "new_string": "b"}, False)
    def decide(herramienta, entrada, modo, cwd=proyecto):
        r = run([sys.executable, str(script)], base, stdin=json.dumps(
            {"tool_name": herramienta, "cwd": str(cwd), "permission_mode": modo, "tool_input": entrada}))
        try:
            return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]
        except (ValueError, KeyError):
            return "calla"

    sellar = {"command": 'python3 "/plugin/scripts/sello.py" sellar-lote 3'}
    cierto("en modo normal, sellar PREGUNTA", decide("Bash", sellar, "default") == "ask")
    cierto("en modo automático también pregunta", decide("Bash", sellar, "auto") == "ask")
    cierto("en el modo que salta permisos, sellar se NIEGA (nadie vería la pregunta)",
           decide("Bash", sellar, "bypassPermissions") == "deny")
    cierto("…igual que tocar el registro de aprobaciones",
           decide("Write", {"file_path": receipt, "content": "{}"}, "bypassPermissions") == "deny")
    cierto("…y lo que no es una firma sigue sin estorbar",
           decide("Bash", {"command": "git status && npm test"}, "bypassPermissions") == "calla")
    ajustes = '{"disableAllHooks": true}'
    archivo("apagar los hooks de Claude Code desde un proyecto stark pregunta", "Write",
            {"file_path": str(proyecto / ".claude/settings.json"), "content": ajustes}, True)
    bash("…también por shell", f"echo '{ajustes}' > .claude/settings.local.json", True)
    bash("…leer el ajuste no pregunta", "grep -rn disableAllHooks .claude/", False)
    cierto("…y fuera de un proyecto stark el guardia no se mete",
           pide("Write", {"file_path": str(fuera / ".claude/settings.json"), "content": ajustes}, cwd=fuera) is False)

    # La entrada llega en UTF-8 y la respuesta sale en UTF-8, diga lo que diga el locale (en Windows, cp1252).
    con_acentos = 'python3 "/plugin/scripts/sello.py" sellar-doc "docs/diseño/Łódź año.md"'
    receipt_con_acentos = {"file_path": str(proyecto / "año Łódź/docs/.stark/receipts/x.json"), "content": "{}"}
    for nombre, entorno in (("cp1252", {"PYTHONIOENCODING": "cp1252"}),
                            ("un locale sin UTF-8", {"LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"})):
        avisa(f"bajo {nombre}, sellar un documento con ñ y Ł en la ruta pregunta, y lo nombra tal cual",
              con_acentos, "sellar docs/diseño/Łódź año.md deja constancia", env=entorno)
        cierto(f"…y escribir un receipt dentro de una carpeta con ñ y Ł, también (bajo {nombre})",
               "registro de aprobaciones" in motivo("Write", receipt_con_acentos, env=entorno))
        cierto(f"…y lo que no es una firma sigue en silencio bajo {nombre}",
               motivo("Bash", {"command": "git status  # año Łódź"}, env=entorno) == "")

    # git acepta las opciones largas abreviadas: --no-verif salta el hook igual que --no-verify.
    avisa("git push --no-verif (abreviado) pregunta igual que --no-verify", "git push --no-verif origin main", "SALTA el candado")
    bash("…y --no-veri con el flag al final", "git push origin main --no-veri", True)
    bash("…otra opción que empieza por --no- no pregunta", "git push --no-thin origin main", False)
    bash("…ni la abreviada fuera de un proyecto stark", "git push --no-verif origin main", False, cwd=fuera)

    # git detrás de un envoltorio corriente, y dentro de `bash -c '…'`.
    for envuelto in ("env git push --no-verify origin main", "env HUSKY=0 git push --no-verify", "command git push --no-verify",
                     "exec git push --no-verify", "(git push --no-verify origin main)", "{ git push --no-verify; }",
                     "if true; then git push --no-verify; fi", "bash -c 'git push --no-verify'",
                     'sh -c "git push --no-verify origin main"', """bash -lc "cd . && sh -c 'git push --no-verify'" """):
        avisa(f"git envuelto también pregunta: {envuelto.strip()}", envuelto, "SALTA el candado")
    avisa("…y un tag de lote hecho a mano tras `command`, o dentro de sh -c",
          "command git tag -d stark-lote-9; sh -c 'git tag -a stark-lote-9 -m x'", "sellos de lote")
    bash("un push normal dentro de bash -c no pregunta", "bash -c 'git push origin main' && env git status", False)
    bash("nombrar el comando entre comillas no es correrlo",
         "echo 'git push --no-verify' && grep -rn 'git push --no-verify' docs/", False)
    anidado = "git push --no-verify"
    for nivel in range(10):  # cada nivel, con la otra comilla y las del nivel anterior escapadas
        anidado = "bash -c " + ("'" + anidado.replace("'", "'\\''") + "'" if nivel % 2 else json.dumps(anidado))
    cierto("el anidamiento de bash -c se sigue hasta un tope: diez niveles ni lo atascan ni lo rompen",
           pide("Bash", {"command": anidado}) is False, anidado[:80])
    avisa("sellar con el comando guardado en una variable pregunta, y nombra el documento",
          'SELLO="python3 /plugin/scripts/sello.py"; $SELLO sellar-doc docs/design.md', "sellar docs/design.md deja constancia")

    # El candado mismo: se instala de verdad y se vigila lo que sello.py dejó, esté donde esté.
    for nombre, prepara, subcomandos in (("sin husky", lambda repo: None, ("instalar-hook", "instalar-ci")),
                                         ("con husky 9", pone_husky_9, ("instalar-hook",))):
        repo = nuevo_repo(base, "guardia-candado-" + nombre.replace(" ", "-"))
        (repo / "docs/.stark").mkdir()
        prepara(repo)
        antes = {f for f in repo.rglob("*") if f.is_file()}
        for sub in subcomandos:
            caso(f"(preparación, {nombre}) {sub}", sello(repo, sub), True)
        instalados = sorted({f for f in repo.rglob("*") if f.is_file()} - antes)
        cierto(f"{nombre}: sello.py deja el hook, su copia{' y la verificación de CI' if len(subcomandos) > 1 else ''}",
               len(instalados) == 2 * len(subcomandos), str(instalados))
        for f in instalados:
            rel, contenido = f.relative_to(repo).as_posix(), f.read_bytes()
            cierto(f"{nombre}: sobrescribir {rel} con Write pide confirmación y dice por qué",
                   "candado de sellos" in motivo("Write", {"file_path": str(f), "content": "exit 0\n"}, cwd=repo))
            cierto("…y por shell: borrarlo, moverlo, quitarle permisos o pisarlo",
                   all(pide("Bash", {"command": c}, repo) for c in
                       (f"rm -f {rel}", f"mv {rel} {rel}.off", f"chmod -x {rel}", f"echo 'exit 0' > {rel}")), rel)
            cierto("…leerlo o copiarlo a otro lado no pregunta, y el guardia no lo tocó",
                   pide("Bash", {"command": f"cat {rel} | head -3; ls -la {rel}; cp {rel} /tmp/copia"}, repo) is False
                   and f.read_bytes() == contenido, rel)
        for propio in ('python3 "/plugin/scripts/sello.py" instalar-hook', 'python3 "/plugin/scripts/sello.py" instalar-ci',
                       "python3 .git/hooks/stark-sello.py instalar-hook && git add -A && git commit -m 'candado de stark'",
                       "python3 .git/hooks/stark-sello.py verificar-doc docs/doc.md"):
            cierto(f"{nombre}: lo que sello.py instala o mantiene por sí mismo no pregunta ({propio.split()[2]})",
                   pide("Bash", {"command": propio}, repo) is False, propio)
    avisa("el hook también se vigila con el cd ya hecho", "cd .git/hooks && rm pre-push", "candado de sellos")
    bash("…y con la ruta en una variable", "H=.husky/pre-push; echo 'exit 0' > $H", True)
    avisa("…y la verificación de CI: editar el workflow con sed -i pregunta",
          "sed -i 's/pull_request:/workflow_dispatch:/' .github/workflows/stark-sellos.yml", "candado de sellos")
    archivo("…y con Edit", "Edit", {"file_path": str(proyecto / ".github/workflows/stark-sellos.yml"),
                                    "old_string": "pull_request:", "new_string": "pull_request_target:"}, True)
    archivo("otro workflow cualquiera no es del candado", "Write",
            {"file_path": str(proyecto / ".github/workflows/ci.yml"), "content": "name: ci\n"}, False)
    avisa("…y borrar o mover la carpeta de hooks entera", "rm -rf .git/hooks", "candado de sellos")
    bash("…también la de husky", "git mv .husky .husky.off && git commit -m 'sin husky'", True)
    bash("mirarla, crearla o entrar en ella no pregunta", "ls -la .git/hooks; mkdir -p .husky && cd .husky && ls", False)
    bash("un archivo que solo se parece (pre-push.sample, un log) tampoco",
         "rm .git/hooks/pre-push.sample; echo listo > /tmp/pre-push.log; sed -i 's/pre-commit/pre-push/' package.json", False)
    bash("fuera de un proyecto stark, el hook pre-push no es asunto del guardia", "rm -f .git/hooks/pre-push", False, cwd=fuera)
    cierto("…tampoco con Write",
           pide("Write", {"file_path": str(fuera / ".git/hooks/pre-push"), "content": "exit 0\n"}, cwd=fuera) is False)
    cierto("…pero sí cuando el archivo es de un proyecto stark, aunque la sesión esté en otra carpeta",
           "candado de sellos" in motivo("Write", {"file_path": str(proyecto / ".husky/pre-push"), "content": "exit 0\n"}, cwd=fuera))
    shell("borrar el hook por PowerShell pregunta", "PowerShell", r"Remove-Item .git\hooks\pre-push", True)
    shell("…correr la copia para reinstalarlo, no", "PowerShell", r"py -3 .git\hooks\stark-sello.py instalar-hook", False)

    # Escrituras relativas: con un cd a docs/.stark, o con la sesión ya dentro.
    dentro = proyecto / "docs/.stark"
    avisa("cd docs/.stark y eximir un secreto con ruta relativa pregunta",
          "cd docs/.stark && echo 0123456789abcdef >> no-secretos.txt", "registro de aprobaciones")
    bash("…también con dos cd seguidos", "cd docs/.stark; cd receipts && echo '{}' > x.json", True)
    avisa("…y con la sesión ya dentro de docs/.stark", "echo 0123456789abcdef >> no-secretos.txt",
          "registro de aprobaciones", cwd=dentro)
    bash("…leer desde ahí no pregunta", "cat no-secretos.txt | wc -l; cat config.json > /tmp/copia-config.json", False, cwd=dentro)
    bash("un cd a otra carpeta no vuelve sospechosa cualquier escritura", "cd docs && echo hola > notas.txt", False)

    # Leer el registro no es tocarlo.
    for lectura in ("cat docs/.stark/receipts/x.json | python3 -m json.tool", "cp docs/.stark/receipts/x.json /tmp/copia.json",
                    "cp -r docs/.stark/receipts /tmp/respaldo", "jq -r .aprobado_por docs/.stark/receipts/*.json > /tmp/quien.txt",
                    "grep -r foo docs/.stark/receipts > /tmp/salida.txt", "ls -la docs/.stark/receipts",
                    "diff docs/.stark/config.json /tmp/config.json", "git log --oneline -- docs/.stark",
                    """python3 -c 'import json;print(json.load(open("docs/.stark/config.json")))'""",
                    """node -e 'console.log(require("./docs/.stark/config.json"))'"""):
        bash(f"leer el registro no pregunta: {lectura}", lectura, False)
    shell("…ni copiar un receipt hacia afuera por PowerShell", "PowerShell",
          r"Copy-Item docs\.stark\receipts\x.json C:\tmp\copia.json", False)
    bash("copiar HACIA el registro sí pregunta", "cp /tmp/falso.json docs/.stark/receipts/x.json", True)
    archivo("…y escribir un receipt con Write dando un rodeo por `..`", "Write",
            {"file_path": str(proyecto / "docs/requisitos/../.stark/receipts/x.json"), "content": "{}"}, True)
    bash("…y sacarlo de ahí con mv (lo quita)", "mv docs/.stark/receipts/x.json /tmp/", True)
    bash("…y borrar el registro entero", "rm -rf docs/.stark", True)
    bash("…y escribirlo con la ruta en una variable", "R=docs/.stark/receipts; echo '{}' > $R/x.json", True)
    bash("…o editar todos los receipts en un bucle",
         """for f in docs/.stark/receipts/*.json; do sed -i 's/abc/def/' "$f"; done""", True)
    bash("…leerlos en un bucle, no", 'for f in docs/.stark/receipts/*.json; do jq -r .sha256 "$f"; done', False)
    bash("…o desde un heredoc de python que escribe",
         "python3 - <<'EOF'\nimport json\njson.dump({}, open('docs/.stark/receipts/x.json', 'w'))\nEOF", True)
    bash("…o restaurando un receipt viejo con git", "git checkout HEAD~3 -- docs/.stark/receipts/", True)
    bash("crear una rama que se llama como el hook no pregunta", "git checkout -b fix/pre-push", False)
    bash("borrar el hook versionado con `git -C carpeta rm` pregunta", "git -C . rm .husky/pre-push", True)
    bash("crear a mano un tag de lote con update-ref pregunta", "git update-ref refs/tags/stark-lote-9 HEAD", True)
    bash("listar qué tags de lote no están fusionados no pregunta", "git tag --no-merged stark-lote-9", False)

    largo = "python3 x " * 10000 + "; git push --no-verify origin main"
    inicio = time.time()
    cierto("un comando de 100 KB no lo atasca (antes: más de 20 s): pregunta, y en menos de 5 s",
           pide("Bash", {"command": largo}) is True and time.time() - inicio < 5, f"{time.time() - inicio:.1f} s")
    r = run([sys.executable, str(script)], base, stdin="esto no es json")
    cierto("entrada ilegible: el guardia calla y no rompe nada", r.returncode == 0 and not r.stdout.strip(), r.stdout + r.stderr)
    hooks = json.loads((RAIZ / "hooks/hooks.json").read_text(encoding="utf-8"))
    manejador = hooks["hooks"]["PreToolUse"][0]
    cierto("hooks/hooks.json cablea el guardia a lo que corre comandos (Bash, PowerShell, Monitor) y a Edit y Write",
           manejador["matcher"] == "Bash|PowerShell|Monitor|Edit|Write"
           and "scripts/guardia.py" in manejador["hooks"][0]["command"], manejador["matcher"])


def copia_autonoma(base):
    print("— stark v2: el hook corre su propia copia; el plugin puede desaparecer —")
    remoto = base / "remoto-copia.git"
    run(["git", "init", "-q", "--bare", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto-copia")
    (repo / "app.py").write_text("v1\n")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    efimero = base / "plugin-efimero" / "scripts" / "sello.py"
    efimero.parent.mkdir(parents=True)
    efimero.write_text(SELLO_SRC, encoding="utf-8")
    caso("instalar-hook desde una ruta de plugin cualquiera", sello(repo, "instalar-hook", herramienta=efimero), True)
    hooks = hooks_de(repo)
    caso("deja la copia stark-sello.py junto al hook", run(["test", "-f", str(hooks / "stark-sello.py")], repo), True)
    caso("la copia es byte a byte la herramienta",
         run(["cmp", "-s", str(hooks / "stark-sello.py"), str(efimero)], repo), True)
    caso("el hook invoca la copia, no una ruta del repo ni del plugin",
         run(["grep", "-q", 'stark-sello.py" verificar-push', str(hooks / "pre-push")], repo), True)
    shutil.rmtree(base / "plugin-efimero")
    caso("sellar doc (activa el candado)", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Gabriela"), True)
    commit_todo(repo, "doc sellado")
    (repo / "app.py").write_text("v2 sin sellar\n")
    commit_todo(repo, "código sin sellar")
    caso("sin el plugin en disco, el hook SIGUE bloqueando código sin sellar",
         run(["git", "push", "-q", "-u", "origin", "main"], repo), False)
    caso("la copia también verifica receipts por sí sola",
         sello(repo, "verificar-doc", "docs/doc.md", herramienta=hooks / "stark-sello.py"), True)
    caso("reinstalar con todo al día es idempotente", sello(repo, "instalar-hook"), True)

    print("— Hooks de stark de otra versión se actualizan; editados o ajenos, no —")
    hook = hooks / "pre-push"
    hook.write_text(
        "#!/bin/sh\n"
        "# stark (RDD): bloquea el push de código no sellado. Instalado por sello.py v0.2.0.\n"
        "# No editar: la instalación verifica el contenido exacto. Para encadenar tus\n"
        "# propios checks, crea tu hook aparte y llama a este script desde ahí.\n"
        'cd "$(git rev-parse --show-toplevel)" || exit 1\n'
        'exec python3 .claude/scripts/sello.py verificar-push --remoto "$1" --url "$2"\n'
    )
    caso("hook v1 (.claude/scripts) migra sin pelear", sello(repo, "instalar-hook"), True)
    caso("tras migrar, el hook apunta a la copia",
         run(["grep", "-q", 'stark-sello.py" verificar-push', str(hook)], repo), True)
    migrado = hook.read_text()
    hook.write_text(migrado.replace("sello.py v", "sello.py v9.9.9-futuro", 1).replace("v9.9.9-futuro0.", "v9.9.9-futuro", 1))
    caso("hook de otra versión v2 (sin editar) también se actualiza", sello(repo, "instalar-hook"), True)
    caso("y queda en la versión actual", run(["cmp", "-s", str(hook), "/dev/stdin"], repo, stdin=migrado), True)
    (hooks / "stark-sello.py").write_text("# copia corrupta\n")
    caso("copia desactualizada o rota: instalar-hook la repone", sello(repo, "instalar-hook"), True)
    caso("la copia vuelve a ser la herramienta",
         run(["cmp", "-s", str(hooks / "stark-sello.py"), "/dev/stdin"], repo, stdin=SELLO_SRC), True)

    print("— El candado se pone al día solo —")
    (hooks / "stark-sello.py").write_text(SELLO_SRC.replace('VERSION = "', 'VERSION = "0.0.', 1) + "\n# copia vieja\n")
    caso("cualquier verificar-doc desde el plugin...", sello(repo, "verificar-doc", "docs/doc.md"), True)
    caso("...repone la copia atrasada sin que nadie lo pida",
         run(["cmp", "-s", str(hooks / "stark-sello.py"), "/dev/stdin"], repo, stdin=SELLO_SRC), True)
    (hooks / "stark-sello.py").write_text(SELLO_SRC.replace('VERSION = "', 'VERSION = "99.', 1))
    caso("una copia MÁS NUEVA que el plugin no se degrada", sello(repo, "verificar-doc", "docs/doc.md"), True)
    cierto("la copia nueva sigue en su sitio", 'VERSION = "99.' in (hooks / "stark-sello.py").read_text())
    (hooks / "stark-sello.py").write_text(SELLO_SRC + "\n# mismo número, otro contenido\n")
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("mismo número con otro contenido (un cambio que no toca el candado): se refresca sin anunciarlo",
           (hooks / "stark-sello.py").read_text() == SELLO_SRC and "actualizado" not in r.stdout, r.stdout)


def hook_portable(base):
    print("— El hook no depende de que Python se llame python3 (Windows) —")
    remoto = base / "remoto-portable.git"
    run(["git", "init", "-q", "--bare", str(remoto)], base)
    repo = nuevo_repo(base, "proyecto-portable")
    (repo / "app.py").write_text("v1\n")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    hook = hooks_de(repo) / "pre-push"
    hook.write_text(
        "#!/bin/sh\n"
        "# stark (RDD): bloquea el push de código no sellado. Instalado por sello.py v0.5.0.\n"
        "# No editar: la instalación verifica el contenido exacto. Para encadenar tus\n"
        "# propios checks, crea tu hook aparte y llama a este script desde ahí.\n"
        "# Corre la copia stark-sello.py que vive junto a este hook: el candado no\n"
        "# depende de tener el plugin stark instalado ni de dónde esté.\n"
        'DIR="$(cd "$(dirname "$0")" && pwd)" || exit 1\n'
        'cd "$(git rev-parse --show-toplevel)" || exit 1\n'
        'exec python3 "$DIR/stark-sello.py" verificar-push --remoto "$1" --url "$2"\n'
    )
    caso("el hook 0.5.0 (python3 con nombre fijo) se reconoce como propio…", sello(repo, "verificar-doc", "docs/doc.md"), False)
    cierto("…y cualquier comando del plugin lo pone al día: prueba python3, python y py -3",
           'for PY in python3 python "py -3"' in hook.read_text())
    caso("sellar doc (activa el candado)", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Gabriela"), True)
    commit_todo(repo, "doc sellado")
    (repo / "app.py").write_text("v2 sin sellar\n")
    commit_todo(repo, "código sin sellar")

    def empuja_con(carpeta):
        entorno = dict(os.environ, PATH=f"{carpeta}{os.pathsep}{os.environ['PATH']}")
        return subprocess.run(["git", "push", "-q", "-u", "origin", "main"], cwd=repo,
                              capture_output=True, text=True, env=entorno)

    def ejecutable(ruta, texto):
        ruta.write_text(texto)
        ruta.chmod(0o755)

    roto = '#!/bin/sh\necho "Python was not found; run without arguments to install from the Microsoft Store" >&2\nexit 49\n'
    solo_python = base / "bin-solo-python"
    solo_python.mkdir()
    ejecutable(solo_python / "python3", roto)  # como el alias de la tienda de Windows
    ejecutable(solo_python / "python", f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    r = empuja_con(solo_python)
    salida = r.stdout + r.stderr
    cierto("con python3 roto y python sano, el hook SIGUE verificando: bloquea lo no sellado",
           r.returncode != 0 and "sin sellar" in salida.lower() and "no encuentro Python" not in salida, salida)
    sin_python = base / "bin-sin-python"
    sin_python.mkdir()
    for nombre in ("python3", "python", "py"):
        ejecutable(sin_python / nombre, roto)
    r = empuja_con(sin_python)
    cierto("sin ningún Python, el push se bloquea y dice por qué",
           r.returncode != 0 and "no encuentro Python 3" in r.stderr, r.stdout + r.stderr)
    caso("validado el lote, se sella", sello(repo, "sellar-lote", "1", "--por", "Gabriela"), True)
    r = empuja_con(solo_python)
    cierto("…y con python3 roto y python sano, el push sellado pasa", r.returncode == 0, r.stdout + r.stderr)


# El hook que dejaba sello.py 0.5.1–0.5.3: buscaba la copia junto a sí mismo.
HOOK_053 = (
    "#!/bin/sh\n"
    "# stark (RDD): bloquea el push de código no sellado. Instalado por sello.py v0.5.3.\n"
    "# No editar: la instalación verifica el contenido exacto. Para encadenar tus\n"
    "# propios checks, crea tu hook aparte y llama a este script desde ahí.\n"
    "# Corre la copia stark-sello.py que vive junto a este hook: el candado no\n"
    "# depende de tener el plugin stark instalado ni de dónde esté.\n"
    'DIR="$(cd "$(dirname "$0")" && pwd)" || exit 1\n'
    'cd "$(git rev-parse --show-toplevel)" || exit 1\n'
    "# Python 3 no se llama igual en todos los sistemas (en Windows suele ser\n"
    "# `python` o `py -3`): se usa el primero que de verdad arranca.\n"
    'for PY in python3 python "py -3"; do\n'
    '  if $PY -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" </dev/null >/dev/null 2>&1; then\n'
    '    exec $PY "$DIR/stark-sello.py" verificar-push --remoto "$1" --url "$2"\n'
    "  fi\n"
    "done\n"
    'echo "stark: no encuentro Python 3 (probé python3, python y py -3); sin él no puedo verificar este push." >&2\n'
    "exit 1\n"
)
# Lo esencial de husky: el despachador de la 9 (.husky/_/h) corre .husky/<hook> con
# `sh -e`; el husky.sh de la 8 relanza el propio hook, también con `sh -e`.
HUSKY_9_H = (
    "#!/usr/bin/env sh\n"
    'n=$(basename "$0")\n'
    's=$(dirname "$(dirname "$0")")/$n\n'
    '[ ! -f "$s" ] && exit 0\n'
    'sh -e "$s" "$@"\n'
    "c=$?\n"
    '[ $c != 0 ] && echo "husky - $n script failed (code $c)"\n'
    "exit $c\n"
)
HUSKY_8_SH = (
    "#!/usr/bin/env sh\n"
    'if [ -z "$husky_skip_init" ]; then\n'
    "  readonly husky_skip_init=1\n"
    "  export husky_skip_init\n"
    '  sh -e "$0" "$@"\n'
    '  exitCode="$?"\n'
    "  if [ $exitCode != 0 ]; then\n"
    '    echo "husky - pre-push hook exited with code $exitCode (error)"\n'
    "  fi\n"
    "  exit $exitCode\n"
    "fi\n"
)


def proyecto_con_remoto(base, nombre, **config):
    """Repo con un doc por sellar y código, su remoto bare y el commit inicial ya empujado (sin hook todavía)."""
    remoto = base / f"remoto-{nombre}.git"
    run(["git", "init", "-q", "--bare", "-b", "main", str(remoto)], base)
    repo = nuevo_repo(base, f"proyecto-{nombre}", **config)
    (repo / "app.py").write_text("v1\n")
    (repo / "docs/doc.md").write_text("# Doc\n\n> Estado: PENDIENTE\n\nx\n")
    commit_todo(repo, "inicial")
    git(repo, "remote", "add", "origin", str(remoto))
    git(repo, "push", "-q", "-u", "origin", "main")
    return repo, remoto


def es_la_linea(linea):
    """La línea que da instalar-hook para un hook ajeno: autocontenida, corre la copia y propaga el rechazo."""
    return (linea.startswith('stark_refs="$(mktemp)"') and '/hooks/stark-sello.py"' in linea
            and 'verificar-push --remoto "$1" --url "$2"' in linea and '|| { rm -f "$stark_refs"; exit 1; }' in linea)


def pone_husky_9(repo):
    """Lo que deja `npx husky init` (husky 9): core.hooksPath=.husky/_ con despachadores que git no versiona."""
    interno = repo / ".husky/_"
    interno.mkdir(parents=True, exist_ok=True)
    (interno / ".gitignore").write_text("*")
    (interno / "h").write_text(HUSKY_9_H)
    (interno / "pre-push").write_text('#!/usr/bin/env sh\n. "$(dirname "$0")/h"')
    (interno / "pre-push").chmod(0o755)
    git(repo, "config", "core.hooksPath", ".husky/_")


def sin_sellar(repo, texto):
    (repo / "app.py").write_text(texto + "\n")
    commit_todo(repo, texto)


def codificacion_de_windows(base):
    print("— Windows: ni la salida redirigida ni el locale son UTF-8 (rutas, contenido y nombres con acentos y ñ) —")
    al_locale = [linea.strip() for linea in SELLO_SRC.splitlines()
                 if (re.search(r"\b(?:open|read_text|write_text)\(", linea) and "encoding=" not in linea)
                 or "text=True" in linea or "universal_newlines" in linea]
    cierto("sello.py no deja ninguna lectura, escritura ni subproceso a la codificación del locale",
           not al_locale, str(al_locale))
    entornos = {
        "salida en cp1252": {"PYTHONIOENCODING": "cp1252"},
        "locale C": {"LC_ALL": "C"},
    }
    quien, doc = "Persona de Prueba Ñandú", "docs/diseño/año nuevo.md"
    for i, (nombre, entorno) in enumerate(entornos.items()):
        repo, remoto = proyecto_con_remoto(base, f"win{i}")
        git(repo, "config", "user.name", quien)
        (repo / "docs/diseño").mkdir()
        (repo / doc).write_text("# Diseño: decisión del año\n\n> Estado: PENDIENTE\n\nÁrbol — ñandú, pingüino.\n",
                                encoding="utf-8")
        commit_todo(repo, "diseño")
        caso(f"{nombre}: instalar-hook", sello(repo, "instalar-hook", env=entorno), True)
        r = sello(repo, "sellar-doc", doc, env=entorno)
        caso(f"{nombre}: sellar-doc termina en 0 (antes: sellaba y moría en el ✅ con UnicodeEncodeError)", r, True)
        cierto("  la salida llega entera y en UTF-8: el ✅, la ruta y el nombre",
               "✅ SELLO" in r.stdout and doc in r.stdout and quien in r.stdout and not r.stderr, r.stdout + r.stderr)
        receipts = list((repo / "docs/.stark/receipts").glob("*.json"))
        receipt = json.loads(receipts[0].read_text(encoding="utf-8")) if len(receipts) == 1 else {}
        cierto("  el receipt guarda la ruta y el nombre tal cual (la identidad de git se lee en UTF-8)",
               receipt.get("artifact") == doc and receipt.get("approved_by") == quien, str(receipt))
        cierto("  y la línea visible del documento también",
               f"> Aprobado por {quien} — " in (repo / doc).read_text(encoding="utf-8"))
        r = sello(repo, "verificar-doc", doc, env=entorno)
        cierto(f"{nombre}: verificar-doc acepta y dice quién aprobó", r.returncode == 0 and quien in r.stdout,
               r.stdout + r.stderr)
        commit_todo(repo, "diseño sellado")
        sin_sellar(repo, "v2 sin sellar")
        r = run(["git", "push", "origin", "main"], repo, env=entorno)
        salida = r.stdout + r.stderr
        cierto(f"{nombre}: verificar-push (el hook) bloquea el código sin sellar con su mensaje, no con un traceback",
               r.returncode != 0 and "❌ SELLO" in salida and "CÓDIGO sin sellar" in salida and "Traceback" not in salida,
               salida)
        r = sello(repo, "sellar-lote", "w-1", "--por", "Peña Añón de Prueba", "--tests", "echo suite", env=entorno)
        caso(f"{nombre}: sellar-lote con --por con ñ", r, True)
        contenido = git(repo, "tag", "-l", "--format=%(contents)", "stark-lote-w-1")
        cierto("  el tag guarda el nombre tal cual", "Aprobado por: Peña Añón de Prueba" in contenido, contenido)
        r = run(["git", "push", "origin", "main"], repo, env=entorno)
        cierto(f"{nombre}: el push sellado pasa y lo dice",
               r.returncode == 0 and "push verificado" in r.stdout + r.stderr, r.stdout + r.stderr)
        cierto("  y el tag llegó al remoto", en_remoto(remoto, "refs/tags/stark-lote-w-1") != "")
        (repo / "docs/.stark/config.json").write_text('{"ramas_protegidas": ["main", "año-*"]}\n', encoding="utf-8")
        commit_todo(repo, "config: protege año-*")
        sin_sellar(repo, "v3 sin sellar")
        r = run(["git", "push", "origin", "main:año-ñ"], repo, env=entorno)
        salida = r.stdout + r.stderr
        cierto(f"{nombre}: una rama protegida con ñ se reconoce (las refs que pasa git se leen en UTF-8)",
               r.returncode != 0 and "refs/heads/año-ñ" in salida and "sin sellar" in salida, salida)


def hooks_en_el_arbol(base):
    print("— Hooks versionados (core.hooksPath dentro del árbol): la herramienta nunca cae en el árbol —")
    repo, remoto = proyecto_con_remoto(base, "arbol", core_hooksPath=".githooks")
    r = sello(repo, "instalar-hook")
    caso("instalar-hook con core.hooksPath=.githooks", r, True)
    cierto("el hook va a la carpeta versionada; la copia de la herramienta, al directorio git",
           (repo / ".githooks/pre-push").is_file() and not (repo / ".githooks/stark-sello.py").exists()
           and (repo / ".git/hooks/stark-sello.py").read_text(encoding="utf-8") == SELLO_SRC)
    cierto("en el árbol solo queda el hook (antes: también stark-sello.py, ~60 KB)",
           git(repo, "status", "--porcelain", "--untracked-files=all") == "?? .githooks/pre-push")
    cierto("…y sello pide commitearlo, en una línea", "commitea .githooks/pre-push como tus demás hooks" in r.stdout,
           r.stdout)
    commit_todo(repo, "candado de stark")
    r = sello(repo, "instalar-hook")
    cierto("commiteado, reinstalar ya no pide nada", r.returncode == 0 and "Falta un paso" not in r.stdout, r.stdout)
    sin_sellar(repo, "lote 1")
    caso("el primer sellar-lote ya NO tropieza con un árbol sucio",
         sello(repo, "sellar-lote", "1", "--por", "Persona de Prueba"), True)
    caso("y el lote sellado llega a main", run(["git", "push", "-q", "origin", "main"], repo), True)
    sin_sellar(repo, "v3 sin sellar")
    r = run(["git", "push", "origin", "main"], repo)
    cierto("el hook versionado encuentra la copia con git y bloquea lo no sellado",
           r.returncode != 0 and "CÓDIGO sin sellar" in r.stdout + r.stderr, r.stdout + r.stderr)

    hook = repo / ".githooks/pre-push"
    de_otra = hook.read_text(encoding="utf-8").replace("sello.py v", "sello.py v9.", 1)
    hook.write_text(de_otra, encoding="utf-8")
    commit_todo(repo, "el hook lo commiteó alguien con otra versión de stark")
    caso("con un hook versionado de otra versión (misma plantilla), instalar-hook pasa", sello(repo, "instalar-hook"), True)
    sello(repo, "verificar-doc", "docs/doc.md")
    cierto("…y nadie lo reescribe: actualizar el plugin no ensucia el árbol de cada persona del equipo",
           hook.read_text(encoding="utf-8") == de_otra and git(repo, "status", "--porcelain") == "")

    print("— Un hook de stark con fin de línea de Windows sigue siendo de stark —")
    repo, remoto = proyecto_con_remoto(base, "crlf")
    caso("instalar-hook", sello(repo, "instalar-hook"), True)
    hook = hooks_de(repo) / "pre-push"
    limpio = hook.read_bytes()
    hook.write_bytes(limpio.replace(b"\n", b"\r\n"))
    caso("un hook propio con CRLF no se toma por ajeno ni por editado", sello(repo, "instalar-hook"), True)
    cierto("…y en el directorio git se reescribe con LF (sh no perdona el CR)", hook.read_bytes() == limpio)


def husky(base):
    print("— husky 9 (core.hooksPath=.husky/_): el candado va en .husky/pre-push, el archivo que se commitea —")
    repo, remoto = proyecto_con_remoto(base, "husky9")
    pone_husky_9(repo)
    despachador = (repo / ".husky/_/pre-push").read_text()
    r = sello(repo, "instalar-hook")
    caso("instalar-hook con husky 9 (antes: «hook ajeno», no instalaba nada)", r, True)
    hook = repo / ".husky/pre-push"
    cierto("crea .husky/pre-push y no toca el despachador de husky",
           hook.is_file() and "stark (RDD)" in hook.read_text(encoding="utf-8")
           and (repo / ".husky/_/pre-push").read_text() == despachador)
    cierto("la copia de la herramienta queda en .git/hooks/, no en .husky/",
           (repo / ".git/hooks/stark-sello.py").is_file() and not list(repo.glob(".husky/**/stark-sello.py")))
    cierto("y dice, en una línea, que se commitee como los demás hooks de husky",
           "commitea .husky/pre-push como tus demás hooks de husky" in r.stdout, r.stdout)
    caso("sellar doc (activa el candado)", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba"), True)
    commit_todo(repo, "doc sellado + candado de stark en husky")
    r = run(["git", "push", "origin", "main"], repo)
    cierto("el commit que trae el hook de stark llega a main sin pedir sello de lote: es parte del candado",
           r.returncode == 0 and "solo docs" in r.stdout + r.stderr, r.stdout + r.stderr)
    hook.write_text(hook.read_text(encoding="utf-8") + "echo colado\n", encoding="utf-8")
    commit_todo(repo, "hook editado a mano")
    r = run(["git", "push", "origin", "main"], repo)
    cierto("editado a mano ya no es el hook de stark: es código y pide sello",
           r.returncode != 0 and "CÓDIGO sin sellar" in r.stdout + r.stderr, r.stdout + r.stderr)
    git(repo, "reset", "-q", "--hard", "HEAD~1")
    sin_sellar(repo, "v2 sin sellar")
    r = run(["git", "push", "origin", "main"], repo)
    salida = r.stdout + r.stderr
    cierto("un push sin sello se rechaza, pasando por el despachador de husky",
           r.returncode != 0 and "CÓDIGO sin sellar" in salida and "husky - pre-push script failed" in salida, salida)
    caso("sellar-lote con el árbol limpio (la herramienta no está en el árbol)",
         sello(repo, "sellar-lote", "1", "--por", "Persona de Prueba"), True)
    r = run(["git", "push", "origin", "main"], repo)
    cierto("y el push sellado pasa con su tag",
           r.returncode == 0 and "push verificado" in r.stdout + r.stderr
           and en_remoto(remoto, "refs/tags/stark-lote-1") != "", r.stdout + r.stderr)

    print("— Un compañero clona el repo con .husky/pre-push commiteado y no tiene stark —")
    clon = base / "clon-husky9"
    run(["git", "clone", "-q", str(remoto), str(clon)], base)
    git(clon, "config", "user.email", "c@t")
    git(clon, "config", "user.name", "compa")
    pone_husky_9(clon)  # lo que hace su `npm install`
    (clon / "docs/nota.md").write_text("nota del compañero\n")
    commit_todo(clon, "nota")
    r = run(["git", "push", "origin", "main"], clon)
    cierto("su push NO se bloquea: el hook avisa en una línea que el candado no está instalado en ese clon",
           r.returncode == 0 and r.stderr.count("stark: el candado de sellos no está instalado en este clon") == 1
           and "/stark:init" in r.stderr and "Traceback" not in r.stderr, r.stdout + r.stderr)
    r = sello(clon, "verificar-doc", "docs/doc.md")
    cierto("cuando usa stark, el primer sellar/verificar instala la copia y lo dice en una línea",
           avisos(r) == 1 and "candado instalado en este clon" in r.stdout
           and (clon / ".git/hooks/stark-sello.py").is_file() and git(clon, "status", "--porcelain") == "", r.stdout)
    sin_sellar(clon, "código del compañero sin sellar")
    r = run(["git", "push", "origin", "main"], clon)
    cierto("y desde entonces su clon también bloquea lo no sellado",
           r.returncode != 0 and "CÓDIGO sin sellar" in r.stdout + r.stderr, r.stdout + r.stderr)

    print("— husky con un pre-push del equipo: no se pisa; la línea que da sello funciona dentro de él —")
    for version in ("9", "8"):
        repo, remoto = proyecto_con_remoto(base, f"husky{version}-ajeno")
        hook = repo / ".husky/pre-push"
        if version == "9":
            pone_husky_9(repo)
            cabecera = ""
        else:  # husky 8: core.hooksPath=.husky y cada hook carga _/husky.sh
            (repo / ".husky/_").mkdir(parents=True)
            (repo / ".husky/_/.gitignore").write_text("*")
            (repo / ".husky/_/husky.sh").write_text(HUSKY_8_SH)
            git(repo, "config", "core.hooksPath", ".husky")
            cabecera = '#!/usr/bin/env sh\n. "$(dirname -- "$0")/_/husky.sh"\n\n'
        comandos = 'echo "pruebas del equipo"\n'
        del_equipo = cabecera + comandos
        hook.write_text(del_equipo)
        hook.chmod(0o755)
        commit_todo(repo, "hook del equipo")
        r = sello(repo, "instalar-hook")
        linea = r.stdout.strip().splitlines()[-1].strip()
        cierto(f"husky {version}: el pre-push del equipo no se pisa y sello da la línea para pegar en él",
               r.returncode != 0 and hook.read_text() == del_equipo and es_la_linea(linea)
               and ".husky/pre-push" in r.stdout, r.stdout)
        hook.write_text(cabecera + linea + "\n" + comandos)
        r = sello(repo, "instalar-hook")
        cierto(f"husky {version}: pegada la línea, instalar-hook lo reconoce (y con pegarla bastaba: la copia ya estaba)",
               r.returncode == 0 and "ya llama al candado de stark" in r.stdout
               and (repo / ".git/hooks/stark-sello.py").is_file(), r.stdout)
        commit_todo(repo, "el hook del equipo llama al candado")
        caso("  sellar doc", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba"), True)
        commit_todo(repo, "doc sellado")
        sin_sellar(repo, "v2 sin sellar")
        r = run(["git", "push", "origin", "main"], repo)
        salida = r.stdout + r.stderr
        cierto(f"husky {version}: la línea propaga el rechazo: lo que sigue en el hook del equipo ya no corre",
               r.returncode != 0 and "CÓDIGO sin sellar" in salida and "pruebas del equipo" not in salida, salida)
        caso("  sellar-lote", sello(repo, "sellar-lote", "1", "--por", "Persona de Prueba"), True)
        r = run(["git", "push", "origin", "main"], repo)
        cierto(f"husky {version}: sellado, pasa, y el hook del equipo corre después",
               r.returncode == 0 and "push verificado" in r.stdout + r.stderr
               and "pruebas del equipo" in r.stdout + r.stderr, r.stdout + r.stderr)


def linea_en_hook_ajeno(base):
    print("— Hook pre-push ajeno fuera de husky: la misma línea, y un clon sin la copia no se bloquea —")
    repo, remoto = proyecto_con_remoto(base, "ajeno-linea")
    hook = hooks_de(repo) / "pre-push"
    hook.parent.mkdir(parents=True, exist_ok=True)
    # Como el de git-lfs (`git lfs pre-push "$@"`), este hook LEE la entrada: las refs que pasa git.
    del_equipo = 'cat > "$(git rev-parse --git-dir)/refs-que-vio-el-equipo"\necho "hook del equipo" >&2\n'
    visto = repo / ".git/refs-que-vio-el-equipo"
    hook.write_text("#!/bin/sh\n" + del_equipo)
    hook.chmod(0o755)
    r = sello(repo, "instalar-hook")
    linea = r.stdout.strip().splitlines()[-1].strip()
    caso("instalar-hook se rehúsa a pisarlo", r, False)
    caso("sellar doc", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba"), True)
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("con sellos y el hook ajeno sin integrar: UNA línea lo recuerda, sin repetir el aviso largo ni tocar el hook",
           avisos(r) == 1 and "SIN candado pre-push" in r.stdout and "stark_refs" not in r.stdout
           and "stark" not in hook.read_text(), r.stdout)
    hook.write_text("#!/bin/sh\n" + linea + "\n" + del_equipo)
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("pegada la línea, el recordatorio desaparece", avisos(r) == 0, r.stdout)
    commit_todo(repo, "doc sellado")
    sin_sellar(repo, "v2 sin sellar")
    r = run(["git", "push", "origin", "main"], repo)
    salida = r.stdout + r.stderr
    cierto("la línea propaga el rechazo del candado: lo que sigue en el hook del equipo ya no corre",
           r.returncode != 0 and "CÓDIGO sin sellar" in salida and "hook del equipo" not in salida
           and not visto.exists(), salida)
    caso("sellar-lote", sello(repo, "sellar-lote", "1", "--por", "Persona de Prueba"), True)
    temporales = base / "tmp-del-hook"
    temporales.mkdir()
    r = run(["git", "push", "origin", "main"], repo, env={"TMPDIR": str(temporales)})
    cierto("sellado, pasa: corre el candado y después el hook del equipo",
           r.returncode == 0 and "push verificado" in r.stdout + r.stderr and "hook del equipo" in r.stderr,
           r.stdout + r.stderr)
    cierto("…que sigue recibiendo las refs del push (la línea no se come la entrada: git-lfs la necesita)",
           visto.is_file() and "refs/heads/main" in visto.read_text(), visto.read_text() if visto.is_file() else "")
    cierto("…y no deja temporales", list(temporales.iterdir()) == [])
    copia = hooks_de(repo) / "stark-sello.py"
    copia.write_text(SELLO_SRC.replace('VERSION = "', 'VERSION = "0.0.', 1), encoding="utf-8")
    sello(repo, "verificar-doc", "docs/doc.md")
    cierto("la copia que ejecuta esa línea también se pone al día sola",
           copia.read_text(encoding="utf-8") == SELLO_SRC)
    copia.unlink()
    (repo / "docs/nota.md").write_text("nota\n")
    commit_todo(repo, "nota")
    visto.unlink()
    r = run(["git", "push", "origin", "main"], repo)
    cierto("en un clon sin la copia, la línea no bloquea (el hook del equipo corre igual, con sus refs)",
           r.returncode == 0 and "hook del equipo" in r.stderr and "Traceback" not in r.stderr
           and visto.is_file() and "refs/heads/main" in visto.read_text(), r.stdout + r.stderr)


def migracion_desde_053(base):
    print("— Proyectos iniciados con sello.py 0.5.3 migran solos, con cualquier sellar/verificar —")
    vieja = re.sub(r'^VERSION = "[^"]+"', 'VERSION = "0.5.3"', SELLO_SRC, 1, re.M) + "\n# la copia que dejó la 0.5.3\n"

    def como_la_053(carpeta):
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "pre-push").write_text(HOOK_053, encoding="utf-8")
        (carpeta / "pre-push").chmod(0o755)
        (carpeta / "stark-sello.py").write_text(vieja, encoding="utf-8")

    def sellado(nombre, **config):
        repo, remoto = proyecto_con_remoto(base, nombre, **config)
        caso("sellar doc", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba"), True)
        commit_todo(repo, "doc sellado")
        return repo

    repo = sellado("migra-git")
    hooks = hooks_de(repo)
    como_la_053(hooks)
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("hook de la 0.5.3 en .git/hooks: se reconoce como propio y se reemplaza, con una línea de aviso",
           avisos(r) == 1 and "candado de este repo actualizado a sello.py v" in r.stdout
           and "--git-common-dir" in (hooks / "pre-push").read_text(encoding="utf-8")
           and 'dirname "$0"' not in (hooks / "pre-push").read_text(encoding="utf-8")
           and (hooks / "stark-sello.py").read_text(encoding="utf-8") == SELLO_SRC, r.stdout)
    sin_sellar(repo, "v2 sin sellar")
    caso("y sigue bloqueando lo no sellado", run(["git", "push", "-q", "origin", "main"], repo), False)

    repo = sellado("migra-arbol", core_hooksPath=".githooks")
    como_la_053(repo / ".githooks")  # sin trackear: así lo dejaba instalar-hook
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("hook de la 0.5.3 DENTRO del árbol: el mantenimiento no toca nada del árbol, solo avisa en una línea",
           (repo / ".githooks/pre-push").read_text(encoding="utf-8") == HOOK_053
           and (repo / ".githooks/stark-sello.py").is_file() and avisos(r) == 1
           and "el hook versionado .githooks/pre-push es de una versión anterior" in r.stdout
           and "`instalar-hook`" in r.stdout, r.stdout)
    caso("…con instalar-hook se pone al día", sello(repo, "instalar-hook"), True)
    cierto("…la copia vieja sin trackear se quita, y la nueva vive en el directorio git",
           not (repo / ".githooks/stark-sello.py").exists()
           and (repo / ".git/hooks/stark-sello.py").read_text(encoding="utf-8") == SELLO_SRC
           and "--git-common-dir" in (repo / ".githooks/pre-push").read_text(encoding="utf-8"))

    repo = sellado("migra-versionado", core_hooksPath=".githooks")
    como_la_053(repo / ".githooks")
    commit_todo(repo, "hooks versionados (con la copia de la herramienta dentro)")
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("hook de la 0.5.3 TRACKEADO: el mantenimiento avisa y deja el árbol limpio",
           avisos(r) == 1 and "es de una versión anterior" in r.stdout and git(repo, "status", "--porcelain") == "", r.stdout)
    (repo / "app.py").write_text("v2\n")
    commit_todo(repo, "v2")
    caso("…así que sellar el lote no tropieza con un árbol que ensució la herramienta",
         sello(repo, "sellar-lote", "m1", "--por", "Persona de Prueba"), True)
    r = sello(repo, "instalar-hook")
    cierto("instalar-hook lo pone al día y dice los dos pasos que quedan: retirar la copia trackeada y commitear el hook",
           r.returncode == 0 and (repo / ".githooks/stark-sello.py").is_file()
           and "git rm .githooks/stark-sello.py" in r.stdout and "commitea .githooks/pre-push" in r.stdout, r.stdout)
    git(repo, "rm", "-q", ".githooks/stark-sello.py")
    commit_todo(repo, "candado de stark al día")
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("hecho eso, ni avisos ni árbol sucio", avisos(r) == 0 and git(repo, "status", "--porcelain") == "", r.stdout)
    sin_sellar(repo, "v2 sin sellar")
    r = run(["git", "push", "origin", "main"], repo)
    cierto("y el hook migrado bloquea lo no sellado", r.returncode != 0 and "CÓDIGO sin sellar" in r.stdout + r.stderr,
           r.stdout + r.stderr)


def hooks_compartidos(base):
    print("— core.hooksPath GLOBAL: la carpeta de hooks de TODOS los repos de la persona no se toca —")
    casa = base / "casa"
    compartida = casa / "hooks de todos"
    compartida.mkdir(parents=True)
    (casa / ".gitconfig").write_text(f'[core]\n\thooksPath = "{compartida.as_posix()}"\n', encoding="utf-8")
    entorno = {"HOME": str(casa), "XDG_CONFIG_HOME": str(casa / ".config"), "GIT_CONFIG_GLOBAL": str(casa / ".gitconfig")}
    repo, remoto = proyecto_con_remoto(base, "global")
    r = sello(repo, "instalar-hook", env=entorno)
    caso("instalar-hook no instala (antes: escribía ahí y el candado corría en todos los repos)", r, False)
    cierto("…no escribió nada en la carpeta compartida", list(compartida.iterdir()) == [])
    orden = re.search(r'git config --local core\.hooksPath "([^"]+)"', r.stdout)
    cierto("explica qué pasa en dos líneas y da, en una, la opción para este repo",
           "COMPARTIDA por todos tus repos" in r.stdout and len(r.stdout.strip().splitlines()) == 3
           and "dejarán de correr aquí" in r.stdout
           and orden is not None and r.stdout.strip().splitlines()[-1].endswith(orden.group(0)), r.stdout)
    cierto("…sin ejecutarla por la persona",
           run(["git", "config", "--local", "--get", "core.hooksPath"], repo).returncode != 0)
    caso("sellar doc", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba", env=entorno), True)
    r = sello(repo, "verificar-doc", "docs/doc.md", env=entorno)
    cierto("el mantenimiento tampoco escribe ahí: con sellos, lo recuerda en UNA línea",
           list(compartida.iterdir()) == [] and avisos(r) == 1 and "SIN candado pre-push" in r.stdout, r.stdout)
    git(repo, "config", "--local", "core.hooksPath", orden.group(1) if orden else "")
    r = sello(repo, "verificar-doc", "docs/doc.md", env=entorno)
    cierto("si la persona corre esa línea, el siguiente sellar/verificar instala el candado de este repo",
           avisos(r) == 1 and "reinstalado" in r.stdout and (repo / ".git/hooks/pre-push").is_file()
           and (repo / ".git/hooks/stark-sello.py").is_file() and list(compartida.iterdir()) == [], r.stdout)
    commit_todo(repo, "doc sellado")
    sin_sellar(repo, "v2 sin sellar")
    r = run(["git", "push", "origin", "main"], repo, env=entorno)
    cierto("y ese candado bloquea lo no sellado", r.returncode != 0 and "CÓDIGO sin sellar" in r.stdout + r.stderr,
           r.stdout + r.stderr)

    repo, remoto = proyecto_con_remoto(base, "global-viejo")
    (compartida / "pre-push").write_text(HOOK_053, encoding="utf-8")
    (compartida / "stark-sello.py").write_text("# la copia que dejó ahí la 0.5.3\n")
    r = sello(repo, "instalar-hook", env=entorno)
    cierto("si una versión anterior de stark ya dejó su hook en la carpeta compartida: lo dice y no lo toca",
           r.returncode != 0 and "Una versión anterior de stark" in r.stdout
           and (compartida / "pre-push").read_text(encoding="utf-8") == HOOK_053
           and (compartida / "stark-sello.py").read_text() == "# la copia que dejó ahí la 0.5.3\n", r.stdout)
    sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba", env=entorno)
    sello(repo, "verificar-doc", "docs/doc.md", env=entorno)
    cierto("el mantenimiento tampoco",
           (compartida / "pre-push").read_text(encoding="utf-8") == HOOK_053
           and (compartida / "stark-sello.py").read_text() == "# la copia que dejó ahí la 0.5.3\n")


def candado_ausente(base):
    print("— El repo tiene sellos y le falta el candado: se reinstala solo y lo dice en una línea —")
    repo, remoto = proyecto_con_remoto(base, "ausente")
    hooks = hooks_de(repo)
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("sin sellos no se instala nada ni se avisa", not (hooks / "pre-push").exists() and avisos(r) == 0, r.stdout)
    caso("primer sello del repo", sello(repo, "sellar-doc", "docs/doc.md", "--por", "Persona de Prueba"), True)
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("con sellos y sin hook (antes: silencio), el siguiente sellar/verificar lo instala",
           (hooks / "pre-push").is_file() and (hooks / "stark-sello.py").read_text(encoding="utf-8") == SELLO_SRC)
    cierto("…y lo dice en UNA línea", avisos(r) == 1 and "le faltaba el candado pre-push: reinstalado en" in r.stdout
           and r.returncode == 0, r.stdout)
    cierto("la siguiente ejecución ya no dice nada", avisos(sello(repo, "verificar-doc", "docs/doc.md")) == 0)
    commit_todo(repo, "doc sellado")
    sin_sellar(repo, "v2 sin sellar")
    caso("el candado reinstalado bloquea lo no sellado", run(["git", "push", "-q", "origin", "main"], repo), False)
    (hooks / "pre-push").unlink()
    r = sello(repo, "sellar-lote", "1", "--por", "Persona de Prueba")
    cierto("alguien borra el hook: sellar-lote lo repone (una línea) y sella igual",
           r.returncode == 0 and avisos(r) == 1 and "reinstalado" in r.stdout and (hooks / "pre-push").is_file(), r.stdout)
    caso("y el lote sellado pasa", run(["git", "push", "-q", "origin", "main"], repo), True)

    print("— La copia falta (un clon nuevo, o alguien la borró): el hook avisa y no bloquea; stark la repone —")
    (hooks / "stark-sello.py").unlink()
    (repo / "docs/nota.md").write_text("nota\n")
    commit_todo(repo, "nota")
    r = run(["git", "push", "origin", "main"], repo)
    cierto("sin la copia, el hook de stark no bloquea: avisa en una línea cómo instalar el candado",
           r.returncode == 0 and "stark: el candado de sellos no está instalado en este clon" in r.stderr
           and "/stark:init" in r.stderr, r.stdout + r.stderr)
    r = sello(repo, "verificar-doc", "docs/doc.md")
    cierto("y el siguiente sellar/verificar la repone, con una línea",
           avisos(r) == 1 and (hooks / "stark-sello.py").read_text(encoding="utf-8") == SELLO_SRC, r.stdout)


def ayuda_del_cli(base):
    print("— La ayuda del CLI cabe en una pantalla; --version —")
    r = sello(base, "--help")
    caso("--help", r, True)
    lineas = r.stdout.splitlines()
    cierto("cabe en una pantalla (≤ 40 líneas, antes 103) y no vuelca la documentación interna",
           0 < len(lineas) <= 40 and "Cadena de aprobación" not in r.stdout and max(len(l) for l in lineas) <= 110,
           f"{len(lineas)} líneas")
    comandos = ("sellar-doc", "verificar-doc", "sellar-lote", "verificar-push", "verificar-rango", "instalar-hook",
                "instalar-ci")
    cierto("cada comando sale con su línea de ayuda",
           all(re.search(rf"^\s+{c}\s{{2,}}\S", r.stdout, re.M) for c in comandos), r.stdout)
    version = re.search(r'^VERSION = "([^"]+)"', SELLO_SRC, re.M).group(1)
    r = sello(base, "--version")
    cierto("--version dice la versión y sale en 0 (antes: error de uso)",
           r.returncode == 0 and r.stdout.strip() == f"sello.py {version}", r.stdout + r.stderr)
    opciones = {
        "sellar-doc": ("artefacto", "--por", "--re-sellar"), "verificar-doc": ("artefacto",),
        "sellar-lote": ("id", "--por", "--invariantes", "--tests"), "verificar-push": ("--remoto", "--url"),
        "verificar-rango": ("base", "head"), "instalar-hook": (), "instalar-ci": (),
    }
    for comando, esperadas in opciones.items():
        r = sello(base, comando, "--help")
        mudas = [o for o in esperadas if not re.search(rf"^  {re.escape(o)}(?: [A-Z]+)?\s{{2,}}\S", r.stdout, re.M)]
        cierto(f"{comando} --help explica cada argumento y opción", r.returncode == 0 and not mudas, f"{mudas}\n{r.stdout}")
    r = sello(base, "sellar-lote", "--help")
    cierto("--invariantes dice que es declarativo", "sello no las ejecuta" in " ".join(r.stdout.split()), r.stdout)


def untracked_oculto(base):
    print("— Config local no debilita el sello (P2-02) —")
    repo = nuevo_repo(base, "proyecto-unt", status_showUntrackedFiles="no")
    (repo / "x.txt").write_text("x\n")
    commit_todo(repo, "inicial")
    (repo / "oculto.txt").write_text("secreto\n")
    caso("status.showUntrackedFiles=no no oculta untracked a sellar-lote",
         sello(repo, "sellar-lote", "u1", "--por", "Gabriela"), False)


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    base = Path(tempfile.mkdtemp(prefix="stark-rdd-"))
    global HERRAMIENTA
    HERRAMIENTA = base / "plugin" / "scripts" / "sello.py"
    HERRAMIENTA.parent.mkdir(parents=True)
    HERRAMIENTA.write_text(SELLO_SRC, encoding="utf-8")
    try:
        flujo_principal(base)
        copia_autonoma(base)
        hook_portable(base)
        hooks_path(base)
        hook_ajeno(base)
        hooks_en_el_arbol(base)
        husky(base)
        linea_en_hook_ajeno(base)
        migracion_desde_053(base)
        hooks_compartidos(base)
        candado_ausente(base)
        codificacion_de_windows(base)
        ayuda_del_cli(base)
        untracked_oculto(base)
        candado_secretos(base)
        fugas_realistas(base)
        cadena_y_evidencia(base)
        cobertura_de_requisitos(base)
        evidencia_por_criterio(base)
        identidad(base)
        ramas_de_trabajo(base)
        cualquier_ref(base)
        merge_y_fecha(base)
        rama_principal_sin_candado(base)
        rama_de_trabajo_no_excusa(base)
        muchas_refs_nuevas(base)
        despues_de_sellar(base)
        verificacion_en_ci(base)
        guardia(base)
        repos_de_evals(base)
        sha256_repo(base)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print()
    if FALLOS:
        print(f"❌ test_sello.py: {len(FALLOS)} caso(s) fallaron")
        for f in FALLOS:
            print(f"  - {f}")
        sys.exit(1)
    print("✅ test_sello.py: todos los escenarios RDD (incluidos los probes de la auditoría) en verde.")


if __name__ == "__main__":
    main()
