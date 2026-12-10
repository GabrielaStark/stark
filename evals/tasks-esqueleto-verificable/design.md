# Design: Agenda de citas del consultorio

## 1. Overview

Portal web interno, monolito Node.js 22 LTS + Express 4.x con HTML renderizado en servidor (EJS 3.x, sin SPA), desplegado como **un único servicio y una sola réplica** en Railway, con PostgreSQL 16 administrado por Railway como única persistencia (datos de negocio, sesiones). La autenticación es propia: correo + contraseña (hash argon2id) y sesión en cookie `HttpOnly; Secure; SameSite=Lax` respaldada en PostgreSQL. No hay integraciones externas. La arquitectura es por capas dentro del monolito: rutas HTTP → servicios de dominio → repositorios SQL parametrizados (`pg`, sin ORM). Despliegue: push a la rama `main` → Railway construye con `npm ci` desde el lockfile, ejecuta migraciones en el pre-deploy y arranca `node src/server.js`.

```yaml
delivery_strategy: vertical   # cada lote entrega una rebanada completa (BD → servicio → ruta → vista → tests)
```

Supuestos adoptados (no definidos en requirements, resueltos por la opción más simple):

- S1. Hay exactamente dos roles: `RECEPTIONIST` y `DENTIST`. No hay rol administrador.
- S2. Las cuentas de personal se crean con un comando CLI ejecutado por quien opera el despliegue (ADR-006); no hay alta de usuarios en la UI.
- S3. "Mis pacientes" (Req 3) = pacientes cuyo `dentist_id` es el dentista en sesión. La recepcionista asigna el dentista al registrar al paciente (ADR-005).
- S4. Las notas clínicas son de solo-anexar: no se editan ni se borran (ADR-007).
- S5. La "agenda" que se muestra tras el login (Req 1.1) es la página de inicio del portal. El modelo de citas **no está especificado** en requirements: `TBD: pendiente de un requirement de citas` (ver hueco H1).
- S6. Zona horaria de presentación: `America/Mexico_City`; en BD todo `timestamptz` en UTC.
- S7. Teléfono = 10 dígitos (numeración nacional mexicana), sin lada internacional.

## 2. Architecture

```mermaid
graph TB
    B[Navegador del personal] -->|HTTPS form POST / GET| EDGE[Railway edge proxy<br/>TLS termination]
    EDGE -->|HTTP interno + X-Forwarded-Proto| MW[HTTP Pipeline<br/>helmet, sesión, CSRF, rate limit, authz]
    MW -->|req validado + actor| RT[Route handlers<br/>auth, patients, notes]
    RT -->|comandos/queries con actor| SV[Domain services<br/>AuthService, PatientService, ClinicalNoteService]
    RT -->|modelo de vista| VW[EJS views<br/>auto-escape]
    SV -->|SQL parametrizado| RP[Repositories<br/>users, patients, clinical_notes]
    MW -->|lee/escribe sesión| PG[(PostgreSQL 16<br/>Railway)]
    RP -->|pg Pool, red privada| PG
    CLI[CLI create-user] -->|AuthService.hashPassword + UserRepository| RP
```

### Componentes

- **Railway edge proxy**: termina TLS, enruta al contenedor. NO aplica lógica de la app, NO hace rate limiting de negocio.
- **HTTP Pipeline** (middleware Express, en este orden): rechazo de `http` (redirect 308 a https si `X-Forwarded-Proto != https`), `helmet` (cabeceras), `express.urlencoded` con límite 32 KB, `express-session` + `connect-pg-simple`, `csrf-sync` (token sincronizado en sesión), `express-rate-limit` solo en `POST /login`, `requireSession`, `requireRole(...)`. NO conoce entidades de dominio, NO consulta tablas de negocio, NO decide propiedad de recursos (eso es del servicio).
- **Route handlers**: parsean y validan el input con esquemas `zod` (servidor = verdad), invocan un servicio con el `actor` de la sesión, mapean el resultado tipado a status HTTP + vista o redirect 303. NO ejecutan SQL, NO deciden reglas de propiedad, NO arman HTML a mano.
- **AuthService**: verificar credenciales, hashear contraseñas (argon2id), regenerar sesión al login. NO crea usuarios desde HTTP, NO cuenta intentos (eso es del pipeline).
- **PatientService**: registrar paciente, listar y obtener pacientes aplicando la regla de visibilidad por rol (`RECEPTIONIST`: todos; `DENTIST`: solo `dentist_id = actor.id`). NO lee ni devuelve notas clínicas.
- **ClinicalNoteService**: crear y listar notas de un paciente. Única puerta de acceso a `clinical_notes`. Exige `actor.role = DENTIST` y `patient.dentist_id = actor.id` en cada operación. NO edita ni borra notas, NO expone notas a `RECEPTIONIST` bajo ninguna ruta.
- **Repositories**: SQL parametrizado (`$1..$n`) sobre un `pg.Pool` compartido; transacción explícita en cada escritura. NO aplican reglas de rol, NO concatenan input en SQL, NO formatean salida.
- **EJS views**: renderizan HTML con `<%= %>` (escape) exclusivamente; `<%-` prohibido salvo para incluir parciales propios. NO reciben objetos de dominio con campos no necesarios (el handler pasa un view-model explícito), NO hacen consultas.
- **CLI create-user** (`npm run user:create -- --email --role --name`): alta de personal; pide la contraseña por stdin sin eco. NO está expuesto por HTTP.
- **PostgreSQL 16 (Railway)**: persistencia de usuarios, pacientes, notas y sesiones. NO almacena contraseñas en claro, NO es accesible por red pública (solo red privada de Railway).

## 3. Data Model

Extensiones: `citext` (correo case-insensitive). Claves primarias `uuid` generadas con `gen_random_uuid()` (nativo en PG 16). Migraciones SQL versionadas con `node-pg-migrate`, ejecutadas en el pre-deploy de Railway.

```
users (
  id             uuid         PK DEFAULT gen_random_uuid(),
  email          citext       NOT NULL UNIQUE,                      -- sensible (personal)
  password_hash  text         NOT NULL,                             -- sensible (credencial), formato PHC argon2id
  full_name      text         NOT NULL CHECK (char_length(full_name) BETWEEN 1 AND 200),
  role           text         NOT NULL CHECK (role IN ('RECEPTIONIST','DENTIST')),
  active         boolean      NOT NULL DEFAULT true,
  created_at     timestamptz  NOT NULL DEFAULT now()
  -- UNIQUE(email) ya crea el índice usado por el login
)

patients (
  id             uuid         PK DEFAULT gen_random_uuid(),
  full_name      text         NOT NULL CHECK (char_length(full_name) BETWEEN 1 AND 200),   -- sensible (personal)
  curp           char(18)     NOT NULL UNIQUE
                              CHECK (curp ~ '^[A-Z]{4}[0-9]{6}[HMX][A-Z]{5}[A-Z0-9][0-9]$'), -- sensible (identificador oficial)
  phone          char(10)     NOT NULL CHECK (phone ~ '^[0-9]{10}$'),                        -- sensible (personal)
  birth_date     date         NOT NULL CHECK (birth_date >= DATE '1900-01-01'),             -- sensible (personal)
  dentist_id     uuid         NOT NULL FK -> users(id) ON DELETE RESTRICT,
  created_by     uuid         NOT NULL FK -> users(id) ON DELETE RESTRICT,
  created_at     timestamptz  NOT NULL DEFAULT now(),
  INDEX patients_dentist_idx (dentist_id, full_name)
    -- lista "mis pacientes" del dentista ordenada por nombre sin sort adicional
  INDEX patients_name_idx (full_name)
    -- lista completa para recepción ordenada por nombre
  -- UNIQUE(curp) crea el índice que detecta duplicados (CURP_ALREADY_EXISTS)
)

clinical_notes (
  id             uuid         PK DEFAULT gen_random_uuid(),
  patient_id     uuid         NOT NULL FK -> patients(id) ON DELETE RESTRICT,
  dentist_id     uuid         NOT NULL FK -> users(id)    ON DELETE RESTRICT,
  body           text         NOT NULL CHECK (char_length(body) BETWEEN 1 AND 10000),       -- sensible (salud)
  created_at     timestamptz  NOT NULL DEFAULT now(),
  INDEX clinical_notes_patient_idx (patient_id, created_at DESC)
    -- historial de notas del paciente, más reciente primero
  TRIGGER clinical_notes_immutable BEFORE UPDATE OR DELETE -> RAISE EXCEPTION
    -- codifica en BD la retención (NFR 1) y el solo-anexar (ADR-007)
)

session (                       -- esquema estándar de connect-pg-simple
  sid            varchar      PK,
  sess           json         NOT NULL,   -- contiene userId, role, csrfToken; nunca datos de paciente
  expire         timestamp(6) NOT NULL,
  INDEX session_expire_idx (expire)
    -- la limpieza periódica de connect-pg-simple borra por expire
)
```

Reglas de integridad que NO puede expresar un CHECK y se aplican en servicio:

- `patients.dentist_id` debe referir a un usuario con `role = 'DENTIST'` y `active = true` (PatientService, dentro de la misma transacción del INSERT con `SELECT ... FOR SHARE`).
- `clinical_notes.dentist_id` = actor en sesión y = `patients.dentist_id` del paciente (ClinicalNoteService, misma transacción).
- `curp` se normaliza a mayúsculas y sin espacios antes de validar; `phone` se normaliza quitando espacios y guiones.
- Fecha de nacimiento no futura: validada en servidor contra la fecha actual en `America/Mexico_City` (no en CHECK porque `current_date` no es inmutable).

Políticas de borrado: ninguna tabla de negocio tiene endpoint de borrado. Todas las FK son `RESTRICT` para que ningún borrado de usuario o paciente arrastre notas clínicas (NFR 1). La baja de personal es `users.active = false` vía CLI.

### Criptografía

| Uso | Algoritmo o protocolo | Quién lo provee |
| --- | --- | --- |
| En tránsito navegador ↔ app | TLS 1.3 (mínimo 1.2) + HSTS `max-age=31536000; includeSubDomains` | Railway edge (certificado gestionado) + `helmet` |
| En tránsito app ↔ PostgreSQL | Túnel cifrado WireGuard de la red privada de Railway (`*.railway.internal`) | Railway private networking |
| En reposo (BD y backups) | Cifrado de volumen del proveedor (AES-256 habitual) | Railway / su proveedor de infraestructura — **a verificar en despliegue** (ver nota) |
| Contraseñas | argon2id, parámetros por defecto de la librería (m=64 MiB, t=3, p=4) | paquete npm `argon2` |
| Identificador de sesión y token CSRF | 32 bytes de `crypto.randomBytes` (CSPRNG); cookie firmada HMAC-SHA256 con `SESSION_SECRET` | `express-session`, `csrf-sync`, `node:crypto` |

Nota de verificación: si al desplegar no se puede confirmar que Railway cifra en reposo el volumen de PostgreSQL y sus backups, eso es una brecha de la línea base que se reporta al humano antes de cargar datos reales; la salida sería un ADR nuevo (cifrado de campo o cambio de proveedor de BD), no decidido aquí.

Confidencialidad a largo plazo: **sí** — notas clínicas (salud), CURP, nombre, teléfono y fecha de nacimiento deben seguir confidenciales por años (las notas se conservan al menos 5). Se requiere intercambio de claves híbrido poscuántico (`X25519MLKEM768`) en el TLS del edge si Railway lo negocia; se comprueba contra lo desplegado y, si no lo negocia, queda como riesgo aceptado reportado en la entrega del lote.

## 4. Interface Contracts

Todas las respuestas son HTML (formularios clásicos, PRG: POST → 303). El código de error tipado se renderiza en la vista y se expone en la cabecera `X-Error-Code` para que los tests lo verifiquen sin parsear texto.

### 4.1 Errores tipados (enum único)

```
ErrorCode =
  | "SESSION_REQUIRED"      // sin sesión válida
  | "FORBIDDEN_ROLE"        // rol no autorizado para la acción
  | "CSRF_INVALID"          // token CSRF ausente o distinto
  | "INVALID_CREDENTIALS"   // login fallido, mensaje genérico (Req 1.2)
  | "TOO_MANY_ATTEMPTS"     // límite de login agotado
  | "FIELD_REQUIRED"        // campo obligatorio ausente o vacío; incluye fields[]
  | "FIELD_INVALID"         // campo presente con formato inválido; incluye fields[]
  | "CURP_ALREADY_EXISTS"   // UNIQUE(curp) violado
  | "DENTIST_NOT_FOUND"     // dentist_id no es un DENTIST activo
  | "PATIENT_NOT_FOUND"     // no existe o no es visible para el actor
  | "NOT_FOUND"             // ruta inexistente
  | "PAYLOAD_TOO_LARGE"     // cuerpo > 32 KB
  | "SERVICE_UNAVAILABLE"   // PostgreSQL inalcanzable
  | "INTERNAL_ERROR"        // cualquier otro fallo; sin detalles al usuario

FieldError = { field: "full_name"|"curp"|"phone"|"birth_date"|"dentist_id"|"body"|"email"|"password",
               code: "FIELD_REQUIRED"|"FIELD_INVALID" }
```

Respuestas transversales a todos los endpoints con sesión:

| Condición | Respuesta |
| --- | --- |
| Sin sesión, GET | 303 → `/login` (`X-Error-Code: SESSION_REQUIRED`) |
| Sin sesión, POST | 401 `SESSION_REQUIRED` |
| Rol no permitido | 403 `FORBIDDEN_ROLE` |
| POST sin token CSRF válido | 403 `CSRF_INVALID` |
| Cuerpo > 32 KB | 413 `PAYLOAD_TOO_LARGE` |
| BD inalcanzable | 503 `SERVICE_UNAVAILABLE` |
| Error no previsto | 500 `INTERNAL_ERROR` |

### 4.2 Endpoints HTTP

**GET `/login`** — Acceso: sin sesión (con sesión → 303 `/agenda`). Respuestas: 200 formulario con token CSRF.

**POST `/login`** — Acceso: sin sesión.
- Body (`application/x-www-form-urlencoded`): `email: string email RFC 5322, 3..254`, `password: string 1..256`, `_csrf: string`.
- Límite de intentos: 10 intentos **fallidos** por correo normalizado en ventana deslizante de 15 min, y 50 fallidos por IP en 15 min (`express-rate-limit`, `skipSuccessfulRequests: true`). Al superarse: 429 `TOO_MANY_ATTEMPTS` con `Retry-After` en segundos, aun si la contraseña es correcta.
- Respuestas: 303 → `/agenda` (sesión regenerada, cookie emitida) | 401 `INVALID_CREDENTIALS` (mismo mensaje y mismo tiempo de cómputo para correo inexistente, usuario inactivo o contraseña errónea) | 400 `FIELD_REQUIRED` (campos vacíos) | 403 `CSRF_INVALID` | 429 `TOO_MANY_ATTEMPTS` | 503 | 500.

**POST `/logout`** — Acceso: cualquier sesión. Body: `_csrf`. Respuestas: 303 → `/login` (sesión destruida en BD, cookie expirada) | 401 | 403 `CSRF_INVALID`.

**GET `/agenda`** — Acceso: `RECEPTIONIST` o `DENTIST`. Respuestas: 200 página de inicio con navegación según rol (`TBD` contenido de citas, ver S5) | 303 sin sesión.

**GET `/patients`** — Acceso: `RECEPTIONIST` (todos los pacientes) o `DENTIST` (solo `dentist_id = actor.id`). Query: `page: integer >= 1, default 1`; 50 por página, orden `full_name ASC`. Respuestas: 200 | 303 sin sesión | 400 `FIELD_INVALID` (page).

**GET `/patients/new`** — Acceso: `RECEPTIONIST`. Respuestas: 200 formulario con lista de dentistas activos | 403 `FORBIDDEN_ROLE`.

**POST `/patients`** — Acceso: `RECEPTIONIST`.
- Body: `full_name: string 1..200 (trim)`, `curp: string 18 chars, patrón CURP tras normalizar`, `phone: string 10 dígitos tras normalizar`, `birth_date: ISO 8601 date (YYYY-MM-DD), >= 1900-01-01, <= hoy MX`, `dentist_id: uuid`, `_csrf`.
- Respuestas: 303 → `/patients/{id}` | 422 `FIELD_REQUIRED` con `fields[]` (todos los faltantes, no solo el primero; formulario re-renderizado con valores capturados) | 422 `FIELD_INVALID` con `fields[]` | 422 `DENTIST_NOT_FOUND` | 409 `CURP_ALREADY_EXISTS` | 401 | 403 `FORBIDDEN_ROLE` / `CSRF_INVALID` | 503 | 500.

**GET `/patients/{id}`** — `id: uuid`. Acceso: `RECEPTIONIST` (datos del paciente, **sin sección de notas ni conteo de notas**) o `DENTIST` dueño (`patients.dentist_id = actor.id`; datos + notas + formulario de nota).
- Respuestas: 200 | 404 `PATIENT_NOT_FOUND` (id inexistente, id mal formado, o dentista no dueño — 404 y no 403 para no revelar existencia) | 303 sin sesión.

**POST `/patients/{id}/notes`** — Acceso: `DENTIST` dueño del paciente.
- Body: `body: string 1..10000 (trim)`, `_csrf`.
- Respuestas: 303 → `/patients/{id}#notes` | 422 `FIELD_REQUIRED` (`body`) | 422 `FIELD_INVALID` (`body` > 10000) | 404 `PATIENT_NOT_FOUND` (inexistente o de otro dentista) | 403 `FORBIDDEN_ROLE` (recepcionista) | 403 `CSRF_INVALID` | 401 | 503 | 500.

No existen rutas `GET /notes`, `PUT`, `PATCH` ni `DELETE` sobre notas o pacientes.

### 4.3 Contratos internos (firmas)

```
type Role  = "RECEPTIONIST" | "DENTIST"
type Actor = { id: uuid, role: Role }
type Result<T, E extends ErrorCode> = { ok: true, value: T } | { ok: false, code: E, fields?: FieldError[] }

AuthService
  verifyCredentials(email: string, password: string)
    -> Promise<Result<Actor, "INVALID_CREDENTIALS">>
       // si el usuario no existe o está inactivo, verifica contra un hash señuelo para igualar tiempo
  hashPassword(plain: string) -> Promise<string /* PHC argon2id */>

PatientService
  register(input: PatientInput, actor: Actor)
    -> Promise<Result<{ id: uuid }, "FORBIDDEN_ROLE"|"DENTIST_NOT_FOUND"|"CURP_ALREADY_EXISTS">>
  list(actor: Actor, page: integer >= 1) -> Promise<{ items: PatientSummary[], total: integer >= 0 }>
  getForActor(id: uuid, actor: Actor) -> Promise<Result<PatientDetail, "PATIENT_NOT_FOUND">>
  listActiveDentists() -> Promise<{ id: uuid, full_name: string }[]>

ClinicalNoteService
  create(patientId: uuid, body: string, actor: Actor)
    -> Promise<Result<{ id: uuid }, "FORBIDDEN_ROLE"|"PATIENT_NOT_FOUND">>
  listForPatient(patientId: uuid, actor: Actor)
    -> Promise<Result<ClinicalNote[], "FORBIDDEN_ROLE"|"PATIENT_NOT_FOUND">>

PatientInput   = { full_name: string, curp: string(18), phone: string(10), birth_date: ISO8601 date, dentist_id: uuid }
PatientSummary = { id: uuid, full_name: string, dentist_name: string }
PatientDetail  = PatientSummary & { curp: string(18), phone: string(10), birth_date: ISO8601 date }
ClinicalNote   = { id: uuid, body: string, dentist_name: string, created_at: ISO8601 datetime }

Validation (zod, en route handlers)
  parsePatientForm(raw) -> Result<PatientInput, "FIELD_REQUIRED"|"FIELD_INVALID">   // acumula todos los FieldError
  parseNoteForm(raw)    -> Result<{ body: string }, "FIELD_REQUIRED"|"FIELD_INVALID">
  parseLoginForm(raw)   -> Result<{ email: string, password: string }, "FIELD_REQUIRED">

Middleware
  requireSession() -> RequestHandler          // adjunta req.actor o responde SESSION_REQUIRED
  requireRole(...roles: Role[]) -> RequestHandler   // responde 403 FORBIDDEN_ROLE

CLI
  user:create --email <email> --role <RECEPTIONIST|DENTIST> --name <text>   // password por stdin, mínimo 12 chars
  user:deactivate --email <email>
  exit codes: 0 ok | 2 FIELD_INVALID | 3 EMAIL_ALREADY_EXISTS | 4 USER_NOT_FOUND | 1 INTERNAL_ERROR
```

### 4.4 Sesión y cookies

- Cookie `sid`: `HttpOnly; Secure; SameSite=Lax; Path=/`, firmada con `SESSION_SECRET` (≥ 32 bytes, variable de entorno).
- Expiración por inactividad: 30 min (`rolling: true`). Expiración absoluta: 10 h desde el login (`sess.loginAt`, verificado en `requireSession`; vencida → destruir y `SESSION_REQUIRED`).
- `req.session.regenerate()` en login exitoso (anti fijación); `destroy()` en logout.
- `app.set('trust proxy', 1)` para que `Secure` y la IP del rate limit funcionen detrás del edge de Railway.
- Si un usuario pasa a `active = false`, `requireSession` lo detecta en la siguiente petición (consulta `users.active` por petición, índice PK) y destruye la sesión.

### 4.5 Cabeceras de seguridad (helmet)

HSTS (1 año), `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `Content-Security-Policy: default-src 'self'; frame-ancestors 'none'; form-action 'self'; object-src 'none'`, `Cache-Control: no-store` en todas las respuestas con datos de paciente.

### 4.6 Variables de entorno

`DATABASE_URL` (host `*.railway.internal`), `SESSION_SECRET`, `NODE_ENV=production`, `PORT` (lo inyecta Railway). Nada más; `.env` local en `.gitignore`.

## 5. Technical Decisions (ADRs)

### ADR-001: HTML renderizado en servidor con EJS, sin SPA

- **Decisión**: Express 4 + EJS 3.x, formularios HTML clásicos con patrón POST-Redirect-GET. Sin framework de frontend ni bundler.
- **Contexto**: Portal interno con 4 pantallas (login, agenda, pacientes, detalle con notas). Sesión por cookie ya decidida. Principio 1 (YAGNI) y Principio 3 (despliegue simple).
- **Consecuencias positivas**:
  - Un solo artefacto que desplegar; sin build de frontend.
  - Escape automático de salida con `<%= %>`; CSRF por formulario es directo.
  - Las reglas de visibilidad (notas ocultas a recepción) se aplican al construir el HTML: el dato nunca llega al navegador.
- **Consecuencias negativas**:
  - Cada acción recarga la página; experiencia menos fluida que una SPA.
  - Si en el futuro se pide app móvil (hoy fuera de alcance) habrá que añadir una API JSON aparte.
  - EJS permite `<%-` (sin escape); requiere regla de lint/revisión que lo restrinja a parciales.

### ADR-002: `pg` con SQL parametrizado y `node-pg-migrate`, sin ORM

- **Decisión**: driver `pg` 8.x con `Pool`, consultas parametrizadas escritas a mano en repositorios; migraciones SQL con `node-pg-migrate` ejecutadas en el pre-deploy de Railway.
- **Contexto**: 3 tablas de negocio, consultas simples. Las reglas críticas (UNIQUE CURP, inmutabilidad de notas) viven en el esquema.
- **Consecuencias positivas**:
  - Cero capa de abstracción que aprender o depurar; SQL visible y revisable.
  - CHECK, UNIQUE y trigger se declaran tal cual en las migraciones.
- **Consecuencias negativas**:
  - Mapeo fila → objeto manual en cada repositorio.
  - Sin protección automática contra concatenación: depende de revisión y de un test que busque interpolación en SQL.
  - Una migración fallida en pre-deploy bloquea el despliegue completo (deseable, pero requiere migraciones reversibles a mano).

### ADR-003: Sesiones persistidas en PostgreSQL (`connect-pg-simple`)

- **Decisión**: `express-session` con store `connect-pg-simple` en la misma BD.
- **Contexto**: Railway reinicia contenedores en cada despliegue; el store en memoria cerraría todas las sesiones. Sin integraciones externas: no se añade Redis.
- **Consecuencias positivas**:
  - Sesiones sobreviven a reinicios y despliegues.
  - Logout y desactivación de usuario destruyen la sesión del lado servidor.
  - Un solo servicio de datos que operar.
- **Consecuencias negativas**:
  - Una lectura (y escritura por `rolling`) a BD en cada petición autenticada.
  - Si PostgreSQL cae, nadie puede autenticarse (no hay modo degradado de lectura).

### ADR-004: Límite de intentos de login en memoria del proceso, una sola réplica

- **Decisión**: `express-rate-limit` con su store en memoria: 10 fallos por correo y 50 fallos por IP en 15 min. El servicio en Railway se fija en **1 réplica**.
- **Contexto**: Principio 2 exige límite de intentos (10/15 min). El volumen esperado (personal de un consultorio) cabe en una réplica.
- **Consecuencias positivas**:
  - Sin tabla ni dependencia adicional; configuración declarativa.
  - Cumple el umbral de la línea base.
- **Consecuencias negativas**:
  - Los contadores se reinician en cada despliegue o reinicio: un atacante obtiene una ventana nueva tras cada reinicio. Riesgo aceptado por la baja frecuencia de despliegues.
  - Escalar a más de una réplica obliga a mover el store a PostgreSQL (cambio de configuración, no de diseño).
  - El límite por correo permite a un tercero bloquear temporalmente (15 min) el login de una cuenta conocida.

### ADR-005: Propiedad del paciente por `patients.dentist_id` asignado en el registro

- **Decisión**: cada paciente tiene un dentista responsable obligatorio, elegido por la recepcionista en el formulario de registro. "Mis pacientes" = `dentist_id = actor.id`.
- **Contexto**: Req 3 habla de "mis pacientes" y "one of their patients" pero ningún requirement define la relación. No hay modelo de citas del que derivarla.
- **Consecuencias positivas**:
  - Regla de propiedad simple, verificable en una consulta y testeable.
  - Ningún dentista ve notas de pacientes ajenos.
- **Consecuencias negativas**:
  - Añade un campo obligatorio (`dentist_id`) que Req 2 no enumera.
  - No hay reasignación de dentista en v1: un paciente atendido por otro dentista requiere un requirement nuevo.
  - Un dentista suplente no puede leer el historial de un paciente ajeno.

### ADR-006: Alta de personal por CLI, sin UI de administración

- **Decisión**: comandos `npm run user:create` / `user:deactivate`, ejecutados con `railway run` por quien opera el despliegue.
- **Contexto**: Req 1 requiere cuentas existentes pero ningún requirement pide gestionarlas en el portal. No hay rol administrador.
- **Consecuencias positivas**:
  - Superficie de ataque mínima: no hay endpoint de alta ni de cambio de rol.
  - Sin pantallas ni permisos adicionales que diseñar.
- **Consecuencias negativas**:
  - Alta, baja y reseteo de contraseña dependen de alguien con acceso a Railway.
  - Sin "olvidé mi contraseña": el reseteo es manual por CLI.

### ADR-007: Notas clínicas de solo-anexar, sin purga automática

- **Decisión**: las notas no se editan ni se borran; un trigger en BD rechaza `UPDATE` y `DELETE`. No se implementa purga al cumplir 5 años.
- **Contexto**: NFR 1 exige conservarlas 5 años; requirements no define qué pasa después ni pide edición.
- **Consecuencias positivas**:
  - La retención mínima la garantiza la BD aunque falle la aplicación.
  - Historial clínico íntegro y auditable por autor y fecha.
- **Consecuencias negativas**:
  - Un error de captura no se corrige: se añade una nota aclaratoria.
  - Las notas se conservan indefinidamente; si la normativa exige destrucción tras el plazo, hará falta un requirement y una migración que relaje el trigger.
  - Una corrección legítima por soporte requiere deshabilitar el trigger manualmente.

## 6. Critical Flows

### 6.1 Login (Req 1)

```mermaid
sequenceDiagram
    actor U as Personal
    participant MW as Pipeline (CSRF, rate limit)
    participant RH as Auth route
    participant AS as AuthService
    participant DB as PostgreSQL
    U->>MW: POST /login (email, password, _csrf)
    alt CSRF inválido
        MW-->>U: 403 CSRF_INVALID
    else >= 10 fallos del correo o >= 50 de la IP en 15 min
        MW-->>U: 429 TOO_MANY_ATTEMPTS + Retry-After
    else
        MW->>RH: forward
        RH->>RH: parseLoginForm (vacíos -> 400 FIELD_REQUIRED)
        RH->>AS: verifyCredentials(email, password)
        AS->>DB: SELECT id, role, password_hash, active FROM users WHERE email = $1
        alt usuario inexistente o inactivo
            AS->>AS: argon2.verify contra hash señuelo (igualar tiempo)
            AS-->>RH: INVALID_CREDENTIALS
            RH-->>U: 401 INVALID_CREDENTIALS (mensaje genérico, cuenta fallo)
        else contraseña incorrecta
            AS-->>RH: INVALID_CREDENTIALS
            RH-->>U: 401 INVALID_CREDENTIALS (mismo mensaje, cuenta fallo)
        else correcta
            AS-->>RH: Actor
            RH->>DB: session.regenerate + guardar {userId, role, loginAt}
            RH-->>U: 303 /agenda + Set-Cookie sid
        end
    end
```

### 6.2 Registro de paciente (Req 2)

```mermaid
sequenceDiagram
    actor R as Recepcionista
    participant RH as Patients route
    participant PS as PatientService
    participant DB as PostgreSQL
    R->>RH: POST /patients (form + _csrf)
    RH->>RH: requireRole(RECEPTIONIST); parsePatientForm
    alt faltan campos
        RH-->>R: 422 FIELD_REQUIRED fields=[...] (form re-renderizado)
    else formato inválido
        RH-->>R: 422 FIELD_INVALID fields=[...]
    else
        RH->>PS: register(input, actor)
        PS->>DB: BEGIN
        PS->>DB: SELECT 1 FROM users WHERE id=$1 AND role='DENTIST' AND active FOR SHARE
        alt dentista no válido
            PS->>DB: ROLLBACK
            PS-->>RH: DENTIST_NOT_FOUND
            RH-->>R: 422 DENTIST_NOT_FOUND
        else
            PS->>DB: INSERT INTO patients (...) VALUES ($1..$6)
            alt unique_violation 23505 en curp
                PS->>DB: ROLLBACK
                PS-->>RH: CURP_ALREADY_EXISTS
                RH-->>R: 409 CURP_ALREADY_EXISTS
            else
                PS->>DB: COMMIT
                RH-->>R: 303 /patients/{id}
            end
        end
    end
```

### 6.3 Escritura y lectura de nota clínica (Req 3)

```mermaid
sequenceDiagram
    actor D as Usuario en sesión
    participant RH as Notes route
    participant NS as ClinicalNoteService
    participant DB as PostgreSQL
    D->>RH: POST /patients/{id}/notes (body, _csrf)
    alt actor.role = RECEPTIONIST
        RH-->>D: 403 FORBIDDEN_ROLE (requireRole)
    else actor.role = DENTIST
        RH->>RH: parseNoteForm (vacío -> 422 FIELD_REQUIRED)
        RH->>NS: create(id, body, actor)
        NS->>DB: BEGIN; SELECT dentist_id FROM patients WHERE id=$1 FOR SHARE
        alt no existe o dentist_id <> actor.id
            NS->>DB: ROLLBACK
            NS-->>RH: PATIENT_NOT_FOUND
            RH-->>D: 404 PATIENT_NOT_FOUND
        else dueño
            NS->>DB: INSERT INTO clinical_notes (patient_id, dentist_id, body) VALUES ($1,$2,$3)
            NS->>DB: COMMIT
            RH-->>D: 303 /patients/{id}#notes
        end
    end
    Note over RH,NS: GET /patients/{id}: si role = RECEPTIONIST el handler NO llama a<br/>ClinicalNoteService y la vista no tiene sección de notas; si se llamara,<br/>el servicio devuelve FORBIDDEN_ROLE (defensa en profundidad).
```

## 7. Error & Edge Case Strategy

| Categoría | Reintento | Log (stdout JSON) | Usuario ve | Degradación |
| --- | --- | --- | --- | --- |
| Validación de formulario (`FIELD_REQUIRED`, `FIELD_INVALID`) | No | No | Formulario re-renderizado con campos marcados y valores capturados (salvo `password`) | — |
| `INVALID_CREDENTIALS` | No | Sí: nivel `warn`, `event=login_failed`, hash SHA-256 truncado del correo, IP | Mensaje genérico único "Correo o contraseña incorrectos" | — |
| `TOO_MANY_ATTEMPTS` | No (cliente espera `Retry-After`) | Sí: `warn`, `event=login_rate_limited` | "Demasiados intentos, intenta en N minutos" | — |
| `CSRF_INVALID` | No | Sí: `warn` | "La sesión del formulario expiró, recarga la página" | — |
| `FORBIDDEN_ROLE`, `PATIENT_NOT_FOUND` en recurso ajeno | No | Sí: `warn`, `event=access_denied`, userId, ruta, id solicitado | Página 403/404 genérica | — |
| `CURP_ALREADY_EXISTS`, `DENTIST_NOT_FOUND` | No | No | Mensaje en el formulario | — |
| PostgreSQL inalcanzable o timeout (conexión > 5 s, query > 10 s vía `statement_timeout`) | No en la petición (el usuario reenvía); el `Pool` reintenta conexiones nuevas en la siguiente petición | Sí: `error`, código PG, sin parámetros | 503 "Servicio no disponible, intenta en unos minutos" | Todo el portal en 503 salvo assets estáticos; sin modo lectura |
| Fallo en mitad de una escritura | No | Sí: `error` | 500 genérico | `ROLLBACK` garantizado: cada escritura en transacción explícita, nunca queda a medio escribir |
| Error no previsto | No | Sí: `error` con stack (solo en log) | 500 genérico con `requestId` | Railway reinicia el proceso si cae (`restartPolicy: ON_FAILURE`, máx. 10) |
| Fallo de migración en pre-deploy | No | Log de Railway | — (la versión anterior sigue sirviendo) | Despliegue abortado |

Reglas de logging:

- Logger mínimo propio sobre `console` con **lista blanca** de campos: `ts, level, requestId, event, method, route, status, userId, errorCode, pgCode, ip, emailHash`. Cualquier otro campo se descarta. Nunca se loguean: cuerpo de peticiones, contraseñas, cookies, CURP, teléfono, nombre, fecha de nacimiento, texto de notas.
- Handler de errores Express único: ningún `catch` vacío; todo error inesperado llega a él, se loguea y responde 500 sin detalles.
- `process.on('unhandledRejection')` loguea y termina el proceso (Railway lo reinicia).

Validación cliente + servidor:

- Cliente: atributos HTML5 (`required`, `pattern`, `maxlength`, `type=date`, `type=email`) solo como ayuda de UX.
- Servidor: esquemas `zod` en cada handler (autoridad) + CHECK/UNIQUE en BD (última línea). Un input que pase el cliente y falle el servidor devuelve el mismo `ErrorCode` que si no hubiera validación cliente.

Casos límite decididos:

- CURP en minúsculas o con espacios → se normaliza antes de validar y de comprobar unicidad.
- Doble envío del formulario de paciente → el segundo recibe 409 `CURP_ALREADY_EXISTS`.
- Doble envío de nota → se crean dos notas (sin idempotencia en v1; se acepta por baja probabilidad con PRG).
- Usuario desactivado con sesión abierta → próxima petición responde `SESSION_REQUIRED`.
- `id` de ruta que no es uuid → 404 `PATIENT_NOT_FOUND` (no 500).

## 8. Testing Strategy

Herramientas: `node:test` + `node:assert` (nativo, Principio 1), `supertest` para HTTP, `fast-check` para propiedades, Playwright para E2E. Integración y E2E corren contra PostgreSQL 16 real (base de pruebas vía `DATABASE_URL_TEST`, migraciones aplicadas al inicio, tablas truncadas entre tests).

### Unit (sin BD, sin HTTP)

- U1 `parsePatientForm`: cada campo ausente/vacío produce `FIELD_REQUIRED` con ese `field`; varios ausentes se acumulan.
- U2 `parsePatientForm`: CURP, teléfono y fecha inválidos producen `FIELD_INVALID`; normalización de CURP/teléfono.
- U3 Propiedad (fast-check): para todo subconjunto no vacío S de los 5 campos requeridos eliminados de un formulario válido, el resultado es `FIELD_REQUIRED` y `fields` = exactamente S.
- U4 Propiedad: para todo formulario válido generado, `parsePatientForm` devuelve `ok: true` y la salida es idempotente al re-parsear.
- U5 `parseNoteForm`: vacío o solo espacios → `FIELD_REQUIRED`; 10001 chars → `FIELD_INVALID`.
- U6 Logger: un objeto con `curp`, `body`, `password` no emite esos campos.

### Integration (supertest + PostgreSQL real)

- I1 Login válido → 303 `/agenda`, cookie con `HttpOnly`, `Secure`, `SameSite=Lax`; `GET /agenda` con la cookie → 200.
- I2 Login con contraseña errónea, correo inexistente y usuario inactivo → los tres 401 `INVALID_CREDENTIALS` con cuerpo idéntico.
- I3 11º intento fallido para un correo en 15 min → 429 `TOO_MANY_ATTEMPTS` con `Retry-After`; incluso con contraseña correcta.
- I4 POST sin `_csrf` en `/login`, `/patients`, `/patients/{id}/notes`, `/logout` → 403 `CSRF_INVALID`.
- I5 Sesión: id cambia tras login; tras logout la cookie anterior → 303 `/login`; sesión con `loginAt` > 10 h → `SESSION_REQUIRED`.
- I6 Recepcionista registra paciente válido → 303 y fila en `patients` con `created_by` = actor.
- I7 POST `/patients` sin cada campo requerido → 422 `FIELD_REQUIRED` indicando el campo; sin fila insertada.
- I8 CURP duplicado → 409 `CURP_ALREADY_EXISTS`; `dentist_id` de recepcionista o inexistente → 422 `DENTIST_NOT_FOUND`.
- I9 Dentista dueño guarda nota → 303; fila con `patient_id` y `dentist_id` = actor; aparece en `GET /patients/{id}`.
- I10 Dentista no dueño: POST nota y GET detalle → 404 `PATIENT_NOT_FOUND`; sin fila insertada.
- I11 Recepcionista: POST nota → 403 `FORBIDDEN_ROLE`; `GET /patients/{id}` de paciente con notas → 200 y el HTML no contiene el texto de ninguna nota ni la sección `#notes`.
- I12 `ClinicalNoteService.listForPatient` con actor `RECEPTIONIST` → `FORBIDDEN_ROLE` (defensa en profundidad).
- I13 Sin sesión: GET `/agenda`, `/patients`, `/patients/{id}` → 303 `/login`; POST `/patients` → 401 `SESSION_REQUIRED`.
- I14 Dentista: POST `/patients` → 403 `FORBIDDEN_ROLE`; `GET /patients` solo lista sus pacientes.
- I15 BD: `UPDATE` y `DELETE` sobre `clinical_notes` fallan por trigger; `DELETE` de paciente o usuario con notas falla por `RESTRICT`.
- I16 Cabeceras: HSTS, `nosniff`, `Referrer-Policy`, CSP con `frame-ancestors 'none'` presentes.
- I17 XSS: paciente con `full_name` = `<script>` se renderiza escapado en lista y detalle.
- I18 BD caída (pool apuntando a puerto cerrado) → 503 `SERVICE_UNAVAILABLE`.

### E2E (Playwright, navegador real contra la app local)

- E1 Recepcionista: login → ve agenda → registra paciente → ve detalle sin notas.
- E2 Dentista: login → abre su paciente → escribe nota → la ve listada.

Regla: cada test de integración sobre una regla de acceso tiene su variante negativa (sin sesión, rol equivocado, recurso ajeno) — I10, I11, I13, I14; el límite de intentos se agota en I3.

## 9. Traceability

| Requirement | EARS Criterion | Component | Test |
| --- | --- | --- | --- |
| Req 1 | 1.1 Login válido crea sesión y muestra agenda | Auth route, AuthService.verifyCredentials, express-session + connect-pg-simple, vista agenda | I1, I5, E1, E2 |
| Req 1 | 1.2 Login inválido rechazado con error genérico | AuthService (hash señuelo), Auth route (401 `INVALID_CREDENTIALS`), express-rate-limit | I2, I3, I4 |
| Req 2 | 2.1 Formulario completo almacena paciente | Patients route, parsePatientForm, PatientService.register, PatientRepository, tabla `patients` | U4, I6, I8, E1 |
| Req 2 | 2.2 Campo faltante rechazado indicando el campo | parsePatientForm (acumula `FieldError`), vista formulario | U1, U2, U3, I7 |
| Req 3 | 3.1 Dentista guarda nota ligada a paciente y dentista | Notes route, parseNoteForm, ClinicalNoteService.create, tabla `clinical_notes` | U5, I9, I10, E2 |
| Req 3 | 3.2 Recepcionista no ve notas clínicas | requireRole, ClinicalNoteService (FORBIDDEN_ROLE), vista detalle sin sección de notas | I11, I12, E1 |
| NFR 1 | Notas se conservan 5 años | Trigger `clinical_notes_immutable`, FK `RESTRICT`, ausencia de endpoints de borrado (ADR-007) | I15 |

Componentes transversales y su justificación:

| Componente | Justificado por |
| --- | --- |
| HTTP Pipeline (helmet, CSRF, rechazo http, límite 32 KB) | Req 1 (sesión por cookie) + Principio 2 (línea base) — I4, I16, I17 |
| requireSession / requireRole | Req 3.2 y propiedad "mis pacientes" de Req 3.1 — I11, I13, I14 |
| PatientService.list / listActiveDentists, `GET /patients` | Req 3.1 ("sus pacientes") y Req 2 (elegir dentista, ADR-005) — I14 |
| CLI create-user / deactivate | Req 1 (las cuentas deben existir, ADR-006) — cubierto por fixtures de I1 |
| Logger con lista blanca | Principio 2 (datos sensibles fuera de logs) — U6 |
| Manejo 503 / handler de errores | Principio 2 (errores) — I18 |
