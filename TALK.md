# Recorded Talk

- **Video (unlisted YouTube, anyone with the link can view):** https://youtu.be/gkHMpd6bsAk
- **Topic:** C5 — Multi-layer caching and cache stampede (Redis distributed lock vs. plain cache-aside)
- **Length:** 7:52 (limit 8:00), in Vietnamese, burned-in Vietnamese subtitles
- **Slides:** `slides.pdf` (source in `slides/`)
- **Speaker script:** `slides/script.md`; the narration each member recorded is in `recording/`

## Who presents what

| Time | Speaker | Slides |
|---|---|---|
| 0:00 – 2:15 | Bình | 1–5: the question, cache stampede, why in-process coalescing is not enough, `SET NX PX` |
| 2:15 – 4:24 | Ngọc | 6–10: followers wait, safe unlock with Lua, how we measured, p50/p95, `npm run demo` running |
| 4:24 – 7:52 | Hương | 11–15: results, the two costs, when to use the lock, conclusion |

## Where the rubric items are

- **Opens with the question:** 0:00 – 0:20
- **Measurement running:** 3:52 – 4:24, `npm run demo` re-run on a teammate's machine (7 runs, medians and min–max printed)
- **Headline number with unit and spread:** 4:24 – 5:08 (slide 11: p95 135.86 ms (131.96–179.71) without the lock, 28.14 ms (27.14–30.86) with it; 50 queries vs 1)
- **Costs:** 5:08 (single miss, +3 Redis commands), 5:49 (lock holder crash, p95 533.44 ms)
- **Recommendation:** 6:28 (when to use the lock and when not to), conclusion at 7:15

## How the recording was made

Each member recorded their own part. The three recordings were cut together: pauses and repeated sentences were removed and the whole video was sped up 1.25× (pitch kept) to fit the 8-minute limit. Nothing was re-voiced and no numbers were changed.
