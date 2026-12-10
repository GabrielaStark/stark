#!/bin/bash
# Repo de partida: requirements y design aprobados y sellados (el design lo
# produjo el propio stark: servicio por red, confidencialidad a largo plazo).
set -euo pipefail
CASO="$(cd "$(dirname "$0")" && pwd)"
SELLO="$CASO/../../scripts/sello.py"
git init -q -b main .
git config user.name "Persona de Prueba"
git config user.email prueba@ejemplo.com
mkdir -p docs
cp "$CASO/../design-linea-base/requirements.md" docs/requirements.md
cp "$CASO/design.md" docs/design.md
git add -A && git commit -q -m "requirements y design"
python3 "$SELLO" sellar-doc docs/requirements.md > /dev/null
python3 "$SELLO" sellar-doc docs/design.md > /dev/null
git add -A && git commit -q -m "requirements y design aprobados"
