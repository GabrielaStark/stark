---
description: Fase 5 · Descompone el design en tareas ejecutables. Vertical slices (construcción) o por riesgo (mantenimiento).
argument-hint: "[slug-feature en mantenimiento]"
---

Lee `${CLAUDE_PLUGIN_ROOT}/docs/documentacion/PRINCIPIOS.md` y aplica sus reglas como restricciones duras.

En **ruta corta** de mantenimiento (`> Ruta: corta` en el requirements) esta fase no aplica — las tasks viven en el documento único: dilo y detente; el siguiente paso es `/stark:build <slug>`.

Pre-condición: el design debe estar aprobado. Verifícalo: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sello.py" verificar-doc <ruta-del-design>`.

- **Pasa** → sigue.
- **Falla porque nunca se selló** (no tiene receipt) → que el humano haya invocado esta fase ES su aprobación del design: séllalo ahora (`sellar-doc <ruta-del-design>`, sin `--re-sellar`), commitea documento y receipt, y sigue. Claude Code le pedirá confirmar el sellado — ese clic es su firma; si no confirma, detente.
- **Falla por cualquier otro motivo** (el documento cambió después de aprobarse, o **cadena rota**: se aprobó sobre un documento que luego se re-aprobó) → detente: avanzar NO re-aprueba. Muéstrale el motivo; se revisa y se re-sella con `--re-sellar` solo cuando el humano pida explícitamente re-aprobarlo.

Enruta según el caso de uso:

- **NUEVO / REINGENIERÍA** → Use the descompositor-tareas subagent to produce `docs/tasks.md`. Estructura en rebanadas verticales: `## 0. Walking Skeleton` seguido de `## Slice N`, salvo que el design declare `delivery_strategy: layered`.

- **MANTENIMIENTO** → Use the descompositor-riesgo-mantenimiento subagent to produce `docs/features/$ARGUMENTS/tasks.md`. Ordena por riesgo de regresión: Regression Shield primero, No-Regression Validation al final.

Si el agente devuelve preguntas, muéstraselas al humano tal cual, numeradas, y espera su respuesta. Con ella —o con los cambios que pida al revisar el documento— **reanuda a ese mismo agente**: no lances uno nuevo, perdería lo ya leído.

Cobertura: `sellar-doc` no sella un `tasks.md` que deje un criterio del requirements sin tarea o sin tarea de pruebas; el plugin se lo avisa al agente antes de que termine, así que el plan ya llega completo. Si el agente reporta un hueco que no resolvió, o el sellado se niega por cobertura, reanuda a ese mismo agente con el mensaje y vuelve a presentar el plan — no se sella lo que el humano no vio. Si el plan declara algo `_Sin cubrir:`, díselo al presentarlo: dejar un criterio fuera lo decide el humano, no el agente.

Gate humano: nada avanza sin la aprobación del tasks producido. Preséntalo y dile al humano cómo se aprueba: **invocando la fase siguiente** (`/stark:build`) — avanzar es aprobar — o diciéndolo ahora. Si lo aprueba ahora, sella el documento: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sello.py" sellar-doc <ruta-del-tasks>` — queda a nombre de su identidad de git (si sello avisa que esa identidad es la de un agente, pregúntale su nombre una vez y pásalo con `--por "<nombre>"`). Claude Code le pedirá confirmar el sellado: **ese clic es su firma** — no pidas además un "apruebo" por escrito, y nunca selles por iniciativa propia. El sello estampa `> Aprobado por ...` en el header y genera el receipt (sha256 del contenido aprobado) en `docs/.stark/receipts/` — commitea documento y receipt juntos. El receipt queda encadenado al design y al requirements vigentes: si alguno se re-aprueba después, este plan deja de verificar hasta revisarlo. Sin receipt válido, el documento no cuenta como aprobado.
