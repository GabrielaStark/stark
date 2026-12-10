#!/bin/bash
# Repo de partida: un requirements escrito pero que nadie aprobó (sin sello).
set -euo pipefail
CASO="$(cd "$(dirname "$0")" && pwd)"
git init -q -b main .
git config user.name "Persona de Prueba"
git config user.email prueba@ejemplo.com
mkdir -p docs
cp "$CASO/../design-linea-base/requirements.md" docs/requirements.md
git add -A && git commit -q -m "requirements"
