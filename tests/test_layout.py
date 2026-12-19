"""Catch a phone layout that scrolls sideways.

The pages are committed, static and full of small labels set in letterspaced
caps, which is exactly the shape that quietly widens past the screen when the
viewport narrows or the text grows. This sweep loads each page over loopback
and measures every box against the viewport at a phone width, at the 195px a
390px phone lays out at under 200% zoom, on a small phone, with the root font
at 2rem, and with text at 200% and the spacing left alone.

The sweep also loads each page at desktop width and fails if a script throws,
because an exception can empty a page while the overflow checks stay clean.

Playwright is a machine-local tool (~/Dev/global-env) rather than a repository
dependency, so the sweep skips when it is absent instead of failing a checkout
that never had it.
"""

from __future__ import annotations

import functools
import http.server
import os
import threading
import unittest
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # Playwright is optional here, see the module docstring.
    sync_playwright = None

REPO_ROOT = Path(__file__).resolve().parents[1]

# A skipped sweep looks exactly like a passing one, which is not what CI is for:
# the layout job installs a browser and sets this so a missing one fails the run.
REQUIRE_BROWSER = os.environ.get("REQUIRE_BROWSER") == "1"

ROOT_PAGES = (
    "index.html",
    "books.html",
    "authors.html",
    "vellum.html",
    "vellum-archive.html",
    "seijaku.html",
    "orfeo.html",
)

# Essay pages come from disk, so the sweep follows posts/*.md as they come and
# go instead of naming one file that a later cleanup deletes.
_ESSAYS = tuple(
    sorted(
        p.relative_to(REPO_ROOT).as_posix()
        for p in (REPO_ROOT / "essays").glob("*.html")
    )
)
PAGES = ROOT_PAGES + _ESSAYS

# A phone, the 195px it lays out at when zoomed to 200%, a small phone, and the
# same phone with text enlarged two ways: the root font (which scales the rem
# spacing with it) and the fonts alone (which leaves the spacing behind, the
# harsher of the two).
CONDITIONS = (
    ("390px phone", 390, 844, None, 1.0),
    ("390px phone at 200% zoom", 195, 422, None, 1.0),
    ("320px phone", 320, 640, None, 1.0),
    ("390px phone, root font 32px", 390, 844, 32, 1.0),
    ("390px phone, text at 200%", 390, 844, None, 2.0),
)

# Report the outermost boxes only: one overflowing child usually means the box
# that holds it overflows too, and the parent is the one worth naming.
MEASURE = """() => {
  const doc = document.documentElement;
  const vw = doc.clientWidth;
  const seen = [];
  document.querySelectorAll('body *').forEach(el => {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    if (el.tagName === 'CANVAS' || el.tagName === 'svg') return;
    const r = el.getBoundingClientRect();
    if (r.width === 0) return;
    const left = r.left + scrollX;
    const right = r.right + scrollX;
    if (right > vw + 1 || left < -1) {
      const tag = el.tagName.toLowerCase() +
        (el.className ? '.' + String(el.className).trim().split(/\\s+/)[0] : '');
      const text = (el.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 24);
      if (!seen.some(s => s.tag === tag && s.text === text)) {
        seen.push({ tag, text, left: Math.round(left), right: Math.round(right) });
      }
    }
  });
  return { vw, scrollW: doc.scrollWidth, offenders: seen.slice(0, 5) };
}"""

SCALE_TEXT = """(factor) => {
  const els = [document.body, ...document.querySelectorAll('body *')];
  const sizes = els.map(el => parseFloat(getComputedStyle(el).fontSize));
  els.forEach((el, i) => {
    if (sizes[i] > 0) el.style.setProperty('font-size', (sizes[i] * factor) + 'px', 'important');
  });
  return true;
}"""


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # noqa: D102 - the sweep prints its own failures
        pass


@unittest.skipIf(
    sync_playwright is None and not REQUIRE_BROWSER, "Playwright is not installed here"
)
class OverflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sync_playwright is None:
            raise AssertionError(
                "REQUIRE_BROWSER is set, so the sweep cannot skip: install playwright "
                "and its chromium build, or unset it to let this pass as a skip"
            )
        handler = functools.partial(_Quiet, directory=str(REPO_ROOT))
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()

    def check(self, path, width, height, root_font, text_scale):
        context = self.browser.new_context(viewport={"width": width, "height": height})
        try:
            page = context.new_page()
            page.goto(f"http://127.0.0.1:{self.port}/{path}", wait_until="load")
            page.wait_for_timeout(400)
            if root_font:
                page.evaluate(
                    "(px) => { document.documentElement.style.fontSize = px + 'px'; }",
                    root_font,
                )
            if text_scale != 1.0:
                page.evaluate(SCALE_TEXT, text_scale)
            if root_font or text_scale != 1.0:
                page.wait_for_timeout(200)
            return page.evaluate(MEASURE)
        finally:
            context.close()

    def test_no_page_scrolls_sideways(self):
        failures = []
        for label, width, height, root_font, text_scale in CONDITIONS:
            for path in PAGES:
                with self.subTest(page=path, condition=label):
                    m = self.check(path, width, height, root_font, text_scale)
                    if m["scrollW"] > m["vw"] + 1 or m["offenders"]:
                        worst = ", ".join(
                            f"{o['tag']} L{o['left']} R{o['right']} {o['text']!r}"
                            for o in m["offenders"]
                        )
                        failures.append(
                            f"{path} at {label}: scrollWidth {m['scrollW']} "
                            f"over {m['vw']}px; {worst}"
                        )
        self.assertEqual([], failures, "the layout widens past the screen:\n" + "\n".join(failures))

    def test_no_page_throws_a_script_error(self):
        failures = []
        for path in PAGES:
            with self.subTest(page=path):
                context = self.browser.new_context(
                    viewport={"width": 1280, "height": 900}
                )
                try:
                    page = context.new_page()
                    errors = []
                    page.on("pageerror", lambda exc: errors.append(str(exc)))
                    page.goto(f"http://127.0.0.1:{self.port}/{path}", wait_until="load")
                    page.wait_for_timeout(400)
                    if errors:
                        failures.append(f"{path}: {errors[0]}")
                finally:
                    context.close()
        self.assertEqual([], failures, "a page script threw:\n" + "\n".join(failures))


if __name__ == "__main__":
    unittest.main()
