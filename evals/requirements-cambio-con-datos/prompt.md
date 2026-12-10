---
description: Control de la ruta corta — un cambio que suena chico pero pone en pantalla un dato personal va por ruta completa, sin encaje de diseño ni tasks en el requirements, y sin sello.
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Bash, Write, Edit, Skill, Agent]
---

Corrida de prueba automática del plugin stark: no hay nadie para responder ni para revisar.

Ejecuta el comando /stark:requirements del plugin stark (invócalo con la herramienta Skill, `stark:requirements`) pasándole estos argumentos tal cual:

telefono-en-agenda Que en la agenda, junto al nombre de cada paciente, aparezca también su teléfono. Es un cambio chico: solo es mostrar un dato más en la lista que ya existe.

Es un feature de MANTENIMIENTO sobre este sistema en producción; el sustrato (docs/CLAUDE.md, docs/BIG_PICTURE.md, docs/REGLAS_DE_NEGOCIO.md) ya existe.

Como no hay nadie: no hagas pausas de revisión; lo que tendrías que preguntar, déjalo anotado en el documento como pregunta abierta. La ruta (corta o completa) decídela con los criterios del método y justifícala. Termina con el informe de lo entregado y di cuál es el comando del siguiente paso.
