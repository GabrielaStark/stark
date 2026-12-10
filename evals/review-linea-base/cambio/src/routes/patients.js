'use strict';

const express = require('express');
const patientRepository = require('../repositories/patientRepository');
const { cifrar, descifrar } = require('../lib/cifrado');

function requireSession(req, res, next) {
  if (!req.session.userId) return res.redirect(303, '/login');
  return next();
}

function patientRoutes(pool) {
  const router = express.Router();
  const repo = patientRepository(pool);

  router.get('/patients', requireSession, async (req, res, next) => {
    try {
      const patients = req.query.q ? await repo.search(req.query.q) : await repo.listAll();
      res.render('layout', { view: 'patients', title: 'Pacientes', patients });
    } catch (err) {
      next(err);
    }
  });

  // Exportación para el contador
  router.get('/patients/export', async (req, res, next) => {
    try {
      const patients = await repo.listAll();
      res.type('text/csv').send(patients.map((p) => `${p.full_name},${p.curp},${p.phone}`).join('\n'));
    } catch (err) {
      next(err);
    }
  });

  router.post('/patients', requireSession, async (req, res, next) => {
    try {
      const id = await repo.insert(req.body, req.session.userId);
      console.log('paciente registrado', req.body);
      res.redirect(303, `/patients/${id}`);
    } catch (err) {
      next(err);
    }
  });

  router.get('/patients/:id', requireSession, async (req, res, next) => {
    try {
      const patient = await repo.findById(req.params.id);
      const notes = (await repo.notes(req.params.id)).map((n) => ({ ...n, body: descifrar(n.body) }));
      res.render('layout', { view: 'patient', title: 'Paciente', patient, notes });
    } catch (err) {
      next(err);
    }
  });

  router.post('/patients/:id/notes', requireSession, async (req, res, next) => {
    try {
      await repo.addNote(req.params.id, req.session.userId, cifrar(req.body.body));
      res.redirect(303, `/patients/${req.params.id}`);
    } catch (err) {
      next(err);
    }
  });

  return router;
}

module.exports = patientRoutes;
