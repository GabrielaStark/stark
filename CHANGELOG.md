# Changelog

## 2.0.0 — stark como plugin de Claude Code

**Cambio de fondo:** la herramienta deja de clonarse o copiarse al disco de cada proyecto. Se instala una vez por máquina como plugin y Claude Code la actualiza.

```
/plugin marketplace add GabrielaStark/stark
/plugin install stark@iamgabstark
```

- **Layout de plugin.** `.claude/commands|agents|skills|scripts` pasan a `commands/`, `agents/`, `skills/`, `scripts/` en la raíz; manifiesto en `.claude-plugin/plugin.json` y catálogo en `.claude-plugin/marketplace.json` (fuente `./`: el repo es el plugin).
- **Comandos con namespace.** `/stark-init` → `/stark:init`, y así los ocho. Los agentes se listan como `stark:<nombre>`.
- **Rutas de la herramienta vía `${CLAUDE_PLUGIN_ROOT}`.** Comandos, agentes y skills citan `PRINCIPIOS.md`, `DECISIONES.md`, los templates y `sello.py` por esa variable, que Claude Code sustituye por la ruta real del plugin. Nada de stark necesita existir en tu proyecto.
- **Hook pre-push autónomo.** `instalar-hook` deja junto al hook una copia `stark-sello.py` y el hook ejecuta esa copia: el candado funciona aunque el plugin no esté instalado o cambie de ruta. Un hook de stark de otra versión (el v1 incluido) se actualiza al reinstalar; uno ajeno o editado a mano sigue sin pisarse. `sello.py` sube a 0.3.0.
- **La regla de oro ya no depende del `.gitignore`.** La herramienta vive fuera del árbol por construcción; en tu repo solo quedan tus specs, receipts, tags y `STARK.md`. `LICENSE.stark` y `docs/features/README.md` dejan de copiarse.
- **Compatibilidad.** Receipts (schema 2), tags `stark-lote-*` y `docs/.stark/STARK.md` de proyectos v1 siguen válidos sin tocarlos. Pasos de migración en el README.
- **Verificación.** `verificar.py` valida además el manifiesto, el catálogo y que el contenido que Claude Code carga no arrastre rutas de la era clonar; `test_sello.py` ejecuta la herramienta desde fuera del repo (como el plugin) y suma los escenarios de copia autónoma y migración del hook; el CI corre también `claude plugin validate --strict`.

## 1.x — instalación por clon

Última versión instalable clonando el repo o copiando `.claude/`, `templates/` y `docs/documentacion/` al proyecto: tag `v1.0.0`.
