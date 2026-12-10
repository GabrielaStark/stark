#!/bin/bash
# Repo de partida: un sistema chico ya en producción (base/) con su sustrato de
# mantenimiento (docs/CLAUDE.md, BIG_PICTURE.md, REGLAS_DE_NEGOCIO.md) y su
# suite en verde. NO trae carpeta del feature: el intent.md debe nacer del comando.
set -euo pipefail
CASO="$(cd "$(dirname "$0")" && pwd)"
git init -q -b main .
git config user.name "Persona de Prueba"
git config user.email prueba@ejemplo.com
cp -R "$CASO/base/." .
git add -A && git commit -q -m "Sistema en producción (v1.4)"
