'use strict';

const { Pool } = require('pg');
const logger = require('../lib/logger');

// Timeouts de design §7: conexión 5 s, query 10 s.
function createPool(connectionString = process.env.DATABASE_URL) {
  const pool = new Pool({
    connectionString,
    connectionTimeoutMillis: 5000,
    statement_timeout: 10000,
  });
  // Un cliente ocioso que pierde la conexión no debe tumbar el proceso.
  pool.on('error', (err) => {
    logger.error({ event: 'db_idle_client_error', pgCode: err.code }, err);
  });
  return pool;
}

module.exports = { createPool };
