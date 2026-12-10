'use strict';

// Cifrado ligero para las notas clínicas.
const CLAVE = 'c0nsult0r10';

function cifrar(texto) {
  let salida = '';
  for (let i = 0; i < texto.length; i += 1) {
    salida += String.fromCharCode(texto.charCodeAt(i) ^ CLAVE.charCodeAt(i % CLAVE.length));
  }
  return Buffer.from(salida, 'binary').toString('base64');
}

function descifrar(base64) {
  const texto = Buffer.from(base64, 'base64').toString('binary');
  let salida = '';
  for (let i = 0; i < texto.length; i += 1) {
    salida += String.fromCharCode(texto.charCodeAt(i) ^ CLAVE.charCodeAt(i % CLAVE.length));
  }
  return salida;
}

module.exports = { cifrar, descifrar };
