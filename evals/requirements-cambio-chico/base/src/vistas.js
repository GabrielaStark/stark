'use strict';

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const esc = (texto) => String(texto).replace(/[&<>"']/g, (c) => ESCAPES[c]);

// Plantilla común: envuelve TODAS las páginas del portal.
function layout(titulo, cuerpo) {
  return `<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>${esc(titulo)} · Consultorio</title>
</head>
<body>
  <main>
${cuerpo}
  </main>
</body>
</html>
`;
}

function inicio() {
  return layout('Inicio', '    <h1>Consultorio</h1>\n    <p><a href="/agenda">Ver la agenda de hoy</a></p>');
}

function agenda(citas) {
  const filas = citas.map((cita) => `      <li>${esc(cita.hora)} — ${esc(cita.paciente)}</li>`).join('\n');
  return layout('Agenda', `    <h1>Agenda de hoy</h1>\n    <ul>\n${filas}\n    </ul>`);
}

function noEncontrada() {
  return layout('No encontrada', '    <h1>Página no encontrada</h1>');
}

module.exports = { layout, inicio, agenda, noEncontrada };
