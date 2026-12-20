import crypto from 'node:crypto';
import { queryHotProductSummary } from './db.mjs';

// Official Redis single-instance safe unlock Lua script:
// https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/
const UNLOCK_LUA = `
if redis.call("get", KEYS[1]) == ARGV[1] then
  return redis.call("del", KEYS[1])
else
  return 0
end
`;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export function cacheKey(productId) {
  return `product:summary:${productId}`;
}

export function lockKey(productId) {
  return `lock:product:summary:${productId}`;
}

/**
 * Baseline: plain cache-aside with no stampede protection.
 * On cache miss, every concurrent request queries PostgreSQL and writes back to Redis.
 */
export async function getProductBaseline({ pool, redis, productId, cacheTtlMs }) {
  const key = cacheKey(productId);
  let redisOps = 1;
  const cached = await redis.get(key);
  if (cached !== null) {
    return {
      data: JSON.parse(cached),
      source: 'cache-hit',
      dbQueries: 0,
      redisOps,
      polls: 0,
    };
  }

  const data = await queryHotProductSummary(pool, productId);
  redisOps += 1;
  await redis.set(key, JSON.stringify(data), { PX: cacheTtlMs });

  return {
    data,
    source: 'db-miss',
    dbQueries: 1,
    redisOps,
    polls: 0,
  };
}

/**
 * Treatment: cache-aside + Redis distributed lock (SET key token NX PX <lockTtlMs>)
 * with safe Lua compare-and-delete unlock and follower wait-and-retry.
 */
export async function getProductWithLock({
  pool,
  redis,
  productId,
  cacheTtlMs,
  lockTtlMs,
  pollMs,
  waitTimeoutMs,
}) {
  const key = cacheKey(productId);
  const lKey = lockKey(productId);

  let redisOps = 1;
  const cached = await redis.get(key);
  if (cached !== null) {
    return {
      data: JSON.parse(cached),
      source: 'cache-hit',
      dbQueries: 0,
      redisOps,
      polls: 0,
    };
  }

  const deadline = performance.now() + waitTimeoutMs;
  let polls = 0;

  while (performance.now() < deadline) {
    const token = crypto.randomUUID();
    redisOps += 1;
    const acquired = await redis.set(lKey, token, { NX: true, PX: lockTtlMs });

    if (acquired === 'OK') {
      let result;
      try {
        // Double-check cache in case the previous lock holder just finished filling it.
        redisOps += 1;
        const afterLock = await redis.get(key);
        if (afterLock !== null) {
          result = {
            data: JSON.parse(afterLock),
            source: 'cache-after-lock',
            dbQueries: 0,
            polls,
          };
        } else {
          const data = await queryHotProductSummary(pool, productId);
          redisOps += 1;
          await redis.set(key, JSON.stringify(data), { PX: cacheTtlMs });

          result = {
            data,
            source: 'db-lock-winner',
            dbQueries: 1,
            polls,
          };
        }
      } finally {
        redisOps += 1;
        await redis.eval(UNLOCK_LUA, {
          keys: [lKey],
          arguments: [token],
        });
      }
      return { ...result, redisOps };
    }

    // Follower path: wait briefly, then re-read cache.
    polls += 1;
    await sleep(pollMs);
    redisOps += 1;
    const retry = await redis.get(key);
    if (retry !== null) {
      return {
        data: JSON.parse(retry),
        source: 'cache-after-wait',
        dbQueries: 0,
        redisOps,
        polls,
      };
    }
  }

  // Safety fallback if wait timeout expires (prevents indefinite hang).
  const data = await queryHotProductSummary(pool, productId);
  redisOps += 1;
  await redis.set(key, JSON.stringify(data), { PX: cacheTtlMs });
  return {
    data,
    source: 'db-timeout-fallback',
    dbQueries: 1,
    redisOps,
    polls,
  };
}
