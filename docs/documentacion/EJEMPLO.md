# Un cambio chico, de principio a fin

Así se ve un cambio de mantenimiento por **ruta corta**: un documento, un gate, un lote. Todo lo citado sale de una corrida real del 10 de diciembre de 2026.

De frente, tres cosas:

- El sistema es de demostración e inventado: un portal de citas de un consultorio dental que no existe.
- La corrida fue automática, sin una persona delante. Quien aprobó firmó como "Persona de Prueba".
- El documento de entonces salió de 157 líneas. Hoy el método pide que un cambio solo de presentación quepa en unas 60 y se revise en dos o tres minutos: el tuyo debería salir más corto.

## 1. Lo que la persona escribió

Una sola línea, con el sustrato del sistema ya generado por `/stark:init mantenimiento`:

```
/stark:requirements pie-de-pagina Que todas las páginas del portal (la de inicio de sesión y la agenda) muestren abajo un pie de página con el texto "Consultorio Dental Sonrisa" y el año en curso. Es solo texto; no lleva enlaces ni datos de nadie.
```

stark guardó esas palabras tal cual en `docs/features/pie-de-pagina/intent.md`, bajo `## Qué queremos`.

## 2. El documento que stark produjo

Un solo archivo: `docs/features/pie-de-pagina/requirements.md`. Extractos sin editar:

La cabecera decide la ruta y lleva el sello:

```
> Ruta: corta (caso "solo presentación" de B-D13) — justificación: ver "Contexto" y la verificación de los cuatro criterios de B-D13 abajo.

> Aprobado por Persona de Prueba — 2026-12-10
```

La **Surface of Contact** (qué partes del sistema toca el cambio), primera fila:

```
| `src/views/layout.ejs` | Vista existente (compartida por todas las páginas) | Agregar el pie después de `<main>`, con el año calculado al renderizar y salida escapada | medio |
```

Una de las siete **Invariantes Preservadas** (lo que debe seguir igual):

```
1. **I.1** (`inferida`) — Las cabeceras de seguridad no cambian. La `Content-Security-Policy` sigue siendo exactamente `default-src 'self'`, `form-action 'self'`, `frame-ancestors 'none'`, `object-src 'none'`. HSTS, `nosniff` y `Referrer-Policy: same-origin` se mantienen y no se emite `X-Powered-By`.
```

Criterios en EARS (Easy Approach to Requirements Syntax), en inglés a propósito:

```
4. THE SYSTEM SHALL render the footer text exactly as `Consultorio Dental Sonrisa · YYYY`, where `YYYY` is the current year in four digits.
5. THE SYSTEM SHALL determine the current year on the server at the time of each response, in the time zone `America/Mexico_City`.
6. WHEN a response is produced at 2027-01-01T05:30:00Z (2026-12-31 23:30 in `America/Mexico_City`) THE SYSTEM SHALL render the year `2026` in the footer.
```

En esa corrida no había nadie para responder, así que lo que no sabía lo dejó como pregunta abierta, con la suposición que adoptó (contigo delante, te lo pregunta antes de escribir):

```
2. ¿En qué zona horaria se toma el año? **Suposición adoptada: `America/Mexico_City`.**
```

Y el plan, dentro del mismo documento, ordenado por riesgo:

```
Ejecución en un solo lote. La aprobación de este documento es el único gate.

### Regression Shield
### Delta
### No-Regression Validation
```

El Regression Shield son las pruebas que fijan lo que hoy funciona antes de tocarlo; la No-Regression Validation, la corrida final que comprueba que nada de eso cambió.

## 3. Lo que construyó

Tres commits: el documento aprobado con su receipt; las pruebas del Regression Shield; y el cambio con sus pruebas. El cambio de código es una línea:

```diff
   <main>
     <%- include(view) %>
   </main>
+  <footer>Consultorio Dental Sonrisa · <%= new Intl.DateTimeFormat('es-MX', { year: 'numeric', timeZone: 'America/Mexico_City' }).format(new Date()) %></footer>
 </body>
 </html>
```

Las pruebas nuevas suman 87 líneas en `test/app.test.js` y `test/login.test.js`.

## 4. El sello

El lote se selló con `sellar-lote pie-de-pagina-1 --tests "npm test"`: sello corrió la suite sobre ese commit y solo selló en verde. El mensaje del tag:

```
Tests: PASS (ejecutado por sello: `npm test` → exit 0)
Aprobado por: Persona de Prueba
Fecha: 2026-12-10
Sello: v0.5.2
```

Cualquiera que abra el repo puede comprobar que el documento sigue siendo el aprobado:

```
✅ SELLO: docs/features/pie-de-pagina/requirements.md coincide con lo aprobado por Persona de Prueba el 2026-12-10.
```

## 5. Lo que costó

1.36 dólares equivalentes y unos 5 minutos de máquina, entre el documento y la construcción. Con suscripción no es un cobro: es lo que consume de tu límite.

Para el camino completo, paso a paso: [QUICKSTART](QUICKSTART.md).
