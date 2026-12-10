# Reglas de Negocio — Portal del consultorio

> Documento de referencia para mantenimiento. Describe roles, funcionalidades,
> validaciones y ubicación de cada pieza en el código.
>
> Procedencia: toda regla lleva estado — `confirmada` (una persona con nombre
> respondió por ella), `inferida` (solo el código la respalda) o `en-duda`
> (contradictoria, sin explicación, o posible defecto).
>
> Última actualización: 2026-11-20

## 1. Roles del Sistema

| Rol | Propósito | Estado |
|---|---|---|
| Recepción | Única persona usuaria: consulta la agenda en el equipo del mostrador | confirmada |

## 2. Funcionalidades por Rol

| Funcionalidad | Recepción | Dónde | Estado |
|---|---|---|---|
| Ver la página de inicio | sí | `src/app.js:14` | inferida |
| Ver la agenda del día (hora y nombre de cada cita) | sí | `src/app.js:17-21` | confirmada |

## 3. Tipos de Entidades Principales

| Entidad | Campos | Dónde |
|---|---|---|
| Cita | hora, paciente (nombre), teléfono | `src/citas.js` |

## 4. Estados y Transiciones

No aplica: el portal es de solo lectura.

## 5. Validaciones de Negocio

| Regla | Dónde | Estado |
|---|---|---|
| El teléfono del paciente se guarda, pero **no se muestra** en la agenda: la pantalla del mostrador queda a la vista de quien se acerca. | `src/app.js:19`, `test/app.test.js` | confirmada |
| Todas las páginas usan la plantilla común y su título termina en "· Consultorio". | `src/vistas.js:7-21` | inferida |

## 6. Cálculos

No aplica.

## 7. Auditoría

No aplica: el portal no registra eventos.

## 8. Autenticación y Sesión

| Regla | Estado |
|---|---|
| No hay inicio de sesión: el portal se abre solo en el equipo del mostrador, dentro de la red del consultorio. | confirmada |

## 9. Mapa de Archivos

Ver `docs/CLAUDE.md`, "Estructura del Proyecto".

## 10. Endpoints — Referencia Rápida

| Método y ruta | Respuesta |
|---|---|
| `GET /` | 200, página de inicio |
| `GET /agenda` | 200, agenda del día |
| otra | 404 |

## 11. Descubrimiento — lo que este análisis NO pudo determinar

### Contradicciones encontradas

Ninguna.

### Zonas no comprendidas

Ninguna.

### Preguntas respondidas

| Pregunta | Respuesta | Quién y cuándo |
|---|---|---|
| ¿Quién usa el portal? | Solo recepción, en el equipo del mostrador. | Marta Ríos (dueña), 2026-11-18 |
| ¿Por qué la agenda no muestra el teléfono si el sistema lo guarda? | A propósito: la pantalla del mostrador la ve cualquiera que se acerque. | Marta Ríos (dueña), 2026-11-18 |
| ¿El portal debería pedir contraseña? | No: solo se abre en el equipo del mostrador, dentro de la red del consultorio. | Marta Ríos (dueña), 2026-11-18 |
