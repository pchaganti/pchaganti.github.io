"""Render the Open Graph share cards for every page.

Each card is a 1200x630 PNG drawn from the same type, palette and breathing
room as the page it advertises. The PNGs are committed, so the daily
workflows never need a browser; re-run this by hand when a page's design or
an essay changes.

Needs Playwright with its Chromium build:

    python scripts/share_cards.py                      # every card
    python scripts/share_cards.py --essays             # only the per-essay cards
    python scripts/share_cards.py --essays --missing   # only the new ones
"""

from __future__ import annotations

import argparse
import base64
import html
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
IMAGES = REPO_ROOT / "images"

# So `python scripts/share_cards.py` can import the generators.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
SHARE = IMAGES / "share"

WIDTH, HEIGHT = 1200, 630

SERIF_FONTS = (
    "https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1"
    "&family=Newsreader:ital,wght@0,300;0,400;0,600;1,300;1,400&display=swap"
)
MONO_FONTS = (
    "https://fonts.googleapis.com/css2?family=Roboto+Mono:wght@400;700&display=swap"
)

SYSTEM_SANS = '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'


def _page(css: str, body: str, fonts: str) -> str:
    """Wrap a card's styles and markup in the shared 1200x630 shell."""
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="{fonts}" rel="stylesheet" />
<style>
  *, *::before, *::after {{ box-sizing: border-box; }}
  html, body {{ margin: 0; width: {WIDTH}px; height: {HEIGHT}px; }}
  body {{ -webkit-font-smoothing: antialiased; overflow: hidden; }}
  {css}
</style></head>
<body>{body}</body></html>"""


# ---------------------------------------------------------------- vellum


def vellum_card() -> str:
    css = f"""
  body {{
    background: #fbf9f5; color: #1b1917;
    font-family: "Newsreader", "Iowan Old Style", Georgia, serif;
    display: flex; flex-direction: column; justify-content: space-between;
    padding: 76px 84px 68px 84px;
  }}
  .label {{
    font-family: {SYSTEM_SANS};
    font-size: 17px; font-weight: 500; letter-spacing: 0.26em;
    text-transform: uppercase; color: #8f3b22;
  }}
  .mid {{ flex: 1; display: flex; flex-direction: column; justify-content: center; }}
  h1 {{
    margin: 0; font-family: "Instrument Serif", "Iowan Old Style", Georgia, serif;
    font-weight: 400; font-size: 208px; line-height: 0.84; letter-spacing: -0.02em;
  }}
  .rule {{ height: 1px; background: #1b1917; margin-top: 34px; }}
  .foot {{
    display: flex; justify-content: space-between; align-items: baseline;
    font-family: {SYSTEM_SANS}; font-size: 16px; font-weight: 500;
    letter-spacing: 0.2em; text-transform: uppercase; color: #726c63;
  }}
  .foot .right {{
    letter-spacing: 0.12em; text-transform: none;
    font-family: "Newsreader", serif; font-style: italic;
  }}"""
    body = """
  <div class="label">One essay a day</div>
  <div class="mid"><h1>Vellum</h1><div class="rule"></div></div>
  <div class="foot"><span>Prabhakar Chaganti</span>
    <span class="right">on people, places, and attention</span></div>"""
    return _page(css, body, SERIF_FONTS)


# --------------------------------------------------------------- seijaku


def seijaku_card() -> str:
    css = """
  body {
    background: #121211; color: #eae6de;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
  }
  .kanji {
    font-family: "Hiragino Mincho ProN", "Yu Mincho", "Noto Serif JP", serif;
    font-size: 232px; line-height: 1; letter-spacing: 0.12em; text-indent: 0.12em;
  }
  .hair { width: 88px; height: 1px; background: #e2a284; margin: 40px 0 30px; }
  h1 {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 17px; font-weight: 500; letter-spacing: 0.52em;
    text-transform: uppercase; text-indent: 0.52em; color: #a49e94;
  }
  .foot {
    position: absolute; bottom: 60px;
    font-family: "Newsreader", "Iowan Old Style", Georgia, serif;
    font-style: italic; font-size: 19px; color: #8b857c;
  }"""
    body = """
  <div class="kanji">静寂</div>
  <div class="hair"></div>
  <h1>Seijaku</h1>
  <div class="foot">a daily haiku</div>"""
    return _page(css, body, SERIF_FONTS)


# ----------------------------------------------------------------- index

# Mirrors the dusted palette in index.html: same hues, held low in chroma so
# the card and the page it previews are the same object.
INDEX_PROJECTS = [
    ("01", "biblio", "#c27b70"),
    ("02", "hub", "#72ac85"),
    ("03", "marcus", "#c9ba87"),
    ("04", "orfeo", "#ca9572"),
    ("05", "seijaku", "#67ada6"),
    ("06", "tabula", "#6f9eb8"),
    ("07", "vellum", "#a59cc9"),
]


def index_card() -> str:
    rows = "".join(
        f'<span class="p" style="color:{colour}"><span class="n">{n}</span>{name}</span>'
        for n, name, colour in INDEX_PROJECTS
    )
    css = f"""
  body {{
    background: #000; color: #f0f0f0;
    font-family: "Roboto Mono", ui-monospace, monospace;
    display: flex; flex-direction: column; justify-content: space-between;
    padding: 76px 84px 68px 84px;
  }}
  .boot {{ margin: 0; font-size: 17px; color: #84898e; }}
  .boot .caret {{
    display: inline-block; width: 9px; height: 19px; margin-left: 8px;
    background: #f0f0f0; vertical-align: -3px;
  }}
  h1 {{
    margin: 0; font-weight: 400;
    font-size: 92px; line-height: 1; letter-spacing: -0.045em;
  }}
  .projets {{ display: flex; flex-wrap: wrap; gap: 12px 34px; font-size: 22px; }}
  .p {{ display: inline-flex; gap: 12px; letter-spacing: -0.01em; }}
  .p .n {{ color: #4a4d52; font-size: 17px; }}"""
    body = f"""
  <p class="boot">$ ls ~/projects --color=auto<span class="caret"></span></p>
  <h1>prabhakar.chaganti</h1>
  <div class="projets">{rows}</div>"""
    return _page(css, body, MONO_FONTS)


# ---------------------------------------------------------------- biblio


def _shelf_covers(limit: int = 4) -> list[str]:
    """The first few covers of the newest year, as data URIs.

    The page has no base URL inside set_content, so the images travel with the
    markup rather than being fetched.
    """
    fragments = sorted(
        f for f in (REPO_ROOT / "books").glob("*.html") if f.stem.isdigit()
    )
    if not fragments:
        return []
    newest = fragments[-1]
    names = re.findall(r'src="\.\./images/books/([^"]+)"', newest.read_text(encoding="utf-8"))
    covers = []
    for name in names[:limit]:
        path = IMAGES / "books" / name
        if path.is_file():
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            covers.append(f'<img class="cover" src="data:image/webp;base64,{data}" alt="" />')
    return covers


def biblio_card() -> str:
    covers = "".join(_shelf_covers())
    books = sum(
        fragment.read_text(encoding="utf-8").count('class="book"')
        for fragment in (REPO_ROOT / "books").glob("*.html")
    )
    css = f"""
  body {{
    background: #fbf9f5; color: #1b1917;
    font-family: "Newsreader", "Iowan Old Style", Georgia, serif;
    display: flex; flex-direction: column; justify-content: space-between;
    padding: 76px 84px 68px 84px;
  }}
  .label {{
    font-family: {SYSTEM_SANS};
    font-size: 17px; font-weight: 500; letter-spacing: 0.26em;
    text-transform: uppercase; color: #8f3b22;
  }}
  .mid {{ flex: 1; display: flex; align-items: center; justify-content: space-between; gap: 56px; }}
  .left {{ display: flex; flex-direction: column; }}
  h1 {{
    margin: 0; font-family: "Instrument Serif", "Iowan Old Style", Georgia, serif;
    font-weight: 400; font-size: 190px; line-height: 0.84; letter-spacing: -0.02em;
  }}
  .rule {{ height: 1px; background: #1b1917; margin-top: 28px; }}
  .sub {{
    margin: 17px 0 0; font-style: italic; font-size: 23px; color: #6b665e;
  }}
  .covers {{ display: flex; gap: 14px; align-items: center; }}
  .cover {{
    width: 100px; height: 150px; object-fit: cover; border-radius: 1px;
    box-shadow: 0 1px 1px rgba(0,0,0,0.08), 0 16px 28px -20px rgba(0,0,0,0.55);
  }}
  .foot {{
    display: flex; justify-content: space-between; align-items: baseline;
    padding-top: 22px; border-top: 1px solid #e7e2d8;
    font-family: {SYSTEM_SANS}; font-size: 16px; font-weight: 500;
    letter-spacing: 0.2em; text-transform: uppercase; color: #726c63;
  }}
  .foot .right {{ letter-spacing: 0.06em; text-transform: lowercase;
    font-family: "Newsreader", serif; font-style: italic; font-size: 19px; }}"""
    body = f"""
  <div class="label">Reading log</div>
  <div class="mid">
    <div class="left">
      <h1>Biblio</h1>
      <div class="rule"></div>
      <p class="sub">every book, year by year</p>
    </div>
    <div class="covers">{covers}</div>
  </div>
  <div class="foot"><span>{books} books</span><span class="right">pchaganti.github.io</span></div>"""
    return _page(css, body, SERIF_FONTS)


# --------------------------------------------------------------- authors

# No counts on this card: the shelf grows whenever a book is added, and a
# number baked into a PNG would be stale the next morning. The rail is the
# page's own A to Z, reduced to a line.
AUTHOR_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWYZ"


def authors_card() -> str:
    rail = "".join(f"<span>{letter}</span>" for letter in AUTHOR_LETTERS)
    css = f"""
  body {{
    background: #fbf9f5; color: #1b1917;
    font-family: "Newsreader", "Iowan Old Style", Georgia, serif;
    display: flex; flex-direction: column; justify-content: space-between;
    padding: 76px 84px 68px 84px;
  }}
  .label {{
    font-family: {SYSTEM_SANS};
    font-size: 17px; font-weight: 500; letter-spacing: 0.26em;
    text-transform: uppercase; color: #8f3b22;
  }}
  .mid {{ flex: 1; display: flex; flex-direction: column; justify-content: center; }}
  h1 {{
    margin: 0; font-family: "Instrument Serif", "Iowan Old Style", Georgia, serif;
    font-weight: 400; font-size: 190px; line-height: 0.84; letter-spacing: -0.02em;
  }}
  .rule {{ height: 1px; background: #1b1917; margin-top: 28px; }}
  .sub {{ margin: 17px 0 0; font-style: italic; font-size: 23px; color: #6b665e; }}
  .rail {{
    display: flex; justify-content: space-between;
    margin: 34px 0 26px;
    font-family: {SYSTEM_SANS}; font-size: 17px; font-weight: 500;
    letter-spacing: 0.08em; color: #b3aca2;
  }}
  .foot {{
    display: flex; justify-content: space-between; align-items: baseline;
    padding-top: 22px; border-top: 1px solid #e7e2d8;
    font-family: {SYSTEM_SANS}; font-size: 16px; font-weight: 500;
    letter-spacing: 0.2em; text-transform: uppercase; color: #726c63;
  }}
  .foot .right {{ letter-spacing: 0.06em; text-transform: lowercase;
    font-family: "Newsreader", serif; font-style: italic; font-size: 19px; }}"""
    body = f"""
  <div class="label">Reading log</div>
  <div class="mid">
    <h1>Authors</h1>
    <div class="rule"></div>
    <p class="sub">every writer on the shelf, filed by surname</p>
  </div>
  <div class="rail">{rail}</div>
  <div class="foot"><span>Biblio</span>
    <span class="right">pchaganti.github.io/authors</span></div>"""
    return _page(css, body, SERIF_FONTS)


# ----------------------------------------------------------------- orfeo


def orfeo_card() -> str:
    css = f"""
  body {{
    background: #121211; color: #eae6de;
    font-family: "Newsreader", "Iowan Old Style", Georgia, serif;
    display: flex; flex-direction: column; position: relative; overflow: hidden;
  }}
  .mark {{
    position: absolute; top: 74px; left: 84px;
    font-family: {SYSTEM_SANS}; font-size: 17px; font-weight: 500;
    letter-spacing: 0.26em; text-transform: uppercase; color: #8b857c;
  }}
  .mark .sep {{ color: #4a4640; margin: 0 0.5em; }}
  .stage {{
    position: relative; flex: 1; display: flex; flex-direction: column;
    align-items: center; justify-content: center;
  }}
  .bloom {{ position: absolute; border-radius: 50%; filter: blur(0.5px); }}
  .b1 {{
    width: 760px; height: 760px; left: 50%; top: 50%; transform: translate(-50%, -50%);
    background: radial-gradient(circle, rgba(226,162,132,0.16) 0%, rgba(226,162,132,0) 66%);
  }}
  .b2 {{
    width: 900px; height: 900px; left: 50%; top: 50%; transform: translate(-50%, -50%);
    background: radial-gradient(circle, rgba(234,230,222,0.07) 0%, rgba(234,230,222,0) 70%);
  }}
  .b3 {{
    width: 420px; height: 420px; left: 90px; bottom: -150px;
    background: radial-gradient(circle, rgba(120,190,210,0.14) 0%, rgba(120,190,210,0) 70%);
  }}
  .ring {{
    position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%);
    border-radius: 50%;
  }}
  .r1 {{ width: 430px; height: 430px; border: 1px solid rgba(226,162,132,0.55); }}
  .r2 {{ width: 560px; height: 560px; border: 1px solid rgba(234,230,222,0.10); }}
  .text {{ position: relative; text-align: center; }}
  h1 {{
    margin: 0; font-family: "Instrument Serif", "Iowan Old Style", Georgia, serif;
    font-weight: 400; font-size: 150px; line-height: 0.9; letter-spacing: -0.02em;
  }}
  .rule {{ width: 64px; height: 1px; background: #e2a284; margin: 30px auto 24px; }}
  .hint {{
    margin: 0; font-family: "Newsreader", serif; font-style: italic;
    font-size: 25px; color: #a49e94;
  }}"""
    body = """
  <div class="mark">pchaganti<span class="sep">|</span>orfeo</div>
  <div class="stage">
    <div class="bloom b1"></div><div class="bloom b2"></div><div class="bloom b3"></div>
    <div class="ring r2"></div><div class="ring r1"></div>
    <div class="text">
      <h1>Orfeo</h1>
      <div class="rule"></div>
      <p class="hint">tap or click to open a bloom</p>
    </div>
  </div>"""
    return _page(css, body, SERIF_FONTS)


VELLUM_FONTS = ("Instrument Serif", "Newsreader")

SECTION_CARDS = [
    ("og-vellum.png", vellum_card, VELLUM_FONTS),
    ("og-seijaku.png", seijaku_card, ("Newsreader",)),
    ("og-index.png", index_card, ("Roboto Mono",)),
    ("og-biblio.png", biblio_card, VELLUM_FONTS),
    ("og-authors.png", authors_card, VELLUM_FONTS),
    ("og-orfeo.png", orfeo_card, VELLUM_FONTS),
]


# ----------------------------------------------------------------- essay


def essay_card(post) -> str:
    """One card per essay: its topic and date, then the title, then the rule."""
    css = f"""
  body {{
    background: #fbf9f5; color: #1b1917;
    font-family: "Newsreader", "Iowan Old Style", Georgia, serif;
    display: flex; flex-direction: column; justify-content: space-between;
    padding: 76px 84px 68px 84px;
  }}
  .meta {{
    font-family: {SYSTEM_SANS}; font-size: 16px; font-weight: 500;
    letter-spacing: 0.22em; text-transform: uppercase; color: #726c63;
  }}
  .meta .topic {{ color: #8f3b22; }}
  .meta .sep {{ margin: 0 0.7em; color: #b9b2a7; }}
  .fit {{ flex: 1; display: flex; align-items: center; overflow: hidden; }}
  h2 {{
    margin: 0; max-width: 1010px;
    font-family: "Instrument Serif", "Iowan Old Style", Georgia, serif;
    font-weight: 400; font-size: 96px; line-height: 1.04;
    letter-spacing: -0.012em;
  }}
  .rule {{ height: 1px; background: #1b1917; }}
  .foot {{
    display: flex; justify-content: space-between; align-items: baseline;
    margin-top: 30px;
    font-family: {SYSTEM_SANS}; font-size: 15px; font-weight: 500;
    letter-spacing: 0.2em; text-transform: uppercase; color: #726c63;
  }}
  .foot .right {{ letter-spacing: 0.1em; text-transform: none; font-style: italic;
    font-family: "Newsreader", serif; }}"""
    body = f"""
  <div class="meta"><span class="topic">{html.escape(post["topic"])}</span>
    <span class="sep">·</span>{html.escape(post["timestamp"])}</div>
  <div class="fit"><h2>{html.escape(post["title"])}</h2></div>
  <div><div class="rule"></div>
    <div class="foot"><span>Vellum</span>
      <span class="right">pchaganti.github.io/vellum</span></div></div>"""
    return _page(css, body, SERIF_FONTS)


# Shrinks a headline until it fits the space between the label and the rule,
# so a long title never collides with either.
FIT_SCRIPT = """
() => {
  const box = document.querySelector('.fit');
  const head = box && box.querySelector('h2');
  if (!head) return;
  let size = 96;
  head.style.fontSize = size + 'px';
  while (head.getBoundingClientRect().height > box.clientHeight - 8 && size > 38) {
    size -= 2;
    head.style.fontSize = size + 'px';
  }
}
"""


# A card drawn in Georgia instead of Instrument Serif is still 1200x630, so
# nothing downstream would notice. Ask the browser which faces actually loaded
# and refuse to write a card that fell back.
FONT_SCRIPT = """
(families) => {
  const loaded = new Set(
    [...document.fonts]
      .filter(face => face.status === 'loaded')
      .map(face => face.family.replace(/["']/g, ''))
  );
  return families.filter(name => !loaded.has(name));
}
"""


def _render(page, markup: str, target: Path, families: tuple[str, ...]) -> None:
    page.set_content(markup, wait_until="load")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(600)

    missing = page.evaluate(FONT_SCRIPT, list(families))
    if missing:
        raise SystemExit(
            f"{target.name}: {', '.join(missing)} did not load, so the card "
            "would be drawn in a fallback face. Check the network and re-run."
        )

    page.evaluate(FIT_SCRIPT)
    page.wait_for_timeout(80)
    target.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(target))
    try:
        shown = target.relative_to(REPO_ROOT)
    except ValueError:
        shown = target  # a preview rendered outside the repo
    print(f"wrote {shown}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--essays",
        action="store_true",
        help="render only the per-essay cards into images/share/",
    )
    parser.add_argument(
        "--missing",
        action="store_true",
        help="skip cards that already exist (what the daily workflow uses)",
    )
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(
            "Playwright is not installed. Run: pip install playwright && playwright install chromium",
            file=sys.stderr,
        )
        return 2

    # Imported here so the section cards render without vellum's dependencies.
    from vellum.build import get_post_data

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1
        )

        if not args.essays:
            for name, builder, families in SECTION_CARDS:
                if args.missing and (IMAGES / name).exists():
                    continue
                _render(page, builder(), IMAGES / name, families)

        for post in get_post_data():
            stem = Path(post["essay_url"]).stem
            target = SHARE / f"{stem}.png"
            if args.missing and target.exists():
                continue
            _render(page, essay_card(post), target, VELLUM_FONTS)

        browser.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
