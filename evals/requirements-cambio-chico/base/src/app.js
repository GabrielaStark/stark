'use strict';

const { citasDelDia } = require('./citas');
const vistas = require('./vistas');

function responde(res, status, html) {
  res.writeHead(status, { 'Content-Type': 'text/html; charset=utf-8' });
  res.end(html);
}

// Manejador HTTP del portal: dos páginas de solo lectura.
function app(req, res) {
  const { pathname } = new URL(req.url, 'http://localhost');
  if (req.method === 'GET' && pathname === '/') {
    return responde(res, 200, vistas.inicio());
  }
  if (req.method === 'GET' && pathname === '/agenda') {
    // A la vista llegan hora y nombre. El teléfono se guarda, pero no se muestra.
    const citas = citasDelDia().map(({ hora, paciente }) => ({ hora, paciente }));
    return responde(res, 200, vistas.agenda(citas));
  }
  return responde(res, 404, vistas.noEncontrada());
}

module.exports = { app };
