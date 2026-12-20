import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createClient } from 'redis';
import {
  HOT_PRODUCT_ID,
  SEED_ROWS,
  createPool,
  ensureSeeded,
  getPgVersion,
  readPgQueryCalls,
  resetPgStats,
} from './db.mjs';
import { cacheKey, lockKey } from './cache.mjs';
import { REDIS_URL, startAppInstance } from './server.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const RESULTS_DIR = path.join(ROOT, 'results');

const args = process.argv.slice(2);
function getArg(name, fallback) {
  const idx = args.indexOf(`--${name}`);
  if (idx !== -1 && args[idx + 1] !== undefined) return Number(args[idx + 1]);
  return fallback;
}
const DEMO_MODE = args.includes('--demo');
const RUNS = getArg('runs', 7);
const CONCURRENCY = getArg('concurrency', 50);

const CONFIG = {
  runs: RUNS,
  concurrency: CONCURRENCY,
  appInstances: 2,
  ports: [3101, 3102],
  pgPoolPerInstance: 5, // 2 instances x 5 = 10 total PostgreSQL connections
  seedRows: SEED_ROWS,
  hotProductId: HOT_PRODUCT_ID,
  warmKeyTtlMs: 200, // Short TTL so each trial observes genuine Redis key expiration
  cacheTtlMs: 5000, // TTL written on cache refill during a trial
  lockTtlMs: 2000, // Lock auto-expiry (PX) for normal stampede runs
  crashLockTtlMs: 500, // Lock auto-expiry (PX) for simulated lock-holder crash
  pollMs: 10, // Follower wait interval before re-checking Redis
  waitTimeoutMs: 5000, // Follower safety timeout
};

const outputLines = [];
function log(line = '') {
  console.log(line);
  outputLines.push(line);
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function percentile(values, p) {
  const sorted = [...values].sort((a, b) => a - b);
  const idx = Math.ceil((p / 100) * sorted.length) - 1;
  return Number(sorted[Math.max(0, Math.min(sorted.length - 1, idx))].toFixed(2));
}

function stats(values) {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  const median =
    sorted.length % 2 === 0
      ? (sorted[mid - 1] + sorted[mid]) / 2
      : sorted[mid];
  const q1 = sorted[Math.floor((sorted.length - 1) * 0.25)];
  const q3 = sorted[Math.floor((sorted.length - 1) * 0.75)];
  return {
    median: Number(median.toFixed(2)),
    min: Number(sorted[0].toFixed(2)),
    max: Number(sorted[sorted.length - 1].toFixed(2)),
    iqr: Number((q3 - q1).toFixed(2)),
    values: values.map((v) => Number(v.toFixed(2))),
  };
}

async function fetchProduct(port, mode, extraQuery = '') {
  const start = performance.now();
  const res = await fetch(
    `http://127.0.0.1:${port}/products/${CONFIG.hotProductId}?mode=${mode}${extraQuery}`
  );
  const body = await res.json();
  const clientMs = Number((performance.now() - start).toFixed(2));
  return { status: res.status, clientMs, ...body };
}

/**
 * Flush Redis, warm the hot key with a short TTL, and wait until Redis naturally
 * expires the key (confirmed by EXISTS === 0) before firing the burst.
 */
async function prepareExpiredKey(adminRedis, adminPool) {
  await adminRedis.flushDb();
  const key = cacheKey(CONFIG.hotProductId);
  await adminRedis.set(key, JSON.stringify({ warmed: true }), {
    PX: CONFIG.warmKeyTtlMs,
  });
  await sleep(CONFIG.warmKeyTtlMs + 30);
  while ((await adminRedis.exists(key)) !== 0) {
    await sleep(10);
  }
  await resetPgStats(adminPool);
}

async function runSingleMiss(mode, adminRedis, adminPool) {
  await prepareExpiredKey(adminRedis, adminPool);
  const r = await fetchProduct(CONFIG.ports[0], mode);
  const dbQueriesPg = await readPgQueryCalls(adminPool);
  return {
    mode,
    latencyMs: r.clientMs,
    serverMs: r.serverMs,
    source: r.source,
    dbQueriesApp: r.dbQueries,
    dbQueriesPg,
    redisOps: r.redisOps,
    status: r.status,
  };
}

async function runStampede(mode, adminRedis, adminPool) {
  await prepareExpiredKey(adminRedis, adminPool);

  const reqs = Array.from({ length: CONFIG.concurrency }, (_, i) => {
    const port = CONFIG.ports[i % CONFIG.ports.length];
    return fetchProduct(port, mode);
  });

  const wallStart = performance.now();
  const responses = await Promise.all(reqs);
  const wallMs = Number((performance.now() - wallStart).toFixed(2));
  const dbQueriesPg = await readPgQueryCalls(adminPool);

  const latencies = responses.map((r) => r.clientMs);
  const dbQueriesApp = responses.reduce((sum, r) => sum + r.dbQueries, 0);
  if (dbQueriesApp !== dbQueriesPg) {
    throw new Error(
      `DB query count mismatch in ${mode}: app=${dbQueriesApp} vs pg_stat_statements=${dbQueriesPg}`
    );
  }
  const cacheHits = responses.filter((r) => r.dbQueries === 0).length;
  const dbBacked = responses.filter((r) => r.dbQueries > 0);
  const firstDbRequestMs =
    dbBacked.length > 0 ? Math.min(...dbBacked.map((r) => r.clientMs)) : null;
  const errors = responses.filter((r) => r.status !== 200 || !r.data?.order_count).length;
  const uniqueOrderCounts = new Set(responses.map((r) => r.data?.order_count));

  return {
    mode,
    concurrency: CONFIG.concurrency,
    dbQueriesApp,
    dbQueriesPg,
    cacheHits,
    cacheHitRatePct: Number(((cacheHits / CONFIG.concurrency) * 100).toFixed(1)),
    firstDbRequestMs: firstDbRequestMs !== null ? Number(firstDbRequestMs.toFixed(2)) : null,
    p50Ms: percentile(latencies, 50),
    p95Ms: percentile(latencies, 95),
    maxMs: Number(Math.max(...latencies).toFixed(2)),
    minMs: Number(Math.min(...latencies).toFixed(2)),
    wallMs,
    errors,
    payloadConsistent: uniqueOrderCounts.size === 1 && errors === 0,
    sourcesBreakdown: responses.reduce((acc, r) => {
      acc[r.source] = (acc[r.source] || 0) + 1;
      return acc;
    }, {}),
    requests: responses.map((r, idx) => ({
      reqId: idx + 1,
      instanceId: r.instanceId,
      status: r.status,
      source: r.source,
      dbQueries: r.dbQueries,
      redisOps: r.redisOps,
      polls: r.polls,
      clientMs: r.clientMs,
      serverMs: r.serverMs,
    })),
  };
}

async function runCrashStall(adminRedis, adminPool) {
  await adminRedis.flushDb();
  await resetPgStats(adminPool);

  // Simulate a lock winner that acquired the lock with PX = crashLockTtlMs and crashed
  // before writing the cache or releasing the lock.
  const lKey = lockKey(CONFIG.hotProductId);
  await adminRedis.set(lKey, 'crashed-worker-token', {
    NX: true,
    PX: CONFIG.crashLockTtlMs,
  });

  const reqs = Array.from({ length: CONFIG.concurrency }, (_, i) => {
    const port = CONFIG.ports[i % CONFIG.ports.length];
    return fetchProduct(port, 'lock', `&lockTtlMs=${CONFIG.crashLockTtlMs}`);
  });

  const wallStart = performance.now();
  const responses = await Promise.all(reqs);
  const wallMs = Number((performance.now() - wallStart).toFixed(2));
  const dbQueriesPg = await readPgQueryCalls(adminPool);

  const latencies = responses.map((r) => r.clientMs);
  const dbQueriesApp = responses.reduce((sum, r) => sum + r.dbQueries, 0);
  const errors = responses.filter((r) => r.status !== 200 || !r.data?.order_count).length;

  return {
    mode: 'lock-holder-crash',
    crashLockTtlMs: CONFIG.crashLockTtlMs,
    concurrency: CONFIG.concurrency,
    dbQueriesApp,
    dbQueriesPg,
    p50Ms: percentile(latencies, 50),
    p95Ms: percentile(latencies, 95),
    maxMs: Number(Math.max(...latencies).toFixed(2)),
    minMs: Number(Math.min(...latencies).toFixed(2)),
    wallMs,
    errors,
    sourcesBreakdown: responses.reduce((acc, r) => {
      acc[r.source] = (acc[r.source] || 0) + 1;
      return acc;
    }, {}),
    requests: responses.map((r, idx) => ({
      reqId: idx + 1,
      instanceId: r.instanceId,
      status: r.status,
      source: r.source,
      dbQueries: r.dbQueries,
      redisOps: r.redisOps,
      polls: r.polls,
      clientMs: r.clientMs,
      serverMs: r.serverMs,
    })),
  };
}

async function getRedisVersion(adminRedis) {
  const info = await adminRedis.info('server');
  const match = info.match(/redis_version:([^\r\n]+)/);
  return match ? match[1].trim() : 'unknown';
}

async function getPackageVersions() {
  const pgPkg = JSON.parse(
    await fs.readFile(path.join(ROOT, 'node_modules/pg/package.json'), 'utf8')
  );
  const redisPkg = JSON.parse(
    await fs.readFile(path.join(ROOT, 'node_modules/redis/package.json'), 'utf8')
  );
  return { pg: pgPkg.version, redis: redisPkg.version };
}

async function main() {
  await fs.mkdir(RESULTS_DIR, { recursive: true });

  const adminPool = createPool(2);
  const adminRedis = createClient({ url: REDIS_URL });
  await adminRedis.connect();

  const instances = [];
  try {
    await ensureSeeded(adminPool);
    const pgVersion = await getPgVersion(adminPool);
    const redisVersion = await getRedisVersion(adminRedis);
    const packages = await getPackageVersions();

    for (let i = 0; i < CONFIG.appInstances; i++) {
      instances.push(
        await startAppInstance({
          instanceId: `app-${i + 1}`,
          port: CONFIG.ports[i],
          config: CONFIG,
        })
      );
    }

    const env = {
      timestamp: new Date().toISOString(),
      node: process.version,
      packages,
      postgres: pgVersion,
      redis: redisVersion,
      os: `${os.type()} ${os.release()} (${os.arch()})`,
      cpu: os.cpus()[0]?.model || 'unknown',
      cpuCores: os.cpus().length,
      memoryGb: Number((os.totalmem() / 1024 ** 3).toFixed(1)),
    };

    log('=== Cache Stampede Study: Plain Cache-Aside vs Redis Distributed Lock ===');
    log(`Node ${env.node} | Redis ${env.redis} | ${env.postgres.split(',')[0]}`);
    log(`CPU: ${env.cpu} (${env.cpuCores} threads) | RAM: ${env.memoryGb} GB`);
    log(
      `Setup: ${CONFIG.appInstances} Node app instances, ${CONFIG.pgPoolPerInstance * CONFIG.appInstances} total PG pool conns, ` +
        `${CONFIG.seedRows.toLocaleString()} order_items rows, ${CONFIG.concurrency} concurrent requests, ${CONFIG.runs} runs`
    );
    log('');

    // Untimed warmup: load PostgreSQL shared buffers and Node JIT before Run 1
    // (Redis is flushed and hot key naturally expired before every timed trial).
    await runSingleMiss('baseline', adminRedis, adminPool);
    await runSingleMiss('lock', adminRedis, adminPool);
    await runStampede('baseline', adminRedis, adminPool);
    await runStampede('lock', adminRedis, adminPool);

    const runs = [];
    for (let i = 1; i <= CONFIG.runs; i++) {
      const order = i % 2 === 1 ? ['baseline', 'lock'] : ['lock', 'baseline'];
      const singleMiss = {};
      const stampede = {};

      for (const mode of order) {
        singleMiss[mode] = await runSingleMiss(mode, adminRedis, adminPool);
        stampede[mode] = await runStampede(mode, adminRedis, adminPool);
      }
      const crashStall = await runCrashStall(adminRedis, adminPool);

      const runRecord = {
        run: i,
        order,
        singleMiss,
        stampede,
        crashStall,
      };
      runs.push(runRecord);

      if (!DEMO_MODE) {
        await fs.writeFile(
          path.join(RESULTS_DIR, `run-${i}.json`),
          JSON.stringify({ env, config: CONFIG, ...runRecord }, null, 2)
        );
      }

      log(
        `Run ${i}/${CONFIG.runs} [order: ${order.join(' -> ')}] | ` +
          `baseline: ${stampede.baseline.dbQueriesPg} DB queries, hit ${stampede.baseline.cacheHitRatePct}%, p50 ${stampede.baseline.p50Ms} ms, p95 ${stampede.baseline.p95Ms} ms | ` +
          `lock: ${stampede.lock.dbQueriesPg} DB queries, hit ${stampede.lock.cacheHitRatePct}%, p50 ${stampede.lock.p50Ms} ms, p95 ${stampede.lock.p95Ms} ms | ` +
          `crash(${CONFIG.crashLockTtlMs}ms): p95 ${crashStall.p95Ms} ms`
      );
    }

    const summary = {
      env,
      config: CONFIG,
      singleMiss: {
        baseline: {
          latencyMs: stats(runs.map((r) => r.singleMiss.baseline.latencyMs)),
          dbQueriesPg: stats(runs.map((r) => r.singleMiss.baseline.dbQueriesPg)),
          redisOps: stats(runs.map((r) => r.singleMiss.baseline.redisOps)),
        },
        lock: {
          latencyMs: stats(runs.map((r) => r.singleMiss.lock.latencyMs)),
          dbQueriesPg: stats(runs.map((r) => r.singleMiss.lock.dbQueriesPg)),
          redisOps: stats(runs.map((r) => r.singleMiss.lock.redisOps)),
        },
      },
      stampede: {
        baseline: {
          dbQueriesApp: stats(runs.map((r) => r.stampede.baseline.dbQueriesApp)),
          dbQueriesPg: stats(runs.map((r) => r.stampede.baseline.dbQueriesPg)),
          cacheHitRatePct: stats(runs.map((r) => r.stampede.baseline.cacheHitRatePct)),
          firstDbRequestMs: stats(runs.map((r) => r.stampede.baseline.firstDbRequestMs)),
          p50Ms: stats(runs.map((r) => r.stampede.baseline.p50Ms)),
          p95Ms: stats(runs.map((r) => r.stampede.baseline.p95Ms)),
          maxMs: stats(runs.map((r) => r.stampede.baseline.maxMs)),
          wallMs: stats(runs.map((r) => r.stampede.baseline.wallMs)),
        },
        lock: {
          dbQueriesApp: stats(runs.map((r) => r.stampede.lock.dbQueriesApp)),
          dbQueriesPg: stats(runs.map((r) => r.stampede.lock.dbQueriesPg)),
          cacheHitRatePct: stats(runs.map((r) => r.stampede.lock.cacheHitRatePct)),
          firstDbRequestMs: stats(runs.map((r) => r.stampede.lock.firstDbRequestMs)),
          p50Ms: stats(runs.map((r) => r.stampede.lock.p50Ms)),
          p95Ms: stats(runs.map((r) => r.stampede.lock.p95Ms)),
          maxMs: stats(runs.map((r) => r.stampede.lock.maxMs)),
          wallMs: stats(runs.map((r) => r.stampede.lock.wallMs)),
        },
      },
      crashStall: {
        crashLockTtlMs: CONFIG.crashLockTtlMs,
        dbQueriesPg: stats(runs.map((r) => r.crashStall.dbQueriesPg)),
        p50Ms: stats(runs.map((r) => r.crashStall.p50Ms)),
        p95Ms: stats(runs.map((r) => r.crashStall.p95Ms)),
        maxMs: stats(runs.map((r) => r.crashStall.maxMs)),
        errors: runs.reduce((sum, r) => sum + r.crashStall.errors, 0),
      },
    };

    const fmt = (s, unit = '') => `${s.median}${unit} (${s.min}–${s.max})`;
    log('');
    log(`=== Summary across ${CONFIG.runs} runs (median, min–max spread) ===`);
    log('1) Single uncontended cache miss (1 request):');
    log(
      `   baseline   : ${fmt(summary.singleMiss.baseline.latencyMs, ' ms')} | Redis ops: ${summary.singleMiss.baseline.redisOps.median}`
    );
    log(
      `   redis-lock : ${fmt(summary.singleMiss.lock.latencyMs, ' ms')} | Redis ops: ${summary.singleMiss.lock.redisOps.median}`
    );
    log('');
    log(`2) Hot-key expiry stampede (${CONFIG.concurrency} concurrent requests across 2 app servers):`);
    log(
      `   baseline   : DB queries ${fmt(summary.stampede.baseline.dbQueriesPg)} | hit rate ${fmt(summary.stampede.baseline.cacheHitRatePct, '%')} | first-DB ${fmt(summary.stampede.baseline.firstDbRequestMs, ' ms')} | p50 ${fmt(summary.stampede.baseline.p50Ms, ' ms')} | p95 ${fmt(summary.stampede.baseline.p95Ms, ' ms')}`
    );
    log(
      `   redis-lock : DB queries ${fmt(summary.stampede.lock.dbQueriesPg)} | hit rate ${fmt(summary.stampede.lock.cacheHitRatePct, '%')} | first-DB ${fmt(summary.stampede.lock.firstDbRequestMs, ' ms')} | p50 ${fmt(summary.stampede.lock.p50Ms, ' ms')} | p95 ${fmt(summary.stampede.lock.p95Ms, ' ms')}`
    );
    log('');
    log(`3) Failure mode — lock holder crashes (lock TTL = ${CONFIG.crashLockTtlMs} ms, ${CONFIG.concurrency} concurrent requests):`);
    log(
      `   crash-stall: DB queries ${fmt(summary.crashStall.dbQueriesPg)} | p50 ${fmt(summary.crashStall.p50Ms, ' ms')} | p95 ${fmt(summary.crashStall.p95Ms, ' ms')} | errors: ${summary.crashStall.errors}`
    );

    if (!DEMO_MODE) {
      await fs.writeFile(
        path.join(RESULTS_DIR, 'summary.json'),
        JSON.stringify(summary, null, 2)
      );
      await fs.writeFile(path.join(RESULTS_DIR, 'latest.txt'), outputLines.join('\n') + '\n');
    }
  } finally {
    for (const inst of instances) await inst.close();
    await adminRedis.quit();
    await adminPool.end();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
