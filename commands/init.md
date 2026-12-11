---
description: Fase 1 · Arranca un proyecto stark - detecta el caso de uso y enruta el flujo. Genera el sustrato en reingeniería y mantenimiento.
argument-hint: "[nuevo|reingenieria|mantenimiento|prototipo]"
---

Lee `${CLAUDE_PLUGIN_ROOT}/docs/documentacion/PRINCIPIOS.md` y aplica sus reglas como restricciones duras durante toda la fase.

Este comando arranca un proyecto stark (fase 1: init). NO produce specs: orquesta el setup y deja claro el siguiente paso. Un único comando cubre los 4 casos de uso — no hay comandos duplicados por pipeline.

## 1. Determina el caso de uso

Tómalo de `$ARGUMENTS`. Si viene vacío o ambiguo, pregunta al humano cuál aplica:

- **nuevo** — proyecto desde cero, sin código previo.
- **reingenieria** — existe código vivo que se va a reescribir.
- **mantenimiento** — código en producción al que se le agrega una feature sin romperlo.
- **prototipo** — mockup interactivo rápido para validar, sin construir el sistema completo.

## 2. Explica la secuencia del caso elegido

Muestra la secuencia stark del caso ([ ] = opcional) y cuál comando sigue:

| Caso | Secuencia |
|------|-----------|
| nuevo | init → requirements → [prototype] → design → tasks → build |
| reingeniería | init (+sustrato) → requirements → [prototype] → design → tasks → build |
| mantenimiento | init (+sustrato) → requirements (delta) → [prototype] → design (delta) → tasks (riesgo) → build |
| prototipo | init → requirements (ligero) → prototype (paras ahí o sigues) |

## 3. Ejecuta el setup del caso

- **NUEVO** → asegura que exista `docs/inputs/`. Indícale **explícitamente al humano** que el siguiente paso es suyo: debe colocar su material de levantamiento (transcripciones, notas, entrevistas, imágenes, PDFs) dentro de `docs/inputs/` **antes** de correr `/stark:requirements`, porque sin material el analista no tiene de dónde partir. Avísale también que `docs/inputs/` se commitea: si el material trae datos personales o confidenciales del cliente, que lo anonimice, mantenga el repo privado o agregue `docs/inputs/` a su `.gitignore` antes del primer commit. Siguiente: el humano llena `docs/inputs/` y luego invoca `/stark:requirements`.

- **REINGENIERÍA** → genera el sustrato sobre el código vivo: corre la skill `onboarding` (produce `docs/CLAUDE.md` y `docs/BIG_PICTURE.md`) y la skill `reglas-negocio` (produce `docs/REGLAS_DE_NEGOCIO.md`). Indícale **explícitamente al humano** que, si tiene material de arqueología previa, lo coloque en `docs/analysis/` antes de requirements. Siguiente: `/stark:requirements`.

- **MANTENIMIENTO** → genera el sustrato (skills `onboarding` + `reglas-negocio`). Pregunta al humano el **slug del feature** (kebab-case, ej. `exportar-reportes-pdf` — `$ARGUMENTS` es el caso de uso, NO el slug); si lo da, crea `docs/features/<slug>/intent.md` desde `${CLAUDE_PLUGIN_ROOT}/templates/intent.md`; si aún no tiene feature en mente, no insistas. Siguiente, a su elección: llenar el `intent.md` y luego `/stark:requirements <slug>`, o describir el cambio directo en el comando: `/stark:requirements <slug> <descripción>`.

- **PROTOTIPO** → indícale al humano que el siguiente paso es `/stark:requirements` en modo ligero (lo mínimo para inferir pantallas y flujos); con ese requirements aprobado, sigue `/stark:prototype`.

En cualquier caso: si el repo git ya existe, instala el candado RDD — `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sello.py" instalar-hook` (hook pre-push: bloquea código sin sellar en la rama principal y credenciales en cualquier rama). Si además el remoto `origin` es de GitHub, instala la verificación en el servidor — `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sello.py" instalar-ci` — y commitea los dos archivos que deja en `.github/`: en cada pull request, GitHub Actions comprueba lo mismo que el hook, también si alguien empujó sin él. Dile al humano en una línea qué instalaste; si `sello.py` deja un paso pendiente (una línea para pegar en su hook, una orden de git, un commit), muéstraselo tal cual. Si aún no hay repo git (caso nuevo antes de `git init`), indícale que lo corra después del primer `git init`.

## 4. Ofrece la constitución del proyecto

Si no existe `CONSTITUTION.md` en la raíz, ofrécele al humano crearlo desde `${CLAUDE_PLUGIN_ROOT}/templates/CONSTITUTION.md`: ahí fija stack (construcción), patrones, vetos, estándares de código y umbrales de calidad que los agentes tratarán como restricciones duras. Es opcional — si dice que no, sigue sin insistir. NO lo llenes tú: cópialo y deja que el humano decida su contenido.

## 5. Cierra

Confirma qué se generó y enuncia explícitamente el siguiente comando a invocar.
