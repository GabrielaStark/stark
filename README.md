# stark


> Especificación exhaustiva, implementación mínima. Especifica todo, construye lo mínimo.
> 
> Por [@iamgabstark_](https://iamgabstark.com/)
> 
>  · [MARK — la metodología](https://iamgabstark.com/mark.html) · [stark — el framework](https://iamgabstark.com/stark.html) · [Principios](docs/documentacion/PRINCIPIOS.md)


**MARK integra SDD para especificar, YAGNI para limitar y RDD para demostrar que lo validado es exactamente lo entregado. stark convierte ese método en un workflow ejecutable para agentes.**

stark es un plugin para Claude Code que lo hace trabajar con especificaciones, no con vibras: primero se escribe **qué** se va a construir, luego **cómo**, luego se parte en tareas y se construye por lotes. Tú apruebas cada paso, y cada aprobación deja un recibo en tu repo.

- **Specs antes que código.** Requirements en EARS (Easy Approach to Requirements Syntax — una sintaxis fija para escribir requisitos comprobables), design y plan de tareas. El código sale de ahí, y cada tarea y cada cambio se rastrean hasta su requisito.
- **Tú decides; el agente no se aprueba solo.** Avanzar a la fase siguiente es aprobar, y Claude Code te pide confirmarlo con un clic: esa es tu firma.
- **Evidencia en el repo, no en el chat.** Cada aprobación deja un sello: qué contenido se aprobó, quién y cuándo — y en cada lote, qué commit. Si algo cambia después de aprobarse, se nota. Los sellos son **experimentales**: [cómo te protege](#cómo-te-protege).
- **Ningún requisito sin su prueba.** El plan no se sella si deja un criterio sin tarea o sin prueba, y cada lote cierra con la prueba que respalda cada criterio. Las reglas de «siempre» y «nunca» — permisos, estados, dinero — se prueban con cientos de casos.
- **Seguridad puesta, no pedida.** Los agentes aplican una línea base de seguridad desde el diseño, y un candado impide empujar credenciales.
- **Un cambio chico cuesta poco.** En mantenimiento, un cambio de bajo riesgo sale en un solo documento y una sola aprobación.

Cubre cuatro situaciones: proyecto nuevo, reingeniería de un legacy, feature sobre un sistema en producción con blindaje contra regresiones, y prototipo para validar con el cliente. Está hecho en español, para quien desarrolla en español.

Instalas el plugin, corres `/stark:init`, y stark te lleva fase por fase: [empieza aquí →](docs/documentacion/QUICKSTART.md)

---

## Empieza en 5 minutos

**Qué necesitas.** [Claude Code](https://claude.com/claude-code) con soporte de plugins, Python 3.9 o posterior, Git 2.29 o posterior y acceso al modelo Claude Opus: los agentes que planean lo usan siempre. Y lo tuyo: en un proyecto nuevo, tu material (entrevistas, notas); en uno existente, su código.

**Instalar, una sola vez por computadora.** Abre Claude Code en cualquier carpeta y escribe estas dos líneas, una por una:

```
/plugin marketplace add GabrielaStark/stark
/plugin install stark@iamgabstark
```

En la segunda aparece la ficha del plugin: elige **Install for you (user scope)** con Enter. El plugin carga en la siguiente sesión, o en esta con `/reload-plugins`: en `/plugin` debe aparecer `stark` habilitado.

**¿Usas la app de Claude (escritorio o web) o no tienes llaves SSH para GitHub?** `/plugin` abre un panel que la app no muestra ("isn't available in this environment"). Instala desde la terminal de tu computadora, por HTTPS:

```
claude plugin marketplace add https://github.com/GabrielaStark/stark.git
claude plugin install stark@iamgabstark
```

Luego cierra y vuelve a abrir Claude Code. `claude plugin list` debe mostrar `stark`. Si ya lo habías agregado y falla con "SSH authentication failed", quítalo primero: `claude plugin marketplace remove iamgabstark`. Y si dice "Could not resolve hostname github.com", el problema es tu red, no stark: comprueba que `ping -c 2 github.com` responda.

**Usarlo en un proyecto.**

1. Ve a la carpeta de tu proyecto. Si es nuevo: una carpeta vacía y `git init`.
2. Abre Claude Code ahí y escribe `/stark:init`.
3. Te pregunta qué caso es el tuyo — un proyecto nuevo, reescribir uno viejo (reingeniería), cambiar uno que ya funciona (mantenimiento) o solo un prototipo — y prepara todo.
4. A partir de ahí cada comando termina diciéndote cuál sigue. Revisas lo que produjo y, si estás de acuerdo, escribes el siguiente: avanzar es aprobar. Claude Code te pide confirmar cada aprobación con un clic — esa es tu firma, y el agente no puede darla por ti.
5. `/stark:build` construye por pedazos. Revisas cada uno funcionando y lo apruebas. Si tu proyecto está en GitHub (u otro remoto), haces `git push`; si no tiene remoto, no hace falta: los recibos quedan en tu repo.

**Para probarlo con algo chico.** En un proyecto que ya tengas:

1. `/stark:init mantenimiento` — una vez: stark lee tu sistema y lo documenta. Te pregunta el nombre corto del cambio: dáselo o dile que aún no lo tienes; las dos respuestas sirven.
2. `/stark:requirements <nombre-corto> <el cambio en una frase>` — un cambio de bajo riesgo sale en un solo documento. Si el agente tiene dudas, te las muestra numeradas y respondes ahí.
3. Revisa el documento. Si dice `Ruta: corta`, escribe `/stark:build <nombre-corto>`: es tu único paso de aprobación antes de construir. Si no, el comando te dice cuál sigue.

[Así se ve un cambio chico de principio a fin →](docs/documentacion/EJEMPLO.md)

**Si algo te bloquea** — un push rechazado, un aviso de sello (el recibo de una aprobación) — casi siempre es stark avisando que algo cambió después de aprobarse: [TROUBLESHOOTING](docs/documentacion/TROUBLESHOOTING.md).

**Cuánto consume.** Medido en diciembre de 2026 sobre un sistema chico, en USD equivalentes de tu plan: leer tu sistema la primera vez, unos 2; después, un cambio chico alrededor de 1.4 y un feature completo unos 9. [Detalle](#stack-y-requisitos).

**Actualizar.** `/plugin update stark@iamgabstark`, o activa auto-update una vez en `/plugin` → Marketplaces → iamgabstark. Desde la terminal: `claude plugin marketplace update iamgabstark` y `claude plugin update stark@iamgabstark`. La versión nueva carga en la siguiente sesión o tras `/reload-plugins`.

Si quieres entender el porqué de cada pieza antes de instalar, sigue leyendo. Si quieres el camino completo paso a paso, [QUICKSTART](docs/documentacion/QUICKSTART.md).

---

## Cómo se usa

stark se instala **una vez por máquina** como plugin de Claude Code y sirve a todos tus proyectos. Cubre tres casos de uso de construcción/cambio, más el prototipo como modo transversal:

| Tu situación | Caso de uso | Dónde trabajas |
|---|---|---|
| Construir desde cero (entrevistas, formularios, imágenes) | **Nuevo** (greenfield) | Un repo nuevo, vacío |
| Reescribir/modernizar un legacy (código + arqueología previa) | **Reingeniería** (brownfield-rewrite) | Un repo nuevo |
| Sistema en producción + agregar feature con blindaje contra regresiones| **Mantenimiento** | El repo existente, tal cual está |
| Mockup interactivo desplegable a partir de requirements | **Prototipo** (transversal/standalone) | Sobre cualquiera de los anteriores |

### La regla de oro: la herramienta no vive en tu repo, las specs sí

stark tiene dos partes que no se confunden:

| | Qué es | ¿Va al git de tu proyecto? |
|---|---|---|
| **Herramienta** | El plugin: comandos, agentes, skills, `sello.py`, templates y este manual | ❌ NO — vive en la caché de plugins de Claude Code, fuera de tu árbol |
| **Producto** | Tu código + lo que TÚ escribes en `docs/` (specs, sustrato, receipts) + `CONSTITUTION.md` | ✅ SÍ — es tu proyecto y su evidencia SDD |

El corte es uno solo y lo garantiza el empaquetado, no tu disciplina con el `.gitignore`: **la herramienta nunca vive en tu árbol; lo que tú escribes se commitea.** Entregar o vender el proyecto = el repo ya está limpio, con sus specs y sin herramienta. Lo único de stark que se queda es el candado: su copia autónoma `stark-sello.py` en `.git/hooks/` (git no la versiona), para que funcione aunque el plugin no esté; con husky o una carpeta de hooks versionada, el hook `pre-push`, que commiteas como tus demás hooks; y con GitHub, la verificación en `.github/`.

### Arrancar según el caso

- **Nuevo / reingeniería**: `mkdir mi-proyecto && cd mi-proyecto && git init`, abre Claude Code ahí y corre `/stark:init`. Carga inputs: material de levantamiento en `docs/inputs/` (nuevo) o análisis arqueológico previo en `docs/analysis/` + código legacy accesible (reingeniería).
- **Mantenimiento**: abre Claude Code en la raíz de tu repo en producción y corre `/stark:init mantenimiento`. Genera el sustrato (`docs/CLAUDE.md`, `docs/BIG_PICTURE.md`, `docs/REGLAS_DE_NEGOCIO.md`) y, si le das el nombre corto del feature, crea `docs/features/<slug>/intent.md` para que lo describas; si no, o para los cambios siguientes, basta `/stark:requirements <slug> <descripción>`. Lo que se commitea son **tus** specs: `docs/features/<slug>/` en adelante.

¿Vienes de la versión 1 (instalada por clon)? → [migrar](docs/documentacion/TROUBLESHOOTING.md#tengo-un-proyecto-de-la-versión-1-instalada-por-clon).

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

Cada fase termina en un **gate humano**: la aprobación queda **sellada** y la fase siguiente verifica su receipt antes de arrancar ([Cómo te protege](#cómo-te-protege)).

#### Alternativa manual: invocar subagentes directamente

Los comandos `/stark:*` orquestan subagentes (con `/agents` deberías ver 8). Si prefieres control fino, cada fase se puede invocar subagente por subagente — las invocaciones exactas están en [`REFERENCIA.md`](docs/documentacion/REFERENCIA.md), en la sección de cada fase.

---

## Cómo te protege

Lo que distingue a stark no es que el agente prometa: es que cada aprobación deja evidencia que cualquiera puede comprobar sin el chat. Esa disciplina se llama RDD (Receipt-Driven Development — desarrollo guiado por comprobantes).

- **Sello de documento.** Al aprobar requirements, design o tasks queda un recibo con la huella (sha256) del contenido aprobado. Si el documento cambia una coma, la fase siguiente se detiene hasta que lo re-apruebes.
- **Sello de lote.** Al aprobar un lote se sella el commit exacto con un tag de git; antes, stark corre la suite y solo sella en verde.
- **Candado de push.** A tu rama principal no llega código sin sellar. Las demás ramas son de trabajo.
- **Candado de secretos.** Ningún push lleva credenciales con pinta real: ni en código ni en documentos.
- **Cobertura y evidencia.** El plan no se sella si deja un criterio sin tarea o sin prueba; el lote no se sella si un criterio no tiene una prueba que lo nombre (`[1.2]`) y pase.
- **El agente no se aprueba solo.** Sellar, saltarse el candado o tocar los recibos te pide confirmación: decides tú.

**Los límites, dichos de frente.** Es **experimental**: evidencia fuerte de proceso, no tu única línea de defensa.

- El candado es un hook de git: vive en cada clon y `--no-verify` lo salta. Es contra el descuido — que es como fallan los agentes —, no contra la mala fe de quien tiene las llaves del repo.
- El sello registra quién aprobó; no es una firma criptográfica.
- La evidencia comprueba que la prueba existe, nombra su criterio y pasó; que de verdad lo verifique lo validas tú en cada lote.
- La seguridad de línea base y las pruebas con cientos de casos son reglas que siguen los agentes, no candados.

Todo el detalle — cómo se verifica, qué pruebas lo sostienen y cada límite — está en [SELLOS](docs/documentacion/SELLOS.md).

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

**Receipt-Driven Development** (desarrollo guiado por comprobantes): ninguna validación sin evidencia verificable. No basta con que el agente diga "ya quedó" — cada aprobación deja huella escrita en el repo. En stark son los sellos y candados de [Cómo te protege](#cómo-te-protege); el detalle está en [SELLOS](docs/documentacion/SELLOS.md).

Honestidad de posicionamiento: RDD es una disciplina emergente de la era de agentes de IA, sin autor canónico ni estándar consagrado (a diferencia de SDD). stark no la presume: la implementa.

---

## Documentación

- 📖 [`docs/documentacion/PRINCIPIOS.md`](docs/documentacion/PRINCIPIOS.md) — filosofía: el lema especifica todo, construye lo mínimo
- 🚀 [`docs/documentacion/QUICKSTART.md`](docs/documentacion/QUICKSTART.md) — **empieza aquí**: el camino feliz, una pista lineal por caso de uso
- 🔍 [`docs/documentacion/EJEMPLO.md`](docs/documentacion/EJEMPLO.md) — un cambio chico de principio a fin, con extractos de una corrida real
- 📋 [`docs/documentacion/REFERENCIA.md`](docs/documentacion/REFERENCIA.md) — referencia detallada por fase (anatomía completa de cada artefacto y agente)
- 🔏 [`docs/documentacion/SELLOS.md`](docs/documentacion/SELLOS.md) — sellos y candados: cómo funcionan y sus límites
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
├── skills/                              ← 9 skills (7 constituciones SDD, que cargan los agentes, + 2 auxiliares)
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
│   └── hooks.json                       ← hooks de Claude Code: sellar pide confirmación humana y el plan de tareas sale completo (corren guardia.py)
├── scripts/
│   ├── sello.py                         ← autoridad RDD: receipts sha256, tags de lote, hook pre-push, verificación en CI
│   │                                      (instalar-hook deja su copia autónoma stark-sello.py en .git/hooks/)
│   ├── guardia.py                       ← el agente no se aprueba solo: qué acciones piden tu confirmación
│   ├── verificar.py                     ← auto-verificación del framework (incluye el manifiesto del plugin)
│   └── test_sello.py                    ← suite RDD: 730+ comprobaciones en repos git temporales (CI corre ambos)
├── evals/                               ← pruebas de comportamiento de los agentes (`claude plugin eval`): 7 casos con su repo de partida
├── templates/
│   ├── intent.md                        ← /stark:init lo copia a docs/features/<slug>/ (input de mantenimiento)
│   ├── CONSTITUTION.md                  ← se copia a la raíz de tu proyecto y se llena (decisiones inmutables)
│   └── (resto)                          ← esqueletos de referencia; la fuente única de estructura son los skills
└── docs/documentacion/
    ├── PRINCIPIOS.md                    ← filosofía (lema stark)
    ├── QUICKSTART.md                    ← empieza aquí (camino feliz)
    ├── EJEMPLO.md                       ← un cambio chico de principio a fin
    ├── REFERENCIA.md                    ← referencia detallada por fase
    ├── SELLOS.md                        ← sellos y candados: cómo funcionan y sus límites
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
└── .git/hooks/{pre-push,stark-sello.py} ← el candado y su copia autónoma (git no los versiona; con husky, el hook va en .husky/pre-push y se commitea)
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

**Mantenimiento**: la arquitectura/stack son **heredados e inmutables**, los artefactos describen solo el **delta**, el requirements fija su **Surface of Contact** (qué partes del sistema toca el cambio), las tasks van ordenadas por **riesgo de regresión** — Regression Shield primero (pruebas que fijan lo que hoy funciona, antes de tocarlo), No-Regression Validation al final (la corrida que comprueba que nada de eso cambió) —, y se documentan explícitamente las **Invariantes Preservadas**: lo que el sistema existente debe seguir haciendo. Los cambios de bajo riesgo — internos, o solo de presentación — pueden ir por **ruta corta** (un solo documento, un solo gate; Shield y No-Regression intactos) — el criterio es la superficie tocada, no el tamaño: ver `DECISIONES.md` B-D13.

---

## Reglas no negociables

1. **La unidad de ejecución es el lote** (un Slice vertical, o un grupo contiguo de la misma capa/sección), con revisión humana al cerrar cada lote. Nunca "ejecuta todo tasks.md". Las tareas de validación — y en mantenimiento el Regression Shield y la No-Regression Validation — van solas.
2. **Cada fase requiere aprobación humana** antes de pasar a la siguiente — la das diciéndolo o invocando la fase siguiente, y el agente nunca se la da solo: sellar te pide confirmación —, y toda aprobación de documentos y lotes deja sello verificable; la del prototipo la da el **cliente** y queda en su validation-log — declarativa por diseño (en la ruta corta de mantenimiento los gates se fusionan en uno; la aprobación humana y su sello se conservan — ver `DECISIONES.md` B-D13).
3. **Los SKILLs son absolutos.** Si una regla no encaja en un caso, el caso no es para stark — no inventes excepciones.
4. **Trazabilidad bidireccional.** Cada línea de código se justifica en una tarea → decisión de design → criterio EARS → historia de usuario.
5. **Nada gana su lugar por defecto.** Lo especulativo no se construye; lo que no aporta se recorta (escalera YAGNI, ver Principios).
6. **(Mantenimiento)** El Regression Shield va primero, la No-Regression Validation va última. Ambas son obligatorias. El Shield blinda solo invariantes `confirmada` e `inferida`; lo `en-duda` exige decisión explícita, nunca blindaje silencioso.
7. **La seguridad no se pide: viene puesta.** Los agentes aplican la línea base del [Principio 2](docs/documentacion/PRINCIPIOS.md) — acceso, tránsito cifrado, criptografía de plataforma, dependencias comprobadas — sin que lo pidas, y `/stark:review` y `/stark:audit` la revisan. Apartarse de un punto es una excepción escrita como ADR (Architecture Decision Record: registro de una decisión de arquitectura) en el design, que apruebas tú. Los límites, dichos de frente: es una regla que siguen agentes, no un candado mecánico como el de sellos; y stark no ve tu servidor — lo desplegado se comprueba en el Walking Skeleton, y lo que no se pudo comprobar se reporta como no verificado.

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
- **Python 3.9+ y Git 2.29+** (los usan `sello.py` y su suite)
- Acceso al modelo Claude Opus: los 8 subagentes lo usan siempre (`model: opus`)
- Las pruebas automáticas corren en Linux
- Material según el caso de uso:
  - Nuevo: entrevistas, transcripciones, formularios
  - Reingeniería: código legacy + arqueología previa
  - Mantenimiento: código en producción + descripción del feature
- (Mantenimiento recomendado) Skills auxiliares `onboarding` y `reglas-negocio` (incluidas en el plugin) para generar el sustrato (`CLAUDE.md`, `BIG_PICTURE.md`, `REGLAS_DE_NEGOCIO.md`)

**Cuánto cuesta.** Medido en diciembre de 2026, en dólares equivalentes según Claude Code (con suscripción no es un cobro: es lo que consume de tu límite): un feature de mantenimiento completo — 27 tareas, unas 750 líneas con sus tests — salió en unos 11 USD: 2 el arranque sobre el sistema heredado (una vez por proyecto), 6 sus tres documentos y 3 construir sus 7 lotes. Un cambio chico por ruta corta — un pie de página, una línea de código con sus pruebas — salió en 1.4 USD: 1.1 su documento único y 0.3 construirlo. Lo que más pesa no es el texto de stark: son los documentos que cada lote lee completos — a propósito, ver [`REFERENCIA.md`](docs/documentacion/REFERENCIA.md) §6 — y **el modelo de tu sesión**, que es el que construye, revisa y audita (los subagentes planean siempre con Opus). En esa prueba los lotes se construyeron con Sonnet y pasaron todas sus comprobaciones; los mismos tokens con el modelo más caro habrían costado más del triple. Es la palanca más grande que tienes: el modelo se elige con `/model` antes de `/stark:build`.

---

## Para quien modifica stark

El repo se auto-verifica: `python3 scripts/verificar.py` (requiere PyYAML: `pip install -r requirements-dev.txt`) valida frontmatters, fences, links, nombres citados, el manifiesto del plugin y que los casos de `evals/` parseen; `python3 scripts/test_sello.py` (sin dependencias) corre las 730+ comprobaciones RDD; y `claude plugin validate --strict .` comprueba el empaquetado con el validador oficial. El CI ejecuta los tres en cada push y exige subir la versión cuando cambia lo que el plugin entrega. En tus proyectos, los sellos los verifica `sello.py` desde el plugin (lo corren los comandos `/stark:*`) o su copia `python3 .git/hooks/stark-sello.py` (receipts sha256, tags de lote, hook pre-push).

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
