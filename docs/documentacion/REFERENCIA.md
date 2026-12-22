# Referencia de stark

> **Referencia detallada por fase. Para el camino feliz, ve a [`QUICKSTART.md`](QUICKSTART.md).**

Detalle exhaustivo de cada fase: qué esperar del agente, cómo validar su output, y el patrón de ejecución del código. No es un tutorial lineal — para eso está [`QUICKSTART.md`](QUICKSTART.md). ¿Algo se trabó? → [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md). ¿Por qué el framework decide lo que decide? → [`PRINCIPIOS.md`](PRINCIPIOS.md) y [`DECISIONES.md`](DECISIONES.md).

Vocabulario de casos de uso: **nuevo** (greenfield), **reingeniería** (brownfield-rewrite), **mantenimiento** y **prototipo**.

---

## Índice

1. [Fase 1: Init / elegir caso de uso](#1-fase-1-init--elegir-caso-de-uso)
2. [Fase 2: Requirements (levantamiento)](#2-fase-2-requirements-levantamiento)
3. [Fase 3: Prototipo visual (opcional)](#3-fase-3-prototipo-visual-opcional)
4. [Fase 4: Design (diseño técnico)](#4-fase-4-design-diseño-técnico)
5. [Fase 5: Tasks (descomposición)](#5-fase-5-tasks-descomposición)
6. [Fase 6: Build / Ejecución del código](#6-fase-6-build--ejecución-del-código)
7. [Glosario](#7-glosario)

### Tiempo estimado por fase

| Tarea | Tiempo |
|-------|--------|
| Setup inicial del repo | 5–10 minutos |
| Requirements | 30–90 minutos |
| Prototipo (opcional) | 30–60 minutos por iteración + validación del cliente |
| Design | 45–90 minutos |
| Tasks | 20–45 minutos |
| Build (código) | Depende del feature; una tarea = 15–45 min en sesión |

No es rápido. Es predecible. Esa es la diferencia con vibe-coding.

---

## 1. Fase 1: Init / elegir caso de uso

Antes de invocar cualquier agente, decides en qué caso de uso vives. Esto se hace una vez por proyecto (o una vez por feature en mantenimiento). El detalle de instalación según caso está en [`QUICKSTART.md`](QUICKSTART.md); aquí solo el árbol de decisión para los casos límite.

| Tu situación | Caso de uso | Agente inicial |
|--|--|--|
| Cliente nuevo, idea nueva, tienes entrevistas/transcripciones/formularios. | Nuevo (greenfield) | `analista-entrevistas` |
| Sistema legacy roto/anticuado que vas a rehacer. Tienes acceso al código + análisis previo. | Reingeniería | `arqueologo-codigo` |
| Sistema en producción que funciona. Quieres agregar algo sin romper. | Mantenimiento | `analista-feature-mantenimiento` |

### Casos límite

Árbol de decisión: ¿tienes un sistema en producción? **NO** → **nuevo** (inputs: entrevistas, formularios, imágenes). **SÍ** → ¿reescribir arquitectura completa, o solo agregar feature? Reescribir → **reingeniería** (inputs: arqueología previa + código legacy). Agregar → **mantenimiento** (inputs: intent del feature + código en prod; sustrato en §2).

Los dos casos que confunden:

| Tu situación | Resolución |
|--|--|
| Sistema legacy pero el feature nuevo no existe en él (mitad y mitad) | Decide caso por caso: si vas a redescribir el sistema viejo + agregar nuevo, reingeniería + nuevo (dos `requirements.md`). Si vas a respetar el viejo y solo agregar, mantenimiento. |
| Sistema en producción + el feature requiere rehacer arquitectura | NO es mantenimiento. Es reingeniería parcial del módulo afectado primero, después feature de mantenimiento. |

**Instalación del framework en mantenimiento:** NO creas un repo nuevo ni copias nada encima del legacy — stark es un plugin de Claude Code instalado en tu máquina; abres Claude Code en la raíz del repo en producción y corres `/stark:init mantenimiento`. El paso a paso está en [`QUICKSTART.md`](QUICKSTART.md). ⚠️ Si el repo legacy ya tiene `CLAUDE.md` en raíz o `.claude/` propio, no chocan con el plugin, pero léelos: el sustrato que genera `onboarding` va en `docs/CLAUDE.md`, no pisa el de la raíz.

---

## 2. Fase 2: Requirements (levantamiento)

Esta fase produce el `requirements.md` correspondiente a tu caso. Tres caminos:

| Caso de uso | Subagente | Output |
|--|--|--|
| Nuevo | `analista-entrevistas` | `docs/requirements.md` (sistema completo) |
| Reingeniería | `arqueologo-codigo` | `docs/requirements.md` (sistema completo, descrito desde código) |
| Mantenimiento | `analista-feature-mantenimiento` | `docs/features/<slug>/requirements.md` (delta del feature) |

### 2A. Nuevo — usando `analista-entrevistas`

Mete en `docs/inputs/` todo lo que tengas (transcripciones, screenshots, fotos de diagramas, PDFs, notas); el agente lee todo. Corre `/stark:requirements`: el comando invoca al agente y, cuando apruebas, sella el documento. A mano, invocando al subagente (sin el sellado que hace el comando):

```
Use the analista-entrevistas subagent to produce docs/requirements.md
from the material in docs/inputs/
```

#### Qué esperar

El agente ejecuta 5 fases internamente y **te pregunta una sola vez**: se detiene, la sesión te muestra su lectura inicial y sus preguntas numeradas, respondes por número y se reanuda el mismo agente. El documento lo revisas completo al final. Así trabajan todos los agentes de stark.

| Fase del agente | Qué hace | Tu trabajo |
|--|--|--|
| 1. Inventario | Lee todo el material y resume qué entendió. | Nada todavía: el resumen llega con las preguntas. |
| 2. Identificación de huecos | Te entrega, en una sola ronda, su resumen y preguntas numeradas sobre cosas ambiguas, casos borde no cubiertos, actores no definidos, restricciones no funcionales ausentes. | Corregir el resumen si malinterpretó algo y responder **TODAS** las preguntas por número. No le dejes rellenar con suposiciones. |
| 3. Síntesis | Escribe el `requirements.md` completo. | Nada todavía. |
| 4. Auto-validación | Ejecuta el checklist del SKILL contra el archivo. Te reporta cada ítem como ✅ o ❌. | Esperar a que llegue a 100% ✅. |
| 5. Cierre | Declara "listo para revisión final". No te pide un "aprobado". | Revisar el documento completo (cada Requirement N: ¿captura lo levantado?, ¿falta o sobra algo?) y aprobar — invocando la fase siguiente o diciéndolo — o pedir cambios: los aplica el mismo agente. |

#### Cómo validar el output

Antes de aprobar, verifica manualmente:

- [ ] Cada `### Requirement N` tiene una **User Story:** en español con la fórmula completa "Como X, quiero Y, para Z".
- [ ] Cada Requirement tiene al menos un criterio EARS en inglés.
- [ ] Los criterios usan **SOLO** `SHALL` (nunca `should`, `would`, `may`).
- [ ] No hay implementación (frameworks, librerías, bases de datos específicas) — eso va en design, no aquí.
- [ ] Existe la sección `## Out of Scope` con cosas explícitas que NO se van a hacer.
- [ ] Tú puedes leer el documento de corrido y entender qué hay que construir.

Si todo eso está, aprueba: invoca la fase siguiente (`/stark:design`, o `/stark:prototype`) — avanzar es aprobar — o dilo, y confirma el sellado cuando Claude Code te lo pida. Si no, pide los cambios específicos y el agente itera.

### 2B. Reingeniería — usando `arqueologo-codigo`

Mete en `docs/analysis/` tus `.md` de análisis arqueológico previo. Asegúrate de que el código legacy esté accesible. Corre `/stark:requirements`. A mano, invocando al subagente (sin el sellado que hace el comando):

```
Use the arqueologo-codigo subagent to produce docs/requirements.md
from the analysis in docs/analysis/ and the legacy code in [ruta_al_código]
```

#### Qué esperar

Similar al analista, pero el agente clasifica cada comportamiento en una categoría:

- **feature intencional** (alta confianza, va al `requirements.md`)
- **probable feature** (media confianza, va con anotación)
- **probable bug** (NO va al requirements, va a sección Detected Anomalies para que tú decidas)
- **ambiguo** (te pregunta antes de clasificar)

Cada criterio derivado de código lleva un comentario de trazabilidad:

```
1. WHEN the user clicks "Calcular" THE SYSTEM SHALL recalculate all fields.
   <!-- confidence: high; source: src/forms/calc.js:142-178 -->
```

Además de la estructura normal, este `requirements.md` tendrá secciones extras: `## Detected Anomalies` (cosas que parecen bug, tú decides si se preservan o corrigen), `## Open Questions` (lo que ni el agente ni tú resolvieron al momento) y `## Coverage Map` (tabla "módulo legacy → Requirement que lo cubre", para detectar código huérfano o requirements sin código).

#### Cómo validar

Mismo checklist que nuevo, **MÁS:**

- [ ] Cada criterio derivado de código tiene su `<!-- confidence: X; source: Y -->`.
- [ ] No quedan criterios con confianza `low` sin resolución (o se promovieron, o se movieron a `Open Questions`).
- [ ] La sección `## Detected Anomalies` tiene contenido si se detectaron cosas raras.
- [ ] La sección `## Coverage Map` está completa.

### 2C. Mantenimiento — usando `analista-feature-mantenimiento`

Pipeline para agregar un feature a un sistema en producción sin romper lo que ya funciona.

#### Pre-requisito recomendado: generar el sustrato

Antes del primer feature, una sola vez por repo. `/stark:init mantenimiento` ya corre las dos skills; para regenerarlas por separado:

```
/stark:onboarding         → genera docs/CLAUDE.md y docs/BIG_PICTURE.md
/stark:reglas-negocio     → genera docs/REGLAS_DE_NEGOCIO.md
```

Los tres archivos viven en `docs/` raíz (no dentro de `features/`) porque aplican a todo el sistema. El agente de mantenimiento los lee como contexto base. **Si no los generas:** el pipeline funciona igual, pero el agente infiere más del código y aumenta la probabilidad de perder invariantes. Inversión: 5–10 minutos cada skill, una vez por sistema.

Al validar el sustrato no solo revises lo encontrado: `REGLAS_DE_NEGOCIO.md` trae estado de procedencia por regla (`confirmada` / `inferida` / `en-duda`) y una sección 11 de **Descubrimiento** con contradicciones, zonas no comprendidas y preguntas abiertas para el Stakeholder técnico. Cada respuesta con nombre promueve la regla a `confirmada`; lo que quede `en-duda` exigirá decisión explícita en cada feature que lo toque (`DECISIONES.md` B-D11 y B-D12).

#### Preparar el feature

Define un slug (kebab-case: `exportar-reportes-pdf`, `auth-mfa`). Si se lo diste a `/stark:init`, ya creó `docs/features/<slug>/intent.md` desde la plantilla del plugin: rellénalo. Secciones del template: **Qué queremos**, **Por qué**, **Quién pidió**, **En qué área del sistema vive** (intuición inicial), **Out of scope explícito**, **Pistas técnicas conocidas** (opcional), **Stakeholder técnico**, **Fecha de pedido / urgencia** y **Notas adicionales**. Escríbelo en prosa libre — es un input para el agente, no un documento formal; él lo refina y formaliza después. Para un cambio chico puedes saltarte la plantilla: `/stark:requirements <slug> <descripción>` crea el `intent.md` con tus palabras textuales, y el analista pregunta lo que falte. Corre `/stark:requirements <slug>`. A mano, invocando al subagente (sin el sellado que hace el comando):

```
Use the analista-feature-mantenimiento subagent to produce
docs/features/<slug>/requirements.md from the intent at
docs/features/<slug>/intent.md and the production code in this repo
```

#### Qué esperar

El agente va a ejecutar 7 fases internamente y te pregunta una sola vez, al terminar la fase 4 (funciona igual que en 2A).

| Fase del agente | Qué hace | Tu trabajo |
|--|--|--|
| 1. Lectura del intent + sustrato | Lee `intent.md`, `docs/CLAUDE.md`, `docs/BIG_PICTURE.md`, `docs/REGLAS_DE_NEGOCIO.md` (si existen), mapea estructura del código y resume qué encontró. | Nada todavía. |
| 2. Triangulación intent ↔ código | Para cada capacidad del intent, localiza módulos relacionados en el código y mapea Surface of Contact (qué módulos toca el feature, lee, modifica, o NO toca). | Nada todavía. |
| 3. Identificación de invariantes | Infiere invariantes preservadas (comportamientos del sistema que NO deben cambiar) con referencias al código y su estado de procedencia. Las que duda van, numeradas (I.1, I.2, ...), a su ronda de preguntas. | Nada todavía. |
| 4. Resolución de huecos | Te entrega su única ronda: el resumen de su lectura, las invariantes en duda y preguntas numeradas sobre actores, casos borde, NFR del feature, out-of-scope, términos ambiguos. Si falta sustrato, lo dice ahí. | Corregir la lectura, confirmar o descartar cada invariante (lo `en-duda` no se blinda — va a decisión explícita; mejor sobre-listar y descartar que omitir) y responder **TODAS** las preguntas por número. |
| 5. Síntesis | Escribe el `requirements.md` completo. | Nada todavía. |
| 6. Auto-validación | Ejecuta el checklist del SKILL contra el archivo. Reporta ✅ / ❌. | Esperar a 100% ✅. |
| 7. Cierre | Declara "listo para revisión final". | Revisar el documento completo — Surface of Contact (fila por fila) e Invariantes Preservadas son lo más crítico — y aprobar, o pedir cambios. |

#### Cómo validar el output

El `requirements.md` de mantenimiento es distinto del de nuevo. Verifica:

- [ ] Existe sección `## Contexto` con qué/por qué/quién/dónde vive el feature.
- [ ] Existe sección `## Surface of Contact` con tabla rellena. Cada fila lista un módulo/archivo/endpoint/tabla que el feature toca, lee, o explícitamente NO toca, con su nivel de riesgo.
- [ ] Existe sección `## Invariantes Preservadas` con mínimo una invariante numerada **I.N**, cada una con comentario `<!-- source: archivo:líneas -->` y su estado (`confirmada` | `inferida`) — ninguna `en-duda` listada como invariante.
- [ ] Existe `## Decisiones sobre hallazgos en-duda` sin filas sin decisión (o con "Sin hallazgos en-duda en la superficie de este feature").
- [ ] La línea `> Ruta:` existe con justificación de superficie tocada; si es corta, cumple los cuatro criterios de `DECISIONES.md` B-D13 (o es su caso de solo presentación) e incorpora `## Encaje de diseño` y `## Tasks por riesgo`.
- [ ] Existe sección `## Tests Existentes a Preservar` con tabla que indica qué tests cubren cada invariante (y cuáles son gaps sin test).
- [ ] Existe sección `## Requirements (del delta)` con al menos un `### Requirement N` que describe solo el feature nuevo, no el sistema.
- [ ] Cada Requirement con **User Story:** "Como X, quiero Y, para Z". en español.
- [ ] Acceptance Criteria en inglés con `SHALL` únicamente.
- [ ] Existe sección `## Out of Scope (del feature)` explícita.
- [ ] El requirements **NO** documenta el sistema completo — solo el delta.
- [ ] El requirements **NO** propone reescribir arquitectura existente. Si lo hace, pausa: probablemente el caso correcto es reingeniería, no mantenimiento.

Si todo está, aprueba — invocando la fase que sigue, o diciéndolo — según la ruta: prototipo opcional si trae UI nueva, Fase 4 (design) en ruta completa, o directo a build en ruta corta.

#### Ruta corta (cambios de bajo riesgo)

El agente propone la ruta en la línea `> Ruta:` del requirements, con justificación de superficie tocada — criterios en `DECISIONES.md` B-D13: dinero, UI, permisos, integraciones, schema o zonas `en-duda` la mandan a completa aunque el cambio sea de una línea. La excepción es el cambio **solo de presentación** (textos fijos, estilos, imágenes, o el acomodo de lo que ya está en pantalla; nada que muestre datos que antes no se veían, ni campos, acciones o condiciones nuevas): va corto aunque lo vea el usuario final. Tú confirmas en el gate: puedes subirla a completa, nunca bajarla. Si queda corta, el mismo `requirements.md` incorpora `## Encaje de diseño` y `## Tasks por riesgo`, el gate único aprueba el documento completo, te saltas las Fases 4 y 5, y pasas directo a build. Regression Shield y No-Regression Validation siguen siendo obligatorias.

#### Caso especial: el feature requiere cambiar arquitectura

Si descubres que el feature no se puede meter sin tocar arquitectura existente (ej. necesitas Redis y el sistema no lo tenía, o el feature implica rehacer el módulo de auth), el agente te lo señala como **alerta crítica**. Opciones:

1. **Salir del pipeline de mantenimiento** y planear una reingeniería del módulo afectado antes del feature. Después, volver a mantenimiento para el feature.
2. **Reducir scope del feature** para evitar el cambio arquitectónico.
3. **Aceptar el cambio arquitectónico** y documentarlo explícitamente con un ADR especial en el design (eso ya es mantenimiento con riesgo elevado — el humano decide).

El framework no te obliga a una opción — **te obliga a hacer explícita la decisión.**

---

## 3. Fase 3: Prototipo visual (opcional)

Opcional y transversal a los tres casos. Aplica cuando el proyecto o feature tiene UI relevante y quieres validar visualmente con el cliente antes de pasar a diseño técnico. Si es backend puro, CLI o librería, sáltala.

### Pre-requisito

- **Nuevo / reingeniería:** `docs/requirements.md` aprobado por ti.
- **Mantenimiento:** `docs/features/<slug>/requirements.md` aprobado por ti, y el feature introduce UI nueva o cambios visuales que el cliente quiere validar.

### Diferencia de path según caso

| Caso de uso | Carpeta del prototipo |
|--|--|
| Nuevo / reingeniería | `docs/prototype/` |
| Mantenimiento | `docs/features/<slug>/prototype/` |

El agente `prototipador-visual` detecta automáticamente cuál usar leyendo qué `requirements.md` está aprobado. Si dudas, pasa el path explícitamente en la invocación.

### ¿Cuándo usarla?

| Tu situación | ¿Invocar prototipo? |
|--|--|
| Proyecto con UI, cliente no-técnico que necesita "ver para creer" | Sí |
| Proyecto con UI, pero el flujo es tan simple que con requirements queda claro | Probablemente no |
| Backend puro, CLI, librería sin frontend | No |

**La regla práctica:** si sospechas que el cliente va a decir "no, así no" cuando vea la UI final, vale la pena invertir en esta fase. Es 100x más barato cambiar un HTML throwaway que código de producción.

### Preparar el material (opcional pero recomendado)

Crea `docs/prototype/context/` y mete lo que tengas: `branding.md` (colores, tipografía, tono), `logos/` (PNG, SVG), `referencias/` (screenshots de competidores, inspiración). Si no tienes nada, el agente genera con placeholders genéricos en la primera iteración (colores neutros, logo `[LOGO]` en cuadro gris, tipografía del sistema). El branding se incorpora en iteraciones posteriores. Corre `/stark:prototype`. A mano, invocando al subagente (sin el sellado que hace el comando):

```
Use the prototipador-visual subagent to produce docs/prototype/
```

### Qué esperar (iteración 1)

| Fase del agente | Qué hace | Tu trabajo |
|--|--|--|
| 1. Lectura | Lee `requirements.md`, `context/` y `CONSTITUTION.md` (si existe). Resume: cantidad de requirements, pantallas inferidas, estado del branding, plataforma de despliegue. | Nada todavía. |
| 2. Plataforma | Si no está en `CONSTITUTION.md`, te pregunta dónde desplegar (Railway default, Netlify, Vercel, Cloudflare Pages, GitHub Pages, manual): es su única ronda, y trae el resumen de su lectura. | Elegir con un número (y corregir la lectura si hace falta). |
| 3. Inventario de pantallas | Lista las pantallas que va a generar, para qué Requirement aplica cada una, y qué interacciones serán simuladas vs. estáticas. | Nada todavía: el inventario abre su reporte de cierre. |
| 4. Generación | Genera `docs/prototype/` completo: HTML + Tailwind CDN, banner permanente "MOCKUP NO FUNCIONAL", datos falsos, `server.js` con basic auth, `DEPLOY.md`, y `validation-log-v1.md` vacío. | Revisar los archivos generados. |
| 5. Auto-validación | Ejecuta checklist del SKILL ítem por ítem. Reporta ✅ o ❌. | Esperar 100% ✅. |
| 6. Cierre | Te dice que despliegues manualmente con las instrucciones de `DEPLOY.md`. | Desplegar, mostrar al cliente. |

**Importante:** el agente **NO** hace `git push` ni despliega por su cuenta. Tú controlas qué se publica. Si quieres que él haga push, díselo explícitamente en la sesión.

### Despliegue (tú lo haces)

Sigue las instrucciones del `DEPLOY.md` del prototipo. El setup detallado por plataforma vive en [`DECISIONES.md`](DECISIONES.md) §A5.

### El loop iterativo con el cliente

Se repite hasta que el cliente apruebe:

1. Le muestras al cliente la URL desplegada con las credenciales.
2. El cliente da feedback (verbal, por Slack, Loom, lo que sea).
3. Tú transcribes el feedback en `docs/prototype/validation-log-v1.md`:
   - **Cambios cosméticos** → lo que el agente puede iterar en HTML (color, posición, texto).
   - **Cambios estructurales** → cosas que implican requirements nuevos (rol nuevo, entidad nueva, flujo nuevo).
   - **Preguntas sin resolver** → dudas que quedaron abiertas.
4. Decisión: marcas si está aprobado, si necesita otra iteración, o si hay que volver al analista.
5. Corres `/stark:prototype` de nuevo y le dices que itere con ese log (o, a mano, invocas al agente):
   ```
   Use the prototipador-visual subagent to iterate on docs/prototype/
   based on validation-log-v1.md
   ```
6. El agente genera v2, tú despliegas, muestras, transcribes, repites.

#### Cambios estructurales: la válvula de retorno

Si el cliente pide algo que no está en requirements (un actor nuevo, una entidad nueva, un flujo completo nuevo, una integración externa), el agente se detiene. No intenta resolverlo en HTML — eso rompería la trazabilidad EARS. El flujo es:

1. El agente te avisa: "Esto es un cambio estructural, necesita pasar por el analista del pipeline."
2. Tú invocas al analista del pipeline (`analista-entrevistas`; en mantenimiento, `analista-feature-mantenimiento`) para actualizar el `requirements.md` correspondiente.
3. Apruebas el requirements actualizado (gate humano normal).
4. Vuelves a invocar al `prototipador-visual` con el contexto enriquecido.

### Cuándo cerrar el loop

Cuando el cliente aprueba explícitamente:

- En el header del último `validation-log-v{N}.md`, marca `Status: APROBADO por cliente el YYYY-MM-DD`.
- Commit final con tag `prototype-approved-v{N}`.

Sin esa aprobación explícita, **no avances a Fase 4 (design).**

### Cómo validar antes de mostrar al cliente

Antes de cada despliegue, verifica:

- [ ] Todas las pantallas tienen el banner fijo amarillo "MOCKUP NO FUNCIONAL" (no removible).
- [ ] Los datos visibles son obviamente falsos ("Cliente Demo", "$1,234.56", "usuario@ejemplo.com").
- [ ] El HTML usa solo Tailwind CDN + JS vanilla o Alpine.js por CDN — no hay React, Vue ni nada con build.
- [ ] `DEPLOY.md` tiene instrucciones claras y NO contiene credenciales reales.
- [ ] Los clicks navegan entre pantallas pero no ejecutan lógica de negocio real.
- [ ] Si hubo cambios estructurales, se canalizaron al analista del pipeline antes de iterar.

### Heurísticas importantes

- **Iteración 1 no necesita branding.** Valida estructura y flujo, no pulido visual.
- **Si llegas a la iteración 3 o superior acumulando 3+ cambios estructurales**, el problema está en `requirements.md`. Vuelve al analista para una pasada completa.
- **El prototipo NO decide el stack.** Que esté en HTML+Tailwind no significa que el sistema final lo será. Eso lo decide `design.md`.
- **El prototipo es throwaway.** No se reutiliza como código de producción.

Si el cliente aprobó el prototipo, pasa a la [Fase 4](#4-fase-4-design-diseño-técnico) con `/stark:design`.

---

## 4. Fase 4: Design (diseño técnico)

Distinto agente según caso: `/stark:design` elige el correcto.

| Caso de uso | Subagente | Output |
|--|--|--|
| Nuevo / reingeniería | `disenador-arquitecto` | `docs/design.md` |
| Mantenimiento | `disenador-delta-mantenimiento` | `docs/features/<slug>/design.md` |

### Pre-requisito

- **Nuevo / reingeniería:** `docs/requirements.md` aprobado por ti.
- **Mantenimiento:** `docs/features/<slug>/requirements.md` aprobado por ti. Si quedó en **ruta corta**, esta fase no aplica: el encaje de diseño ya vive en el requirements (ver §2C).

### (Opcional pero recomendado) Crea un `CONSTITUTION.md`

Antes de invocar al diseñador, si tienes decisiones técnicas estándar del proyecto o del cliente (stack obligatorio, patrones, librerías vetadas, estándares de código, umbrales de calidad), copia `templates/CONSTITUTION.md` a la raíz como `CONSTITUTION.md` y llénalo. Los agentes lo tratan como restricciones duras en TODAS las fases: el diseñador usa sus decisiones sin preguntar, `/stark:build` aplica sus estándares al escribir código y verifica sus umbrales al cerrar cada lote, y `/stark:review` / `/stark:audit` cazan sus violaciones como severidad alta. La plantilla trae la regla clave de blindaje: si algo necesita contradecir la constitución, el agente se detiene con alerta crítica — la resuelve el humano editando la constitución o el artefacto, nunca el agente en silencio. Sin `CONSTITUTION.md`, el diseñador te va a preguntar el stack en la Fase 2 de su workflow y el codificador solo tendrá los Principios como guía.

### Invocación

Corre `/stark:design` (en mantenimiento, `/stark:design <slug>`): el comando comprueba que el requirements esté aprobado, invoca al agente y, cuando apruebas, sella el documento. A mano, invocando al subagente (sin el sellado que hace el comando):

**Nuevo / reingeniería:**

```
Use the disenador-arquitecto subagent to produce docs/design.md
```

**Mantenimiento:**

```
Use the disenador-delta-mantenimiento subagent to produce
docs/features/<slug>/design.md
```

### Qué esperar (nuevo + reingeniería)

Funciona igual que en requirements (2A): una sola ronda de preguntas y el documento completo al final. Vale también para mantenimiento y para tasks.

| Fase del agente | Qué hace | Tu trabajo |
|--|--|--|
| 1. Lectura | Lee `requirements.md` y `CONSTITUTION.md` si existe. Resume cuántos Requirements detectó y qué decisiones técnicas faltan. | Nada todavía. |
| 2. Decisiones técnicas | Te entrega, en una sola ronda, su resumen y preguntas numeradas sobre stack, persistencia, despliegue, autenticación, integraciones. | Responder. Si ya están en `CONSTITUTION.md`, el agente las usa sin preguntar. |
| 3. Generación | Escribe el `design.md` completo, con sus 9 secciones. | Nada todavía. |
| 4. Trazabilidad | Construye la tabla final conectando cada criterio EARS → componente → test. | Verificar que no haya huecos. |
| 5. Auto-validación | Ejecuta checklist del SKILL. | Esperar 100% ✅. |
| 6. Cierre | Declara listo. | Revisar el documento completo; apruebas o pides cambios. |

### Qué esperar (mantenimiento)

El agente `disenador-delta-mantenimiento` ejecuta 7 fases internas (similares pero acotadas al delta):

| Fase del agente | Qué hace | Tu trabajo |
|--|--|--|
| 1. Lectura completa | Lee `requirements.md` del feature, `BIG_PICTURE.md`, `REGLAS_DE_NEGOCIO.md`, `CONSTITUTION.md` si existen, y los componentes listados en Surface of Contact. Resume stack heredado, patrones detectados, componentes del delta. | Nada todavía. |
| 2. Mapeo de invariantes a tests | Para cada invariante del requirements, identifica si tiene test existente. Las que no tienen test van a Regression Shield. | Nada todavía. |
| 3. Decisiones técnicas (solo del delta) | Si quedan dudas, su única ronda: el resumen de su lectura y preguntas numeradas sobre decisiones **NUEVAS** del feature. NO te pregunta stack porque está heredado. | Responder. Si una decisión nueva contradice una decisión heredada, el agente te alerta — decides cómo proceder. |
| 4. Generación | Escribe el design delta completo, con sus 9 secciones (hasta 600 líneas, sin mínimo: un delta chico da un design corto). | Nada todavía. |
| 5. Validación de no-invasión | Cruza componentes del design contra Surface of Contact del requirements. Si el design propone tocar algo no autorizado, te alerta. | Decidir: actualizar Surface of Contact (vuelta al analista) o quitar del design. |
| 6. Auto-validación | Checklist del SKILL `sdd-design-delta`. | Esperar 100% ✅. |
| 7. Cierre | Declara listo. | Revisar el documento completo — la sección 2.2 (Delta Architecture con Mermaid) y la sección 8 (tabla invariantes → tests) son las más críticas —; apruebas o pides cambios. |

### Las 9 secciones que debe tener el `design.md`

**Nuevo / reingeniería** (`docs/design.md`):

1. Overview
2. Architecture (con diagrama Mermaid)
3. Data Model
4. Interface Contracts
5. Technical Decisions (ADRs)
6. Critical Flows (diagramas de secuencia Mermaid)
7. Error & Edge Case Strategy
8. Testing Strategy
9. Traceability (tabla obligatoria)

**Mantenimiento** (`docs/features/<slug>/design.md`) — mismas 9 secciones pero acotadas al delta:

1. Overview del Delta
2. Architecture (2.1 Arquitectura Heredada inmutable + 2.2 Delta Architecture con Mermaid diferenciando nuevo/modificado/existente)
3. Data Model Delta (solo entidades nuevas o modificaciones, `ALTER` explícito si modifica)
4. Interface Contracts Delta (endpoints nuevos + extensiones a existentes con qué preservan)
5. Technical Decisions (ADRs del delta, prefijo ADR-D001) + sección "Decisiones heredadas que se mantienen"
6. Critical Flows Afectados + sección "Coexistencia con flujos existentes"
7. Error & Edge Case Strategy del Delta
8. Testing Strategy (delta + tabla obligatoria invariantes → tests de regresión)
9. Traceability (tabla doble: criterios EARS del delta + invariantes preservadas)

### Cómo validar

**Nuevo / reingeniería:**

- [ ] Tiene las 9 secciones en orden.
- [ ] No pasa de 800 líneas (sin mínimo: lo que no aplica no se rellena). Si pasa de 800, el feature es muy grande y hay que partirlo en sub-features.
- [ ] Cero funciones completas de código (pseudocódigo está bien, código no).
- [ ] Cada ADR tiene consecuencias positivas **Y NEGATIVAS** (si no, la decisión no se pensó).
- [ ] Los errores están tipados como enum ("USER_NOT_FOUND"), no descritos en prosa.
- [ ] La tabla de Traceability está completa: cada criterio EARS aparece con su componente y su test.
- [ ] Las reglas de «siempre» o «nunca» (quién puede ver o cambiar qué, estados, dinero) traen su propiedad escrita en la Testing Strategy. Si hay recursos con dueño o con rol, revisa la **lista de rutas públicas**: todo lo que no esté ahí exigirá sesión.
- [ ] Seguridad: si el design marca datos sensibles, trae la tabla de Criptografía. Si se aparta de la línea base del Principio 2, hay un ADR que lo dice — y su consecuencia negativa es el riesgo que aceptas al aprobar. Es lo único de seguridad que te toca revisar: lo demás se aplica solo.

**Mantenimiento (adicional a lo anterior):**

- [ ] Entre 200–600 líneas (más corto porque es solo delta).
- [ ] La sección 2 tiene 2.1 Arquitectura Heredada **Y** 2.2 Delta Architecture.
- [ ] El diagrama Mermaid de 2.2 distingue visualmente componentes nuevos / modificados / existentes (colores o estilos distintos).
- [ ] Ningún componente del design queda fuera de la Surface of Contact del requirements (no se invade territorio no autorizado).
- [ ] La sección 6 tiene "Coexistencia con flujos existentes" si Surface of Contact tiene filas riesgo medio/alto.
- [ ] ADRs solo para decisiones **NUEVAS** del delta (prefijo ADR-D001). Decisiones heredadas se citan, no se redeciden.
- [ ] Sección 8 tiene tabla Invariante → Test que la valida → ¿Existe hoy?. Cualquier invariante sin test existente lleva tarea de blindaje en `tasks.md`.
- [ ] Sección 9 Traceability tiene doble tabla: criterios EARS del delta + invariantes preservadas.
- [ ] Cambios en data model son compatibles hacia atrás (`NOT NULL` con `DEFAULT`, etc.).

Si todo está, aprueba: invoca `/stark:tasks` — avanzar es aprobar — o dilo, y confirma el sellado cuando Claude Code te lo pida.

---

## 5. Fase 5: Tasks (descomposición)

Distinto agente según caso: `/stark:tasks` elige el correcto.

| Caso de uso | Subagente | Output | Orden |
|--|--|--|--|
| Nuevo / reingeniería | `descompositor-tareas` | `docs/tasks.md` | Rebanadas verticales (default); por capa solo si el design declara `layered` |
| Mantenimiento | `descompositor-riesgo-mantenimiento` | `docs/features/<slug>/tasks.md` | Por riesgo de regresión |

### Pre-requisito

- **Nuevo / reingeniería:** `docs/design.md` aprobado por ti.
- **Mantenimiento:** `docs/features/<slug>/design.md` aprobado por ti. Si el feature va en **ruta corta**, esta fase no aplica: las tasks por riesgo ya viven en el requirements (ver §2C).

### Invocación

Corre `/stark:tasks` (en mantenimiento, `/stark:tasks <slug>`): el comando comprueba que el design esté aprobado, invoca al agente y, cuando apruebas, sella el plan. A mano, invocando al subagente (sin el sellado que hace el comando):

**Nuevo / reingeniería:**

```
Use the descompositor-tareas subagent to produce docs/tasks.md
```

**Mantenimiento:**

```
Use the descompositor-riesgo-mantenimiento subagent to produce
docs/features/<slug>/tasks.md
```

### Qué esperar (nuevo / reingeniería)

El agente:

1. Lee `design.md` y `requirements.md` completos.
2. Estima cuántas tareas va a generar; solo pregunta si un riesgo de descomposición cambia el documento.
3. Mapea cada criterio EARS a tarea(s) tentativa(s).
4. Genera el `tasks.md`. Por default usa **walking skeleton + rebanadas verticales** (`delivery_strategy: vertical`): cada Slice atraviesa las capas necesarias para entregar valor end-to-end. Solo si el `design.md` declara `delivery_strategy: layered` lo descompone por capas (Setup → Data Model → Data Access → Business Logic → API → UI → Integration Tests → Documentation).
5. Cada tarea tiene checkbox, número, verbo concreto, sub-pasos, criterio de hecho, y footer _Requirements: X.Y_.
6. Hace una pasada de podado (quita redundantes, parte las grandes, promueve tests a tareas independientes).
7. Auto-valida.

### Qué esperar (mantenimiento)

El agente `descompositor-riesgo-mantenimiento`:

1. Lee `design.md` delta y `requirements.md` delta completos.
2. Mapea estructura de tests existentes (con Glob/Read).
3. Estima cantidad de tareas, cuántas invariantes a blindar y cuántos puntos de integración aislados (va en su reporte de cierre).
4. Genera el `tasks.md` con estructura por riesgo:
   - **Regression Shield** (PRIMERO): verificar suite existente + Blindar invariantes sin test
   - **Spike** (opcional)
   - **Data Model Delta** (si aplica)
   - **Backend Delta**
   - **API Delta**
   - **Frontend Delta** (si aplica)
   - **Integration** (una tarea aislada por punto de coexistencia)
   - **Integration Tests** (E2E del feature)
   - **Documentation**
   - **No-Regression Validation** (ÚLTIMO): suite completa + verificar todas las invariantes
5. Cada tarea con footer doble: _Requirements: X.Y_ | _Invariants: I.A_.
6. Hace pasada de podado y auto-valida.

### Cómo validar

**Nuevo / reingeniería:**

- [ ] El archivo está organizado por rebanadas verticales (walking skeleton + slices end-to-end); por capas solo si el design declaró `delivery_strategy: layered`.
- [ ] Cada tarea tiene los 5 elementos (checkbox + número + verbo + sub-pasos + criterio de hecho) más el footer.
- [ ] Tareas son chiquitas (1–3 archivos, 50–200 líneas estimadas).
- [ ] Tests están como tareas independientes, no como sub-pasos.
- [ ] Cada criterio EARS del `requirements.md` aparece referenciado en la tarea que lo cumple y en una tarea de tests. Lo comprueba `sello.py` al sellar el plan (sin sellar: `sello.py cobertura <tasks.md>`); lo que se deja fuera a propósito va escrito en el plan como `_Sin cubrir: X.Y_` y su motivo.
- [ ] Hay al menos una tarea de tests E2E al final.

**Mantenimiento (adicional):**

- [ ] La primera sección es `## Regression Shield`. Tiene al menos: tarea 1 = ejecutar suite existente + una tarea Blindar por cada invariante sin test.
- [ ] Las tareas con verbo Blindar van **ANTES** de las tareas que modifican el módulo correspondiente.
- [ ] Cada tarea tiene footer doble: _Requirements: X.Y_ | _Invariants: I.A_ (al menos uno con referencia; ambos `-` solo en tareas estructurales: gate de suite, Spike, Documentation).
- [ ] Las tareas de Modificar declaran explícitamente **QUÉ preservar** (referencia a la invariante correspondiente).
- [ ] Sección `## Integration` tiene una tarea aislada por cada punto de coexistencia (cada fila de Surface of Contact con riesgo medio/alto). NO se agrupan.
- [ ] La última sección es `## No-Regression Validation` con una tarea final de verbo Verificar regresión que cubre **TODAS** las invariantes.
- [ ] Cada invariante del requirements aparece referenciada en al menos una tarea.
- [ ] Cada criterio EARS del delta aparece referenciado en al menos una tarea de implementación y en una de tests.

### Antes de aprobar el plan

Léelo buscando lo que el agente no ve. Lo que cuesta minutos aquí ahorra horas en la construcción:

- Tareas demasiado grandes que el agente no partió.
- Tareas redundantes "por completitud".
- Tests escondidos como sub-pasos.
- **(Mantenimiento)** Tareas de integración agrupadas: va una por punto de coexistencia.
- **(Mantenimiento)** Tareas de modificación sin invariante a preservar: revisa si falta su blindaje en el Regression Shield.

Pídele los cambios al agente en vez de editar a mano: la cobertura de criterios se vuelve a comprobar al sellar.

---

## 6. Fase 6: Build / Ejecución del código

Aquí ya no trabajan los subagentes: construye tu sesión de Claude Code, con `/stark:build`, **un lote a la vez** y con tu revisión al cerrar cada lote.

```
/stark:build Slice 1        ← un Slice del plan
/stark:build 4-7            ← o un rango de tareas
/stark:build                ← sin argumento: propone el siguiente lote sin completar y te lo confirma
```

En mantenimiento lleva el nombre corto del feature: `/stark:build <slug>`.

### Qué es un lote

Un grupo de tareas contiguas que se construyen en una sola conversación: en modo vertical (el default), una **rebanada vertical** — un Slice completo, demostrable de punta a punta —; en modo `layered` o en mantenimiento, las tareas contiguas de una misma capa o sección. Si un Slice es enorme, pártelo por tamaño; no mezcles features ni capas distintas en un lote.

**Van solas, nunca en lote:**

- Las tareas de validación (`Validar integración…`, `Verificar regresión`): son puntos de control donde **tú** decides si lo anterior quedó bien.
- Las tareas con una decisión humana pendiente (un ADR que aún no apruebas).
- **(Mantenimiento)** El Regression Shield y la No-Regression Validation final.

### Qué hace `/stark:build` en cada lote

1. **Comprueba que el plan esté aprobado.** Si nunca se selló, invocar el build es tu aprobación: lo sella y Claude Code te pide confirmarlo. Si el plan cambió después de aprobarse, se detiene: avanzar no re-aprueba.
2. **Lee la especificación completa del lote, una sola vez** — requirements y design íntegros — y construye solo lo que dicen. Si algo no está especificado o es ambiguo, se detiene y te pregunta: no infiere.
3. **Construye las tareas en orden**, con sus pruebas. Cada prueba lleva en su nombre el criterio que demuestra (`[1.2]`).
4. **Se revisa antes de entregarte el lote**: pasa su propio cambio por los criterios de seguridad de `/stark:review` y comprueba que cada criterio del lote tenga su prueba. Lo que encuentra lo corrige él; a ti te llega el lote ya revisado.
5. **Te entrega el lote** con cómo verificarlo. No marca `[x]`: eso lo haces tú.

### Lo que haces tú

1. Revisas el lote **funcionando**: corres las pruebas, pruebas el sistema, relees el criterio de hecho de cada tarea. El gate valida software que corre y se puede demostrar de punta a punta, no código que compila.
2. Marcas `[x]` las tareas que pasen. Marcarlas no invalida el sello del plan: el estado de los checkboxes no es contenido aprobado.
3. Apruebas el lote — diciéndolo, o invocando el lote siguiente: avanzar es aprobar. stark sella el commit validado (`sello.py sellar-lote <id> --tests "<suite>" --tareas <tareas>`) y Claude Code te pide confirmarlo: **ese clic es tu firma**. Con la suite del proyecto, el sello la ejecuta sobre ese commit y solo sella en verde.
4. `git push` cuando quieras: el tag del lote viaja con el código.

### El siguiente lote: ¿misma conversación o una nueva?

| Señal | Qué hacer |
|--|--|
| El lote anterior pasó tu revisión y el agente sigue coherente | Invoca el siguiente `/stark:build` ahí mismo: el contexto ya está cargado y no se repaga. |
| La conversación ya está muy larga, o el agente repite o confunde cosas | Cierra y abre una conversación nueva para el siguiente lote. |
| Sigue una tarea de validación | Va sola, en su propio `/stark:build`. |

Ante la duda, cierra: recargar el contexto es barato comparado con un lote construido por un agente confundido.

### Por qué el lote lee todo completo

**El código se genera desde la especificación leída, nunca desde lo que el agente recuerde o infiera.** Un token ahorrado a costa de una inferencia incorrecta cuesta una sesión completa de re-trabajo. Por eso el ahorro nunca viene de leer menos especificación: viene de leerla completa **una sola vez por lote** y reutilizar ese contexto en todas sus tareas. Además, Claude cachea lo ya leído, así que mantenerlo a la vista durante el lote cuesta una fracción de leerlo de nuevo.

**En una frase:** contexto completo, pagado una vez por lote. Nunca "contexto recortado para ahorrar".

### Si solo necesitas UNA tarea suelta

Para retomar algo o hacer un arreglo puntual: `/stark:build <número de la tarea>`. Es razonable para una tarea; si vas a hacer varias, el lote siempre gana en costo y en corrección.

### Cómo está construida una tarea

Esta tabla es solo para que entiendas qué significan los símbolos que verás dentro de una tarea al revisar el plan. No tienes que escribir nada de esto: el agente lo interpreta solo.

Cada tarea del `tasks.md` está construida siempre con las mismas piezas. Ejemplo anotado pieza por pieza:

```
- [ ] 3. Definir tipos de dominio y enums en backend/src/types        ← el NÚMERO es lo que le das a /stark:build
  - Crear los tipos de entrada según §3 del design.                   ← § = sección del design a leer
  - ...consumidos por los contratos internos de §4...                 ← otra sección del design
  - Crear los tipos auxiliares... (tareas 1, 2)                       ← depende de esas tareas (ya hechas)
  - Criterio de hecho: los tipos compilan y el enum cubre sus casos.  ← cómo sabes que terminó bien
  - _Requirements: 1.1, 1.2, 3.1_                                     ← criterios EARS: el agente los busca SOLO
```

Las 5 piezas y qué hace cada una:

| Pieza | Aspecto | Para qué sirve |
|--|--|--|
| Número (3) | `- [ ] 3.` | Lo único que tú escribes: el número o el rango en `/stark:build`. |
| Sub-pasos | viñetas con archivos a crear | Lo que el agente ejecuta. Tú no haces nada. |
| §N | "según §3", "§4", "§6.1" | Apunta a una sección del `design.md`. El agente lee solo esa. |
| "(tareas X, Y)" | "(tareas 1, 2)" | Dependencias: esas tareas deben estar hechas antes. Por eso se ejecutan en orden. |
| _Requirements:_ | el footer | Los criterios EARS que el agente busca solo en `requirements.md`. Tú no los copias. |

Dos detalles del footer que verás y son normales:

- `_Requirements: NFR 5.1, NFR 5.2_` → el prefijo NFR significa "requerimiento no funcional" (rendimiento, seguridad, etc.). El agente los busca igual, en la sección de NFR del `requirements.md`.
- `_Requirements: -_` → esa tarea no traza a ningún requerimiento (típico en Setup y Documentación). Es normal: el agente se guía por los sub-pasos y el criterio de hecho.

El **"Criterio de hecho" es TU herramienta de aprobación.** Cuando el agente termina, no le creas porque sí: relees esa línea y verificas que se cumple (corre los tests, revisa que compile, lo que diga). Solo entonces marcas `[x]`.

### El error que NUNCA debes cometer

❌ **"Lee `tasks.md` y ejecuta TODO".**

Rompe siempre, sin excepción:

- El agente pierde el hilo a la mitad → toma decisiones que se contradicen entre tareas.
- Los errores se van encadenando sin que nadie los revise.
- Si algo sale mal, no puedes deshacer solo una parte: se ensucia todo.
- Marca tareas como "hechas" con código que ni siquiera funciona.

**¿Cuál es la diferencia con un lote?** Un lote son pocas tareas de un mismo Slice (o de una misma capa en `layered`) que **TÚ revisas** al cerrar la conversación. "Ejecuta todo" son las 48 de corrido sin que nadie revise nada. Lo primero ahorra tokens y es seguro; lo segundo te explota en la cara.

**Regla de oro:** lote por rebanada vertical (o por capa en `layered`), revisión por lote. Junta las tareas de un mismo Slice en una conversación; revisa el resultado antes de marcar `[x]`. Si dudas si dos tareas van juntas, pregúntate: **"¿necesito ver el resultado de la primera antes de que empiece la segunda?"** Si la respuesta es sí, van en conversaciones separadas.

### Evidencia por criterio al cerrar el lote

El agente nombra cada prueba con el criterio que demuestra (`test('[1.2] …')`) y, al sellar, `sellar-lote --tests "<suite>" --tareas <tareas del lote>` exige que cada criterio que prueban las tareas del lote tenga una prueba así que pase sobre ese commit, o que el plan lo declare `_Aceptación manual:_` (tu firma del lote lo acepta). Si falta alguno, lo nombra y no sella. Sin sellar: `sello.py evidencia <id> --tareas <lista>`. Aplica a planes aprobados desde la 2.6; los anteriores se sellan como siempre.

### Reglas de «siempre» y «nunca»: pruebas por propiedades

Una regla que debe cumplirse siempre —quién puede ver o cambiar qué, qué transiciones de estado son válidas, cálculos de dinero— no se demuestra con un caso. El design la escribe como propiedad en una línea, el plan la pide en su tarea de tests (`Propiedad: …`) y el agente la prueba con casos generados en cantidad y repetibles. Si hay recursos con dueño o con rol, una prueba recorre todas las rutas del enrutador y comprueba que ninguna responde sin sesión ni entrega lo ajeno; las rutas públicas se listan en el design. Solo esas reglas: el resto lleva pruebas normales. No es una demostración matemática y no es un candado: es una regla para el agente, que revisas con el lote.

### Cuándo terminaste el feature

**Nuevo / reingeniería** — cuando se cumplen **LAS TRES condiciones:**

- Todas las tareas en `tasks.md` están en `[x]`.
- Todos los tests pasan.
- La tabla de Traceability del `design.md` está cubierta end-to-end.

**Mantenimiento** — cuando se cumplen **LAS CINCO condiciones:**

- Todas las tareas en `tasks.md` están en `[x]`.
- La suite completa de tests del repo pasa (no solo los nuevos del feature).
- Cada invariante del `requirements.md` se verificó manualmente y sigue cumpliéndose.
- La tabla de Traceability cubre criterios EARS del delta **E** invariantes preservadas.
- La tarea final Verificar regresión (sección No-Regression Validation) está en `[x]`.

**Sin No-Regression Validation, NO se cierra el feature.** Es no negociable.

### Consideraciones específicas de mantenimiento durante ejecución

- **Antes de empezar la tarea 1 del Regression Shield:** confirma que el repo está limpio (sin cambios sin commit) y que la suite completa de tests del repo pasa en verde. Si no, detente — el sistema está roto independientemente del feature.

- **Las tareas Blindar van antes de las tareas de modificación** de su módulo. Esto es por diseño. No las saltes "para ir más rápido".

- **Después de cada tarea de Modificar:** corre los tests del módulo modificado (no toda la suite todavía, solo los del módulo) y verifica que los tests de blindaje correspondientes siguen pasando. Solo entonces marca `[x]`.

- **Las tareas de Integration son una por punto de coexistencia.** NO agrupes varios puntos en una sola tarea (pueden ejecutarse en el mismo lote de la sección Integration); "todas las integraciones en una sola tarea" es el anti-patrón.

- **La tarea final Verificar regresión** es la más importante de todo el feature. Tómate el tiempo:
  - Corre **TODA** la suite del repo (ej. `mvn test`, `npm test`, `pytest`, según el stack).
  - Para cada invariante de `requirements.md`, verifica manualmente que el comportamiento referenciado sigue siendo idéntico.
  - Si algo falla, **no marques `[x]`.** Detente, investiga, repara. Solo cierras cuando todo está verde.

---

## 7. Glosario

### Conceptos generales

- **SDD** (Spec-Driven Development): metodología donde las specs son el artefacto primario y el código se genera a partir de ellas.
- **EARS** (Easy Approach to Requirements Syntax): notación formal para escribir criterios de aceptación. Usa palabras clave fijas: THE SYSTEM SHALL, WHEN, WHILE, WHERE, IF/THEN.
- **User Story** (Historia de Usuario): descripción corta de una necesidad en formato "Como [rol], quiero [acción], para [objetivo]".
- **Acceptance Criteria** (Criterios de Aceptación): condiciones testeables que definen "está hecho". En SDD se escriben en EARS.
- **ADR** (Architecture Decision Record): registro corto de una decisión técnica con su contexto, consecuencias positivas y negativas.
- **Quality Gate:** punto de revisión humana obligatoria entre fases. No es opcional.
- **RDD** (Receipt-Driven Development): ninguna validación sin evidencia verificable — el agente no dice "ya quedó", lo demuestra el repo. stark lo implementa con los sellos de aprobación y su autoridad ejecutable: `scripts/sello.py` dentro del plugin, más la copia autónoma `stark-sello.py` que `instalar-hook` deja en `.git/hooks/` de cada clon (la que ejecuta el hook pre-push).
- **Sello de aprobación:** la evidencia que deja cada gate, con autoridad ejecutable (`sello.py`), no solo una línea de Markdown. De documento: `> Aprobado por [nombre] — fecha` en el header **+ receipt JSON con sha256 del contenido aprobado** (atado a la ruta canónica, en `docs/.stark/receipts/`) — la fase siguiente recalcula el hash (`verificar-doc`) y se bloquea si el documento cambió tras aprobarse; marcar checkboxes `[x]` no cuenta como cambio, el fin de línea tampoco, y los receipts van encadenados (design sobre requirements; tasks sobre ambos: re-aprobar un padre obliga a revisar a sus hijos). De lote: **annotated tag** `stark-lote-<id>` sobre el commit validado (exige working tree limpio; con `--tests` ejecuta la suite y solo sella en verde; inmutable vía push — la inmutabilidad total pide tags protegidos en el servidor). Quién aprueba sale de la identidad de git del clon (`--por` la reemplaza; una identidad de agente se rechaza), y el plugin trae un hook de Claude Code (`guardia.py`) que pide confirmación humana antes de sellar: el agente no se aprueba solo. El hook pre-push (`verificar-push`) revisa **cada commit que llega a una rama protegida** — main, master y la principal del remoto; `docs/.stark/config.json` las cambia — contra su remoto: bloquea código sin sellar (por otra rama, tras un revert o renombrado a docs/ también) y exige que el tag viaje en el mismo push o exista ya en el remoto; las demás ramas son de trabajo y aceptan el lote en curso; `instalar-ci` lleva la misma verificación a cada pull request (`verificar-rango`); los pushes de solo documentación pasan, y el candado se activa con el primer sello (un clon con receipts lo hereda al correr `instalar-hook`; el hook ejecuta su propia copia de `sello.py`, así que no depende de que el plugin siga instalado). El mismo hook monta el **candado de secretos**: escanea cada commit empujado (tokens con formato de proveedor, private keys, credenciales asignadas (también con nombre compuesto como `DB_PASSWORD` o dentro de un JSON), claves en `.env` y archivos de configuración, URLs con usuario:clave y JWT) — corre siempre, con o sin sellos y docs incluidos; el aviso nunca imprime el valor, y un falso positivo lo exime una persona con `stark:no-secreto` en la línea o su huella en `docs/.stark/no-secretos.txt`. El primer sello del repo deja además la **firma de origen** `docs/.stark/STARK.md` (una sola vez; si se elimina, no se regenera). Sin receipt/tag válido, no hay aprobación. RDD es **experimental**: candado contra el descuido y la deriva, no contra la mala fe (`--no-verify` lo salta; el hook es por clon) — límites completos en el README. Los escenarios completos son reproducibles: `python3 scripts/test_sello.py`.
- **Cobertura del plan:** cada criterio del requirements tiene la tarea que lo cumple y una tarea de pruebas; `sello.py` lo comprueba al sellar el `tasks.md`.
- **Evidencia por criterio:** al cerrar un lote, cada criterio que prueban sus tareas tiene una prueba que lleva su número (`[1.2]`) y pasa, o está declarado de aceptación manual en el plan.
- **Prueba por propiedades:** prueba con casos generados en cantidad, en vez de un ejemplo. stark la pide para las reglas de «siempre» o «nunca»: permisos, estados, dinero.
- **Trazabilidad:** capacidad de rastrear cada línea de código → tarea → componente del design → criterio EARS → historia de usuario.
- **Subagente:** instancia de Claude con system prompt propio, herramientas propias, identidad propia. Cada uno hace un trabajo específico.
- **Skill:** archivo `SKILL.md` con reglas y procedimientos que un subagente consulta. Es la "constitución" compartida.
- **CONSTITUTION.md:** archivo opcional en la raíz con decisiones inmutables de un proyecto (stack obligatorio, patrones, vetos, estándares de código, umbrales de calidad). Plantilla en `templates/CONSTITUTION.md`. Jerarquía: PRINCIPIOS > CONSTITUTION > artefactos > código. En mantenimiento NO duplica el stack heredado (eso vive en `docs/BIG_PICTURE.md`): aporta las reglas que ningún delta puede violar.
- **Vibe-coding:** pedirle código a la IA conversacionalmente sin estructura. Funciona para prototipos, rompe para producción.

### Casos de uso (pipelines)

- **Nuevo (greenfield):** proyecto desde cero. No hay código previo. Pipeline con `analista-entrevistas` → `disenador-arquitecto` → `descompositor-tareas`.
- **Reingeniería (brownfield-rewrite):** sistema legacy existente que se va a reescribir o modernizar arquitectura completa. Pipeline con `arqueologo-codigo` → `disenador-arquitecto` → `descompositor-tareas`.
- **Mantenimiento:** sistema en producción al que se le agrega un feature nuevo sin romper lo que ya funciona. Stack y arquitectura están dados. Pipeline con `analista-feature-mantenimiento` → `disenador-delta-mantenimiento` → `descompositor-riesgo-mantenimiento`.

### Conceptos específicos de mantenimiento

- **Delta:** el conjunto de cambios que un feature de mantenimiento introduce. Los artefactos del pipeline de mantenimiento describen solo el delta, no el sistema completo.
- **Surface of Contact:** tabla en el `requirements.md` de mantenimiento que lista exhaustivamente los módulos, archivos, endpoints, tablas que el feature toca, lee, modifica o explícitamente NO toca. Cada fila con nivel de riesgo (alto / medio / bajo / — no se toca).
- **Invariantes Preservadas:** lista numerada (I.1, I.2, ...) de comportamientos del sistema existente que **NO deben cambiar** tras el feature. Cada una con referencia al código fuente (`<!-- source: archivo:líneas -->`), su estado de procedencia (`confirmada` | `inferida` — lo `en-duda` no puede ser invariante) y un test (existente o de blindaje) que la valida.
- **Sustrato** (de mantenimiento): los tres archivos `docs/CLAUDE.md`, `docs/BIG_PICTURE.md` y `docs/REGLAS_DE_NEGOCIO.md` que documentan el sistema existente. Generados por las skills auxiliares `onboarding` y `reglas-negocio` (incluidas en el plugin). Recomendados pero no obligatorios. Su sección 11 (Descubrimiento) lista lo que el análisis no pudo determinar.
- **Intent.md:** archivo de entrada del pipeline de mantenimiento. Lo escribe el humano describiendo el feature en lenguaje de negocio. Vive en `docs/features/<slug>/intent.md`.
- **Regression Shield:** primera sección del `tasks.md` de mantenimiento. Tareas de blindaje (verbo Blindar) que escriben tests de regresión sobre código existente que el feature va a tocar. Se ejecutan **ANTES** de cualquier modificación.
- **No-Regression Validation:** última sección obligatoria del `tasks.md` de mantenimiento. Tarea de verbo Verificar regresión que corre suite completa + verifica cada invariante manualmente antes de cerrar el feature.
- **Trazabilidad doble:** cada tarea del `tasks.md` de mantenimiento lleva footer `_Requirements: X.Y_ | _Invariants: I.A_`, conectando tanto criterios EARS del delta como invariantes preservadas.
- **Blindar:** verbo nuevo de tareas en pipeline de mantenimiento. Significa "escribir un test de regresión sobre código existente para asegurar que su comportamiento actual se preserve durante el feature".
- **Coexistencia:** estrategia de cómo el delta convive con flujos existentes sin alterarlos. Documentada en sección 6 del `design.md` delta cuando hay puntos de Surface of Contact con riesgo medio/alto.
- **Válvula de retorno:** volver al analista del pipeline para actualizar el requirements antes de seguir. Dos disparadores: feedback estructural del cliente durante el prototipo (Fase 3), y un design delta que propone tocar componentes fuera de Surface of Contact (mantenimiento, Fase 4).
- **Procedencia:** estado de cada regla del sustrato y de cada invariante: `confirmada` (una persona con nombre respondió por ella), `inferida` (solo el código la respalda) o `en-duda` (contradictoria, sin explicación, o posible defecto). El Shield blinda las dos primeras; lo `en-duda` exige decisión explícita. Ver `DECISIONES.md` B-D11.
- **Ruta corta:** fusión de los tres gates de mantenimiento en uno para cambios de bajo riesgo (internos, o solo de presentación), decidida por superficie tocada (no por tamaño). El mismo requirements incorpora encaje de diseño y tasks por riesgo; Shield y No-Regression Validation intactos. Ver `DECISIONES.md` B-D13.

### Skills auxiliares del framework (usadas como sustrato del pipeline de mantenimiento)

- **onboarding** (skill): protocolo de reconocimiento para proyectos heredados. Genera `CLAUDE.md` (guía del repo) y `BIG_PICTURE.md` (radiografía arquitectónica). Recomendada antes del primer feature de mantenimiento sobre un sistema. Vive en `skills/onboarding/` del plugin.
- **reglas-negocio** (skill): extrae roles, permisos, flujos de estados, validaciones, mapa funcional del código existente. Genera `docs/REGLAS_DE_NEGOCIO.md`. Recomendada antes del primer feature de mantenimiento. Vive en `skills/reglas-negocio/` del plugin.

Aunque son de stark, son agnósticas al pipeline SDD per se — sirven para analizar cualquier repo, no solo proyectos que usen SDD. El pipeline de mantenimiento las usa porque su output es exactamente el sustrato que el agente `analista-feature-mantenimiento` necesita.

---

## Cierre

Para el camino feliz lineal, usa [`QUICKSTART.md`](QUICKSTART.md). Si algo se trabó, [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md). Para el "por qué" detrás de cada decisión, [`PRINCIPIOS.md`](PRINCIPIOS.md) y [`DECISIONES.md`](DECISIONES.md).

Recuerda: una fase a la vez, un lote por sesión, tú apruebas.
