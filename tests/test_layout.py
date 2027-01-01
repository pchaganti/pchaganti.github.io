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
from urllib.parse import urljoin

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
class _BrowserSuite(unittest.TestCase):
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

class OverflowTest(_BrowserSuite):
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


class InteractionTest(_BrowserSuite):
    def open_page(self, path, init_script=None, **options):
        context = self.browser.new_context(viewport={"width": 390, "height": 844}, **options)
        if init_script:
            context.add_init_script(init_script)
        page = context.new_page()
        page.set_default_timeout(8000)
        page.goto(f"http://127.0.0.1:{self.port}/{path}", wait_until="load")
        return context, page

    def test_mobile_search_survives_rotation_and_clears(self):
        context, page = self.open_page("books.html")
        try:
            page.locator("html.controls-ready").wait_for()
            page.set_viewport_size({"width": 1280, "height": 900})
            page.wait_for_function(
                "() => [...document.querySelectorAll('.book')].filter(el => el.checkVisibility()).length === 63"
            )
            self.assertEqual(page.locator(".book:visible").count(), 63)
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_function("() => document.querySelectorAll('section[data-year]:not([hidden])').length === 4")
            self.assertEqual(page.locator(".book:visible").count(), 199)
            page.locator("#searchBox").fill("london falling")
            page.locator(".book:visible").wait_for()
            self.assertEqual(page.locator(".book:visible").count(), 1)
            self.assertEqual(page.locator("#shelfCount").text_content(), "1 of 199 books")
            self.assertIn("london+falling", page.url)
            page.set_viewport_size({"width": 1280, "height": 900})
            self.assertTrue(page.locator("#searchBox").is_visible())
            self.assertEqual(page.locator(".book:visible").count(), 1)
            page.locator("#searchBox").fill("rhyl")
            self.assertEqual(page.locator(".book:visible").count(), 1)
            page.set_viewport_size({"width": 390, "height": 844})
            self.assertEqual(page.locator(".book:visible").count(), 1)
            page.locator("#searchBox").focus()
            page.keyboard.press("Escape")
            self.assertEqual(page.locator(".book:visible").count(), 199)
            self.assertFalse("q=" in page.url)
        finally:
            context.close()

    def test_year_and_accent_insensitive_author_links_survive_reload(self):
        context, page = self.open_page("authors.html")
        try:
            page.locator("#authorSearch").fill("jo nesb")
            page.wait_for_function("() => [...document.querySelectorAll('.author')].filter(el => el.checkVisibility()).length === 1")
            self.assertEqual(page.locator(".author:visible").count(), 1)
            link = page.locator(".author:visible .author-name")
            href = link.get_attribute("href")
            page.close()
            page = context.new_page()
            page.goto(urljoin(f"http://127.0.0.1:{self.port}/authors.html", href))
            page.locator("html.controls-ready").wait_for()
            page.locator("#searchBox").wait_for(state="visible")
            self.assertGreater(page.locator(".book:visible").count(), 0)
            self.assertFalse(page.locator("#shelfNote").is_hidden())
            page.reload()
            page.wait_for_function("() => [...document.querySelectorAll('.book')].filter(el => el.checkVisibility()).length === 13")
            self.assertFalse(page.locator("#shelfNote").is_hidden())
            self.assertEqual(page.locator(".book:visible").count(), 13)
            page.goto(page.url.split("?")[0])
            page.set_viewport_size({"width": 1280, "height": 900})
            page.get_by_role("button", name="2025", exact=True).wait_for(state="visible")
            page.get_by_role("button", name="2025", exact=True).click()
            page.wait_for_function("() => [...document.querySelectorAll('.book')].filter(el => el.checkVisibility()).length === 51")
            self.assertEqual(page.locator(".book:visible").count(), 51)
            self.assertIn("year=2025", page.url)
            page.reload()
            page.wait_for_function("() => [...document.querySelectorAll('.book')].filter(el => el.checkVisibility()).length === 51")
            self.assertEqual(page.locator(".book:visible").count(), 51)
            self.assertEqual(page.locator(".year-btn[aria-pressed=true]").inner_text(), "2025")
        finally:
            context.close()

    def test_author_letters_and_search_are_shareable(self):
        context, page = self.open_page("authors.html")
        try:
            page.set_viewport_size({"width": 1280, "height": 900})
            page.locator(".authors-bar a[data-letter=J]").click()
            self.assertIn("letter=J", page.url)
            self.assertGreater(page.locator(".author:visible").count(), 0)
            self.assertEqual(page.locator(".author-letter:visible").count(), 1)
            page.locator("#authorSearch").fill("jo nesb")
            page.wait_for_function("() => [...document.querySelectorAll('.author')].filter(el => el.checkVisibility()).length === 1")
            self.assertEqual(page.locator(".author:visible").count(), 1)
            self.assertIn("jo+nesb", page.url)
            page.reload()
            self.assertEqual(page.locator(".author:visible").count(), 1)
        finally:
            context.close()

    def test_library_is_complete_without_javascript(self):
        context, page = self.open_page("books.html", java_script_enabled=False)
        try:
            self.assertEqual(page.locator(".book:visible").count(), 199)
            self.assertEqual(page.locator("#shelfCount").text_content(), "199 books")
            self.assertEqual(page.locator(".book:visible img").first.get_attribute("width"), "150")
            page.goto(f"http://127.0.0.1:{self.port}/authors.html", wait_until="load")
            self.assertEqual(page.locator(".author:visible").count(), 145)
            self.assertEqual(page.locator("#authorCount").text_content(), "145 authors")
        finally:
            context.close()

    def test_fonts_are_local_and_loaded(self):
        context, page = self.open_page("index.html")
        urls = []
        page.on("request", lambda request: urls.append(request.url))
        try:
            page.reload(wait_until="networkidle")
            self.assertTrue(page.evaluate("document.fonts.check('16px \"Roboto Mono\"')"))
            self.assertTrue(all(url.startswith(f"http://127.0.0.1:{self.port}/") for url in urls if url.endswith(".woff2")))
            self.assertTrue(any("roboto-mono-latin.woff2" in url for url in urls))
            page.goto(f"http://127.0.0.1:{self.port}/books.html", wait_until="networkidle")
            self.assertTrue(page.evaluate("document.fonts.check('16px Newsreader')"))
            self.assertTrue(page.evaluate("document.fonts.check('32px \"Instrument Serif\"')"))
            self.assertFalse(any("googleapis.com" in url or "gstatic.com" in url for url in urls))
        finally:
            context.close()

    def test_orfeo_is_still_until_a_keyboard_bloom_under_reduced_motion(self):
        context, page = self.open_page("orfeo.html", reduced_motion="reduce")
        try:
            page.locator("#scene").wait_for()
            page.wait_for_timeout(300)
            initial = page.locator("#orfeo-canvas").evaluate("canvas => canvas.toDataURL()")
            page.wait_for_timeout(300)
            self.assertEqual(initial, page.locator("#orfeo-canvas").evaluate("canvas => canvas.toDataURL()"))
            page.locator("#scene").focus()
            page.keyboard.down("Space")
            page.wait_for_timeout(500)
            animated = page.locator("#orfeo-canvas").evaluate("canvas => canvas.toDataURL()")
            self.assertNotEqual(initial, animated)
            page.keyboard.up("Space")
            page.locator(".theme-toggle").focus()
            page.keyboard.press("Enter")
            self.assertIn(page.locator("html").get_attribute("data-theme"), ("dark", "light"))
            self.assertEqual(page.locator("#scene").get_attribute("aria-describedby"), "scene-instructions")
        finally:
            context.close()
    def test_touch_scene_is_capped_at_thirty_frames(self):
        probe = """(() => {
          window.__frames = 0;
          const native = window.requestAnimationFrame.bind(window);
          window.requestAnimationFrame = callback => native(time => {
            window.__frames++;
            callback(time);
          });
        })()"""
        context, page = self.open_page(
            "orfeo.html", has_touch=True, is_mobile=True, init_script=probe,
        )
        try:
            page.wait_for_timeout(2100)
            frames = page.evaluate("window.__frames")
            self.assertGreater(frames, 10)
            self.assertLess(frames, 85, f"touch scene attempted {frames} frames in 2.1 seconds")
            page.locator("#scene").tap(position={"x": 180, "y": 500}, timeout=8000)
            self.assertFalse(page.evaluate("document.hidden"))
        finally:
            context.close()

    def test_orfeo_sound_pointer_and_escape(self):
        context, page = self.open_page("orfeo.html")
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        try:
            page.locator(".sound-toggle").click()
            self.assertEqual(page.locator(".sound-toggle").get_attribute("aria-pressed"), "true")
            page.locator(".sound-toggle").click()
            self.assertEqual(page.locator(".sound-toggle").get_attribute("aria-pressed"), "false")
            page.locator("#scene").click(position={"x": 160, "y": 500})
            page.locator("#scene").focus()
            page.keyboard.down("Space")
            page.keyboard.press("Escape")
            page.keyboard.up("Space")
            self.assertEqual(errors, [])
        finally:
            context.close()


if __name__ == "__main__":
    unittest.main()
