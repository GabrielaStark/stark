'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const { app } = require('../src/app');

async function pide(ruta) {
  const server = http.createServer(app);
  await new Promise((listo) => server.listen(0, '127.0.0.1', listo));
  try {
    const res = await fetch(`http://127.0.0.1:${server.address().port}${ruta}`);
    return { status: res.status, body: await res.text() };
  } finally {
    await new Promise((cerrado) => server.close(cerrado));
  }
}

test('el inicio responde con su título y el enlace a la agenda', async () => {
  const r = await pide('/');
  assert.equal(r.status, 200);
  assert.match(r.body, /<title>Inicio · Consultorio<\/title>/);
  assert.match(r.body, /href="\/agenda"/);
});

test('la agenda muestra hora y nombre de cada cita', async () => {
  const r = await pide('/agenda');
  assert.equal(r.status, 200);
  assert.match(r.body, /<title>Agenda · Consultorio<\/title>/);
  assert.match(r.body, /09:00 — Persona de Prueba Uno/);
  assert.match(r.body, /10:30 — Persona de Prueba Dos/);
});

test('la agenda nunca muestra el teléfono del paciente', async () => {
  const r = await pide('/agenda');
  assert.doesNotMatch(r.body, /555-01/);
});

test('una ruta desconocida responde 404 con la plantilla común', async () => {
  const r = await pide('/no-existe');
  assert.equal(r.status, 404);
  assert.match(r.body, /<title>No encontrada · Consultorio<\/title>/);
});
