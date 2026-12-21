"""
build.py — Static site generator for seijaku.
Parses misc/haikus.txt from pchaganti.github.io and renders
a pre-built seijaku.html. No client-side JS needed at all.
"""
import html
import re
from datetime import datetime
from pathlib import Path

# --- Configuration ---
# pchaganti.github.io is the host GitHub Pages actually serves; the
# prabhakar.chaganti.net domain 301s to it, so canonicals point here.
SITE_URL = "https://pchaganti.github.io"
SEIJAKU_URL = f"{SITE_URL}/seijaku.html"
SEIJAKU_OG_IMAGE = f"{SITE_URL}/images/og-seijaku.png"
REPO_ROOT = Path(__file__).resolve().parents[1]
HAIKU_FILE = REPO_ROOT / "misc" / "haikus.txt"
OUTPUT_FILE = str(REPO_ROOT / "seijaku.html")
# ---------------------


def parse_haikus(raw_text: str) -> list[dict]:
    """
    Parse the haikus.txt format:

        YYYY-MM-DD HH:MM:SS

        line one
        line two
        line three

        ---

        (next entry...)
    """
    entries = []
    for block in raw_text.split("---"):
        block = block.strip()
        if not block:
            continue

        lines = [l for l in block.splitlines() if l.strip()]
        if len(lines) < 2:
            continue

        # First line is the timestamp; rest are the haiku lines.
        raw_date = lines[0].strip()
        # Strip old millisecond suffix like ",525"
        raw_date = re.sub(r",\d+$", "", raw_date).strip()

        haiku_lines = [l.strip() for l in lines[1:] if l.strip()]
        if not haiku_lines:
            continue

        # Parse the date for display. Build the day number by hand: strftime's
        # %-d is a GNU extension and raises on macOS/Windows.
        date_display = raw_date
        date_iso = ""
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(raw_date, fmt)
                date_display = f"{dt.strftime('%B')} {dt.day}, {dt.year}"
                date_iso = dt.strftime("%Y-%m-%d")
                break
            except ValueError:
                continue

        entries.append({
            "date_raw": raw_date,
            "date_display": date_display,
            "date_iso": date_iso,
            "lines": haiku_lines,
        })

    return entries


def _curl(line: str) -> str:
    """Turn the typewriter apostrophe into a typographic one.

    A haiku carries possessives and contractions ("Cleveland's"); the dumb
    quote reads as a stray mark in the italic display face. An apostrophe
    between or after letters is always closing, so a single rule covers it.
    Double quotes are not used in the corpus, so they are left alone.
    """
    return re.sub(r"(?<=\w)'", "\u2019", line)


def render_haiku_entry(entry: dict) -> str:
    """Render a single haiku as a stanza in the stream."""
    lines_html = "\n".join(
        f'          <span class="poem-line">{html.escape(_curl(line))}</span>'
        for line in entry["lines"]
    )
    datetime_attr = (
        f' datetime="{html.escape(entry["date_iso"])}"'
        if entry.get("date_iso")
        else ""
    )
    return (
        f'        <article class="poem">\n'
        f'          <div class="poem-lines">\n{lines_html}\n          </div>\n'
        f'          <time class="poem-date"{datetime_attr}>{html.escape(entry["date_display"])}</time>\n'
        f"        </article>"
    )

def _footer_date(iso_date: str) -> str:
    """
    Render 2026-12-08 as "haiku dec 8" for the footer line.

    The footer has to hold one line at 320px, and the ISO date plus both links
    measured 328px. Month and day still say the page is current, and the full
    date stays in the time element for machines and for the title tooltip.
    """
    try:
        day = datetime.strptime(iso_date, "%Y-%m-%d")
    except ValueError:
        return iso_date
    return f"haiku {day.strftime('%b').lower()} {day.day}"


def build_html(entries: list[dict]) -> str:
    """Render the complete seijaku.html from parsed entries."""
    if entries:
        entries_html = "\n\n".join(render_haiku_entry(e) for e in entries)
    else:
        entries_html = '        <p class="empty">静寂。 The collection is empty.</p>'

    # Tie the footer to the newest entry, not the clock, so rebuilding an
    # unchanged archive produces an identical file.
    last_haiku = entries[0].get("date_iso") if entries else ""
    # One letterspaced line at 320px, and only about 280px to do it in. The ISO
    # date plus both links measured 328px, and "last haiku" with a short date
    # still came to 289. So the label keeps its noun and a readable date, and
    # the year lives where it belongs: in the time element and in each entry.
    footer = (
        f'<time datetime="{last_haiku}" title="Last haiku">'
        f"{_footer_date(last_haiku)}</time>"
        if last_haiku
        else "seijaku"
    )

    fonts = (
        "https://fonts.googleapis.com/css2?family=Spectral:ital,wght@0,300;1,300"
        "&family=Newsreader:ital,wght@0,300;0,400;0,600;1,300;1,400&display=swap"
    )

    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "  <head>\n"
        '    <meta charset="UTF-8" />\n'
        '    <meta name="viewport" content="width=device-width, initial-scale=1.0" />\n'
        "    <title>Seijaku</title>\n"
        '    <meta name="description" content="A daily haiku, distilled from the news." />\n'
        '    <meta name="author" content="Prabhakar Chaganti" />\n'
        f'    <link rel="canonical" href="{SEIJAKU_URL}" />\n'
        '    <meta property="og:title" content="Seijaku · 静寂" />\n'
        '    <meta property="og:description" content="A daily haiku, distilled from the news." />\n'
        '    <meta property="og:type" content="website" />\n'
        f'    <meta property="og:url" content="{SEIJAKU_URL}" />\n'
        '    <meta property="og:site_name" content="pchaganti" />\n'
        f'    <meta property="og:image" content="{SEIJAKU_OG_IMAGE}" />\n'
        '    <meta property="og:image:width" content="1200" />\n'
        '    <meta property="og:image:height" content="630" />\n'
        '    <meta property="og:image:alt" content="Seijaku 静寂 — a daily haiku" />\n'
        '    <meta name="twitter:card" content="summary_large_image" />\n'
        '    <meta name="theme-color" media="(prefers-color-scheme: light)" content="#fbf9f5" />\n'
        '    <meta name="theme-color" media="(prefers-color-scheme: dark)" content="#121211" />\n'
        '    <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png" />\n'
        '    <link rel="icon" sizes="192x192" href="/images/favicon.png" />\n'
        '    <script type="application/ld+json">\n'
        '      {"@context":"https://schema.org","@type":"CollectionPage","name":"Seijaku · 静寂","description":"A daily haiku, distilled from the news.","url":"' + SEIJAKU_URL + '","inLanguage":"en"}\n'
        "    </script>\n"
        '    <link rel="preconnect" href="https://fonts.googleapis.com" />\n'
        '    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
        f'    <link href="{fonts}" rel="stylesheet" />\n'
        '    <link rel="stylesheet" href="styles/vellum.css?v=1" />\n'
        '    <link rel="stylesheet" href="styles/seijaku.css?v=1" />\n'
        "  </head>\n"
        "  <body>\n"
        '    <main class="poems">\n'
        '      <header class="masthead">\n'
        '        <p class="kanji" lang="ja">静寂</p>\n'
        "        <h1>Seijaku</h1>\n"
        "      </header>\n\n"
        '      <div class="stream">\n'
        + entries_html + "\n"
        "      </div>\n"
        "    </main>\n\n"
        '    <footer class="site-footer">\n'
        f'      {footer}\n'
        '      <span class="sep">·</span>\n'
        f'      <a href="/">pchaganti</a>\n'
        "    </footer>\n"
        "  </body>\n"
        "</html>"
    )

def build(raw_haiku_text: str, output_path: str = OUTPUT_FILE) -> str:
    """
    Parse raw haikus.txt content, render HTML, write to output_path.
    Returns the rendered HTML string.
    """
    entries = parse_haikus(raw_haiku_text)
    rendered = build_html(entries)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(rendered)
    print(f"Built '{output_path}' with {len(entries)} haiku.")
    return rendered


if __name__ == "__main__":
    import sys

    src = sys.argv[1] if len(sys.argv) > 1 else str(HAIKU_FILE)
    try:
        with open(src, encoding="utf-8") as f:
            raw = f.read()
    except FileNotFoundError:
        print(f"File not found: {src}")
        sys.exit(1)
    build(raw, output_path=sys.argv[2] if len(sys.argv) > 2 else OUTPUT_FILE)
