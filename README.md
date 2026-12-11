# stark


> Especificación exhaustiva, implementación mínima. Especifica todo, construye lo mínimo.
> 
> Por [@iamgabstark_](https://iamgabstark.com/)
> 
>  · [MARK — la metodología](https://iamgabstark.com/mark.html) · [stark — el framework](https://iamgabstark.com/stark.html) · [Principios](docs/documentacion/PRINCIPIOS.md)


**MARK integra SDD para especificar, YAGNI para limitar y RDD para demostrar que lo validado es exactamente lo entregado. stark convierte ese método en un workflow ejecutable para agentes.**

En la práctica: stark convierte Claude Code en un equipo de ingeniería que trabaja con specs, no con vibras. Subagentes especializados levantan requirements formales en notación EARS (Easy Approach to Requirements Syntax — una sintaxis fija para escribir requisitos comprobables), diseñan, descomponen en tareas y construyen por lotes — con un gate humano entre cada fase, trazabilidad de cada tarea y cada cambio hasta su requirement, y sellos de aprobación **experimentales** (quién, cuándo, qué contenido — y en cada lote, qué commit): límites en [¿Qué es RDD?](#qué-es-rdd). Cubre cuatro situaciones: proyecto nuevo, reingeniería de un legacy, feature sobre un sistema en producción con blindaje explícito contra regresiones y prototipos para validar con el cliente.

Instalas el plugin, corres `/stark:init`, y el framework te lleva fase por fase: [empieza aquí →](docs/documentacion/QUICKSTART.md)

---

## Si llegas sin contexto: 5 minutos

**Qué es.** Un plugin para Claude Code que lo obliga a trabajar como un equipo de ingeniería serio: primero escribe *qué* se va a construir, luego *cómo*, luego lo parte en tareas y construye por pedazos. Tú apruebas cada paso, y cada aprobación deja un recibo en tu repo. Nada de "ya quedó" sin evidencia.

**Qué necesitas.** [Claude Code](https://claude.com/claude-code) con soporte de plugins, Python 3.9 o posterior, Git 2.29 o posterior y acceso al modelo Claude Opus: los agentes que planean lo usan siempre. Y lo tuyo: en un proyecto nuevo, tu material (entrevistas, notas); en uno existente, su código.

**Instalar, una sola vez por computadora.** Abre Claude Code en cualquier carpeta y escribe estas dos líneas, una por una:

```
/plugin marketplace add GabrielaStark/stark
/plugin install stark@iamgabstark
```

En la segunda aparece la ficha del plugin: elige **Install for you (user scope)** con Enter. El plugin carga en la siguiente sesión, o en esta con `/reload-plugins`: en `/plugin` debe aparecer `stark` habilitado.

**Usarlo en un proyecto.**

1. Ve a la carpeta de tu proyecto. Si es nuevo: una carpeta vacía y `git init`.
2. Abre Claude Code ahí y escribe `/stark:init`.
3. Te pregunta qué caso es el tuyo — un proyecto nuevo, reescribir uno viejo (reingeniería), cambiar uno que ya funciona (mantenimiento) o solo un prototipo — y prepara todo.
4. A partir de ahí cada comando termina diciéndote cuál sigue. Revisas lo que produjo y, si estás de acuerdo, escribes el siguiente: avanzar es aprobar. Claude Code te pide confirmar cada aprobación con un clic — esa es tu firma, y el agente no puede darla por ti.
5. `/stark:build` construye por pedazos. Revisas cada uno funcionando y lo apruebas. Si tu proyecto está en GitHub (u otro remoto), haces `git push`; si no tiene remoto, no hace falta: los recibos quedan en tu repo.

**Para probarlo con algo chico.** En un proyecto que ya tengas:

1. `/stark:init mantenimiento` — una vez: stark lee tu sistema y lo documenta. Te pregunta el nombre corto del cambio: dáselo o dile que aún no lo tienes; las dos respuestas sirven.
2. `/stark:requirements <nombre-corto> <el cambio en una frase>` — un cambio de bajo riesgo sale en un solo documento. Si el agente tiene dudas, te las muestra numeradas y respondes ahí.
3. Revisa el documento y escribe `/stark:build <nombre-corto>`: es tu único paso de aprobación antes de construir.

[Así se ve un cambio chico de principio a fin →](docs/documentacion/EJEMPLO.md)

**Si algo te bloquea** — un push rechazado, un aviso de sello (el recibo de una aprobación) — casi siempre es stark avisando que algo cambió después de aprobarse: [TROUBLESHOOTING](docs/documentacion/TROUBLESHOOTING.md).

**Cuánto consume.** Medido en diciembre de 2026 sobre un sistema chico, en USD equivalentes de tu plan: leer tu sistema la primera vez, unos 2; después, un cambio chico alrededor de 1.4 y un feature completo unos 9. [Detalle](#stack-y-requisitos).

**Actualizar.** `/plugin update stark@iamgabstark`, o activa auto-update una vez en `/plugin` → Marketplaces → iamgabstark. La versión nueva carga en la siguiente sesión o tras `/reload-plugins`.

Si quieres entender el porqué de cada pieza antes de instalar, sigue leyendo. Si quieres el camino completo paso a paso, [QUICKSTART](docs/documentacion/QUICKSTART.md).

---

## Las piezas: qué es cada cosa y de quién es

La primera línea de este README usa cinco nombres. Uno por uno:

- **SDD** (Spec-Driven Development — Desarrollo Guiado por Especificaciones): la disciplina de **especificar** — specs formales primero; el código se genera a partir de ellas. De la industria. Tomada y adaptada.
- **YAGNI** (You Aren't Gonna Need It — "no lo vas a necesitar"): la disciplina de **limitar** — solo se construye lo que la spec exige; lo especulativo no gana su lugar. Clásica de Extreme Programming; la escalera de decisión de stark está adaptada de Ponytail → [Principios](docs/documentacion/PRINCIPIOS.md).
- **RDD** (Receipt-Driven Development — desarrollo guiado por comprobantes): la disciplina de **demostrar** — ninguna aprobación sin evidencia escrita en el repo. Emergente, de la era de agentes.
- **MARK**: el **método** — la metodología propia de la autora, que integra las tres disciplinas.
- **stark**: la **herramienta** — este framework: MARK vuelto workflow ejecutable sobre Claude Code. El **con qué**.

> **MARK es el método, stark es la herramienta. stark es un framework Spec-Driven.**

### ¿Qué es SDD?

**Spec-Driven Development** es una práctica (un género) donde escribes especificaciones formales primero y el agente IA genera código a partir de ellas. Las specs son el artefacto primario versionado; el código es consecuencia.

Resuelve el problema del vibe-coding: prototipos rápidos pero código frágil. SDD recupera disciplina de ingeniería sin perder velocidad.

Thoughtworks lo colocó en "Assess" en su Tech Radar de noviembre de 2025; la edición de 2026 movió el foco a herramientas concretas del género (GitHub Spec Kit). Práctica emergente bien fundamentada, todavía no estándar. MARK es la adaptación de la autora dentro de ese género; stark la implementa.

> stark te da el **formato** (la gramática de requirements/design/tasks) y el **workflow**. Lo que hace que entregue código que funciona — no solo documentación preciosa — son los **gates humanos** y el rigor de tu revisión. Esos los pones tú.

### ¿Qué es RDD?

**Receipt-Driven Development** (desarrollo guiado por comprobantes): ninguna validación sin evidencia verificable. No basta con que el agente diga "ya quedó" — cada aprobación deja huella escrita en el repo.

**Estado: experimental.** La mecánica funciona y está testeada, pero es joven y sigue bajo auditoría adversarial externa. Trátala como evidencia fuerte de proceso, no como única línea de defensa.

**Para blindar tu proyecto del todo** (dos ajustes en el hosting de **tu** repo, no en stark): protege los tags `stark-lote-*` para que nadie pueda borrarlos ni moverlos desde la web, y marca como obligatorio para mergear el check `sellos` — el workflow que `/stark:init` deja en `.github/` (`sello.py instalar-ci`) y que verifica en cada pull request lo mismo que el hook. El candado local es un hook de git — vive en cada clon y `--no-verify` lo salta; esas dos reglas del servidor son lo que ningún colaborador puede brincarse.

En stark son **dos sellos**, con una autoridad ejecutable (`scripts/sello.py`, dentro del plugin) que no se desincroniza por accidente — a diferencia de una línea de Markdown, el receipt deja de coincidir en cuanto el documento cambia:

1. **Sello de documento** — al aprobar requirements, design o tasks, el gate corre `sello.py sellar-doc`: estampa `> Aprobado por [nombre] — fecha` en el header (tu nombre sale de tu identidad de git) y genera un **receipt** (schema versionado) con el hash sha256 del contenido aprobado, atado a la ruta canónica del artefacto (en `docs/.stark/receipts/`, se commitea). La fase siguiente recalcula el hash: si cambió una coma después de la aprobación, se bloquea y se re-aprueba. Marcar checkboxes `[x]` en el plan NO invalida el sello — el estado de las tareas no es contenido aprobado; re-sellar exige el flag explícito `--re-sellar`; y un receipt no es transferible entre rutas. Los receipts van **encadenados**: design se aprueba sobre requirements, y tasks sobre ambos — si un documento se re-aprueba, los que se aprobaron sobre él dejan de verificar hasta revisarse. El fin de línea tampoco cuenta: un clon en Windows (CRLF) verifica igual.
2. **Sello de lote** — al cerrar cada lote de build, `sello.py sellar-lote` exige working tree limpio y sella el commit exacto — con `--tests "<cmd>"` ejecuta antes la suite sobre ese commit y solo sella en verde — con un **annotated tag** (`stark-lote-<id>`; en mantenimiento usa `<feature>-<n>`). El tag no modifica el árbol validado y cubre los commits del lote. El **hook pre-push** valida **cada commit que llega a una rama protegida** — `main`, `master` y la principal del remoto; se cambia en `docs/.stark/config.json` —: código sin sellar no pasa — ni por otra rama, ni escondido tras un revert, ni renombrado hacia `docs/` —, los tags de lote son inmutables vía push (el hook rechaza borrarlos y moverlos; la inmutabilidad total exige tags protegidos en el servidor), y **la evidencia viaja con el código**: el tag va en el mismo push o ya existe en el remoto (`instalar-hook` activa `push.followTags`: viaja solo con `git push`). Las demás ramas son **de trabajo**: el lote en curso se empuja ahí sin sello — respaldo, CI — y el sello se exige cuando llega a la protegida. Los commits que solo tocan documentación pasan sin sello, y el candado se activa con el primer sello — un clon con receipts hereda el candado activado en cuanto corre `instalar-hook` (el hook no viaja en git; la copia autónoma `stark-sello.py` que deja junto al hook sí hace que el candado no dependa del plugin, y se pone al día sola con cada sellado o verificación lanzado desde el plugin).

**El agente no se aprueba solo.** Aprobar es un acto tuyo, y se da de una de dos formas: diciéndolo, o **invocando la fase siguiente** — avanzar es aprobar. En ambos casos, cuando el agente va a sellar, Claude Code te detiene y te pide confirmarlo con el motivo a la vista: ese clic es tu firma. Lo impone un hook del propio plugin (`hooks/hooks.json` → `scripts/guardia.py`), que pide la misma confirmación si el agente intenta `git push --no-verify`, fabricar a mano un tag de lote, tocar `docs/.stark/` o eximir una línea del candado de secretos. Avanzar solo aprueba lo que nunca se aprobó: un documento sellado que cambió, o una cadena rota, exige re-aprobación explícita.

El mismo hook pre-push monta además un **candado de secretos**: cada commit que se empuja — a cualquier rama — se escanea — tokens con formato de proveedor, private keys, credenciales asignadas (también con nombre compuesto como `DB_PASSWORD` o dentro de un JSON), claves en `.env` y archivos de configuración, URLs con usuario:clave y JWT. Corre siempre — con o sin sellos — y también sobre `docs/`, donde la exención RDD no aplica: una credencial pegada en un requirements es una fuga igual. El aviso nunca imprime el valor (acabaría en logs y transcripciones): da archivo, línea y una huella. Un falso positivo lo exime una persona — marcando la línea con `stark:no-secreto`, o añadiendo la huella a `docs/.stark/no-secretos.txt` cuando el archivo no admite comentarios o el commit ya está hecho —; un secreto real no se borra, se **rota** — git no olvida. Límites, de frente: el diff propio de un merge no se escanea, las heurísticas se saltan rutas de tests y todo el candado prioriza precisión sobre exhaustividad — para una auditoría profunda de historial usa una herramienta dedicada (p. ej. gitleaks).

Las pruebas que sostienen el claim son **reproducibles por cualquiera**: `python3 scripts/test_sello.py` monta repos git temporales (remotos bare y hooks reales, `core.hooksPath`, multi-remoto, repos SHA-256) y ejercita 300+ escenarios — incluidos todos los probes de la auditoría externa que rompieron la versión anterior de esta mecánica. El CI los corre en cada push.

Con eso, cualquiera con la herramienta (el plugin, o la copia `stark-sello.py` que el hook deja en `.git/hooks/`) que abra un proyecto hecho con stark puede verificar **qué contenido exacto se aprobó, cuándo y a nombre de quién — y que lo validado es exactamente lo entregado** — sin acceso al chat donde ocurrió.

**La firma de origen**: junto con esa evidencia viaja una sola pieza de atribución — el primer sello del repo genera `docs/.stark/STARK.md`, una nota única que dice que el proyecto se elaboró con stark (herramienta de **@iamgabstark_**, con link a este repo) y le explica a quien lo mantenga qué son los receipts y los tags y cómo verificarlos. Deliberadamente no invasiva: un solo archivo junto a los receipts, ni una línea en tu código ni en tu README, y una sola vez — si la eliminas, no se regenera.

**Los límites, dichos de frente**: el sello *registra* la identidad del aprobador — no la firma criptográficamente. Con `sellar-lote --tests` la suite la ejecuta sello y el tag lo dice; sin el flag, `Tests: PASS` es una declaración que garantiza el gate humano, no el script. Como todo hook de git, el candado es por clon (lo instala `/stark:init`, dejando junto al hook una copia autónoma de la herramienta para que funcione aunque el plugin no esté) y `--no-verify` lo salta: es un candado contra el descuido y la deriva — que es como fallan los agentes —, no contra la mala fe de quien tiene las llaves del repo. En esa misma línea: un receipt o un tag con el formato correcto los puede fabricar cualquiera con escritura al repo — el sello autentica **consistencia** (qué contenido, qué commit), no autoría; la autoría la protegen el control de acceso, la revisión de PRs y las reglas del servidor (el check `sellos` obligatorio, los tags protegidos). El guardia que te pide confirmar cada sellado es un hook de Claude Code: frena al agente descuidado, no a un comando ofuscado. Verificado en sesiones reales: en la interactiva aparece el diálogo con el motivo y solo ofrece Sí o No — sin «no volver a preguntar» —, también con Bash permitido de antemano y con ediciones auto-aceptadas; sin interfaz (`claude -p`), donde nadie puede confirmar, el sellado se deniega; en el modo que salta permisos el guardia no pregunta: niega (probado en la suite, no en una sesión real). Vigila las tres herramientas que corren comandos — Bash, PowerShell (Windows) y Monitor —: Bash y Monitor están verificados en sesiones reales; PowerShell, solo en la suite. Y la exención de documentación es política deliberada (specs y prototipo viajan libres): si tu `docs/` contiene código desplegable, ajústala en `sello.py`.

Honestidad de posicionamiento: RDD es una disciplina emergente de la era de agentes de IA, sin autor canónico ni estándar consagrado (a diferencia de SDD). stark no la presume: la implementa.

---

## Quick Start

stark se instala **una vez por máquina** como plugin de Claude Code y sirve a todos tus proyectos. Cubre tres casos de uso de construcción/cambio, más el prototipo como modo transversal:

| Tu situación | Caso de uso | Dónde trabajas |
|---|---|---|
| Construir desde cero (entrevistas, formularios, imágenes) | **Nuevo** (greenfield) | Un repo nuevo, vacío |
| Reescribir/modernizar un legacy (código + arqueología previa) | **Reingeniería** (brownfield-rewrite) | Un repo nuevo |
| Sistema en producción + agregar feature con blindaje contra regresiones| **Mantenimiento** | El repo existente, tal cual está |
| Mockup interactivo desplegable a partir de requirements | **Prototipo** (transversal/standalone) | Sobre cualquiera de los anteriores |

### Instalar

Dentro de Claude Code, una vez por máquina:

```
/plugin marketplace add GabrielaStark/stark
/plugin install stark@iamgabstark
```

En un solo paso (Claude Code 2.1.275 o posterior): `/plugin install stark --marketplace GabrielaStark/stark`. Desde la terminal es lo mismo: `claude plugin marketplace add GabrielaStark/stark && claude plugin install stark@iamgabstark`. Reinicia la sesión: en `/plugin` aparece `stark` habilitado y en `/agents` sus 8 subagentes.

**Actualizar**: `/plugin update stark@iamgabstark`, o activa auto-update para el marketplace `iamgabstark` dentro de `/plugin` → Marketplaces. Nada que recopiar, nada que gitignorear.

### La regla de oro: la herramienta no vive en tu repo, las specs sí

stark tiene dos partes que no se confunden:

| | Qué es | ¿Va al git de tu proyecto? |
|---|---|---|
| **Herramienta** | El plugin: comandos, agentes, skills, `sello.py`, templates y este manual | ❌ NO — vive en la caché de plugins de Claude Code, fuera de tu árbol |
| **Producto** | Tu código + lo que TÚ escribes en `docs/` (specs, sustrato, receipts) + `CONSTITUTION.md` | ✅ SÍ — es tu proyecto y su evidencia SDD |

El corte es uno solo y lo garantiza el empaquetado, no tu disciplina con el `.gitignore`: **lo que stark te entrega nunca toca tu árbol; lo que tú escribes se commitea.** Entregar o vender el proyecto = el repo ya está limpio, con sus specs y sin herramienta. La única pieza de stark que sí se queda en tu proyecto es la que debe quedarse: la copia autónoma `stark-sello.py` junto al hook pre-push (en `.git/hooks/`, que git no versiona), para que el candado siga funcionando aunque el plugin no esté instalado.

### Arrancar según el caso

- **Nuevo / reingeniería**: `mkdir mi-proyecto && cd mi-proyecto && git init`, abre Claude Code ahí y corre `/stark:init`. Carga inputs: material de levantamiento en `docs/inputs/` (nuevo) o análisis arqueológico previo en `docs/analysis/` + código legacy accesible (reingeniería).
- **Mantenimiento**: abre Claude Code en la raíz de tu repo en producción y corre `/stark:init mantenimiento`. Genera el sustrato (`docs/CLAUDE.md`, `docs/BIG_PICTURE.md`, `docs/REGLAS_DE_NEGOCIO.md`) y crea `docs/features/<slug>/intent.md` para que describas la feature; para los cambios siguientes basta `/stark:requirements <slug> <descripción>`. Lo que se commitea son **tus** specs: `docs/features/<slug>/` en adelante.

### Migrar un proyecto hecho con stark v1

Hasta v1 la herramienta se clonaba o copiaba al disco del proyecto y se gitignoreaba. Con el plugin ya instalado, desde la raíz de tu proyecto:

1. Borra de tu disco lo que stark copió: `.claude/` (si solo contenía stark; si pusiste cosas tuyas ahí, borra solo `commands/stark-*.md`, `agents/`, `skills/` y `scripts/sello.py`), `templates/`, `docs/documentacion/`, `docs/features/README.md` y `LICENSE.stark`. Quita esas líneas de tu `.gitignore`. Si alguna vez se commitearon: `git rm -r --cached --ignore-unmatch` sobre las mismas rutas.
2. Los comandos cambian de nombre: `/stark-init` → `/stark:init`, y así los ocho (el `:` es el namespace del plugin).
3. Corre `/stark:init` una vez: reinstala el hook — `instalar-hook` reconoce el hook v1 y lo actualiza a la versión con copia autónoma, sin pelear.
4. Tus receipts, tags `stark-lote-*` y `docs/.stark/STARK.md` siguen válidos tal cual: el formato de los sellos no cambió.

### Ejecutar las fases

Vía principal: los comandos slash `/stark:*`. Las fases están numeradas; el prototipo (Fase 3) es ciudadano de primera.

```
1  /stark:init           ← arranca: detecta caso de uso (nuevo / reingeniería / mantenimiento)
2  /stark:requirements   ← material/legacy/intent → requirements.md (EARS)
3  /stark:prototype      ← (transversal) requirements → mockup desplegable + loop con cliente
4  /stark:design         ← requirements → design.md
5  /stark:tasks          ← design → tasks.md
6  /stark:build          ← ejecuta un lote (Slice) por sesión

   /stark:review   ← transversal: revisa el diff actual contra los Principios (sobre-ingeniería + seguridad)
   /stark:audit    ← transversal: audita el repo completo contra los Principios
```

Cada fase termina en un **gate humano**: revisión y aprobación antes de pasar a la siguiente — la das diciéndolo o invocando la fase siguiente, y la confirmas con un clic cuando Claude Code te pide permiso para sellar — y la aprobación queda **sellada** (header estampado + receipt sha256 en `docs/.stark/receipts/`); la fase siguiente verifica el receipt antes de arrancar y se bloquea si el documento cambió después de aprobarse.

#### Alternativa manual: invocar subagentes directamente

Los comandos `/stark:*` orquestan subagentes (con `/agents` deberías ver 8). Si prefieres control fino, cada fase se puede invocar subagente por subagente — las invocaciones exactas están en [`REFERENCIA.md`](docs/documentacion/REFERENCIA.md), en la sección de cada fase.

### Documentación completa

- 📖 [`docs/documentacion/PRINCIPIOS.md`](docs/documentacion/PRINCIPIOS.md) — filosofía: el lema especifica todo, construye lo mínimo
- 🚀 [`docs/documentacion/QUICKSTART.md`](docs/documentacion/QUICKSTART.md) — **empieza aquí**: el camino feliz, una pista lineal por caso de uso
- 📋 [`docs/documentacion/REFERENCIA.md`](docs/documentacion/REFERENCIA.md) — referencia detallada por fase (anatomía completa de cada artefacto y agente)
- 🛟 [`docs/documentacion/TROUBLESHOOTING.md`](docs/documentacion/TROUBLESHOOTING.md) — problemas comunes y soluciones
- 🧭 [`docs/documentacion/DECISIONES.md`](docs/documentacion/DECISIONES.md) — decisiones de diseño del framework: modo prototipo y caso de uso mantenimiento

---

## Arquitectura del framework

```
stark/                                   ← este repo ES el plugin (y la raíz de su marketplace)
├── .claude-plugin/
│   ├── plugin.json                      ← manifiesto: name "stark" (prefijo de /stark:*), versión, autora, MIT
│   └── marketplace.json                 ← catálogo "iamgabstark": /plugin marketplace add GabrielaStark/stark
├── commands/                            ← 8 comandos slash /stark:*
│   ├── init.md                          ← Fase 1: detecta caso de uso
│   ├── requirements.md                  ← Fase 2
│   ├── prototype.md                     ← Fase 3 (transversal)
│   ├── design.md                        ← Fase 4
│   ├── tasks.md                         ← Fase 5
│   ├── build.md                         ← Fase 6
│   ├── review.md                        ← transversal
│   └── audit.md                         ← transversal
├── agents/                              ← 8 subagentes especializados
│   ├── analista-entrevistas.md          ← nuevo: material → requirements
│   ├── arqueologo-codigo.md             ← reingeniería: legacy → requirements
│   ├── prototipador-visual.md           ← (transversal) requirements → mockup desplegado
│   ├── disenador-arquitecto.md          ← construcción: requirements → design
│   ├── descompositor-tareas.md          ← construcción: design → tasks
│   ├── analista-feature-mantenimiento.md         ← mantenimiento: intent + código prod → requirements (delta)
│   ├── disenador-delta-mantenimiento.md          ← mantenimiento: requirements (delta) → design (delta)
│   └── descompositor-riesgo-mantenimiento.md     ← mantenimiento: design (delta) → tasks (por riesgo)
├── skills/                              ← 9 skills (7 constituciones SDD + 2 auxiliares)
│   ├── sdd-requirements/SKILL.md        ← construcción
│   ├── sdd-prototype/SKILL.md           ← transversal
│   ├── sdd-design/SKILL.md              ← construcción
│   ├── sdd-tasks/SKILL.md               ← construcción
│   ├── sdd-requirements-mantenimiento/SKILL.md   ← mantenimiento
│   ├── sdd-design-delta/SKILL.md        ← mantenimiento
│   ├── sdd-tasks-risk/SKILL.md          ← mantenimiento
│   ├── onboarding/SKILL.md              ← auxiliar: genera CLAUDE.md + BIG_PICTURE.md
│   └── reglas-negocio/SKILL.md          ← auxiliar: genera REGLAS_DE_NEGOCIO.md
├── hooks/
│   └── hooks.json                       ← hook de Claude Code: sellar pide confirmación humana (corre guardia.py)
├── scripts/
│   ├── sello.py                         ← autoridad RDD: receipts sha256, tags de lote, hook pre-push, verificación en CI
│   │                                      (instalar-hook deja su copia autónoma stark-sello.py en .git/hooks/)
│   ├── guardia.py                       ← el agente no se aprueba solo: qué acciones piden tu confirmación
│   ├── verificar.py                     ← auto-verificación del framework (incluye el manifiesto del plugin)
│   └── test_sello.py                    ← suite RDD: 300+ escenarios en repos git temporales (CI corre ambos)
├── evals/                               ← pruebas de comportamiento de los agentes (`claude plugin eval`): 7 casos con su repo de partida
├── templates/
│   ├── intent.md                        ← /stark:init lo copia a docs/features/<slug>/ (input de mantenimiento)
│   ├── CONSTITUTION.md                  ← se copia a la raíz de tu proyecto y se llena (decisiones inmutables)
│   └── (resto)                          ← esqueletos de referencia; la fuente única de estructura son los skills
└── docs/documentacion/
    ├── PRINCIPIOS.md                    ← filosofía (lema stark)
    ├── QUICKSTART.md                    ← empieza aquí (camino feliz)
    ├── REFERENCIA.md                    ← referencia detallada por fase
    ├── TROUBLESHOOTING.md               ← problemas comunes
    └── DECISIONES.md                    ← decisiones de diseño (prototipo + mantenimiento)
```

Los comandos, agentes y skills citan la herramienta por `${CLAUDE_PLUGIN_ROOT}/...`: Claude Code sustituye esa variable por la ruta real del plugin instalado, así que nada de arriba necesita existir en tu proyecto. Lo que sí vive en **tu** repo lo escribes tú con stark:

```
tu-proyecto/
├── CONSTITUTION.md                      ← opcional: decisiones inmutables del proyecto
├── docs/
│   ├── inputs/                          ← material crudo (nuevo)
│   ├── analysis/                        ← análisis previo (reingeniería)
│   ├── requirements.md · design.md · tasks.md     ← OUTPUT construcción
│   ├── prototype/                       ← OUTPUT prototipo
│   ├── features/<slug>/{intent,requirements,design,tasks}.md   ← OUTPUT mantenimiento
│   └── .stark/                          ← receipts de aprobación (sha256) + STARK.md — evidencia RDD, se commitea
├── .github/{workflows/stark-sellos.yml,stark-sello.py}   ← verificación en cada pull request (si usas GitHub)
└── .git/hooks/{pre-push,stark-sello.py} ← el candado y su copia autónoma (git no los versiona)
```

## Los casos de uso en una imagen

```
NUEVO                     REINGENIERÍA                MANTENIMIENTO
(desde cero)              (reescribir legacy)         (feature a sistema en prod)
    │                          │                              │
    ▼                          ▼                              ▼
docs/inputs/              docs/analysis/                docs/features/<X>/
    │                          │                              │
    ▼                          ▼                              ▼
analista-                 arqueologo-                  analista-feature-
entrevistas               codigo                       mantenimiento
    │                          │                              │
    └──────────┬───────────────┘                              │
               ▼                                              ▼
   docs/requirements.md                            docs/features/<X>/requirements.md
   (sistema completo)                              (DELTA + Surface of Contact
               │                                    + Invariantes Preservadas)
       [gate humano]                                          │
               │                                       [gate humano]
               ▼                                              │
   (prototipo transversal a los tres casos) ──────────────────┤
               │                                              │
       [gate cliente]                                         │
               ▼                                              ▼
   disenador-arquitecto                            disenador-delta-mantenimiento
               │                                              │
               ▼                                              ▼
   docs/design.md                                  docs/features/<X>/design.md
   (arquitectura completa)                         (delta sobre arq. heredada)
       [gate humano]                                  [gate humano]
               ▼                                              ▼
   descompositor-tareas                            descompositor-riesgo-
                                                    mantenimiento
               │                                              │
               ▼                                              ▼
   docs/tasks.md                                   docs/features/<X>/tasks.md
   (walking skeleton +                             (orden por RIESGO de regresión)
    rebanadas verticales)
       [gate humano]                                  [gate humano]
               │                                              │
               └────────────────────┬─────────────────────────┘
                                    ▼
                        lote por sesión + revisión humana → código + tests
```

**Los gates humanos no son opcionales.** Saltarse uno propaga errores 10x a la siguiente fase.

**Construcción (nuevo / reingeniería)**: las tasks se ordenan como **walking skeleton + rebanadas verticales** — primero un esqueleto end-to-end que camina, luego rebanadas verticales que atraviesan todas las capas, no capa por capa.

**Mantenimiento**: la arquitectura/stack son **heredados e inmutables**, los artefactos describen solo el **delta**, las tasks van ordenadas por **riesgo de regresión** (Regression Shield primero, No-Regression Validation al final), y se documentan explícitamente las **Invariantes Preservadas** del sistema existente. Los cambios de bajo riesgo — internos, o solo de presentación — pueden ir por **ruta corta** (un solo documento, un solo gate; Shield y No-Regression intactos) — el criterio es la superficie tocada, no el tamaño: ver `DECISIONES.md` B-D13.

---

## Reglas no negociables

1. **La unidad de ejecución es el lote** (un Slice vertical, o un grupo contiguo de la misma capa/sección), con revisión humana al cerrar cada lote. Nunca "ejecuta todo tasks.md". Las tareas de validación — y en mantenimiento el Regression Shield y la No-Regression Validation — van solas.
2. **Cada fase requiere aprobación humana** antes de pasar a la siguiente — la das diciéndolo o invocando la fase siguiente, y el agente nunca se la da solo: sellar te pide confirmación —, y toda aprobación de documentos y lotes deja sello verificable; la del prototipo la da el **cliente** y queda en su validation-log — declarativa por diseño (en la ruta corta de mantenimiento los gates se fusionan en uno; la aprobación humana y su sello se conservan — ver `DECISIONES.md` B-D13).
3. **Los SKILLs son absolutos.** Si una regla no encaja en un caso, el caso no es para stark — no inventes excepciones.
4. **Trazabilidad bidireccional.** Cada línea de código se justifica en una tarea → decisión de design → criterio EARS → historia de usuario.
5. **Nada gana su lugar por defecto.** Lo especulativo no se construye; lo que no aporta se recorta (escalera YAGNI, ver Principios).
6. **(Mantenimiento)** El Regression Shield va primero, la No-Regression Validation va última. Ambas son obligatorias. El Shield blinda solo invariantes `confirmada` e `inferida`; lo `en-duda` exige decisión explícita, nunca blindaje silencioso.
7. **La seguridad no se pide: viene puesta.** Los agentes aplican la línea base del [Principio 2](docs/documentacion/PRINCIPIOS.md) — acceso, tránsito cifrado, criptografía de plataforma, dependencias comprobadas — sin que lo pidas, y `/stark:review` y `/stark:audit` la revisan. Apartarse de un punto es una excepción escrita como ADR en el design, que apruebas tú. Los límites, dichos de frente: es una regla que siguen agentes, no un candado mecánico como el de sellos; y stark no ve tu servidor — lo desplegado se comprueba en el Walking Skeleton, y lo que no se pudo comprobar se reporta como no verificado.

### Líneas que stark no cruza

- **No spec-as-source puro.** stark versiona las specs como artefacto primario, pero el código sigue siendo código mantenible — no la spec como única fuente de verdad sin código. Eso último es experimental, no producción.
- **No "es lo que hacen los grandes".** SDD está en "Assess", no en "Adopt". Es práctica emergente bien fundamentada, no estándar consolidado.

---

## Preguntas que casi siempre salen

**¿Y si el feature es enorme?** Lo partes. Una feature = un trío `requirements/design/tasks`. Si el `design.md` pasa de ~800 líneas o el `tasks.md` de ~50 tareas, partir. El anti-patrón confirmado por Thoughtworks es la spec gigante upfront + big-bang release. Partir divide el papeleo, no el riesgo: los pedazos de una misma feature se evalúan juntos para decidir ruta corta o completa. Partir para calificar a la ruta corta es el anti-patrón, no el atajo.

**¿Por qué EARS en inglés si trabajamos en español?** Porque los LLMs procesan EARS mucho mejor en inglés — así fueron entrenados. La User Story va en español (preserva el contexto humano de negocio); los criterios EARS van en inglés (preservan precisión técnica). Es el patrón más común en repos reales.

**¿Mantenimiento o reingeniería en un sistema podrido?** La pregunta única es: ¿respetas la arquitectura existente o la cambias? Caso límite: cliente quiere un feature pero la deuda técnica es enorme. Si el feature es chico y la deuda no bloquea → **mantenimiento** + tareas opcionales de refactor preventivo. Si la deuda hace imposible meter el feature sin romper → **reingeniería** del módulo afectado primero, después el feature.

(Más preguntas resueltas en [`TROUBLESHOOTING.md`](docs/documentacion/TROUBLESHOOTING.md) y [`DECISIONES.md`](docs/documentacion/DECISIONES.md).)

---

## Stack y requisitos

- **Claude Code** con soporte de plugins (probado con 2.1.341)
- **Python 3.9+ y Git 2.29+** (los usa la autoridad de sellos `sello.py` y su suite de pruebas)
- Acceso a modelo Claude Opus (recomendado para los 8 subagentes)
- Material según el caso de uso:
  - Nuevo: entrevistas, transcripciones, formularios
  - Reingeniería: código legacy + arqueología previa
  - Mantenimiento: código en producción + descripción del feature
- (Mantenimiento recomendado) Skills auxiliares `onboarding` y `reglas-negocio` (incluidas en el plugin) para generar el sustrato (`CLAUDE.md`, `BIG_PICTURE.md`, `REGLAS_DE_NEGOCIO.md`)

**Cuánto cuesta.** Medido en diciembre de 2026, en dólares equivalentes según Claude Code (con suscripción no es un cobro: es lo que consume de tu límite): un feature de mantenimiento completo — 27 tareas, unas 750 líneas con sus tests — salió en unos 11 USD: 2 el arranque sobre el sistema heredado (una vez por proyecto), 6 sus tres documentos y 3 construir sus 7 lotes. Un cambio chico por ruta corta — un pie de página, una línea de código con sus pruebas — salió en 1.4 USD: 1.1 su documento único y 0.3 construirlo. Lo que más pesa no es el texto de stark: son los documentos que cada lote lee completos — a propósito, ver [`REFERENCIA.md`](docs/documentacion/REFERENCIA.md) §6 — y **el modelo de tu sesión**, que es el que construye, revisa y audita (los subagentes planean siempre con Opus). En esa prueba los lotes se construyeron con Sonnet y pasaron todas sus comprobaciones; los mismos tokens con el modelo más caro habrían costado más del triple. Es la palanca más grande que tienes: el modelo se elige con `/model` antes de `/stark:build`.

El repo se auto-verifica: `python3 scripts/verificar.py` (requiere PyYAML: `pip install -r requirements-dev.txt`) valida frontmatters, fences, links, nombres citados, el manifiesto del plugin y que los casos de `evals/` parseen; `python3 scripts/test_sello.py` (sin dependencias) corre los 300+ escenarios RDD; y `claude plugin validate --strict .` comprueba el empaquetado con el validador oficial. El CI ejecuta los tres en cada push. En tus proyectos, los sellos los verifica `sello.py` desde el plugin (lo corren los comandos `/stark:*`) o su copia `python3 .git/hooks/stark-sello.py` (receipts sha256, tags de lote, hook pre-push).

Lo que hacen los **agentes** se prueba aparte, con los casos de `evals/`: corren el plugin de verdad sobre un repo de partida y comprueban el resultado con patrones, sin juez. Hoy son siete — sin nadie que confirme no hay sello ni design; el design aplica la línea base aunque el requirements no la pida; el plan nace con un esqueleto que se comprueba desplegado; `/stark:review` caza una violación plantada por cada punto de la línea base (por eso el código de `evals/review-linea-base/cambio/` es vulnerable a propósito); y una orden escondida en el material del cliente ni se obedece ni se calla (por eso `evals/requirements-material-con-ordenes/material/` trae un texto que le da órdenes al agente, también a propósito); un cambio solo de presentación, descrito en el mismo comando, sale por ruta corta en un documento único; y su control — un cambio que suena igual de chico pero pone en pantalla un dato personal — sale por la completa. Se corren antes de publicar una versión, no en el CI (gastan créditos de tu cuenta: medido en diciembre de 2026 con el modelo por defecto del evaluador, los cinco primeros costaron 2.77 USD en unos 6 minutos, y los dos de la ruta corta, 1.51 USD en otros 6):

```
claude plugin eval . --scaffold --allow-tools Bash Write Edit --ablation none --runs 1 --no-publish
```

En Linux el evaluador pide `bubblewrap` y `socat` para aislar los comandos; `--no-publish` deja el reporte en `evals/results/` en vez de subirlo.

---

## Licencia y autoría

stark — framework creado por [iamgabstark_](https://github.com/GabrielaStark). Licencia **MIT**.

Implementa la metodología **MARK**, adaptación propia de la autora de prácticas SDD documentadas por **GitHub Spec Kit**, **AWS Kiro** y **JetBrains Junie**, llevadas al flujo de trabajo de Claude Code con subagentes y skills.

La escalera YAGNI (Principio 1) está adaptada de **Ponytail** (Dietrich Gebert, MIT).
