'use strict';

const logger = require('./lib/logger');
const { createApp } = require('./app');
const { createPool } = require('./db/pool');

process.on('unhandledRejection', (reason) => {
  logger.error({ event: 'unhandled_rejection' }, reason);
  process.exit(1);
});

async function main() {
  if (!process.env.DATABASE_URL) {
    logger.error({ event: 'config_missing', errorCode: 'DATABASE_URL' });
    process.exit(1);
  }
  const pool = createPool();
  try {
    await pool.query('SELECT 1');
  } catch (err) {
    // Solo el código: el mensaje del driver puede traer host y usuario.
    logger.error({ event: 'db_unreachable', pgCode: err.code });
    process.exit(1);
  }
  const port = Number(process.env.PORT) || 3000;
  createApp().listen(port, () => {
    logger.info({ event: 'server_started' });
  });
}

main();
