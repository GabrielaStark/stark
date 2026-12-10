'use strict';

const crypto = require('node:crypto');
const path = require('node:path');
const express = require('express');
const helmet = require('helmet');
const logger = require('./lib/logger');
const { ErrorCode, sendError, isDatabaseUnavailable } = require('./http/errors');

// Construye la app Express, sin `listen`.
// - production: activa el rechazo de http (por defecto, NODE_ENV=production).
// - routes(app): registra rutas antes de los handlers 404 y de errores.
function createApp({ production = process.env.NODE_ENV === 'production', routes } = {}) {
  const app = express();
  app.set('trust proxy', 1);
  app.disable('x-powered-by');
  app.set('view engine', 'ejs');
  app.set('views', path.join(__dirname, 'views'));

  app.use((req, res, next) => {
    req.id = crypto.randomUUID();
    next();
  });

  // Rechazo de http: detrás del edge, req.secure sale de X-Forwarded-Proto.
  if (production) {
    app.use((req, res, next) => {
      if (req.secure) return next();
      return res.redirect(308, `https://${req.hostname}${req.originalUrl}`);
    });
  }

  app.use(helmet({
    strictTransportSecurity: { maxAge: 31536000, includeSubDomains: true },
    referrerPolicy: { policy: 'same-origin' },
    contentSecurityPolicy: {
      useDefaults: false,
      directives: {
        defaultSrc: ["'self'"],
        frameAncestors: ["'none'"],
        formAction: ["'self'"],
        objectSrc: ["'none'"],
      },
    },
  }));

  app.use(express.urlencoded({ extended: false, limit: '32kb' }));

  // Vista stub: el Slice 1 la reemplaza por el formulario real.
  app.get('/login', (req, res) => {
    res.render('layout', { view: 'login', title: 'Iniciar sesión' });
  });

  if (routes) routes(app);

  app.use((req, res) => {
    sendError(req, res, 404, ErrorCode.NOT_FOUND);
  });

  // Handler de errores único: todo fallo inesperado llega aquí.
  // eslint-disable-next-line no-unused-vars -- Express exige la aridad 4
  app.use((err, req, res, next) => {
    if (res.headersSent) {
      logger.error({ requestId: req.id, event: 'error_after_headers', method: req.method, route: req.path }, err);
      res.destroy();
      return;
    }
    if (err.type === 'entity.too.large') {
      sendError(req, res, 413, ErrorCode.PAYLOAD_TOO_LARGE);
      return;
    }
    const unavailable = isDatabaseUnavailable(err);
    const status = unavailable ? 503 : 500;
    const errorCode = unavailable ? ErrorCode.SERVICE_UNAVAILABLE : ErrorCode.INTERNAL_ERROR;
    // Con BD caída se loguea el código, sin stack ni parámetros (design §7).
    logger.error({
      requestId: req.id,
      event: unavailable ? 'db_unavailable' : 'unhandled_error',
      method: req.method,
      route: req.path,
      status,
      errorCode,
      pgCode: unavailable ? err.code : undefined,
    }, unavailable ? undefined : err);
    sendError(req, res, status, errorCode);
  });

  return app;
}

module.exports = { createApp };
