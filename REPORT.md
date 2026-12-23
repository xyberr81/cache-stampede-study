Repository: https://github.com/<TODO-your-username>/cache-stampede-study

# Measuring a Redis Distributed Lock Against Cache Stampede on PostgreSQL

## 1. Question

When a hot Redis cache key expires under 50 concurrent requests across two Node.js server processes backed by PostgreSQL, how much does a **Redis distributed lock (`SET key token NX PX` + atomic Lua unlock + wait-and-retry)** reduce PostgreSQL queries per expiry (queries/expiry), and what does it cost in single-miss latency (ms), burst tail latency (`p95`, ms), and lock-holder crash stall latency (ms)?

## 2. Setup and What Was Held Fixed

| Component | Version / Value | Source / Verification |
|---|---|---|
| PostgreSQL | 17.11 (`postgres:17.11-alpine`, released 2026-08-13; PG 17.0 released 2024-09-26) | `SELECT version()`, [1][2] |
| Redis | 7.4.11 (`redis:7.4.11-alpine`, released 2026-08-17; Redis 7.4.0 released 2024-07-29) | `INFO server`, [3][4] |
| Runtime & clients | Node.js `v26.9.0`, `pg` `8.23.1`, `redis` `4.7.1` | `package-lock.json` |
| Machine | AMD Ryzen 7 6800H (16 threads), 14.8 GB RAM, Linux 7.3.7 (x64) | `results/summary.json` |
| Dataset & query | 400,000 deterministic rows in `order_items` (44,000 rows for hot `product_id = 42`); `COUNT/SUM/AVG` aggregation with no `pg_sleep` | `src/db.mjs` |
| App servers & pool | 2 Node HTTP servers, each its own OS process (`:3101`, `:3102`), `pg.Pool({ max: 5 })` each (10 total connections — matching `pg`'s documented default pool size of 10 [5]) | `src/server.mjs`, `src/server-process.mjs` |
| Load & runs | 50 concurrent requests (25 per server), 1 untimed warmup pass (for PostgreSQL shared buffers & Node JIT), then **7 interleaved runs** (`baseline -> lock` on odd runs, `lock -> baseline` on even runs) | `src/measure.mjs` |

**Held strictly fixed between baseline and treatment:** same 2 Node servers, same PostgreSQL 17.11 and Redis 7.4.11 containers, same 400k-row table and SQL query, same 10-connection DB budget, same 50 concurrent HTTP requests, and the same expiry procedure before every trial (`FLUSHDB` -> `SET product:summary:42` with `PX 200` -> wait until Redis naturally expires the key and `EXISTS === 0` -> `pg_stat_statements_reset()`).

**The single change:** on a cache miss:
- **Baseline (`baseline`):** query PostgreSQL, `SET` cache key (`PX 5000`), return. Every concurrent miss queries PostgreSQL.
- **Treatment (`redis-lock`):** attempt `SET lock:product:summary:42 <uuid> NX PX 2000` [6][7]. The single winner double-checks the cache, queries PostgreSQL, populates the cache, and releases the lock atomically via the official Redis `EVAL` compare-and-delete Lua script [7][8]. Losing requests ("followers") sleep `10 ms` and re-read Redis until the cache is populated (fallback after `5000 ms`).

Every reported PostgreSQL query count was verified against both the application counter and PostgreSQL's `pg_stat_statements` extension (`dbQueriesApp === dbQueriesPg` asserted on every run) [9].

## 3. Results (7 Runs: Median and Min–Max Spread)

All numbers below come directly from [results/summary.json](results/summary.json) and raw per-run logs `results/run-1.json` through `results/run-7.json`.

### A. Single uncontended cache miss (1 request on an expired key)

| Mode | Latency median (min–max) | Redis commands / request | DB queries |
|---|---|---|---|
| `baseline` (no lock) | **14.62 ms** (12.93–20.87) | 2 (`GET`, `SET`) | 1 (1–1) |
| `redis-lock` | **15.32 ms** (14.24–16.65) | 5 (`GET`, `SET NX PX`, `GET`, `SET`, `EVAL`) | 1 (1–1) |

On a quiet single miss, the lock adds **+3 Redis commands** and **+0.70 ms** to the median on localhost. The two min–max ranges overlap, so these runs do not show a real latency difference.

### B. Hot-key expiry stampede (50 concurrent requests across 2 app servers)

| Metric | `baseline` median (min–max) | `redis-lock` median (min–max) | Change |
|---|---|---|---|
| PostgreSQL queries / expiry | **50** (50–50) | **1** (1–1) | **−98% (50× fewer)** |
| Burst cache hit rate | **0.0%** (0–0%) | **98.0%** (98–98%) | **+98 percentage points** |
| First DB-backed request | **26.44 ms** (22.96–29.18) | **17.59 ms** (15.26–18.91) | **−33% (8.85 ms faster)** |
| Median latency (`p50`) | **84.22 ms** (79.36–106.38) | **26.50 ms** (25.12–28.53) | **3.2× faster** |
| Tail latency (`p95`) | **135.86 ms** (131.96–179.71) | **28.14 ms** (27.14–30.86) | **4.8× faster** |

Without the lock, all 50 requests query PostgreSQL and share 10 connections, so most of them queue: even the *fastest* takes 26.44 ms, against 14.62 ms for a lone request, and `p95` reaches **135.86 ms**. With the lock, one request queries PostgreSQL (17.59 ms). The other 49 wait two 10 ms polls (`polls` is 2 for all 49 in every run) and read the result from Redis, so `p95` stays at **28.14 ms**.

### C. Failure mode — lock holder crashes (fault injection, `lockTtlMs = 500 ms`)

To measure the downside of blocking on a lock, we pre-acquired `lock:product:summary:42` with `PX 500` (simulating a worker that wins the lock and dies before populating the cache or unlocking) and sent 50 concurrent requests:

| Scenario | DB queries | `p50` median (min–max) | `p95` median (min–max) | HTTP errors |
|---|---|---|---|---|
| `lock-holder-crash` (`PX = 500 ms`) | **1** (1–1) | **529.72 ms** (523.53–532.92) | **533.44 ms** (527.44–746.68) | **0** |

The `PX` auto-expiry prevented a permanent deadlock and recovered with 1 DB query and 0 errors, but **every single request stalled for the full 500 ms lock TTL** — `p95` hit **533.44 ms**, **19.0× slower** than a healthy lock and **3.9× slower** than having no lock at all.

Run 6 is the outlier (`p95` 746.68 ms). Its servers finished every request in about 527 ms (`serverMs` in `results/run-6.json`), but 15 responses reached the load generator about 220 ms later. The delay is on the client side of the measurement; we did not find its cause and kept the run.

## 4. Recommendation and When Not to Use It

**Use a Redis distributed lock (`SET NX PX` + Lua unlock) when:**
1. Multiple app instances share one Redis cache,
2. Hot keys receive bursts of concurrent requests at expiry, and
3. The underlying DB query is expensive enough that simultaneous misses would saturate the DB pool or CPU. Keep `PX` tight (just above worst-case query time, our own rule of thumb: 2–3× the expected query time) so a crashed worker cannot stall traffic for tens of seconds.

**Do NOT use a Redis distributed lock when:**
- **You run a single app server:** an in-process singleflight map (coalescing concurrent `Promise`s per key) cuts DB load to 1 without extra Redis round-trips, Lua scripts, or distributed crash stalls.
- **Queries are cheap or keys are rarely concurrent:** paying +3 Redis commands on every miss and maintaining lock TTL tuning adds complexity for little gain.
- **Stale reads are acceptable:** serving stale cached data while refreshing asynchronously (stale-while-revalidate) or Probabilistic Early Expiration (XFetch) avoids blocking followers even when a refresh hangs.

We measured only the Redis lock. The advice on in-process coalescing and stale reads follows from how those techniques work, not from our numbers.

## 5. Limits of This Measurement

1. **Loopback networking:** App servers, Redis, and PostgreSQL ran on one host (`127.0.0.1`). Over a real VPC/cloud network (1–3 ms RTT), the 3 extra Redis commands on an uncontended miss would add roughly 3–9 ms (3 commands × RTT), and each follower poll adds another RTT.
2. **Single Redis instance:** We tested the single-instance pattern documented by Redis [7]. Redis failover or multi-node Redlock adds consensus latency and clock-drift failure modes not measured here.
3. **Synthetic synchronized burst & fixed polling:** All 50 requests arrived simultaneously (`Promise.all`) and followers polled on a fixed `10 ms` sleep. Real traffic arrives staggered, and Redis Pub/Sub notifications could shave ~5–10 ms off follower wait latency at the cost of extra subscription complexity.
4. **Unindexed query:** `order_items` has no index on `product_id`, so every miss scans the table. A cheaper query shrinks the latency gain; the query count (50 vs 1) stays.
5. **Hardware-dependent milliseconds:** While query counts (`50` vs `1`) and burst hit rate (`0%` vs `98%`) should not depend on the machine, absolute `ms` latencies scale with CPU speed on another host.

## 6. Sources (read 2026-12-20; source 7 read again 2026-12-23)

1. PostgreSQL Global Development Group, *PostgreSQL 17.0 Release Notes* (released 2024-09-26): https://www.postgresql.org/docs/17/release-17.html
2. PostgreSQL Global Development Group, *PostgreSQL 17.11 Release Notes* (released 2026-08-13): https://www.postgresql.org/docs/17/release-17-11.html
3. Redis GitHub Releases, *Redis 7.4.0* (released 2024-07-29): https://github.com/redis/redis/releases/tag/7.4.0
4. Redis GitHub Releases, *Redis 7.4.11* (released 2026-08-17): https://github.com/redis/redis/releases/tag/7.4.11
5. node-postgres (`pg`) Documentation, *Pool API (`max` default = 10)*: https://node-postgres.com/apis/pool
6. Redis Official Documentation, *`SET` command (`NX`, `PX` added in Redis 2.6.12)*: https://redis.io/docs/latest/commands/set/
7. Redis Official Documentation, *Distributed Locks with Redis (single-instance `SET ... NX PX` and safe Lua unlock; since Redis 8.4 `DELEX key IFEQ value` replaces the script, and we run 7.4)*: https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/
8. Redis Official Documentation, *`EVAL` command (atomic Lua execution)*: https://redis.io/docs/latest/commands/eval/
9. PostgreSQL 17 Documentation, *`pg_stat_statements`*: https://www.postgresql.org/docs/17/pgstatstatements.html
