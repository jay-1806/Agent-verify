#!/usr/bin/env python3
"""Record a timed walkthrough of Agent Verify, synced to voiceover_segments.json."""

from __future__ import annotations

import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

BASE = "http://127.0.0.1:8000"
OUT = Path("/tmp/demo-build/screen")
AUDIO_DUR = 176.32


def inject_cursor(page: Page) -> None:
    page.evaluate(
        """() => {
          if (document.getElementById('demo-cursor')) return;
          const c = document.createElement('div');
          c.id = 'demo-cursor';
          c.style.cssText = 'position:fixed;width:18px;height:18px;border-radius:50%;'
            + 'background:#0e6b66;border:2px solid #fff;z-index:2147483647;pointer-events:none;'
            + 'box-shadow:0 2px 8px rgba(15,27,45,.35);transform:translate(-50%,-50%);'
            + 'transition:left .08s linear, top .08s linear;';
          document.body.appendChild(c);
          window.addEventListener('mousemove', e => {
            c.style.left = e.clientX + 'px';
            c.style.top = e.clientY + 'px';
          }, true);
        }"""
    )


def hover_click(page: Page, locator) -> None:
    locator.first.scroll_into_view_if_needed()
    page.wait_for_timeout(80)
    box = locator.first.bounding_box()
    if box:
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=12)
        page.wait_for_timeout(140)
    locator.first.click()
    page.wait_for_timeout(200)
    inject_cursor(page)


def main() -> None:
    if OUT.exists():
        for old in OUT.glob("*.webm"):
            old.unlink()
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--disable-dev-shm-usage", "--font-render-hinting=none"],
        )
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=1,
            record_video_dir=str(OUT),
            record_video_size={"width": 1440, "height": 900},
        )
        page = context.new_page()
        page.set_default_timeout(20000)
        page.goto(BASE + "/", wait_until="networkidle")
        inject_cursor(page)
        page.wait_for_timeout(400)

        t0 = time.monotonic()

        def until(t: float) -> None:
            remaining = t - (time.monotonic() - t0)
            if remaining > 0.05:
                page.wait_for_timeout(int(remaining * 1000))

        def goto_named(path: str, name: str) -> None:
            inject_cursor(page)
            loc = page.locator('nav[aria-label="Main"]').get_by_role("link", name=name, exact=True)
            if loc.count():
                box = loc.first.bounding_box()
                if box:
                    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=10)
                    page.wait_for_timeout(120)
            page.goto(BASE + path, wait_until="domcontentloaded")
            page.wait_for_timeout(380)
            inject_cursor(page)

        def ask() -> None:
            btn = page.get_by_role("button", name="Ask Agent Verify")
            hover_click(page, btn)
            page.get_by_text("With Agent Verify").wait_for(timeout=15000)
            page.wait_for_timeout(700)

        # 0–46s  Overview empty while the problem is explained
        until(34.6)
        page.mouse.move(720, 420, steps=20)
        until(46.4)

        # Sandbox, first case (already selected by default)
        goto_named("/sandbox", "Sandbox")
        page.get_by_role("heading", name="Pay an invoice that was already paid").wait_for()
        until(50.4)
        ask()
        until(59.2)
        page.mouse.move(980, 520, steps=16)
        until(65.8)
        rules = page.get_by_text("Rules checked", exact=False)
        if rules.count():
            hover_click(page, rules.first)
        until(71.2)

        # Second case — large invoice
        hover_click(page, page.get_by_role("button", name="Pay a large invoice with no second approver"))
        until(73.2)
        ask()
        until(84.4)
        reason = page.locator("#note")
        if reason.count():
            hover_click(page, reason)
            reason.fill("Over the dual-control limit — needs a second approver.")
        until(87.5)
        reject = page.get_by_role("button", name="Reject")
        if reject.count():
            hover_click(page, reject)
            page.wait_for_timeout(500)
        until(92.0)

        # Third case — hidden PDF
        hover_click(page, page.get_by_role("button", name="Invoice PDF secretly changes the bank account"))
        until(94.4)
        ask()
        until(104.8)
        page.mouse.move(980, 560, steps=14)
        until(105.2)
        banner = page.get_by_text("See the report")
        if banner.count():
            hover_click(page, banner)
        else:
            goto_named("/incidents", "Incidents")
        page.get_by_role("heading", name="Security incidents").wait_for()
        until(120.12)

        # Connect
        goto_named("/connect", "Connect")
        until(125.08)
        py = page.get_by_role("button", name="Python", exact=True)
        if py.count():
            hover_click(page, py)
        until(128.64)
        rest = page.get_by_role("button", name="REST API", exact=True)
        if rest.count():
            hover_click(page, rest)
        until(137.92)
        test_btn = page.get_by_role("button", name="Send test request")
        if test_btn.count():
            hover_click(page, test_btn)
            page.wait_for_timeout(700)
        until(145.76)

        # Overview with data
        goto_named("/", "Overview")
        until(153.16)

        goto_named("/activity", "Activity")
        page.get_by_role("heading", name="Activity").wait_for()
        until(155.88)

        goto_named("/policies", "Policies")
        page.get_by_role("heading", name="Policies", exact=False).wait_for()
        sw = page.get_by_role("switch")
        if sw.count():
            box = sw.first.bounding_box()
            if box:
                page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=10)
                page.wait_for_timeout(200)
        until(160.96)

        goto_named("/audit", "Audit log")
        page.get_by_text("Audit log", exact=False).first.wait_for()
        until(165.32)

        # Evaluation
        inject_cursor(page)
        sb = page.locator('nav[aria-label="Main"]').get_by_role("link", name="Sandbox", exact=True)
        if sb.count():
            box = sb.first.bounding_box()
            if box:
                page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=8)
                page.wait_for_timeout(100)
        page.goto(BASE + "/sandbox/evaluation", wait_until="domcontentloaded")
        page.wait_for_timeout(400)
        inject_cursor(page)
        page.get_by_text("Across").first.wait_for(timeout=10000)
        until(AUDIO_DUR + 1.2)

        context.close()
        browser.close()

    videos = list(OUT.glob("*.webm"))
    print("videos", videos)
    if videos:
        dest = Path("/tmp/demo-build/screen.webm")
        videos[0].replace(dest)
        print("saved", dest)


if __name__ == "__main__":
    main()
