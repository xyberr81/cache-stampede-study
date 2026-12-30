#!/usr/bin/env python3
"""Render-check harness per tech-presentation-design/references/review-process.md.
Captures every slide at 1920x1080 with all reveals shown, verifies fonts, counter,
overflow/collisions, unique image hashes, and exports slides.pdf.
"""
import hashlib
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INDEX = HERE / "index.html"
RENDERS = HERE / "renders"
PDF_OUT = ROOT / "slides.pdf"


def main():
    RENDERS.mkdir(parents=True, exist_ok=True)
    for old in RENDERS.glob("slide-*.png"):
        old.unlink()
    url = INDEX.resolve().as_uri()
    page_errors = []
    console_errors = []
    hashes = {}
    issues = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, reduced_motion="reduce")
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )

        page.goto(url, wait_until="networkidle")
        loaded_fonts = page.evaluate(
            """async () => {
                await document.fonts.ready;
                return [...document.fonts].filter(f => f.status === 'loaded').map(f => `${f.family} (${f.weight})`);
            }"""
        )
        print("Loaded fonts:", sorted(set(loaded_fonts)))
        if not loaded_fonts:
            raise RuntimeError("No fonts loaded!")

        total = page.evaluate("document.querySelectorAll('.slide').length")
        print(f"Total slides: {total}")

        for idx in range(total):
            # Navigate to slide idx with all reveals shown
            page.evaluate(f"show({idx}, true)")
            page.wait_for_timeout(40)

            counter = page.locator("#counter").inner_text().strip()
            expected = f"{idx + 1} / {total}"
            if counter != expected:
                raise RuntimeError(f"Counter mismatch on slide {idx+1}: got {counter!r}, expected {expected!r}")

            # Check geometry & overflow inside 1920x1080 deck
            geom = page.evaluate(
                """() => {
                    const deck = document.getElementById('deck').getBoundingClientRect();
                    const slide = document.querySelector('.slide.active');
                    const src = slide.querySelector('.src');
                    const srcTop = src ? src.getBoundingClientRect().top - deck.top : 1050;
                    const problems = [];

                    const els = slide.querySelectorAll('h1, .pre, .main, .main *, .src');
                    for (const el of els) {
                        if (el.classList.contains('notes') || el.closest('.notes')) continue;
                        const style = getComputedStyle(el);
                        if (style.display === 'none' || style.visibility === 'hidden') continue;
                        const r = el.getBoundingClientRect();
                        if (r.width === 0 || r.height === 0) continue;
                        const left = r.left - deck.left;
                        const top = r.top - deck.top;
                        const right = r.right - deck.left;
                        const bottom = r.bottom - deck.top;
                        const tag = el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().replace(/\\s+/g, '.') : '');

                        if (left < -2 || top < -2 || right > 1922 || bottom > 1082) {
                            problems.push(`EDGE(${tag}: l=${left.toFixed(0)} t=${top.toFixed(0)} r=${right.toFixed(0)} b=${bottom.toFixed(0)})`);
                        }
                        if (el.closest('.main') && bottom > srcTop - 4) {
                            problems.push(`FOOTER_OVERLAP(${tag}: b=${bottom.toFixed(0)} > srcTop=${srcTop.toFixed(0)})`);
                        }
                        if (el.tagName !== 'svg' && !el.closest('svg') && el.scrollWidth > el.clientWidth + 4 && style.overflow === 'hidden') {
                            problems.push(`H_CLIP(${tag}: scrollW=${el.scrollWidth} > clientW=${el.clientWidth})`);
                        }
                        if (el.tagName !== 'svg' && !el.closest('svg') && el.scrollHeight > el.clientHeight + 4 && style.overflow === 'hidden') {
                            problems.push(`V_CLIP(${tag}: scrollH=${el.scrollHeight} > clientH=${el.clientHeight})`);
                        }
                    }
                    // Labels inside diagrams must not touch each other.
                    const labels = [...slide.querySelectorAll('svg text')].map(t => [t.textContent, t.getBoundingClientRect()]);
                    labels.forEach(([a, p], i) => labels.slice(i + 1).forEach(([b, q]) => {
                        if (p.left < q.right - 2 && q.left < p.right - 2 && p.top < q.bottom - 8 && q.top < p.bottom - 8) problems.push(`TEXT_OVERLAP(${a} | ${b})`);
                    }));
                    return problems;
                }"""
            )
            if geom:
                issues.append((idx + 1, geom))

            out_png = RENDERS / f"slide-{idx + 1:02d}.png"
            page.screenshot(path=str(out_png))
            h = hashlib.sha256(out_png.read_bytes()).hexdigest()[:12]
            if h in hashes.values():
                raise RuntimeError(f"Duplicate render hash {h} on slide {idx+1}!")
            hashes[idx + 1] = h
            status = "OK" if not geom else f"ISSUES({len(geom)})"
            print(f"  Slide {idx+1:02d} [{counter}] hash={h} -> {status}")
            for p_msg in geom:
                print(f"    ! {p_msg}")

        # Export slides.pdf via print media
        page.emulate_media(media="print")
        page.pdf(
            path=str(PDF_OUT),
            width="1920px",
            height="1080px",
            print_background=True,
            margin={"top": "0px", "right": "0px", "bottom": "0px", "left": "0px"},
        )
        browser.close()

    print(f"Exported PDF: {PDF_OUT} ({PDF_OUT.stat().st_size:,} bytes)")
    if page_errors or console_errors:
        print("Page errors:", page_errors)
        print("Console errors:", console_errors)
        sys.exit(1)
    if issues:
        print(f"Found layout issues on {len(issues)} slide(s).")
        sys.exit(2)


if __name__ == "__main__":
    main()
