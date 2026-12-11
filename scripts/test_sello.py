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
verificar-rango), el guardia del plugin (el agente no se aprueba solo) y los
repos de partida de las pruebas de agentes (evals/).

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
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SELLO_SRC = (RAIZ / "scripts/sello.py").read_text(encoding="utf-8")
# La herramienta se ejecuta desde FUERA de los repos de prueba, como el plugin
# instalado en la caché de Claude Code (${CLAUDE_PLUGIN_ROOT}/scripts/sello.py).
HERRAMIENTA = None
FALLOS = []


def run(args, cwd, stdin=""):
    return subprocess.run(args, cwd=cwd, input=stdin, capture_output=True, text=True)


def git(repo, *args):
    r = run(["git", *args], repo)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} falló: {r.stderr.strip()}")
    return r.stdout.strip()


def sello(repo, *args, herramienta=None):
    return run([sys.executable, str(herramienta or HERRAMIENTA), *args], repo)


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
    caso("hook ajeno: instalar-hook se rehúsa", sello(repo, "instalar-hook"), False)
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
    ]
    for desc, archivo, contenido in fugas:
        empuja(f"fuga bloqueada: {desc}", archivo, contenido, False)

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
    ]
    for desc, archivo, contenido in inocuos:
        empuja(f"sin falso positivo: {desc}", archivo, contenido, True)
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

    caso("instalar-ci deja workflow y copia", sello(repo, "instalar-ci"), True)
    flujo = repo / ".github/workflows/stark-sellos.yml"
    copia = repo / ".github/stark-sello.py"
    cierto("el workflow solo lee el repo y corre la copia",
           "contents: read" in flujo.read_text() and ".github/stark-sello.py verificar-rango" in flujo.read_text())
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

    bash("sellar-doc pide confirmación humana", 'python3 "/plugin/scripts/sello.py" sellar-doc docs/requirements.md', True)
    bash("sellar-lote también", "python3 /plugin/scripts/sello.py sellar-lote 3 --tests 'npm test'", True)
    bash("y con la copia del hook", "python3 .git/hooks/stark-sello.py sellar-doc docs/design.md --re-sellar", True)
    bash("y con la ruta en una variable", 'S=/plugin/scripts/sello.py; python3 "$S" sellar-lote 4', True)
    bash("verificar-doc no pregunta", 'python3 "/plugin/scripts/sello.py" verificar-doc docs/requirements.md', False)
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
    (hooks / "stark-sello.py").write_text(SELLO_SRC)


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


def untracked_oculto(base):
    print("— Config local no debilita el sello (P2-02) —")
    repo = nuevo_repo(base, "proyecto-unt", status_showUntrackedFiles="no")
    (repo / "x.txt").write_text("x\n")
    commit_todo(repo, "inicial")
    (repo / "oculto.txt").write_text("secreto\n")
    caso("status.showUntrackedFiles=no no oculta untracked a sellar-lote",
         sello(repo, "sellar-lote", "u1", "--por", "Gabriela"), False)


def main():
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
        untracked_oculto(base)
        candado_secretos(base)
        fugas_realistas(base)
        cadena_y_evidencia(base)
        identidad(base)
        ramas_de_trabajo(base)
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
