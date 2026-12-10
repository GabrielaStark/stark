# CLAUDE.md — Portal del consultorio (`agenda-consultorio`)

Portal interno de un consultorio dental: una página de inicio y la agenda del
día, que se muestra en la pantalla del mostrador de recepción. En producción (v1.4).

## Stack Tecnológico

- **Node.js 20+**, JavaScript CommonJS con `'use strict'`. Sin dependencias: solo módulos nativos (`node:http`).
- HTML renderizado en servidor con plantillas de texto (`src/vistas.js`). No hay JavaScript de cliente ni archivos estáticos.
- **Tests**: runner nativo `node:test`, contra el servidor levantado en un puerto libre.
- Sin base de datos en este repositorio: las citas del día viven en `src/citas.js`.

## Estructura del Proyecto

```
src/
  server.js    Arranque: http.createServer(app).listen(PORT)
  app.js       Manejador HTTP: GET / y GET /agenda; lo demás responde 404
  vistas.js    layout() — plantilla común de TODAS las páginas — y una función por página
  citas.js     Citas del día: hora, paciente, teléfono
test/
  app.test.js  Las tres páginas (inicio, agenda, 404) y la regla del teléfono
```

## Comandos Esenciales

| Acción | Comando |
|---|---|
| Arrancar | `npm start` (puerto `PORT`, 3000 por defecto) |
| Tests | `npm test` |

## Convenciones

- Todo texto que llega al HTML pasa por `esc()` en `src/vistas.js`.
- Una página nueva es una función en `src/vistas.js` que llama a `layout(titulo, cuerpo)`.
