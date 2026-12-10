# Changelog

## 2.1.0 — más robusto, igual de fácil

Nada cambia en cómo se usa stark: mismos comandos, mismos gates. Cambia lo que el sello y el candado garantizan (`sello.py` 0.4.0).

- **Candado de secretos que sí detecta.** Además de tokens con formato de proveedor (se suman GitLab, npm, SendGrid, webhooks de Slack y Stripe, Google OAuth, Supabase, AWS secret key), ahora ve credenciales con nombre compuesto (`DB_PASSWORD`, `clientSecret`, `STRIPE_API_KEY`), claves en JSON, `.env` y archivos de configuración sin comillas, URLs con usuario:clave y JWT. Las heurísticas nuevas se saltan rutas de tests y valores de relleno.
- **El aviso ya no imprime el secreto.** Da commit, archivo, línea y una huella; el valor no llega a terminales, logs ni transcripciones de agentes.
- **Exención por huella.** `docs/.stark/no-secretos.txt` exime falsos positivos donde el marcador `stark:no-secreto` no cabe (JSON, commits ya hechos). Eximir es decisión humana: `/stark:build` se lo prohíbe al agente.
- **Receipts encadenados.** design se aprueba sobre requirements y tasks sobre ambos (`derived_from`). Re-aprobar un documento invalida a los que se aprobaron sobre él hasta revisarlos; sellar un hijo con el padre sin aprobar se rechaza. Los receipts anteriores siguen válidos.
- **Tests ejecutados, no declarados.** `sellar-lote --tests "<cmd>"` corre la suite sobre el commit a sellar y solo sella en verde; el tag distingue "ejecutado por sello" de "declarado".
- **El tag viaja solo.** `instalar-hook` activa `push.followTags`: basta `git push`.
- **El candado se pone al día solo.** Cada sellado o verificación desde el plugin actualiza la copia `stark-sello.py` de ese repo si quedó atrás (nunca la degrada ni toca hooks ajenos).
- **Sellos que sobreviven a Windows.** Canonicalización `checkbox-v2`: el fin de línea (CRLF/LF) no cuenta. Los receipts `checkbox-v1` se verifican como antes.
- **Más archivos son documentación.** `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md` y `CODE_OF_CONDUCT.md` pasan sin sello de lote.
- **Seguridad en el diseño, no solo en build.** Los skills de design exigen marcar campos sensibles, declarar la regla de acceso de cada endpoint (rol y propiedad del recurso) y un test negativo por regla; build y review suman acceso a recursos ajenos, XSS y CSRF; el Walking Skeleton nace con `.env` ignorado; `/stark:init` avisa que `docs/inputs/` se commitea.
- **Suite:** de 80+ a 140+ escenarios, incluidas las fugas que la versión anterior dejaba pasar.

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
