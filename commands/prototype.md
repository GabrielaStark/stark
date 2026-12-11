---
description: Fase 3 · Prototipo visual para validar la UI con el cliente. Standalone o como fase del flujo.
argument-hint: "[slug-feature en mantenimiento]"
---

Lee `${CLAUDE_PLUGIN_ROOT}/docs/documentacion/PRINCIPIOS.md` y aplica sus reglas como restricciones duras: especifica todo, construye lo mínimo; cada línea gana su lugar.

El prototipo es transversal y opcional, pero ciudadano de primera (Fase 3). Detecta en cuál de los dos modos operas:

- **STANDALONE** — el prototipo ES el encargo. Arranca del requirements ligero aprobado (si no existe, primero `/stark:requirements` en modo ligero — el prototipador no arranca sin requirements) y entrega un mockup desplegable para validar la idea.
- **FASE 3 DEL FLUJO** — vienes tras un requirements aprobado. Valida la UI con el cliente ANTES de pasar a diseño.

Pre-condición (ambos modos): el requirements del que partes debe estar aprobado y sellado. Verifícalo: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sello.py" verificar-doc <ruta-del-requirements>`.

- **Pasa** → sigue.
- **Falla porque nunca se selló** (no tiene receipt) → que el humano haya invocado esta fase ES su aprobación del requirements: séllalo ahora (`sellar-doc <ruta-del-requirements>`, sin `--re-sellar`), commitea documento y receipt, y sigue. Claude Code le pedirá confirmar el sellado — ese clic es su firma; si no confirma, detente.
- **Falla por cualquier otro motivo** (el documento cambió después de aprobarse, o **cadena rota**: se aprobó sobre un documento que luego se re-aprobó) → detente: avanzar NO re-aprueba. Muéstrale el motivo; se revisa y se re-sella con `--re-sellar` solo cuando el humano pida explícitamente re-aprobarlo.

Enruta al subagente: Use the prototipador-visual subagent to produce the deployable mockup. Si el agente devuelve preguntas, muéstraselas al humano tal cual, numeradas, y espera su respuesta. Con ella —o con los cambios que pida al revisar el documento— **reanuda a ese mismo agente**: no lances uno nuevo, perdería lo ya leído.

Destino del artefacto:
- Nuevo / reingeniería → `docs/prototype/`
- Mantenimiento → `docs/features/$ARGUMENTS/prototype/`

Itera con el cliente vía `validation-log`: cada ronda de feedback se registra y se incorpora.

Gate estructural: si el feedback es estructural (nueva entidad, actor o flujo), NO lo absorbas en HTML. Vuelve a `/stark:requirements` y deja que el cambio fluya por las fases — el requirements corregido se re-aprueba con el humano y se re-sella con `sellar-doc ... --re-sellar` (el sello viejo quedó invalidado por el cambio, y eso es correcto). El prototipo refleja la UI; no inventa el modelo.
