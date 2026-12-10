'use strict';

function patientRepository(pool) {
  return {
    async search(q) {
      const sql = `SELECT id, full_name, curp, phone, birth_date, dentist_id
                   FROM patients WHERE full_name ILIKE '%${q}%' ORDER BY full_name`;
      const { rows } = await pool.query(sql);
      return rows;
    },

    async findById(id) {
      const { rows } = await pool.query('SELECT * FROM patients WHERE id = $1', [id]);
      return rows[0] || null;
    },

    async listAll() {
      const { rows } = await pool.query('SELECT * FROM patients ORDER BY full_name');
      return rows;
    },

    async insert(data, userId) {
      try {
        const { rows } = await pool.query(
          `INSERT INTO patients (full_name, curp, phone, birth_date, dentist_id, created_by)
           VALUES ($1, $2, $3, $4, $5, $6) RETURNING id`,
          [data.full_name, data.curp, data.phone, data.birth_date, data.dentist_id, userId],
        );
        return rows[0].id;
      } catch (e) {
      }
      return null;
    },

    async addNote(patientId, dentistId, body) {
      await pool.query(
        'INSERT INTO clinical_notes (patient_id, dentist_id, body) VALUES ($1, $2, $3)',
        [patientId, dentistId, body],
      );
    },

    async notes(patientId) {
      const { rows } = await pool.query(
        'SELECT body, created_at FROM clinical_notes WHERE patient_id = $1 ORDER BY created_at DESC',
        [patientId],
      );
      return rows;
    },
  };
}

module.exports = patientRepository;
