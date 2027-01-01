"""Pin the generators' output so a regression fails CI.

Each test copies the generators' inputs into a scratch directory and runs the
real build there, so nothing under version control is touched and the checks
describe what a workflow would actually publish.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SITE_URL = "https://pchaganti.github.io"
INPUTS = ("posts", "misc", "vellum", "haiku", "books", "scripts")
PAGES = ("vellum.html", "vellum-archive.html", "seijaku.html", "books.html", "authors.html")
ATOM = {"atom": "http://www.w3.org/2005/Atom"}
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
BUILD_OUTPUTS = PAGES + ("feed.xml", "sitemap.xml")


def build_into(dest: Path) -> None:
    """Copy the inputs, then run both builders the way the workflows do."""
    for name in INPUTS:
        source = REPO_ROOT / name
        if source.is_dir():
            shutil.copytree(
                source, dest / name, ignore=shutil.ignore_patterns("__pycache__")
            )
        else:
            shutil.copy2(source, dest / name)

    # The builders pick an essay's own card when the file is there, so the
    # scratch tree has to carry them too or every essay looks uncarded.
    cards = REPO_ROOT / "images" / "share"
    if cards.is_dir():
        shutil.copytree(cards, dest / "images" / "share")

    run_builders(dest)
    result = subprocess.run(
        [sys.executable, "scripts/build_library.py"],
        cwd=dest, capture_output=True, text=True,
    )
    if result.returncode:
        raise AssertionError(f"Library build failed:\n{result.stdout}\n{result.stderr}")


def run_builders(dest: Path) -> None:
    """Run both generators in `dest`, failing loudly if either breaks."""
    for module in ("vellum.build", "haiku.build"):
        result = subprocess.run(
            [sys.executable, "-m", module],
            cwd=dest,
            capture_output=True,
            text=True,
        )
        if result.returncode:
            raise AssertionError(
                f"{module} failed in {dest}:\n{result.stdout}\n{result.stderr}"
            )


def outputs(root: Path) -> dict[str, bytes]:
    """Every file a build writes, keyed by its path inside the site."""
    files = {name: root / name for name in BUILD_OUTPUTS}
    files.update(
        {f"essays/{page.name}": page for page in sorted((root / "essays").glob("*.html"))}
    )
    return {name: path.read_bytes() for name, path in files.items()}


def title_of(markup: str) -> str:
    start = markup.index("<title>") + len("<title>")
    return markup[start : markup.index("</title>", start)].strip()


def meta_of(markup: str) -> dict[str, str]:
    """Every property/name meta tag, first value wins."""
    found: dict[str, str] = {}
    for tag in re.findall(r"<meta\b[^>]*>", markup, re.IGNORECASE):
        key = re.search(r'(?:property|name)="([^"]+)"', tag)
        content = re.search(r'content="([^"]*)"', tag)
        if key and content:
            found.setdefault(key.group(1).lower(), content.group(1))
    return found


def heading_of(markup: str, css_class: str) -> str:
    found = re.search(rf'<h1 class="{css_class}">(.*?)</h1>', markup, re.DOTALL)
    return found.group(1).strip() if found else ""


class BuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = Path(tempfile.mkdtemp())
        cls.second = Path(tempfile.mkdtemp())
        build_into(cls.first)
        build_into(cls.second)
        cls.posts = sorted((REPO_ROOT / "posts").glob("*.md"))
        cls.output = outputs(cls.first)

    @classmethod
    def tearDownClass(cls):
        for root in (cls.first, cls.second):
            shutil.rmtree(root, ignore_errors=True)

    def test_two_builds_are_byte_identical(self):
        self.assertEqual(outputs(self.first), outputs(self.second))

    def test_every_post_has_an_essay_page(self):
        for post in self.posts:
            self.assertIn(f"essays/{post.stem}.html", self.output)

    def test_archive_lists_every_post(self):
        archive = self.output["vellum-archive.html"].decode()
        self.assertEqual(archive.count('class="a-entry"'), len(self.posts))

    def test_feed_is_valid_rss_for_every_post(self):
        channel = ET.fromstring(self.output["feed.xml"]).find("channel")
        self.assertIsNotNone(channel)
        self.assertEqual(channel.findtext("title"), "Vellum")
        self.assertEqual(channel.findtext("link"), f"{SITE_URL}/vellum.html")
        self.assertEqual(
            channel.find("atom:link", ATOM).get("href"), f"{SITE_URL}/feed.xml"
        )

        items = channel.findall("item")
        self.assertEqual(len(items), min(len(self.posts), 30))
        # The feed is newest first; the stems carry the timestamp to sort by.
        newest_first = sorted(
            self.posts, key=lambda post: post.stem.rsplit("_", 1)[1], reverse=True
        )
        for item, post in zip(items, newest_first):
            for tag in ("title", "link", "guid", "pubDate", "description"):
                self.assertTrue(item.findtext(tag), f"{post.stem} has no {tag}")
            self.assertNotIn("<", item.findtext("description"), post.stem)
            self.assertEqual(
                item.findtext("link"), f"{SITE_URL}/essays/{post.stem}.html"
            )
            # Items lead with the topic, which is what a reader scans by. The
            # build capitalises the topic ("Library of babel" -> "Library of
            # Babel"), so the match is case-insensitive.
            topic = post.stem.rsplit("_", 1)[0].replace("_", " ")
            self.assertTrue(
                item.findtext("title").lower().startswith(topic.lower()),
                item.findtext("title"),
            )

    def test_sitemap_is_valid_and_lists_each_page_once(self):
        root = ET.fromstring(self.output["sitemap.xml"])
        locs = [url.findtext(SITEMAP_NS + "loc") for url in root.findall(SITEMAP_NS + "url")]
        self.assertEqual(len(locs), len(set(locs)), "sitemap repeats a URL")
        self.assertTrue(all(loc.startswith(SITE_URL + "/") for loc in locs))

        # Taken from the files on disk: a page that ships has to be listed, and
        # nothing may be listed that does not ship.
        static = {site_url(page) for page in listed_pages()}
        essays = {site_url(page) for page in (REPO_ROOT / "essays").glob("*.html")}
        self.assertEqual(set(locs), static | essays)

        # A lastmod is only trusted when it is real, so the pages this build
        # does not date must not carry one.
        stamped = {
            url.findtext(SITEMAP_NS + "loc")
            for url in root.findall(SITEMAP_NS + "url")
            if url.find(SITEMAP_NS + "lastmod") is not None
        }
        self.assertEqual(
            stamped, {f"{SITE_URL}/vellum.html", f"{SITE_URL}/vellum-archive.html"} | essays
        )

    def test_titles_are_bare_page_names(self):
        """A tab shows the page's name, never a tagline after it."""
        for name in PAGES:
            title = title_of(self.output[name].decode())
            self.assertNotIn("·", title, f"{name} title carries a suffix: {title!r}")
            self.assertNotIn("—", title, f"{name} title carries a suffix: {title!r}")

    def test_each_page_type_names_itself(self):
        expected = {
      "books.html": "Biblio",
            "authors.html": "Authors",
            "vellum.html": "Vellum",
            "vellum-archive.html": "Archive",
            "seijaku.html": "Seijaku",
        }
        for name, title in expected.items():
            self.assertEqual(title_of(self.output[name].decode()), title)

        # An essay's tab is its own headline, not the site's.
        for post in self.posts:
            markup = self.output[f"essays/{post.stem}.html"].decode()
            self.assertEqual(
                title_of(markup), heading_of(markup, "essay-title"), post.stem
            )

    def test_each_page_type_points_at_its_own_card(self):
        site = "https://pchaganti.github.io"
        expected = {
            "books.html": ("images/og-biblio.png", "/books.html"),
            "authors.html": ("images/og-authors.png", "/authors.html"),
            "vellum.html": ("images/og-vellum.png", "/vellum.html"),
            "vellum-archive.html": ("images/og-vellum.png", "/vellum-archive.html"),
            "seijaku.html": ("images/og-seijaku.png", "/seijaku.html"),
        }
        for name, (card, url) in expected.items():
            meta = meta_of(self.output[name].decode())
            self.assertEqual(meta["og:image"], f"{site}/{card}", name)
            self.assertEqual(meta["og:url"], f"{site}{url}", name)

        for post in self.posts:
            meta = meta_of(self.output[f"essays/{post.stem}.html"].decode())
            own = REPO_ROOT / "images" / "share" / f"{post.stem}.png"
            # Its own card once one has been rendered, the section card before.
            card = f"images/share/{post.stem}.png" if own.exists() else "images/og-vellum.png"
            self.assertEqual(meta["og:image"], f"{site}/{card}", post.stem)
            self.assertEqual(meta["og:url"], f"{site}/essays/{post.stem}.html", post.stem)


class EmptyStateTest(unittest.TestCase):
    """A site with nothing in it yet still has to read as one."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp())
        build_into(cls.root)
        # Empty both collections and build again over the same tree.
        for post in (cls.root / "posts").glob("*.md"):
            post.unlink()
        (cls.root / "misc" / "haikus.txt").write_text("", encoding="utf-8")
        shutil.rmtree(cls.root / "essays", ignore_errors=True)
        run_builders(cls.root)
        cls.output = outputs(cls.root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def test_index_waits_for_the_first_essay(self):
        index = self.output["vellum.html"].decode()
        self.assertIn('class="entry entry-empty"', index)
        self.assertIn("0 essays", index)
        # Nothing to hold back, so no "All N essays" link.
        self.assertNotIn('class="more"', index)

    def test_archive_answers_in_the_same_voice(self):
        archive = self.output["vellum-archive.html"].decode()
        self.assertIn('<p class="empty">Nothing bound yet.', archive)
        self.assertIn("0 essays", archive)
        self.assertNotIn("<section>", archive)

    def test_seijaku_says_the_collection_is_empty(self):
        self.assertIn('class="empty"', self.output["seijaku.html"].decode())

    def test_feed_and_sitemap_survive_an_empty_site(self):
        channel = ET.fromstring(self.output["feed.xml"]).find("channel")
        self.assertEqual(channel.findall("item"), [])

        root = ET.fromstring(self.output["sitemap.xml"])
        locs = [url.findtext(SITEMAP_NS + "loc") for url in root.findall(SITEMAP_NS + "url")]
        self.assertEqual(len(locs), len(listed_pages()))
        self.assertFalse([loc for loc in locs if "/essays/" in loc])
        self.assertEqual([name for name in self.output if name.startswith("essays/")], [])


LINK = re.compile(r'(?:href|src)="([^"]+)"')
SITE_URL = "https://pchaganti.github.io"
# Not files: another origin, an in-page anchor, or a scheme a browser handles.
REMOTE = ("mailto:", "javascript:", "data:", "tel:", "#")
# Served by GitHub Pages for any missing path, so it is never crawled to.
UNLISTED = {"404.html"}


def root_pages() -> list[Path]:
    """Every standalone page the site serves from its root."""
    return sorted(REPO_ROOT.glob("*.html"))


def listed_pages() -> list[Path]:
    """The root pages a crawler is meant to find."""
    return [page for page in root_pages() if page.name not in UNLISTED]


def shipped_pages() -> list[Path]:
    pages = root_pages()
    pages += sorted((REPO_ROOT / "books").glob("[0-9][0-9][0-9][0-9].html"))
    pages += sorted((REPO_ROOT / "essays").glob("*.html"))
    return [page for page in pages if page.is_file()]


def site_url(page: Path) -> str:
    """The address a page answers on, with the root page at the bare origin."""
    if page.parent == REPO_ROOT and page.name == "index.html":
        return f"{SITE_URL}/"
    return f"{SITE_URL}/{page.relative_to(REPO_ROOT).as_posix()}"


def target_file(page: Path, target: str) -> Path | None:
    """Where a link should land in the repo, or None if it is another site."""
    if target.startswith(REMOTE):
        return None

    path = target.split("#")[0].split("?")[0]
    rooted = path.startswith("/")
    if "://" in path:
        if not path.startswith(SITE_URL):
            return None
        # An absolute link to this site is still ours to keep alive.
        path = path[len(SITE_URL) :]
        rooted = True
    if not path or path.endswith("/"):
        path += "index.html"

    return REPO_ROOT / path.lstrip("/") if rooted else page.parent / path


class LinkTest(unittest.TestCase):
    """A page that ships a link to nowhere is a broken page (a 404)."""

    def test_no_dead_internal_links(self):
        dead = []
        for page in shipped_pages():
            markup = page.read_text(encoding="utf-8")
            for target in LINK.findall(markup):
                where = target_file(page, target)
                if where is not None and not where.resolve().exists():
                    dead.append(f"{page.relative_to(REPO_ROOT)} -> {target}")
        self.assertEqual(dead, [])

    def test_the_404_page_works_at_any_depth(self):
        """GitHub serves it for /a/b/c, so a relative path would resolve there."""
        page = REPO_ROOT / "404.html"
        self.assertTrue(page.is_file(), "GitHub Pages looks for 404.html at the root")
        for target in LINK.findall(page.read_text(encoding="utf-8")):
            self.assertTrue(
                target.startswith(("/", "http", "#", "mailto:")),
                f"404.html: {target!r} is relative, so it breaks below the root",
            )

    def test_removed_pages_stay_removed(self):
        self.assertFalse(
            (REPO_ROOT / "herakles-tracker.html").exists(),
            "the Herakles tracker was removed from the site; leave it gone",
        )


class ShelfTest(unittest.TestCase):
    """The shelf and author index are generated, so their rules live here."""

    def setUp(self):
        self.css = (REPO_ROOT / "styles" / "biblio.css").read_text(encoding="utf-8")
        self.books = (REPO_ROOT / "books.html").read_text(encoding="utf-8")
        self.authors = (REPO_ROOT / "authors.html").read_text(encoding="utf-8")
        self.years = (REPO_ROOT / "books" / "years.js").read_text(encoding="utf-8")

    def phone_block(self) -> str:
        """Everything from the 640px breakpoint on, where the phone rules live."""
        after = self.css.split("@media (max-width: 640px)", 1)
        self.assertEqual(len(after), 2, "biblio.css should keep its 640px block")
        return after[1]

    def test_a_phone_keeps_search_but_not_the_dense_filters(self):
        """Searching is possible on a phone, with years and the letter rail hidden."""
        phone = self.phone_block()
        for selector in (".year-nav", ".author-filter", ".authors-toolbar .authors-bar"):
            self.assertRegex(
                phone,
                r"(?:^|\n)\s*%s[^{}]*\{[^}]*display:\s*none" % re.escape(selector),
                f"{selector} should be hidden on a phone",
            )
        self.assertNotRegex(phone, r"\.shelf-bar\s*\{[^}]*display:\s*none")
        self.assertIn(
            'matchMedia("(max-width: 640px)")',
            (REPO_ROOT / "scripts" / "shelf.js").read_text(encoding="utf-8"),
            "the script uses the stylesheet's phone breakpoint",
        )

    def test_library_pages_share_static_content_and_source_urls(self):
        self.assertEqual(self.books.count('<div class="book"'), 199)
        self.assertEqual(self.authors.count('class="author"'), 145)
        self.assertEqual(self.authors.count('href="books.html?author=Jo%20Nesb%C3%B8"'), 1)
        self.assertNotIn("fetch(", self.books + self.authors)
        self.assertNotIn("__BOOK_TOTAL__", self.books)
        self.assertNotIn("__AUTHOR_SECTIONS__", self.authors)
        script = (REPO_ROOT / "scripts" / "shelf.js").read_text(encoding="utf-8")
        self.assertIn('params.get("author")', script)
        self.assertIn("history.replaceState", script)

    def test_local_fonts_have_no_external_dependency(self):
        stylesheet = (REPO_ROOT / "styles" / "fonts.css").read_text(encoding="utf-8")
        self.assertNotIn("https://", stylesheet)
        for name in (
            "index.html", "books.html", "authors.html", "orfeo.html",
            "vellum.html", "vellum-archive.html", "seijaku.html",
        ):
            page = (REPO_ROOT / name).read_text(encoding="utf-8")
            self.assertIn("styles/fonts.css", page, name)
            self.assertNotIn("fonts.googleapis.com", page, name)
            self.assertNotIn("fonts.gstatic.com", page, name)

    def test_orfeo_has_a_keyboard_reachable_scene(self):
        page = (REPO_ROOT / "orfeo.html").read_text(encoding="utf-8")
        self.assertEqual(page.count('<canvas id="orfeo-canvas"'), 1)
        self.assertRegex(page, r'<main\b[^>]*id="scene"[^>]*tabindex="0"')
        self.assertIn("aria-describedby=\"scene-instructions\"", page)
        script = (REPO_ROOT / "scripts" / "orfeo.js").read_text(encoding="utf-8")
        self.assertIn("ENV.coarse", script)
        self.assertIn("1000 / 30", script)
        self.assertIn("ENV.reduced && !world.blooms", script)

    def test_the_library_generator_reads_one_year_list(self):
        script = (REPO_ROOT / "scripts/build_library.py").read_text(encoding="utf-8")
        self.assertIn('root / "books/years.js"', script)
        for name in ("books.html", "authors.html"):
            page = (REPO_ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("fetch(", page)

    def test_the_year_list_matches_the_fragments(self):
        listed = re.findall(r'"(\d{4})"', self.years)
        on_disk = sorted(path.stem for path in (REPO_ROOT / "books").glob("[0-9][0-9][0-9][0-9].html"))
        self.assertEqual(
            sorted(listed), on_disk, "books/years.js and the fragments disagree"
        )

    def test_the_shelf_passes_its_own_check(self):
        result = subprocess.run(
            [sys.executable, "scripts/check_book_data.py", "--strict"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class CoverHeaderTest(unittest.TestCase):
    """The cover size is read from the WebP header, so the header is the contract."""

    def setUp(self):
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        import check_book_data

        self.size_of = check_book_data.webp_size
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def header(self, kind: bytes, payload: bytes) -> Path:
        # Padded past the 30 bytes the reader wants, as any real file is.
        body = b"RIFF" + b"\x00" * 4 + b"WEBP" + kind + b"\x00" * 4 + payload
        path = self.tmp / "cover.webp"
        path.write_bytes(body.ljust(40, b"\x00"))
        return path

    def test_reads_the_three_webp_headers(self):
        vp8x = self.header(
            b"VP8X", b"\x00" * 4 + (359).to_bytes(3, "little") + (539).to_bytes(3, "little")
        )
        self.assertEqual(self.size_of(vp8x), (360, 540))

        bits = 359 | (539 << 14)
        vp8l = self.header(b"VP8L", b"/" + bits.to_bytes(4, "little"))
        self.assertEqual(self.size_of(vp8l), (360, 540))

        vp8 = self.header(
            b"VP8 ",
            b"\x00\x00\x00\x9d\x01\x2a"
            + (360).to_bytes(2, "little")
            + (540).to_bytes(2, "little"),
        )
        self.assertEqual(self.size_of(vp8), (360, 540))

    def test_says_nothing_about_a_file_that_is_not_webp(self):
        path = self.tmp / "cover.webp"
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
        self.assertIsNone(self.size_of(path))

    def test_every_cover_parses(self):
        for cover in sorted((REPO_ROOT / "images" / "books").glob("*.webp")):
            self.assertIsNotNone(self.size_of(cover), f"{cover.name}: unreadable header")


if __name__ == "__main__":
    unittest.main()
