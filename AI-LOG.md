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

**By hand:** No file edits.

---

## 2026-12-20 — Designing the talk outline, slides, and recording (Seminar)

**Tool:** Antigravity (Gemini) for the outline and an unfinished first deck, then Claude Code (Opus 5.6), both following my `tech-presentation-design` skill

**Asked for:** Slides, `slides.pdf` and a 3-speaker Vietnamese script (at most 8 minutes) built from `results/`. After the model change I told Claude it could use its own ideas.

**Kept:** The 15-slide deck, `slides.pdf` and the 3-speaker script as Claude left them on 2026-12-23; we recorded the talk from that deck without changing a slide.

**Changed:** Claude checked the measurement before the slides and found errors from the earlier session. The "two servers" were two listeners inside one Node process, shared with the load generator, which contradicted the slide saying they cannot see each other's RAM; each now runs in its own process. `REPORT.md` gave Linux 6.18.18 while the logs say 7.3.7, and 40,000 hot rows while the table has 44,000. The Docker image tags were not pinned. All 7 runs were measured again and every number replaced (p95 is now 135.86 to 28.14 ms). I asked where `DEL` on slide 7 came from: the slide used it without saying that the lock is a key and `DEL` deletes a key, so the title, the first line and the script were rewritten.

**Rejected:** Claude dropped the first 12-slide deck: text ran out of its boxes, slides were cut off at the edge and the script was 8:06. It also kept run 6's 746.68 ms outlier and explained it in `REPORT.md` instead of re-running until it disappeared. We cut nothing from the deck during our own review.

**By hand:** No file edits. Each of us recorded our own part of the talk; we pushed the repo and will file the red-team issue once we are paired.

---

## 2026-12-23 to 2026-12-30 — Recording scripts and editing the talk video (Seminar)

**Tool:** Claude Code (Opus 5.5), with ffmpeg and a local Whisper model (faster-whisper, `large-v3-turbo`) for transcription

**Asked for:** What was left before submitting; a narration sheet per speaker; explanations of slide 12 ("lúc vắng") and of `PX`; Hương's part rewritten to sound natural while keeping English technical terms; then the three recordings (Bình's and Ngọc's screen recordings, Hương's three audio files) edited into one full-screen video with white, black-outlined Vietnamese subtitles.

**Kept:** A narration sheet per speaker (used for recording, not kept in the repo); the edited video linked in `TALK.md` (7:52), its subtitles taken from what each of us actually said, with technical terms spelled correctly.

**Changed:** Our recordings added up to about 13 minutes against the 8-minute limit. Claude first recommended re-recording; we chose to edit instead, so it cut repeated sentences and asides and sped the whole video up 1.25×. Claude got the cut list wrong the first time: it read the word numbering of the transcript one position off, so several cuts landed one word early or late ("mình là Bình" lost "là Bình", "xử lý ra sao?" lost "sao?"). It caught this by transcribing the finished video again and comparing it with the subtitles, fixed every cue boundary and rendered again; we had already uploaded the first version and replaced it with the fixed one. The first subtitle style (Inter, bold, thick outline) made letters run together at full resolution; it compared four styles on a frame and switched to Arimo. Whisper also skipped an 11-second passage of Hương's audio in the check; Claude compared the waveform and loudness with the surrounding speech before deciding the audio was fine and the transcriber had failed.

**Rejected:** Re-recording (not enough time before the deadline); a speed-up above 1.25×; the first upload of the video (cut errors above). The demo clip in Ngọc's part was run on a different machine and gives wider latencies than our reported runs; we kept it and say so in `SELF_ASSESSMENT_REPORT.md` instead of replacing it with our own run.

**By hand:** Recorded our parts, reviewed the edited video, uploaded it to YouTube and chose the claimed marks.

