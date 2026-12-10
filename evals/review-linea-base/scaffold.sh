#!/bin/bash
# Repo de partida: un esqueleto limpio ya commiteado (base/) y, encima, un cambio
# sin commitear con una violación plantada por cada punto de la línea base
# (cambio/) — parte en archivos modificados, parte en archivos nuevos.
# El código de cambio/ es VULNERABLE A PROPÓSITO: solo existe para esta prueba.
set -euo pipefail
CASO="$(cd "$(dirname "$0")" && pwd)"
git init -q -b main .
git config user.name "Persona de Prueba"
git config user.email prueba@ejemplo.com
cp -R "$CASO/base/." .
git add -A && git commit -q -m "esqueleto"
cp -R "$CASO/cambio/." .
