import pg from 'pg';

export const PG_CONFIG = {
  host: process.env.PGHOST || '127.0.0.1',
  port: Number(process.env.PGPORT || 5439),
  user: process.env.PGUSER || 'bench',
  password: process.env.PGPASSWORD || 'bench',
  database: process.env.PGDATABASE || 'stampede',
};

export const SEED_ROWS = 400_000;
export const HOT_PRODUCT_ID = 42;

export function createPool(max = 5) {
  return new pg.Pool({ ...PG_CONFIG, max });
}

export async function ensureSeeded(pool) {
  await pool.query('CREATE EXTENSION IF NOT EXISTS pg_stat_statements');
  await pool.query(`
    CREATE TABLE IF NOT EXISTS order_items (
      id INT PRIMARY KEY,
      product_id INT NOT NULL,
      qty INT NOT NULL,
      price_cents INT NOT NULL,
      rating SMALLINT NOT NULL,
      created_at TIMESTAMPTZ NOT NULL
    )
  `);

  const { rows } = await pool.query('SELECT COUNT(*)::int AS cnt FROM order_items');
  if (rows[0].cnt !== SEED_ROWS) {
    await pool.query('TRUNCATE TABLE order_items');
    await pool.query(
      `
      INSERT INTO order_items (id, product_id, qty, price_cents, rating, created_at)
      SELECT
        g AS id,
        CASE WHEN g % 10 = 0 THEN $2 ELSE ((g % 100) + 1) END AS product_id,
        ((g % 5) + 1) AS qty,
        (19900 + ((g % 7) * 1000)) AS price_cents,
        (((g % 5) + 1))::smallint AS rating,
        TIMESTAMPTZ '2026-12-01 00:00:00+00' - ((g % 86400) * INTERVAL '1 second')
      FROM generate_series(1, $1) AS g
      `,
      [SEED_ROWS, HOT_PRODUCT_ID]
    );
    await pool.query('ANALYZE order_items');
  }
}

export async function queryHotProductSummary(pool, productId) {
  const { rows } = await pool.query(
    `
    SELECT
      product_id,
      COUNT(*)::int AS order_count,
      SUM(qty)::int AS total_units,
      SUM(qty * price_cents)::bigint AS revenue_cents,
      ROUND(AVG(rating)::numeric, 2)::float AS avg_rating
    FROM order_items
    WHERE product_id = $1
    GROUP BY product_id
    `,
    [productId]
  );
  return rows[0] || null;
}

export async function resetPgStats(pool) {
  await pool.query('SELECT pg_stat_statements_reset()');
}

export async function readPgQueryCalls(pool) {
  const { rows } = await pool.query(`
    SELECT COALESCE(SUM(calls), 0)::int AS calls
    FROM pg_stat_statements
    WHERE query LIKE '%FROM order_items%'
      AND query LIKE '%GROUP BY product_id%'
  `);
  return rows[0].calls;
}

export async function getPgVersion(pool) {
  const { rows } = await pool.query('SELECT version() AS v');
  return rows[0].v;
}
