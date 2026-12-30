# Self-assessment — Seminar (C5: Cache Stampede)

Submitted by:
- 23120024 — Nguyễn Thanh Bình
- 23120046 — Hồ Thùy Hương
- 23120061 — Nguyễn Thị Ánh Ngọc

Total we claim: **98 / 100**

| Criterion | Max | We claim | Evidence |
|---|---|---|---|
| 1. The question and the baseline | 15 | 15 | `REPORT.md` §1–§2 names the single change (`baseline` vs `redis-lock`), metrics with units (DB queries/expiry, hit rate %, latency ms), and lists every fixed variable (`src/cache.mjs`, `src/server.mjs`). |
| 2. The measurement re-runs | 30 | 28 | `README.md` gives exact fresh-clone steps (`docker compose up -d --wait`, `npm install`, `npm run measure`). 7 interleaved runs saved in `results/run-1.json`–`run-7.json`, medians & min–max spreads in `results/summary.json` and `results/latest.txt`. DB counts cross-checked via PostgreSQL `pg_stat_statements`. |
| 3. Findings and recommendation | 20 | 20 | `REPORT.md` §3–§5 reports stampede gains (50→1 DB queries, p95 135.86→28.14 ms), single-miss cost (+3 Redis ops), measured `500 ms` lock-holder crash stall (p95 533.44 ms), when not to use a distributed lock, and 5 explicit measurement limits. |
| 4. The talk | 15 | 15 | Recording linked in `TALK.md`, 7:52, within the 8-minute limit. Opens with the question (0:00–0:20); `npm run demo` running with medians and min–max (3:52–4:24); headline number with unit and spread on slide 11 (4:24–5:08: p95 135.86 ms (131.96–179.71) → 28.14 ms (27.14–30.86), 50 → 1 query); costs (5:08, 5:49); recommendation (6:28) and conclusion (7:15). Numbers on the slides are readable, with burned-in subtitles. All three members present (Bình 0:00, Ngọc 2:15, Hương 4:24). |
| 5. Sources and facts | 10 | 10 | `REPORT.md` §6 cites official PostgreSQL 17.0/17.11 release notes, Redis 7.4.0/7.4.11 GitHub releases, Redis `SET`/`EVAL`/distributed-locks docs, `pg` Pool docs, and `pg_stat_statements` docs, all read 2026-12-20. |
| 6. AI-LOG.md | 10 | 10 | `AI-LOG.md` logs topic switch from E3 to C5, user decisions, the `src/cache.mjs` `finally`-block `redisOps` under-counting bug caught during benchmark audit (4 vs 5 Redis ops), the single-process "two servers" error caught before the slides, and the off-by-one video cuts caught by re-transcribing the edited talk. |
| **Total** | **100** | **98** | |

## What we did not manage

- Measured on localhost (`127.0.0.1`) rather than across separate network hosts, so Redis network RTT overhead on uncontended misses and follower polls is smaller than in production VPCs.
- Tested single-instance Redis locking only, not multi-node Redis Sentinel/Cluster failover or Redlock.
- Did not compare Redis Pub/Sub wake-ups against fixed `10 ms` follower polling.
- A re-run on a second machine (the demo clip in the talk, 3:52: Intel i7-12700H, Node v24.11.0) gave the same query counts (50 vs 1 in all 7 runs) but wider latencies than our reported runs: with the lock, p95 median 33.50 ms (28.27–66.86) against our 28.14 ms (27.14–30.86); without it, 139.03 ms (125.13–191.33) against 135.86 ms (131.96–179.71). The query reduction reproduces; the exact milliseconds depend on the machine.
- Our recordings ran about 13 minutes together; to stay within 8 minutes we cut repeated sentences and sped the video up 1.25× instead of re-recording.

## What we would do differently

- Inject controlled network latency (e.g., 2 ms RTT between app instances and Redis) to quantify the exact break-even concurrency where the lock beats plain cache-aside.
- Benchmark Probabilistic Early Expiration (XFetch) alongside the distributed lock to compare blocking vs. non-blocking stampede protection.
- Rehearse against the script and record each part within its time budget, so the talk needs no speed-up.
