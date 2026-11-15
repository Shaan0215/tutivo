"""Measure page speed the way a phone on a slow mobile connection sees it (PLAN.md Phase 7).

    .venv/bin/python scripts/perf_check.py

Starts the same throwaway demo app as scripts/screenshots.py, then loads each
page in Chromium at phone size with the CPU slowed 4x and the network limited
to roughly "slow 4G" (1.6 Mbit/s down, 150 ms round trips). It reports what
Lighthouse's main scores are built from: first contentful paint, largest
contentful paint, layout shift, blocking time, and how much was downloaded.
It also times how fast the server answers each page and a few button presses.
"""

import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.screenshots import PASSWORD, start_server  # noqa: E402

PAGES = [
    (None, "/"),
    (None, "/auth/signup"),
    (None, "/t/avery-d"),
    ("avery@example.com", "/home"),
    ("avery@example.com", "/sessions/calendar?view=week"),
    ("sam@example.com", "/home"),
    ("sam@example.com", "/sessions/book/{tutor}"),
]

# Lighthouse's "good" lines for mobile.
GOOD = {"fcp_ms": 1800, "lcp_ms": 2500, "cls": 0.1, "tbt_ms": 200}

OBSERVE = """
window.__lcp = 0; window.__cls = 0; window.__long = 0;
new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = e.startTime; })
  .observe({type: 'largest-contentful-paint', buffered: true});
new PerformanceObserver(l => {
  for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value;
}).observe({type: 'layout-shift', buffered: true});
new PerformanceObserver(l => {
  for (const e of l.getEntries()) window.__long += Math.max(0, e.duration - 50);
}).observe({type: 'longtask', buffered: true});
"""

READ = """() => {
  const paint = performance.getEntriesByName('first-contentful-paint')[0];
  const resources = performance.getEntriesByType('resource');
  const nav = performance.getEntriesByType('navigation')[0];
  const bytes = resources.reduce((sum, r) => sum + (r.transferSize || r.encodedBodySize || 0),
                                 nav.transferSize || nav.encodedBodySize || 0);
  return {fcp_ms: paint ? paint.startTime : null, lcp_ms: window.__lcp, cls: window.__cls,
          tbt_ms: window.__long, requests: resources.length + 1, kb: bytes / 1024};
}"""


def sign_in(page, base, email):
    page.goto(f"{base}/auth/login")
    page.fill("#email", email)
    page.fill("#password", PASSWORD)
    page.click("button:has-text('Sign in')")
    page.wait_for_load_state("networkidle")


def throttled_page(browser):
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
    context.add_init_script("try { localStorage.setItem('cookie_notice_seen', '1') } catch (e) {}")
    context.add_init_script(OBSERVE)
    page = context.new_page()
    cdp = context.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
    cdp.send(
        "Network.emulateNetworkConditions",
        {
            "offline": False,
            "latency": 150,
            "downloadThroughput": 1.6 * 1024 * 1024 / 8,
            "uploadThroughput": 750 * 1024 / 8,
        },
    )
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    return page


def server_times(page, base, path, runs=10):
    """Median time for the server to answer, measured in the browser, no throttling."""
    times = []
    for _ in range(runs):
        start = time.perf_counter()
        page.request.get(base + path)
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times)


def main() -> int:
    import logging

    from playwright.sync_api import sync_playwright

    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    base, app = start_server()
    ids = {"tutor": app.config["SCREENSHOT_TUTOR_ID"]}
    failures = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        columns = ["FCP", "LCP", "CLS", "TBT", "reqs", "KB", "server"]
        widths = [6, 6, 5, 5, 4, 6, 7]
        print(f"{'page':44} " + " ".join(f"{c:>{w}}" for c, w in zip(columns, widths, strict=True)))
        signed_in = {}
        for who, path in PAGES:
            path = path.format(**ids)
            page = signed_in.get(who)
            if page is None:
                page = throttled_page(browser)
                if who:
                    sign_in(page, base, who)
                signed_in[who] = page
            page.goto(base + path, wait_until="networkidle")
            page.wait_for_timeout(500)
            m = page.evaluate(READ)
            server_ms = server_times(page, base, path)
            bad = [k for k, limit in GOOD.items() if m[k] is not None and m[k] > limit]
            failures += bool(bad)
            label = f"{path} ({who.split('@')[0] if who else 'visitor'})"
            print(
                f"{label:44} {m['fcp_ms']:6.0f} {m['lcp_ms']:6.0f} {m['cls']:5.2f} "
                f"{m['tbt_ms']:5.0f} {m['requests']:4d} {m['kb']:6.1f} {server_ms:6.1f}ms"
                + (f"  over: {', '.join(bad)}" if bad else "")
            )
        browser.close()
    print("\nTimes in milliseconds. Good on mobile: FCP under 1800, LCP under 2500, CLS under 0.1,")
    print("TBT under 200. 'server' is how long the app takes to answer, without throttling.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
