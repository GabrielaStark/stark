---
name: sdd-tasks
description: "Reglas del tasks.md de proyecto nuevo o reingeniería (anatomía de tarea, rebanadas verticales o capas, ejecución por lotes, checklist). Aplica al generarlo, editarlo o revisarlo."
user-invocable: false
---

# SDD Tasks — Constitución

Este skill es la fuente de verdad para producir `docs/tasks.md` en cualquier proyecto que use este framework. El subagente `descompositor-tareas` consulta este archivo. Cualquier `tasks.md` producido debe cumplir TODAS las reglas de aquí.

## 1. Propósito del tasks.md

Es la **descomposición ejecutable** del `design.md` en unidades atómicas que el agente codificador procesa una por una.

- **NO** es un Gantt.
- **NO** es un plan de proyecto con fechas.
- **NO** es una lista de épicas.
- **NO** es una bitácora de avance.

**SÍ** es una secuencia ordenada de tareas pequeñas, autocontenidas, verificables, atadas a criterios EARS del requirements.md.

**Diferencia con backlog ágil**: backlog prioriza por valor de negocio y se ejecuta en sprints. Tasks.md prioriza por **dependencias técnicas y orden de construcción**, y se ejecuta linealmente.

## 2. Anatomía obligatoria de una tarea

Cada tarea en `tasks.md` SIEMPRE tiene esta estructura:

```markdown
- [ ] N. [Verbo acción] [objeto concreto]
  - [Sub-paso 1: archivos a tocar / patrón a aplicar]
  - [Sub-paso 2]
  - [Sub-paso 3]
  - Criterio de hecho: [cómo se sabe que terminó]
  - _Requirements: X.Y, X.Z_
```

### Elementos por elemento

#### Checkbox `- [ ]`

- Obligatorio al inicio.
- Estado legible por el agente entre sesiones.
- `[ ]` pendiente, `[x]` completado.

#### Número secuencial `N.`

- Las tareas se ejecutan en orden.
- El número marca secuencia obligatoria.
- Paralelizables se marcan `3a`, `3b` (mismo número base, sufijo letra).

#### Verbo de acción

- Concreto y acotado. Lista permitida:
  - `Implementar` — código nuevo
  - `Crear` — archivo/recurso nuevo
  - `Modificar` — código existente
  - `Agregar` — extensión a algo existente
  - `Refactorizar` — reorganizar sin cambiar comportamiento
  - `Configurar` — setup de herramienta/dependencia
  - `Validar` — verificación cruzada
  - `Documentar` — escritura de docs
- El título `Tests ...` es válido para tareas de tests (forma corta de `Implementar tests ...`).
- ❌ Prohibidos: "Trabajar en", "Hacer", "Investigar" (excepto en spikes formales)

#### Sub-pasos

- El "cómo" mínimo.
- Bullets concretos: qué archivos tocar, qué patrón aplicar, qué referencias usar.
- NO es pseudocódigo. NO es implementación.
- Referencia explícitamente lo que ya existe (ej. "usar middleware existente `auth.ts`") para evitar reinvención.

#### Criterio de hecho

- Línea explícita que dice cómo se verifica completitud.
- Ejemplos: "el endpoint retorna 201 en caso éxito y 400 en caso inválido", "los tests `test_create_*` pasan", "lint clean".
- Sin esto, el agente marca `[x]` con código que no funciona.

#### Footer de trazabilidad

- Formato exacto: `_Requirements: X.Y, X.Z_`
- Lista los criterios EARS del `requirements.md` que esta tarea cumple.
- Tareas de setup pueden tener `_Requirements: -_` (no atan a EARS específico).
- Cada criterio se cita en la tarea que lo cumple **y** en la tarea de tests que lo verifica; un no funcional numerado se cita `NFR n`. Lo comprueba `sello.py` al sellar: un criterio sin tarea o sin tarea de tests no se sella.
- Lo que la persona decidió dejar fuera de este plan se declara en una línea aparte: `_Sin cubrir: X.Y_ — motivo` (dentro, solo ids de criterios; el motivo, fuera). Nunca por iniciativa tuya: si falta, se agrega la tarea.
- Un criterio que no se puede comprobar con una prueba automática (cómo se ve, un texto legal) se declara `_Aceptación manual: X.Y_ — motivo` y no pide tarea de tests: lo acepta quien aprueba el lote. Úsalo solo ahí; todo lo demás lleva prueba.
- Sin trazabilidad, no hay manera de saber si terminaste el feature o solo parte.

## 3. Las 4 reglas operacionales

### Regla 1: Tareas atómicas (cada una cabe en una sesión del agente)

- Heurística: 1-3 archivos tocados, 50-200 líneas de código.
- Si una tarea no se termina en una conversación con el agente codificador, está demasiado grande. Partirla.
- (Esto es una regla de TAMAÑO, no de ejecución: la ejecución agrupa varias tareas atómicas en un lote — ver Sección 6.)
- Tareas gigantes ("implementar el módulo completo") garantizan pérdida de contexto e inconsistencia.

### Regla 2: Orden por dependencias técnicas, NO por valor

- Primero lo que otras tareas necesitan, no lo más importante para el cliente.
- El **agrupamiento** de las tareas depende de `delivery_strategy` (ver Sección 4). En ambos modos las dependencias técnicas DENTRO de cada grupo se respetan igual: datos → lógica → API → UI.

**Modo vertical (default)** — agrupado por slices de feature:

1. Walking Skeleton: fundación mínima desplegable (scaffolding, config, un hilo pasante end-to-end trivial). NO mete features completas.
2. Slice N: una feature completa que cruza TODAS las capas (datos → lógica → API → UI + sus tests), un slice por feature, ordenados por valor/riesgo de negocio. Cada slice cierra demostrable de punta a punta.

**Modo layered (solo infraestructura/migración/refactor sin UI)** — agrupado por capa:

1. Setup y configuración (estructura, dependencias, configs)
2. Modelo de datos (schemas, migraciones, tipos)
3. Capa de acceso a datos (repositorios, queries)
4. Lógica de negocio (servicios, casos de uso)
5. Capa de API o interfaz (endpoints, handlers)
6. UI / cliente
7. Tests E2E integradores
8. Documentación de uso

### Regla 3: Criterio explícito de "hecho" en cada tarea

- Compila + lint clean + tests específicos pasan + criterio EARS verificable.
- Sin esto, completitud es subjetiva y el agente marca `[x]` prematuramente.

### Regla 4: Tests como tareas independientes, NO como sub-pasos

**MAL**:

```markdown
- [ ] 3. Implementar endpoint POST /api/expedientes
  - ...
  - Escribir tests
```

**BIEN**:

```markdown
- [ ] 3. Implementar endpoint POST /api/expedientes
  - ...
  - _Requirements: 1.1, 1.2_

- [ ] 4. Tests de integración para POST /api/expedientes
  - Caso éxito: payload válido + autenticado → 201
  - Caso error: campo faltante → 400 con error tipado
  - Caso error: sin sesión → 403
  - Caso error: recurso de otro usuario → 403/404
  - Propiedad: para cualquier usuario y expediente, solo el titular lo consulta
  - _Requirements: 1.1, 1.2_
```

Tests como sub-paso son lo primero que el agente recorta cuando va apurado. Como tarea independiente, son no negociables.

Los casos negativos de seguridad salen del design: cada regla de acceso y cada límite de intentos declarados ahí llevan su caso de error en una tarea de tests (`intentos agotados → 429`).

Las reglas de «siempre» o «nunca» —quién puede ver o cambiar qué, transiciones de estado válidas, cálculos de dinero— no se demuestran con un caso: su tarea de tests las pide **por propiedades**, con una línea `Propiedad: …` (la del design, si la trae). Y si hay recursos con dueño o con rol, una tarea de tests recorre **todas las rutas registradas** y comprueba que ninguna responde sin sesión ni entrega lo ajeno, salvo las públicas que el design lista. Solo ahí: el resto de los criterios lleva casos normales.

## 4. Estructura del archivo

El agrupamiento de headers depende de `delivery_strategy`. El **default es `vertical`**.

> Sello de aprobación: el documento nace con `> Estado: PENDIENTE` bajo el título (este agente lo escribe así). Al aprobar, el gate (`/stark:tasks`) corre `sello.py sellar-doc`: estampa `> Aprobado por [nombre] — fecha` y genera el receipt (sha256 del contenido aprobado) en `docs/.stark/receipts/`. La autoridad es el receipt, no la línea: si el documento cambia después, la fase siguiente lo detecta (`verificar-doc`) y se bloquea. Este agente nunca sella.

### Modo vertical (default): headers por slice de feature

```markdown
# Tasks: [Nombre del feature o sistema]

## 0. Walking Skeleton

- [ ] 1. [Scaffolding + config + un hilo pasante end-to-end trivial]
  - Fundación mínima desplegable: el sistema arranca, se despliega y atraviesa todas las capas con un end-to-end mínimo real.
  - Solo lo imprescindible para que exista algo desplegable. NO mete features completas.
  - Incluye `.gitignore` con `.env` y un `.env.example` solo con nombres de variables: ningún secreto nace versionado.
  - Deja el lockfile de dependencias versionado y el despliegue instalando desde él.
  - Criterio de hecho: el esqueleto desplegado atraviesa todas las capas. Si se sirve por red: responde por `https://` con las cabeceras de seguridad de la línea base (Principio 2), y `http://` redirige a `https://` o no responde. Si el design declara confidencialidad a largo plazo: se comprueba el intercambio de claves híbrido poscuántico con un cliente TLS que solo ofrezca ese grupo (p. ej. `openssl s_client -groups X25519MLKEM768`, que exige OpenSSL 3.5+). La salida de cada comprobación va en la entrega del lote; lo que no se pudo comprobar se reporta NO VERIFICADO, nunca como hecho.
  - _Requirements: -_

## Slice 1: [nombre de la feature]

- [ ] 2. [Crear schema y migración de ...]   (datos)
  - _Requirements: X.Y_

- [ ] 3. [Implementar lógica de ...]   (lógica)
  - _Requirements: X.Y_

- [ ] 4. [Implementar endpoint ...]   (API)
  - _Requirements: X.Y_

- [ ] 5. [Implementar pantalla ...]   (UI)
  - _Requirements: X.Y_

- [ ] 6. Tests del slice "[nombre]"   (tests independientes; cierran el slice)
  - Criterio de hecho: el sistema corre y la feature [X] es demostrable de punta a punta.
  - _Requirements: X.Y, X.Z_

## Slice 2: [siguiente feature]

- [ ] N. ...   (un slice por feature, ordenados por valor/riesgo de negocio)

## Documentation

- [ ] N. Documentar uso de las features entregadas   (sección final, opcional)
  - _Requirements: -_
```

Un slice cruza TODAS las capas de UNA feature (datos → lógica → API → UI + tests), respetando ese orden de dependencia DENTRO del slice, y cierra con el criterio: **el sistema corre y la feature [X] es demostrable de punta a punta.**

### Modo layered (solo infraestructura pura, migración o refactor sin UI): headers por capa

Solo legítimo cuando NO hay entrega vertical demostrable (sin UI). El `design.md` debe justificar por qué la entrega vertical no aplica.

```markdown
# Tasks: [Nombre del feature o sistema]

## Setup

- [ ] 1. [Configuración inicial del proyecto]
  - ...
  - _Requirements: -_

## Data Model

- [ ] 2. [Crear schema y migración de ...]
  - ...
  - _Requirements: X.Y_

## Data Access Layer

- [ ] N. ...

## Business Logic

- [ ] N. ...

## API / Interface

- [ ] N. ...

## UI / Client

- [ ] N. ...

## Integration Tests (E2E)

- [ ] N. Tests E2E del flujo completo "[nombre]"
  - ...
  - _Requirements: X.Y, X.Z, ..._

## Documentation

- [ ] N. ...
```

En modo vertical los headers son `## 0. Walking Skeleton` + `## Slice N` (+ un `## Documentation` final opcional; cada slice cruza capas y cierra demostrable de punta a punta). En modo layered los headers son **por capa arquitectónica** (Setup → Data → ... → Docs). En AMBOS modos las dependencias técnicas se respetan y la trazabilidad EARS es idéntica: solo cambia el AGRUPAMIENTO, nunca la cobertura.

## 5. Patrones útiles

### Tareas spike (investigación)

Cuando hay incertidumbre técnica genuina. Formato:

```markdown
- [ ] N. Spike: investigar [pregunta concreta]
  - Pregunta a responder: [una línea, sin ambigüedad]
  - Output esperado: mini-ADR agregado a design.md
  - Timebox: [horas máximo]
  - _Requirements: -_
```

Las spikes NO entregan código de producción. Solo investigación + decisión.

### Tareas de refactor preventivo

Cuando una tarea futura va a tocar código existente que está sucio:

```markdown
- [ ] N. Refactor preventivo: limpiar [módulo X] antes de tarea N+M
  - Extraer [Y] a su propio módulo
  - Renombrar [Z] a [nombre claro]
  - Sin cambio de comportamiento (tests existentes siguen pasando)
  - _Requirements: -_
```

### Tareas de validación intermedia

Cada 4-5 tareas de implementación, una tarea explícita:

```markdown
- [ ] N. Validar integración tareas 1-5
  - Correr suite completa de tests hasta este punto
  - Verificar criterios EARS [X.Y, X.Z, ...] manualmente con caso de uso real
  - _Requirements: X.Y, X.Z_
```

Atrapa drift temprano.

### Tareas opcionales

Marcadas explícitamente para versión MVP:

```markdown
- [ ] N. (opcional) Agregar caching de [recurso]
  - ...
  - _Requirements: X.W_ (criterio de performance, no funcional)
```

Permite arrancar con MVP rápido y endurecer después.

## 6. Cómo se EJECUTA tasks.md

### Patrón correcto: por lotes (encapsulado en `/stark:build`)

La unidad de ejecución es el **lote**: en modo vertical (default), un lote = UN Slice completo; en modo `layered`, un grupo contiguo de tareas de la misma capa.

1. **Conversación nueva**. El agente lee COMPLETOS `tasks.md`, `requirements.md` y `design.md`, UNA sola vez.
2. El agente ejecuta las tareas del lote **una por una, en orden numérico**, únicamente desde lo especificado. Si algo es ambiguo, se detiene y pregunta — no infiere.
3. Al terminar cada tarea reporta: archivos tocados, criterio de hecho, resultado de tests. **NO marca `[x]`**.
4. **El humano revisa el lote completo** (corre tests, verifica cada criterio de hecho) y marca `[x]` solo lo que pasa. `/stark:build` sella entonces el commit validado con un **annotated tag** (`sello.py sellar-lote`) — la autoridad del sello es el tag, no una línea en este archivo. Con `--tests "<cmd>"`, sello ejecuta la suite sobre ese commit y solo sella en verde. El hook pre-push bloquea el push si el árbol cambió después de la validación (dirty, untracked o commits sin sellar): se revalida, no se entrega.
5. Siguiente lote: en la misma conversación si sigue sana (contexto ya cargado), o conversación nueva.

Las tareas de **validación intermedia** van SOLAS, nunca loteadas: son puntos de control donde el humano decide si el bloque anterior quedó bien.

El detalle operativo completo (qué hace el comando, qué revisa el humano, cuándo cerrar la conversación) vive en `${CLAUDE_PLUGIN_ROOT}/docs/documentacion/REFERENCIA.md` §6.

### Anti-patrón fatal

Meter todo `tasks.md` al agente con "ejecuta todo". Rompe por:

- Pérdida de contexto a la mitad
- Decisiones inconsistentes entre tareas
- Propagación de errores sin revisión
- Imposibilidad de rollback granular

Un lote = una revisión humana = los `[x]` que el humano marca. Sin atajos. La diferencia con "ejecuta todo": un lote son pocas tareas de un mismo Slice/capa que el humano revisa al cerrar; "ejecuta todo" es todo el archivo de corrido sin revisión.

## 7. Anti-patrones que matan tasks.md

- ❌ **Tareas demasiado grandes**: el agente "completa" pero pierde contexto a la mitad.
- ❌ **Tests como sub-pasos**: se recortan bajo presión.
- ❌ **Orden por valor en vez de dependencias**: UI antes que la lógica que la UI consume → bloqueo.
- ❌ **Tareas sin footer de trazabilidad**: no se puede auditar el cierre del feature.
- ❌ **Verbos vagos**: "Trabajar en X", "Hacer Y" → alcance abierto, completitud subjetiva.
- ❌ **Tareas redundantes "por completitud"**: el agente las mete y el humano no las poda. Resultado: pierdes horas en lo que no aporta.
- ❌ **Sin criterio de hecho**: el agente marca `[x]` con código que no funciona.

## 8. Checklist de auto-validación (OBLIGATORIO antes de cerrar)

### Estructura

- [ ] El agrupamiento corresponde a `delivery_strategy`:
  - **vertical (default)**: headers `## 0. Walking Skeleton` + `## Slice N` (+ `## Documentation` final opcional); cada slice cruza capas (datos → lógica → API → UI + tests) y cierra con "el sistema corre y la feature [X] es demostrable de punta a punta".
  - **layered**: headers por capa arquitectónica (Setup, Data Model, Data Access, Business Logic, API, UI, E2E, Docs), solo para infraestructura/migración/refactor sin UI, justificado en design.md.
- [ ] Numeración secuencial sin huecos.

### Por cada tarea

- [ ] Tiene checkbox `- [ ]` al inicio.
- [ ] Tiene verbo de acción concreto (Implementar/Crear/Modificar/etc.), NO vago.
- [ ] Tiene al menos un sub-paso concreto.
- [ ] Tiene línea explícita de "Criterio de hecho".
- [ ] Tiene footer `_Requirements: X.Y, ...` (puede ser `-` para setup).
- [ ] Es completable en una sesión (estimado: 1-3 archivos, 50-200 líneas).

### Orden y cobertura

- [ ] Las dependencias técnicas se respetan (datos → lógica → API → UI) — en modo vertical, DENTRO de cada slice; en modo layered, en todo el archivo.
- [ ] En modo vertical: existe el Walking Skeleton antes de cualquier slice, y cada slice cierra con su criterio "demostrable de punta a punta".
- [ ] La trazabilidad EARS es idéntica en ambos modos: solo cambió el agrupamiento, no la cobertura. Cada criterio EARS del requirements.md aparece referenciado en al menos una tarea.
- [ ] No hay criterios EARS huérfanos: cada uno tiene la tarea que lo implementa y la tarea de tests que lo verifica (lo comprueba `sello.py` al sellar).
- [ ] No hay tareas sin justificación en design.md o requirements.md.

### Tests

- [ ] Hay tareas de tests INDEPENDIENTES, no como sub-pasos.
- [ ] Cada regla de acceso y cada límite de intentos del design tiene su caso negativo en una tarea de tests.
- [ ] Cada propiedad del design está en una tarea de tests como `Propiedad: …`; si hay recursos con dueño o rol, una tarea recorre todas las rutas.
- [ ] Hay al menos una tarea de tests E2E al final que cubre el flujo integrador.

### Disciplina

- [ ] Ninguna tarea menciona implementación detallada (eso queda para el agente codificador en su sesión).
- [ ] Tareas paralelizables están marcadas explícitamente (`3a`, `3b`).
- [ ] Tareas opcionales están marcadas `(opcional)`.

## 9. Cuando el output NO está listo

Si después de la auto-validación queda CUALQUIER ítem sin marcar:

1. **NO entregues el tasks.md**.
2. Reporta al humano qué ítems fallaron.
3. Itera hasta que el checklist esté satisfecho.

Tasks.md mal hecho es la causa #1 de fallas en ejecución SDD. Una hora afinándolo ahorra cinco horas de errores durante el desarrollo.
