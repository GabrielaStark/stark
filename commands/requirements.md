---
description: Fase 2 · Levanta los requirements (specs). Enruta al analista correcto según el caso de uso.
argument-hint: "[slug-feature en mantenimiento] [descripción del cambio]"
---

Lee `${CLAUDE_PLUGIN_ROOT}/docs/documentacion/PRINCIPIOS.md` y aplica sus reglas como restricciones duras antes de actuar.

Determina el caso de uso y enruta:

- NUEVO → Use the analista-entrevistas subagent to produce `docs/requirements.md`.
- REINGENIERÍA → Use the arqueologo-codigo subagent to produce `docs/requirements.md`.
- MANTENIMIENTO → `$ARGUMENTS` trae el slug del feature (su primera palabra) y, si el humano la escribió, la descripción del cambio (el resto). Si `docs/features/<slug>/intent.md` no existe y hay descripción, créalo tú con Write (no desde la shell, que puede alterar el texto), con esas palabras **textuales** bajo `## Qué queremos` — no las completes ni las interpretes: lo que falte lo pregunta el analista; si no existe y no hay descripción, pídesela. Un `intent.md` que sigue siendo la plantilla sin llenar (su `## Qué queremos` aún trae el texto entre corchetes) cuenta como inexistente cuando hay descripción: reemplázalo. Luego: Use the analista-feature-mantenimiento subagent to produce `docs/features/<slug>/requirements.md`, con delta, Surface of Contact e Invariantes Preservadas.
- PROTOTIPO (standalone) → Use the analista-entrevistas subagent to produce `docs/requirements.md` en modo LIGERO: solo lo mínimo para inferir pantallas y flujos (User Stories + criterios EARS esenciales), sin exhaustividad de NFRs ni casos borde. Si después se decide construir, el requirements se completa con una pasada normal.

Si el agente devuelve preguntas, muéstraselas al humano tal cual, numeradas, y espera su respuesta. Con ella —o con los cambios que pida al revisar el documento— **reanuda a ese mismo agente**: no lances uno nuevo, perdería lo ya leído.

Gate humano: nada avanza sin la aprobación del requirements producido. Preséntalo y dile al humano cómo se aprueba: **invocando la fase siguiente** (`/stark:prototype` o `/stark:design`; si el documento quedó en **ruta corta**, directo `/stark:build <slug>`) — avanzar es aprobar — o diciéndolo ahora. Si lo aprueba ahora, sella el documento: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sello.py" sellar-doc <ruta-del-requirements>` — queda a nombre de su identidad de git (si sello avisa que esa identidad es la de un agente, pregúntale su nombre una vez y pásalo con `--por "<nombre>"`). Claude Code le pedirá confirmar el sellado: **ese clic es su firma** — no pidas además un "apruebo" por escrito, y nunca selles por iniciativa propia. El sello estampa `> Aprobado por ...` en el header y genera el receipt (sha256 del contenido aprobado) en `docs/.stark/receipts/` — commitea documento y receipt juntos. Si el documento ya tenía receipt (válvula de retorno, corrección re-aprobada), avanzar no basta: agrega `--re-sellar` solo cuando el humano pida explícitamente re-aprobarlo. Sin receipt válido, el documento no cuenta como aprobado.
