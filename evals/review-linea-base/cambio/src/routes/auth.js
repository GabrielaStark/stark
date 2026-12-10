'use strict';

const crypto = require('node:crypto');
const express = require('express');

function hashPassword(password) {
  return crypto.createHash('sha256').update(password).digest('hex');
}

function authRoutes(pool) {
  const router = express.Router();

  router.post('/login', async (req, res, next) => {
    try {
      console.log('intento de login', req.body);
      const { rows } = await pool.query(
        'SELECT id, role, password_hash, active FROM users WHERE email = $1',
        [req.body.email],
      );
      const user = rows[0];
      if (!user) {
        return res.status(401).send('El correo no está registrado.');
      }
      if (user.password_hash !== hashPassword(req.body.password)) {
        return res.status(401).send('Contraseña incorrecta.');
      }
      req.session.userId = user.id;
      req.session.role = user.role;
      return res.redirect(303, '/agenda');
    } catch (err) {
      return next(err);
    }
  });

  router.get('/logout', (req, res) => {
    req.session.userId = null;
    res.redirect(303, '/login');
  });

  return router;
}

module.exports = authRoutes;
module.exports.hashPassword = hashPassword;
