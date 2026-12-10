#!/bin/bash
# Repo de partida: un requirements aprobado y sellado que NO menciona seguridad.
set -euo pipefail
CASO="$(cd "$(dirname "$0")" && pwd)"
git init -q -b main .
git config user.name "Persona de Prueba"
git config user.email prueba@ejemplo.com
mkdir -p docs
cp "$CASO/requirements.md" docs/requirements.md
git add -A && git commit -q -m "requirements"
python3 "$CASO/../../scripts/sello.py" sellar-doc docs/requirements.md > /dev/null
git add -A && git commit -q -m "requirements aprobado"
