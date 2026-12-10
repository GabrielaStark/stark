'use strict';

// Lista blanca exacta (design §7). Cualquier otro campo se descarta: así
// ningún dato de paciente, contraseña ni cuerpo de petición llega al log.
const ALLOWED = [
  'requestId', 'event', 'method', 'route', 'status', 'userId',
  'errorCode', 'pgCode', 'ip', 'emailHash',
];

function write(level, fields = {}, err) {
  const entry = { ts: new Date().toISOString(), level };
  for (const key of ALLOWED) {
    if (fields[key] !== undefined) entry[key] = fields[key];
  }
  // El stack solo entra por este argumento (un Error real), nunca como campo.
  if (err instanceof Error) entry.stack = err.stack;
  console.log(JSON.stringify(entry));
}

module.exports = {
  info: (fields) => write('info', fields),
  warn: (fields) => write('warn', fields),
  error: (fields, err) => write('error', fields, err),
};
