---
description: Fase 4 · Diseño técnico. Enruta a arquitecto (nuevo/reingeniería) o delta (mantenimiento).
argument-hint: "[slug-feature en mantenimiento]"
---

Lee `${CLAUDE_PLUGIN_ROOT}/docs/documentacion/PRINCIPIOS.md` y aplica sus reglas como restricciones duras antes de actuar.

Pre-condición: el requirements de esta fase debe estar aprobado. Verifícalo: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sello.py" verificar-doc <ruta-del-requirements>` — comprueba que el contenido actual coincide (sha256) con la versión aprobada.

- **Pasa** → sigue.
- **Falla porque nunca se selló** (no tiene receipt) → que el humano haya invocado esta fase ES su aprobación del requirements: séllalo ahora (`sellar-doc <ruta-del-requirements>`, sin `--re-sellar`), commitea documento y receipt, y sigue. Claude Code le pedirá confirmar el sellado — ese clic es su firma; si no confirma, detente.
- **Falla por cualquier otro motivo** (el documento cambió después de aprobarse, o **cadena rota**: se aprobó sobre un documento que luego se re-aprobó) → detente: avanzar NO re-aprueba. Muéstrale el motivo; se revisa y se re-sella con `--re-sellar` solo cuando el humano pida explícitamente re-aprobarlo.

Si el requirements vigente fue LIGERO (modo prototipo), tampoco basta: complétalo a full con `/stark:requirements`, re-apruébalo y re-séllalo antes de diseñar — una spec deliberadamente incompleta no pasa a construcción.

Si el requirements va por **ruta corta** (`> Ruta: corta`), esta fase no aplica — el documento único ya trae el encaje de diseño y las tasks: dilo y detente; el siguiente paso es `/stark:build <slug>`. Subir la ruta a completa se pide en el gate de requirements.

Enruta según el caso de uso:

- NUEVO / REINGENIERÍA → Use the disenador-arquitecto subagent to produce `docs/design.md`.
- MANTENIMIENTO → Use the disenador-delta-mantenimiento subagent to produce `docs/features/$ARGUMENTS/design.md`, diseñando solo el delta sobre la arquitectura heredada e inmutable.

Si el agente devuelve preguntas, muéstraselas al humano tal cual, numeradas, y espera su respuesta. Con ella —o con los cambios que pida al revisar el documento— **reanuda a ese mismo agente**: no lances uno nuevo, perdería lo ya leído.

El campo `delivery_strategy` del Overview del design (`vertical` por defecto | `layered`) gobierna cómo se descompondrá en la Fase 5; déjalo explícito. Aplica solo a construcción (nuevo/reingeniería): en mantenimiento el orden es siempre por riesgo de regresión y el design delta no lo declara.

Gate humano: nada avanza sin la aprobación del design producido. Preséntalo y dile al humano cómo se aprueba: **invocando la fase siguiente** (`/stark:tasks`) — avanzar es aprobar — o diciéndolo ahora. Si lo aprueba ahora, sella el documento: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sello.py" sellar-doc <ruta-del-design>` — queda a nombre de su identidad de git (si sello avisa que esa identidad es la de un agente, pregúntale su nombre una vez y pásalo con `--por "<nombre>"`). Claude Code le pedirá confirmar el sellado: **ese clic es su firma** — no pidas además un "apruebo" por escrito, y nunca selles por iniciativa propia. El sello estampa `> Aprobado por ...` en el header y genera el receipt (sha256 del contenido aprobado) en `docs/.stark/receipts/` — commitea documento y receipt juntos. El receipt queda encadenado al requirements vigente: si este se re-aprueba después, el design deja de verificar hasta revisarlo. Sin receipt válido, el documento no cuenta como aprobado.
