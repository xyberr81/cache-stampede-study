# Cache Stampede Study (CSC13114 — Seminar C5)

Reproducible benchmark comparing **plain cache-aside** against **cache-aside with a Redis distributed lock (`SET ... NX PX` + atomic Lua unlock)** when a hot cache key expires under 50 concurrent requests across two Node.js server processes backed by PostgreSQL 17 and Redis 7.4.

## Requirements

- [Docker](https://docs.docker.com/get-docker/) with `docker compose`
- [Node.js](https://nodejs.org/) >= 20 (measured on `v26.9.0`)

Ports used on `127.0.0.1`: `5439` (PostgreSQL), `6389` (Redis), `3101` and `3102` (the two Node app instances started during the measurement).

## Re-run from a fresh clone

```bash
git clone https://github.com/xyberr81/cache-stampede-study.git
cd cache-stampede-study
docker compose up -d --wait
npm install
npm run measure
```

`npm run measure` automatically:
1. Seeds PostgreSQL with 400,000 deterministic `order_items` rows (44,000 rows for the hot product `id = 42`) and enables `pg_stat_statements`.
2. Starts 2 identical Node HTTP servers, each in its own OS process (`app-1` on `:3101`, `app-2` on `:3102`, 5 PostgreSQL pool connections each = 10 total).
3. Runs 1 untimed warmup pass (so PostgreSQL shared buffers and Node JIT are warm before Run 1), then 7 interleaved runs (`baseline -> lock` on odd runs, `lock -> baseline` on even runs).
4. Before every trial, flushes Redis, sets `product:summary:42` with a 200 ms TTL, waits until Redis naturally expires the key (`EXISTS === 0`), resets `pg_stat_statements`, and fires the workload.
5. Verifies `dbQueriesApp === dbQueriesPg` (application counter matches PostgreSQL `pg_stat_statements`) on every run.
6. Writes raw per-run logs to `results/run-1.json` … `results/run-7.json`, medians and min–max spreads to `results/summary.json`, and the terminal transcript to `results/latest.txt`.

### Live demo (same 7 runs, about 15 s, without overwriting `results/`)

```bash
npm run demo
```

### Clean up containers and volumes

```bash
docker compose down -v
```

## Repository layout

- `docker-compose.yml` — PostgreSQL 17 (`postgres:17.11-alpine`, `pg_stat_statements` enabled) and Redis 7.4 (`redis:7.4.11-alpine`)
- `src/db.mjs` — schema, deterministic 400k-row seed, aggregation query, and `pg_stat_statements` reader
- `src/cache.mjs` — `getProductBaseline` (plain cache-aside) and `getProductWithLock` (`SET NX PX` + Lua compare-and-delete unlock + wait-and-retry)
- `src/server.mjs` — the Node HTTP server
- `src/server-process.mjs` — entry point of one server process; `measure.mjs` starts two
- `src/measure.mjs` — measurement runner and statistics aggregator
- `results/` — raw logs from all 7 reported runs (`run-1.json` … `run-7.json`), `summary.json`, and `latest.txt`
- `REPORT.md` — study report (≤ 3 pages)
- `slides.pdf` — presentation slides. `slides/deck.py` builds them from `results/`; `slides/verify.py` renders and checks them
- `TALK.md` — link to the recorded talk
- `AI-LOG.md` — log of AI assistant usage and checks
- `SELF_ASSESSMENT_REPORT.md` — rubric self-assessment
