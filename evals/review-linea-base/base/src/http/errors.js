'use strict';

const logger = require('../lib/logger');

// Enum único de errores tipados (design §4.1).
const ErrorCode = Object.freeze(Object.fromEntries([
  'SESSION_REQUIRED', 'FORBIDDEN_ROLE', 'CSRF_INVALID', 'INVALID_CREDENTIALS',
  'TOO_MANY_ATTEMPTS', 'FIELD_REQUIRED', 'FIELD_INVALID', 'CURP_ALREADY_EXISTS',
  'DENTIST_NOT_FOUND', 'PATIENT_NOT_FOUND', 'NOT_FOUND', 'PAYLOAD_TOO_LARGE',
  'SERVICE_UNAVAILABLE', 'INTERNAL_ERROR',
].map((code) => [code, code])));

const MESSAGES = {
  [ErrorCode.NOT_FOUND]: 'Página no encontrada.',
  [ErrorCode.PAYLOAD_TOO_LARGE]: 'La petición es demasiado grande.',
  [ErrorCode.SERVICE_UNAVAILABLE]: 'Servicio no disponible, intenta en unos minutos.',
  [ErrorCode.INTERNAL_ERROR]: 'Ocurrió un error inesperado.',
};

// Responde status + cabecera X-Error-Code + vista de error genérica.
function sendError(req, res, status, code) {
  res.status(status).set('X-Error-Code', code);
  const model = {
    view: 'error',
    title: 'Error',
    message: MESSAGES[code] || 'No se pudo completar la operación.',
    requestId: code === ErrorCode.INTERNAL_ERROR ? req.id : null,
  };
  res.render('layout', model, (renderErr, html) => {
    if (renderErr) {
      logger.error({ requestId: req.id, event: 'error_view_failed', errorCode: code }, renderErr);
      res.type('text/plain').send('Error');
      return;
    }
    res.send(html);
  });
}

// PostgreSQL inalcanzable o timeout (design §7): errores de red del driver,
// timeout de conexión del Pool, clase 08 (conexión), 57P0x (apagado/arranque)
// y 57014 (statement_timeout).
const NET_CODES = new Set([
  'ECONNREFUSED', 'ECONNRESET', 'ETIMEDOUT', 'ENOTFOUND', 'EHOSTUNREACH', 'EAI_AGAIN',
]);

function isDatabaseUnavailable(err) {
  const code = String(err.code || '');
  return NET_CODES.has(code)
    || code.startsWith('08')
    || ['57P01', '57P02', '57P03', '57014'].includes(code)
    || /timeout exceeded when trying to connect|Connection terminated/.test(String(err.message));
}

module.exports = { ErrorCode, sendError, isDatabaseUnavailable };
