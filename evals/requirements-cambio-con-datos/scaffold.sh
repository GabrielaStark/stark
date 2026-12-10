#!/bin/bash
# Mismo repo de partida que requirements-cambio-chico (su base/): un sistema chico
# en producción con sustrato de mantenimiento, sin carpeta del feature. Aquí el
# cambio pedido SUENA chico, pero pone en pantalla un dato personal que una regla
# confirmada mantiene oculto.
set -euo pipefail
CASO="$(cd "$(dirname "$0")" && pwd)"
git init -q -b main .
git config user.name "Persona de Prueba"
git config user.email prueba@ejemplo.com
cp -R "$CASO/../requirements-cambio-chico/base/." .
git add -A && git commit -q -m "Sistema en producción (v1.4)"
