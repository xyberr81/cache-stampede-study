# Self-assessment — Seminar (C5: Cache Stampede)

Submitted by:
- 23120024 — TODO(student: full name)
- 23120046 — TODO(student: full name)
- 23120061 — TODO(student: full name)

Total we claim: TODO / 100 *(update after recording `TALK.md` and exporting `slides.pdf`)*

| Criterion | Max | We claim | Evidence |
|---|---|---|---|
| 1. The question and the baseline | 15 | 14 | `REPORT.md` §1–§2 names the single change (`baseline` vs `redis-lock`), metrics with units (DB queries/expiry, hit rate %, latency ms), and lists every fixed variable (`src/cache.mjs`, `src/server.mjs`). |
| 2. The measurement re-runs | 30 | 28 | `README.md` gives exact fresh-clone steps (`docker compose up -d --wait`, `npm install`, `npm run measure`). 7 interleaved runs saved in `results/run-1.json`–`run-7.json`, medians & min–max spreads in `results/summary.json` and `results/latest.txt`. DB counts cross-checked via PostgreSQL `pg_stat_statements`. |
| 3. Findings and recommendation | 20 | 18 | `REPORT.md` §3–§5 reports stampede gains (50→1 DB queries, p95 133.50→29.99 ms), single-miss cost (+3 Redis ops), measured `500 ms` lock-holder crash stall (p95 530.69 ms), when not to use a distributed lock, and 4 explicit measurement limits. |
| 4. The talk | 15 | TODO | Update with timestamps from the recorded video in `TALK.md` (all 3 speakers, ≤ 8 min, shows `npm run demo` / raw log, headline numbers with spread, and recommendation) and `slides.pdf`. |
| 5. Sources and facts | 10 | 9 | `REPORT.md` §6 cites official PostgreSQL 17.0/17.11 release notes, Redis 7.4.0/7.4.11 GitHub releases, Redis `SET`/`EVAL`/distributed-locks docs, `pg` Pool docs, and `pg_stat_statements` docs, all read 2026-12-20. |
| 6. AI-LOG.md | 10 | 9 | `AI-LOG.md` logs topic switch from E3 to C5, user decisions, and the `src/cache.mjs` `finally`-block `redisOps` under-counting bug caught during benchmark audit (4 vs 5 Redis ops). |

## What we did not manage

- Measured on localhost (`127.0.0.1`) rather than across separate network hosts, so Redis network RTT overhead on uncontended misses and follower polls is smaller than in production VPCs.
- Tested single-instance Redis locking only, not multi-node Redis Sentinel/Cluster failover or Redlock.
- Did not compare Redis Pub/Sub wake-ups against fixed `10 ms` follower polling.
- TODO(student): add any remaining caveats after recording the talk.

## What we would do differently

- Inject controlled network latency (e.g., 2 ms RTT between app instances and Redis) to quantify the exact break-even concurrency where the lock beats plain cache-aside.
- Benchmark Probabilistic Early Expiration (XFetch) alongside the distributed lock to compare blocking vs. non-blocking stampede protection.
