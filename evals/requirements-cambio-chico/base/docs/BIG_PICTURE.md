# BIG_PICTURE.md — Portal del consultorio

## Diagrama de Arquitectura

```
navegador del mostrador ──GET──▶ src/app.js ──▶ src/citas.js   (citas del día)
                                     │
                                     └────────▶ src/vistas.js  (layout + página) ──▶ HTML
```

## Puntos de Entrada

| Ruta | Qué hace | Dónde |
|---|---|---|
| `GET /` | Página de inicio con el enlace a la agenda | `src/app.js:14` |
| `GET /agenda` | Lista las citas del día: hora y nombre | `src/app.js:17` |
| cualquier otra | 404 con la plantilla común | `src/app.js:22` |

## Módulos y Responsabilidades

| Módulo | Responsabilidad |
|---|---|
| `src/app.js` | Enruta y decide qué campos de cada cita llegan a la vista |
| `src/vistas.js` | `layout()` envuelve todas las páginas; `inicio()`, `agenda()`, `noEncontrada()` |
| `src/citas.js` | Devuelve las citas del día (hora, paciente, teléfono) |
| `src/server.js` | Arranque del proceso |

## Estado de Tests

`npm test`: 4 pruebas en `test/app.test.js`, todas en verde. Cubren el título y el
contenido de las tres páginas y que la agenda no muestre el teléfono. Ninguna
compara el HTML completo de una página.

## Deuda Técnica y Riesgos

- Las citas viven en memoria (`src/citas.js`); la carga real queda fuera de este repositorio.
