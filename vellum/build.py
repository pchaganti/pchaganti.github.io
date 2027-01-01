"""Render vellum.html, essays/*.html, vellum-archive.html and feed.xml."""
import html
import json
import re
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

from markdown_it import MarkdownIt

# --- Configuration ---
SITE_URL = "https://pchaganti.github.io"
SITE_NAME = "Vellum"
SITE_DESCRIPTION = (
    "Simple words arranged, One door opens to a room, The vellum holds its breath."
)
REPO_ROOT = Path(__file__).resolve().parents[1]
POSTS_DIR = REPO_ROOT / "posts"
TEMPLATE_FILE = Path(__file__).resolve().parent / "template.html"
OUTPUT_FILE = REPO_ROOT / "vellum.html"
ARCHIVE_FILE = REPO_ROOT / "vellum-archive.html"
ESSAYS_DIR = REPO_ROOT / "essays"
SHARE_DIR = REPO_ROOT / "images" / "share"
FEED_FILE = REPO_ROOT / "feed.xml"
SITEMAP_FILE = REPO_ROOT / "sitemap.xml"

# The index is a list of links, so each entry is cheap. Everything older is one
# click away in vellum-archive.html.
MAX_POSTS = 20
FEED_ITEMS = 30
# -------------------

POST_FILENAME = re.compile(r"(.+?)_(\d{8}T\d{6})\.md$")
# Both page families use one set of faces; the same paths also work on essays.
FONT_HEAD = """<link rel="preload" href="{prefix}fonts/newsreader-latin-normal.woff2" as="font" type="font/woff2" crossorigin />
    <link rel="preload" href="{prefix}fonts/instrument-serif-latin-regular.woff2" as="font" type="font/woff2" crossorigin />
    <link rel="stylesheet" href="{prefix}styles/fonts.css?v=1" />"""
FONT_HEAD_ESSAY = FONT_HEAD.format(prefix="../")
FONT_HEAD = FONT_HEAD.format(prefix="")
# Preload text and display faces; the stylesheet discovers italics as used.
# typographer turns straight quotes into curly ones and -- / ... into en-dash
# and ellipsis, so essays read with real punctuation. The plain-text excerpts
# and descriptions decode the resulting entities through html.unescape.
md = MarkdownIt("commonmark", {"typographer": True})
md.enable(["smartquotes", "replacements"])


def _shorten(text: str, limit: int) -> str:
    """Cut at a sentence end when one falls late enough, else at a word.

    A preview that stops mid-clause reads as broken, so a whole sentence is
    worth running a little past the limit: the search reaches to 1.4x and only
    settles for an ellipsis when no sentence ends in the last 40%.
    """
    window = text[: round(limit * 1.4)]
    floor = limit * 0.6
    for found in re.finditer(r'[.!?](?=\s)|[.!?]["”]', window):
        if found.start() >= floor:
            return window[: found.start() + 1]
    trimmed = window.rstrip()
    if trimmed.endswith((".", "!", "?")) and len(trimmed) - 1 >= floor:
        return trimmed
    return text[:limit].rsplit(" ", 1)[0] + "…"


def _plain(markup: str, limit: int | None = None) -> str:
    """Strip tags/entities from rendered HTML and collapse whitespace."""
    text = re.sub(r"<[^>]+>", "", markup)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = _shorten(text, limit)
    return text


def _stem(filename: str) -> str:
    return filename[:-3]


# "The [noun] That …", "The [noun] of …" and "The [noun] and …" were the
# model's default shape (5 of the first 8 essays). Drop the article only in
# those frames. A real name keeps it: "The Horses of St. Mark's" and
# "The Louvre" are the topic itself, not a template.
def _drop_template_article(title: str) -> str:
    match = re.match(r"(?i)^(the|a|an)\s+(.+)", title)
    if not match:
        return title
    rest = match.group(2).strip()
    words = rest.split()
    if len(words) < 3:
        return title
    # A saint's name means the article belongs to a real work, not a frame.
    if any(w.lower().strip("'.,") == "st" for w in words):
        return title
    second = words[1].lower().strip(",.;:")
    if second in {"that", "of", "and"}:
        return rest[:1].upper() + rest[1:]
    return title


def _write_if_changed(path: Path, text: str) -> bool:
    """Write only when the content differs, so unchanged pages never churn."""
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def parse_post_file(filename, filepath):
    """Parse one markdown post into metadata plus rendered HTML."""
    match = POST_FILENAME.match(filename)
    if not match:
        return None

    raw_topic, iso_ts = match.groups()
    # Topics come from the filename ("Library_of_babel"), where a stray
    # lowercase word leaks into the RSS <title>, which is not CSS-uppercased
    # like the on-page eyebrow. Capitalise each word so the feed reads right,
    # but leave the small joining words ("of", "the") lowercase unless they
    # lead; words already capitalised ("Quantum Computing") are untouched.
    _MINOR = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of",
              "on", "or", "the", "to", "with"}
    _words = raw_topic.replace("_", " ").split(" ")
    topic = " ".join(
        w if (w and w[0].isupper()) or (i and w.lower() in _MINOR)
        else (w[:1].upper() + w[1:] if w else w)
        for i, w in enumerate(_words)
    )
    try:
        post_time = datetime.strptime(iso_ts, "%Y%m%dT%H%M%S")
    except ValueError:
        return None

    raw_content = Path(filepath).read_text(encoding="utf-8").strip()
    if not raw_content or raw_content.startswith("Okay, please provide"):
        return None

    tokens = md.parse(raw_content)

    # 1. Title = first h1/h2.
    title = ""
    i = 0
    while i < len(tokens):
        if tokens[i].type == "heading_open" and tokens[i].tag in ("h1", "h2"):
            if i + 1 < len(tokens) and tokens[i + 1].type == "inline":
                title = tokens[i + 1].content.strip()
            while i < len(tokens) and tokens[i].type != "heading_close":
                i += 1
            i += 1
            break
        i += 1

    # 2. Excerpt = the first paragraph after the title.
    excerpt_html = ""
    while i < len(tokens):
        if tokens[i].type == "paragraph_open":
            para = []
            while i < len(tokens) and tokens[i].type != "paragraph_close":
                para.append(tokens[i])
                i += 1
            if i < len(tokens):
                para.append(tokens[i])
                i += 1
            excerpt_html = md.renderer.render(para, md.options, {}).strip()
            break
        i += 1

    body_html = md.renderer.render(tokens[i:], md.options, {}).strip()
    if not excerpt_html:
        excerpt_html = f"<p>{html.escape(_plain(body_html, 240))}</p>"

    word_count = len(raw_content.split())
    reading_time = f"{max(1, round(word_count / 200))} min read"

    # "Topic: subtitle" titles read better as just the subtitle.
    display_title = title.split(":", 1)[1].strip() if ":" in title else title
    display_title = display_title or title or topic
    display_title = _drop_template_article(display_title)

    return {
        "filename": filename,
        "id": f"post-{filename[:-3]}",
        "topic": topic,
        "title": display_title,
        "full_title": title,
        "timestamp": f"{post_time.strftime('%B')} {post_time.day}, {post_time.year}",
        "iso_date": post_time.strftime("%Y-%m-%d"),
        "iso_timestamp": iso_ts,
        "datetime": post_time,
        "reading_time": reading_time,
        "excerpt_html": excerpt_html,
        "body_html": body_html,
        "raw_content": raw_content,
        "essay_url": f"essays/{_stem(filename)}.html",
    }


def get_post_data():
    """Return all posts, newest first."""
    if not POSTS_DIR.is_dir():
        print(f"Error: directory '{POSTS_DIR}' not found.")
        return []

    posts = []
    for path in sorted(POSTS_DIR.glob("*.md")):
        post = parse_post_file(path.name, path)
        if post:
            posts.append(post)

    posts.sort(key=lambda p: p["iso_timestamp"], reverse=True)
    print(f"Found and parsed {len(posts)} markdown files.")
    return posts


def render_post_card(post, number):
    """Render one essay as a numbered row of the index."""
    excerpt = _plain(post["excerpt_html"], 210)

    return f"""      <li class="entry">
        <a class="entry-link" href="{post['essay_url']}">
          <span class="entry-num" aria-hidden="true">{number:02d}</span>
          <span class="entry-body">
            <span class="entry-meta"><span class="entry-topic">{html.escape(post['topic'])}</span><span class="sep">·</span><time datetime="{post['iso_date']}">{html.escape(post['timestamp'])}</time><span class="sep">·</span><span>{html.escape(post['reading_time'])}</span></span>
            <h2 class="entry-title">{html.escape(post['title'])}</h2>
            <p class="entry-excerpt">{html.escape(excerpt)}</p>
          </span>
        </a>
      </li>"""

def render_essay_page(post, newer, older):
    """Render one essay as a standalone page."""
    canonical = f"{SITE_URL}/{post['essay_url']}"
    description = _plain(post["excerpt_html"], 160) or post["title"]
    article = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": post["title"],
        "datePublished": post["iso_date"],
        "author": {"@type": "Person", "name": "Prabhakar Chaganti"},
        "mainEntityOfPage": canonical,
    }
    ld_json = json.dumps(article, ensure_ascii=False).replace("</", "<\\/")

    # scripts/share_cards.py gives each essay its own card; until one exists the
    # section card stands in, so an essay is never published without a preview.
    card = SHARE_DIR / f"{Path(post['essay_url']).stem}.png"
    og_image = (
        f"{SITE_URL}/images/share/{card.name}"
        if card.exists()
        else f"{SITE_URL}/images/og-vellum.png"
    )

    def nav_link(target, label, css_class):
        if not target:
            return ""
        # Neighbours sit beside this page, so link by filename: essay_url is
        # relative to the site root and would resolve inside essays/essays/.
        href = Path(target["essay_url"]).name
        return (
            f'      <a class="{css_class}" href="{href}">'
            f'<span class="label">{label}</span>'
            f'<span class="title">{html.escape(target["title"])}</span></a>'
        )

    links = "\n".join(
        filter(None, [nav_link(older, "Older", "prev"), nav_link(newer, "Newer", "next")])
    )
    # Labelled so the two landmarks on an essay page stay apart in a screen
    # reader's landmark list: the top bar is "Vellum", this one is the
    # older/newer pair.
    nav_block = (
        f'\n  <nav class="essay-nav" aria-label="Adjacent essays">\n{links}\n  </nav>'
        if links
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{html.escape(post['title'])}</title>
    <meta name="description" content="{html.escape(description)}" />
    <meta name="author" content="Prabhakar Chaganti" />
    <link rel="canonical" href="{canonical}" />
    <meta property="og:title" content="{html.escape(post['title'])}" />
    <meta property="og:description" content="{html.escape(description)}" />
    <meta property="og:type" content="article" />
    <meta property="og:url" content="{canonical}" />
    <meta property="og:site_name" content="pchaganti" />
    <meta property="article:published_time" content="{post['iso_date']}" />
    <meta property="og:image" content="{og_image}" />
    <meta property="og:image:width" content="1200" />
    <meta property="og:image:height" content="630" />
    <meta property="og:image:alt" content="{html.escape(post['title'])}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="theme-color" media="(prefers-color-scheme: light)" content="#fbf9f5" />
    <meta name="theme-color" media="(prefers-color-scheme: dark)" content="#121211" />
    <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png" />
    <link rel="icon" sizes="192x192" href="/images/favicon.png" />
    <link rel="alternate" type="application/rss+xml" title="Vellum" href="../feed.xml" />
    {FONT_HEAD_ESSAY}
    <link rel="stylesheet" href="../styles/vellum.css?v=2" />
    <script type="application/ld+json">
      {ld_json}
    </script>
  </head>
  <body class="reading">
    <header class="topbar">
      <div class="topbar-inner">
        <a class="mark" href="../vellum.html">pchaganti<span class="sep">|</span>vellum</a>
        <nav class="topnav" aria-label="Vellum">
          <a href="../vellum-archive.html">archive</a>
          <a href="../feed.xml">rss</a>
        </nav>
      </div>
    </header>

    <main class="essay">
      <p class="eyebrow">{html.escape(post['topic'])}</p>
      <h1 class="essay-title">{html.escape(post['title'])}</h1>
      <p class="essay-meta">
        <time datetime="{post['iso_date']}">{html.escape(post['timestamp'])}</time>
        <span class="sep">·</span>
        <span>{html.escape(post['reading_time'])}</span>
      </p>

      <div class="essay-body">
        {post['excerpt_html']}
        {post['body_html']}
      </div>
    </main>{nav_block}

    <footer class="site-footer">
      <a href="../vellum.html">latest</a>
      <span class="sep">·</span>
      <a href="../vellum-archive.html">all essays</a>
      <span class="sep">·</span>
      <a href="../">pchaganti</a>
    </footer>
  </body>
</html>"""

def build_essays(posts):
    """Write one page per essay, skipping pages whose content is unchanged."""
    written = 0
    for index, post in enumerate(posts):
        newer = posts[index - 1] if index > 0 else None
        older = posts[index + 1] if index + 1 < len(posts) else None
        page = render_essay_page(post, newer, older)
        target = ESSAYS_DIR / f"{_stem(post['filename'])}.html"
        if _write_if_changed(target, page):
            written += 1
    print(f"Wrote {written} of {len(posts)} essay pages to '{ESSAYS_DIR}'.")


def build_feed(posts, output_feed=FEED_FILE):
    """Write an RSS 2.0 feed: newest items, summary-only descriptions."""
    items = []
    for post in posts[:FEED_ITEMS]:
        link = f"{SITE_URL}/{post['essay_url']}"
        summary = _plain(post["excerpt_html"], 400) or post["title"]
        pub_date = format_datetime(post["datetime"].replace(tzinfo=timezone.utc))
        items.append(
            f"    <item>\n"
            f"      <title>{html.escape(post['topic'] + ' — ' + post['title'])}</title>\n"
            f"      <link>{html.escape(link)}</link>\n"
            f"      <guid isPermaLink=\"false\">{html.escape(post['id'])}</guid>\n"
            f"      <pubDate>{pub_date}</pubDate>\n"
            f"      <description>{html.escape(summary)}</description>\n"
            f"    </item>"
        )

    items_block = "\n" + "\n".join(items) if items else ""
    # Tie the build date to the content, not the clock: the feed then only
    # changes when a new essay lands. An empty feed omits it entirely, so
    # rebuilding the empty state stays byte-identical.
    last_build = (
        "    <lastBuildDate>"
        + format_datetime(posts[0]["datetime"].replace(tzinfo=timezone.utc))
        + "</lastBuildDate>\n"
        if posts
        else ""
    )
    feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{SITE_NAME}</title>
    <link>{SITE_URL}/vellum.html</link>
    <atom:link href="{SITE_URL}/feed.xml" rel="self" type="application/rss+xml" />
    <description>{html.escape(SITE_DESCRIPTION)}</description>
    <language>en-us</language>
    {last_build}{items_block}
  </channel>
</rss>"""

    _write_if_changed(Path(output_feed), feed)
    print(f"Wrote '{output_feed}' with {len(items)} items.")


def build_archive(posts, output_archive=ARCHIVE_FILE):
    """Write a compact index of every post, grouped by year."""
    by_year = {}
    for post in posts:
        by_year.setdefault(post["datetime"].year, []).append(post)

    # Ordinals count from the newest essay, so a row keeps the same number on
    # the index and in the archive.
    ranks = {post["essay_url"]: number for number, post in enumerate(posts, 1)}

    sections = []
    for year in sorted(by_year, reverse=True):
        rows = []
        for post in by_year[year]:
            rows.append(
                f'          <li class="a-entry">\n'
                f'            <a class="a-link" href="{post["essay_url"]}">\n'
                f'              <span class="a-num" aria-hidden="true">{ranks[post["essay_url"]]:02d}</span>\n'
                f'              <span class="a-body">\n'
                f'                <span class="a-meta"><span class="a-topic">{html.escape(post["topic"])}</span><span class="sep">·</span><time datetime="{post["iso_date"]}">{html.escape(post["timestamp"])}</time></span>\n'
                f'                <span class="a-title">{html.escape(post["title"])}</span>\n'
                f'              </span>\n'
                f'            </a>\n'
                f"          </li>"
            )
        sections.append(
            f'      <section>\n        <h2>{year} <span class="a-count">{len(by_year[year])}</span></h2>\n'
            f"        <ul>\n" + "\n".join(rows) + "\n        </ul>\n      </section>"
        )

    body = (
        "\n".join(sections)
        or '      <p class="empty">Nothing bound yet. The first essay will open the ledger.</p>'
    )

    page = f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Archive</title>
    <meta name="description" content="Every Vellum essay, newest first." />
    <link rel="canonical" href="{SITE_URL}/vellum-archive.html" />
    <meta property="og:title" content="Archive · Vellum" />
    <meta property="og:description" content="Every Vellum essay, newest first." />
    <meta property="og:type" content="website" />
    <meta property="og:url" content="{SITE_URL}/vellum-archive.html" />
    <meta property="og:site_name" content="pchaganti" />
    <meta property="og:image" content="{SITE_URL}/images/og-vellum.png" />
    <meta property="og:image:width" content="1200" />
    <meta property="og:image:height" content="630" />
    <meta property="og:image:alt" content="Vellum — essays by Prabhakar Chaganti" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="theme-color" media="(prefers-color-scheme: light)" content="#fbf9f5" />
    <meta name="theme-color" media="(prefers-color-scheme: dark)" content="#121211" />
    <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png" />
    <link rel="icon" sizes="192x192" href="/images/favicon.png" />
    <link rel="alternate" type="application/rss+xml" title="Vellum" href="feed.xml" />
    {FONT_HEAD}
    <link rel="stylesheet" href="styles/vellum.css?v=2" />
  </head>
  <body>
    <header class="topbar">
      <div class="topbar-inner">
        <a class="mark" href="vellum.html">pchaganti<span class="sep">|</span>vellum</a>
        <nav class="topnav" aria-label="Vellum">
          <a href="vellum.html">latest</a>
          <a href="feed.xml">rss</a>
        </nav>
      </div>
    </header>

    <main class="archive">
      <header class="masthead masthead-archive">
        <h1>Archive</h1>
        <p class="mast-meta"><span class="count">{len(posts)} essay{"" if len(posts) == 1 else "s"}</span></p>
      </header>

{body}
    </main>

    <footer class="site-footer">
      <a href="vellum.html">latest</a>
      <span class="sep">·</span>
      <a href="feed.xml">rss</a>
      <span class="sep">·</span>
      <a href="/">pchaganti</a>
    </footer>
  </body>
</html>"""

    _write_if_changed(Path(output_archive), page)
    print(f"Wrote '{output_archive}' with {len(posts)} entries.")

def build_sitemap(posts, output_sitemap=SITEMAP_FILE):
    """List every page of the site for crawlers.

    Only the pages this build owns carry a lastmod: an essay knows its own
    date, and the two Vellum pages change whenever an essay lands. The rest
    are written or dated elsewhere, and a wrong lastmod is worse than none.
    """
    newest = posts[0]["iso_date"] if posts else ""
    urls = [
        (f"{SITE_URL}/vellum.html", newest),
        (f"{SITE_URL}/vellum-archive.html", newest),
        (f"{SITE_URL}/", ""),
        (f"{SITE_URL}/seijaku.html", ""),
        (f"{SITE_URL}/books.html", ""),
        (f"{SITE_URL}/authors.html", ""),
        (f"{SITE_URL}/orfeo.html", ""),
    ]
    urls += [(f"{SITE_URL}/{post['essay_url']}", post["iso_date"]) for post in posts]

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc, lastmod in urls:
        location = f"<loc>{html.escape(loc)}</loc>"
        stamp = f"<lastmod>{lastmod}</lastmod>" if lastmod else ""
        lines.append(f"  <url>{location}{stamp}</url>")
    lines.append("</urlset>")

    _write_if_changed(Path(output_sitemap), "\n".join(lines) + "\n")
    print(f"Wrote '{output_sitemap}' with {len(urls)} URLs.")


def build_html(posts):
    """Render the newest posts into the template and write vellum.html."""
    template = TEMPLATE_FILE.read_text(encoding="utf-8")
    recent = posts[:MAX_POSTS]

    entries_html = "\n".join(
        render_post_card(p, i) for i, p in enumerate(recent, 1)
    )
    if not entries_html:
        entries_html = (
            '<li class="entry entry-empty">'
            "The vellum holds its breath. A first essay will appear shortly."
            "</li>"
        )

    # Only point at the archive when the index is holding some back. The
    # wrapper goes with the link, so an index that fits emits no empty block.
    archive_link = (
        f'<p class="more"><a class="more-link" href="vellum-archive.html">'
        f"All {len(posts)} essays &#8594;</a></p>"
        if len(posts) > len(recent)
        else ""
    )
    count_label = f"{len(posts)} essay" + ("s" if len(posts) != 1 else "")

    output = (
        template.replace("<!-- __COUNT_LABEL__ -->", count_label)
        .replace("<!-- __ARCHIVE_LINK__ -->", archive_link)
        .replace("<!-- __POSTS_HTML__ -->", entries_html)
    )
    _write_if_changed(OUTPUT_FILE, output)
    print(f"Wrote '{OUTPUT_FILE}' with {len(recent)} rendered posts.")

    build_essays(posts)
    build_archive(posts)
    build_feed(posts)
    build_sitemap(posts)

if __name__ == "__main__":
    build_html(get_post_data())