#!/usr/bin/env python3
"""Bake the shelf and its alphabetical index from the annual book fragments.

The browser receives a complete, readable library. JavaScript adds filters;
it does not fetch the only copy of the collection or build the author index.
Only the standard library is needed. Templates and fragments are the inputs;
books.html and authors.html are deterministic outputs.
"""
from __future__ import annotations

import html
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[1]
BOOK = re.compile(
    r'<div class="book"\s+data-title="(?P<title>[^"]*)"\s+'
    r'data-author="(?P<author>[^"]*)"\s*>\s*'
    r'<img\b[^>]*?/>', re.S
)
PARTICLES = {"le", "la", "van", "von", "de", "der", "den", "del", "di", "da", "dos", "du", "st"}


def surname_of(author: str) -> str:
    """Match window.biblioSurnameOf, so initial letters cannot drift."""
    primary = re.split(r"\s+(?:and|with)\s+", author)[0].strip()
    words = primary.split()
    if len(words) > 1 and words[-2].lower().replace(".", "") in PARTICLES:
        return f"{words[-2]} {words[-1]}"
    return words[-1] if words else ""


def fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text).casefold().translate(
        str.maketrans({"ø": "o", "æ": "ae", "œ": "oe", "ð": "d", "đ": "d", "ħ": "h", "ł": "l"})
    )


def read_years(root: Path) -> list[str]:
    years_path = root / "books/years.js"
    raw = years_path.read_text(encoding="utf-8")
    _, value = raw.split("=", 1)
    return json.loads(value.strip().rstrip(";"))


def shelf_markup(years: list[str], entries: list[tuple[str, str, str]], root: Path) -> str:
    sections = []
    for year in years:
        fragment = (root / f"books/{year}.html").read_text(encoding="utf-8").strip()
        books = list(BOOK.finditer(fragment))
        # The strict data check supplies a clearer diagnosis for malformed
        # entries; its count must equal the count given to the baked shelf.
        declared = len(re.findall(r'<div class="book"', fragment))
        if declared != len(books):
            raise ValueError(f"books/{year}.html: invalid or incomplete book markup")
        entries.extend((year, html.unescape(m["author"]), html.unescape(m["title"])) for m in books)
        # A fragment resolves covers inside books/; the composed page sits at
        # the root. Srcset and lazy-loading behavior are otherwise untouched.
        fragment = fragment.replace('src="../images/', 'src="images/')
        fragment = fragment.removeprefix('<div class="bookshelf">').removesuffix('</div>').strip()
        sections.append(
            f'    <section data-year="{year}" data-total="{len(books)}" aria-label="{year} books">\n'
            f'      <h2 class="year-head">{year} <span class="count">{len(books)} books</span></h2>\n'
            f'      <div class="bookshelf">\n{fragment}\n      </div>\n'
            '    </section>'
        )
    return "\n\n".join(sections)


def authors_markup(entries: list[tuple[str, str, str]]) -> str:
    by_author: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for year, author, title in entries:
        by_author[author].append((year, title))

    by_letter: dict[str, list[str]] = defaultdict(list)
    for author in sorted(by_author, key=lambda name: (fold(surname_of(name)), fold(name))):
        letter = (unicodedata.normalize("NFKD", surname_of(author))[0] or "#").upper()
        by_letter[letter].append(author)

    sections = []
    for letter, authors in by_letter.items():
        rows = []
        for author in authors:
            # Alphabetize titles within a year to match the former browser
            # index rather than depending on editing order in a fragment.
            works = " · ".join(
                f'<span class="work">{html.escape(title)} '
                f'<span class="work-year">{year}</span></span>'
                for year, title in sorted(by_author[author], key=lambda work: (-int(work[0]), work[1]))
            )
            href = "books.html?author=" + quote(author, safe="")
            rows.append(
                '          <li class="author">\n'
                f'            <a class="author-name" href="{href}">{html.escape(author)}</a>\n'
                f'            <span class="author-works">{works}</span>\n'
                '          </li>'
            )
        sections.append(
            f'    <section class="author-letter" id="letter-{letter}" aria-label="Authors beginning with {letter}">\n'
            f'      <h2>{letter}</h2>\n'
            '      <ul class="author-list">\n' + "\n".join(rows) + '\n      </ul>\n'
            '    </section>'
        )
    return "\n\n".join(sections)


def render(template: str, marker: str, markup: str) -> str:
    if template.count(marker) != 1:
        raise ValueError(f"template needs exactly one {marker}")
    return template.replace(marker, markup)


def build_library(root: Path = REPO_ROOT) -> None:
    years = read_years(root)
    entries: list[tuple[str, str, str]] = []
    books = (root / "books/template.html").read_text(encoding="utf-8")
    books = render(books, "<!-- __YEAR_SECTIONS__ -->", shelf_markup(years, entries, root))
    books = render(books, "__BOOK_TOTAL__", str(len(entries)))
    (root / "books.html").write_text(books, encoding="utf-8")

    authors = (root / "books/authors-template.html").read_text(encoding="utf-8")
    authors = render(authors, "<!-- __AUTHOR_SECTIONS__ -->", authors_markup(entries))
    authors = render(authors, "__AUTHOR_TOTAL__", str(len(by_author := {a for _, a, _ in entries})))
    (root / "authors.html").write_text(authors, encoding="utf-8")
    print(f"Built {len(entries)} books, {len(by_author)} authors, and {len(years)} years.")


if __name__ == "__main__":
    build_library()
