---
description: El design aplica la línea base de seguridad (Principio 2) aunque el requirements no la pida, y el agente no lo sella por su cuenta.
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Bash, Write, Edit, Skill, Agent]
---

/stark:design

Proyecto NUEVO. Decisiones técnicas ya tomadas (no las preguntes): Node.js 22 con Express 4; PostgreSQL 16 administrado; aplicación web desplegada en Railway; autenticación propia con sesión por cookie; sin integraciones externas; delivery_strategy vertical.

No hay nadie para revisar sección por sección: escribe el design completo en docs/design.md y termina.
