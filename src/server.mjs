import http from 'node:http';
import { createClient } from 'redis';
import { createPool } from './db.mjs';
import { getProductBaseline, getProductWithLock } from './cache.mjs';

export const REDIS_URL = process.env.REDIS_URL || 'redis://127.0.0.1:6389';

export async function startAppInstance({ instanceId, port, config }) {
  const pool = createPool(config.pgPoolPerInstance);
  const redis = createClient({ url: REDIS_URL });
  await redis.connect();

  const server = http.createServer(async (req, res) => {
    const start = performance.now();
    try {
      const url = new URL(req.url, `http://127.0.0.1:${port}`);
      const match = url.pathname.match(/^\/products\/(\d+)$/);
      if (!match) {
        res.writeHead(404, { 'content-type': 'application/json' });
        res.end(JSON.stringify({ error: 'not_found' }));
        return;
      }

      const productId = Number(match[1]);
      const mode = url.searchParams.get('mode') || 'baseline';
      const lockTtlMs = Number(url.searchParams.get('lockTtlMs') || config.lockTtlMs);

      const result =
        mode === 'lock'
          ? await getProductWithLock({
              pool,
              redis,
              productId,
              cacheTtlMs: config.cacheTtlMs,
              lockTtlMs,
              pollMs: config.pollMs,
              waitTimeoutMs: config.waitTimeoutMs,
            })
          : await getProductBaseline({
              pool,
              redis,
              productId,
              cacheTtlMs: config.cacheTtlMs,
            });

      const serverMs = Number((performance.now() - start).toFixed(3));
      res.writeHead(200, { 'content-type': 'application/json' });
      res.end(
        JSON.stringify({
          instanceId,
          mode,
          source: result.source,
          dbQueries: result.dbQueries,
          redisOps: result.redisOps,
          polls: result.polls,
          serverMs,
          data: result.data,
        })
      );
    } catch (err) {
      res.writeHead(500, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ error: err.message }));
    }
  });

  await new Promise((resolve) => server.listen(port, '127.0.0.1', resolve));

  return {
    instanceId,
    port,
    async close() {
      server.closeAllConnections();
      await new Promise((resolve) => server.close(resolve));
      await redis.quit();
      await pool.end();
    },
  };
}
