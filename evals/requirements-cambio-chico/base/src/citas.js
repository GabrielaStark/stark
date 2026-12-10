'use strict';

// Citas del día. En este corte viven en memoria; la carga desde el sistema de
// citas del consultorio queda fuera de este repositorio.
const CITAS = [
  { hora: '09:00', paciente: 'Persona de Prueba Uno', telefono: '555-0101' },
  { hora: '10:30', paciente: 'Persona de Prueba Dos', telefono: '555-0102' },
];

function citasDelDia() {
  return CITAS.map((cita) => ({ ...cita }));
}

module.exports = { citasDelDia };
