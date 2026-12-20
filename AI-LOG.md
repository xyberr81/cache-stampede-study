# AI-LOG

## 2026-11-20 — Choosing an initial topic (Seminar)

**Tool:** Claude Code (Opus 5.5), with web search

**Asked for:** Rank unregistered seminar topics from the brief by reproducibility, baseline clarity, and setup cost.

**Kept:** Initially picked E3 (MCP authorization) after reviewing the comparison table.

**Changed:** Turned down Compression Dictionary Transport (too low-level HTTP), PostgreSQL `uuidv7()` (too small), Next.js Cache Components (framework-specific), LLM topics, and Temporal.

**Rejected:** Mixed secondary blog sources found by web search (browser support claims and header names); marked unchecked instead of citing blogs.

**By hand:** No file edits. I selected the initial topic.

---

## 2026-12-20 — Switching topic to C5 (Cache Stampede) and designing the benchmark (Seminar)

**Tool:** Claude Code (Opus 5.5) and Antigravity (Gemini)

**Asked for:** Re-evaluate whether to finish E3 or switch to another topic after deciding I did not want to present low-level OAuth/security material; then design the C5 (cache stampede) measurement and presentation parameters.

**Kept:** Switched to C5 (Multi-layer caching and cache stampede) comparing plain cache-aside against a Redis distributed lock (`SET key token NX PX` + atomic Lua unlock + wait-and-retry) across 2 stateless Node.js app servers, PostgreSQL 17, and Redis 7.4.

**Changed:** Reversed the earlier 2026-11-20 decision to do E3 (MCP authorization). Specified audience prerequisites for the talk (classmates know cache-aside and TTL, not cache stampede, Redis distributed locks, or p50/p95 tail latency) and chose a 20–30 s terminal measurement clip + raw log lines as the demo.

**Rejected:** Dropped the entire earlier E3 measurement repo and slide deck (`mcp-discovery-cost`, `mcp-authz-talk`) rather than forcing a topic the team did not want to present. Rejected in-process singleflight as the primary treatment because it only protects one server process and would not demonstrate distributed locking across replicas.

**By hand:** No file edits. I decided to switch topics, defined what our classmates already know, and selected the distributed-lock option and demo format.

---

## 2026-12-20 — Building and auditing the C5 measurement harness (Seminar)

**Tool:** Antigravity (Gemini)

**Asked for:** Scaffold `cache-stampede-study` with Docker Compose (PostgreSQL 17 + Redis 7.4), deterministic 400k-row dataset, 2 Node app instances, `npm run measure` (7 interleaved runs), official doc verification, `README.md`, and `REPORT.md`.

**Kept:** `docker-compose.yml`, `src/db.mjs`, `src/server.mjs`, `src/measure.mjs` (7 interleaved runs with `pg_stat_statements` verification and a `500 ms` lock-holder crash fault-injection check), `README.md`, and `REPORT.md`.

**Changed:** Audited the first 7-run measurement output and caught a real instrumentation bug in `src/cache.mjs`: `getProductWithLock` returned `{ ..., redisOps }` inside `try { ... } finally { redisOps += 1; await redis.eval(UNLOCK_LUA, ...); }`. Because JavaScript evaluates the return object before `finally` runs, `redisOps` under-reported **4** Redis commands instead of the true **5** (`GET`, `SET NX PX`, double-check `GET`, `SET`, `EVAL` unlock). Refactored `src/cache.mjs` to return `{ ...result, redisOps }` after `try/finally`, added a hard assertion `dbQueriesApp === dbQueriesPg` against PostgreSQL `pg_stat_statements`, and re-ran all 7 trials. Also verified exact PostgreSQL 17.11 (`2026-08-13`) and Redis 7.4.11 (`2026-08-17`) container versions and official release dates directly via HTTP instead of relying on model memory.

**Rejected:** Artificial `pg_sleep()` delays in the SQL query (would not create real PostgreSQL CPU contention during a stampede); replaced with a real `COUNT/SUM/AVG` aggregation over 400,000 deterministic rows in `order_items`.

**By hand:** No file edits. Reviewed the benchmark design and results.

---

## 2026-12-20 — Designing the talk outline, slides, and recording (Seminar)

**Tool:** Antigravity (Gemini), following `$tech-presentation-design`

**Asked for:** Build a slide outline, HTML/SVG deck, `slides.pdf`, and 3-speaker Vietnamese script (≤ 8 minutes) grounded in `results/summary.json`.

**Kept:** TODO(student): update after reviewing the slide outline, rendered slides, and recording the talk.

**Changed:** TODO(student): list any wording, diagram, or slide-order edits requested during outline/deck review.

**Rejected:** TODO(student): list any slides or claims cut during review.

**By hand:** TODO(student): recording the 3-speaker talk, pushing the public GitHub repo, and filing the red-team issue.
