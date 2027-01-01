#!/usr/bin/env python3
"""Check the hand-written book fragments against the contract books.html needs.

    python3 scripts/check_book_data.py           # report, exit 1 on errors
    python3 scripts/check_book_data.py --strict  # warnings fail too
    python3 scripts/check_book_data.py -v        # list every warning

Each `<div class="book">` in books/*.html carries what the shelf, the search
box and the share cards read: a title, an author, a cover at 150x225, and an
`alt` that reads as a sentence. This walks them and says what is off.
"""

from __future__ import annotations

import argparse
import re
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BOOKS = REPO_ROOT / "books"
COVERS = REPO_ROOT / "images" / "books"
# Only the annual fragments carry books; the colocated templates must not
# inflate the fragment count or change when the library markup changes.
MAX_COVER_BYTES = 180_000
WARN_COVER_BYTES = 120_000

BOOK = re.compile(
    r'<div class="book"\s+data-title="(?P<title>[^"]*)"\s+data-author="(?P<author>[^"]*)"\s*>'
    r"\s*<img\s+class=\"cover\"\s+src=\"(?P<src>[^\"]+)\"\s+alt=\"(?P<alt>[^\"]*)\""
    r'\s+width="(?P<width>[^"]*)"\s+height="(?P<height>[^"]*)"',
    re.S,
)


def webp_size(path: Path) -> tuple[int, int] | None:
    """Read a WebP's pixel size from its header.

    The shelf draws covers in a 2:3 box with `object-fit: cover`, so a file that
    is not roughly 2:3 has its edges cut away. Nothing else in the repo opens an
    image, and this check has to run on a bare `python3`, so the size is read
    from the three WebP headers rather than through Pillow.
    """
    head = path.read_bytes()[:64]
    if len(head) < 30 or head[:4] != b"RIFF" or head[8:12] != b"WEBP":
        return None

    kind = head[12:16]
    if kind == b"VP8 ":  # lossy: the 3-byte start code, then two 14-bit sizes
        if head[23:26] != b"\x9d\x01\x2a":
            return None
        width, height = struct.unpack("<HH", head[26:30])
        return width & 0x3FFF, height & 0x3FFF
    if kind == b"VP8L":  # lossless: 14 bits each, both stored minus one
        bits = int.from_bytes(head[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if kind == b"VP8X":  # extended: a 24-bit canvas, stored minus one
        width = int.from_bytes(head[24:27], "little")
        height = int.from_bytes(head[27:30], "little")
        return width + 1, height + 1
    return None


def looks_like_initials(author: str) -> bool:
    """`MH` or `A.P.` rather than a name. Two words is enough to pass."""
    cleaned = author.replace(".", "").strip()
    return len(cleaned) <= 3 and " " not in cleaned


def check_file(fragment: Path) -> tuple[list[str], list[str], int]:
    errors: list[str] = []
    warnings: list[str] = []
    html = fragment.read_text(encoding="utf-8")
    matches = list(BOOK.finditer(html))
    if not matches:
        return errors, warnings, 0

    # A div the regex skipped is a div with an attribute missing or reordered,
    # which the shelf would still render but the search could not read.
    declared = html.count('class="book"')
    if declared != len(matches):
        skipped = declared - len(matches)
        errors.append(
            f"{fragment.name}: {skipped} entry(s) do not match the expected "
            "shape (check attribute order and that nothing is missing)"
        )

    for m in matches:
        title = m.group("title").strip()
        author = m.group("author").strip()
        src = m.group("src").strip()
        alt = m.group("alt").strip()
        where = f"{fragment.name}: {title or '(untitled)'}"

        if not title:
            errors.append(f"{where}: empty data-title")
        if not author:
            errors.append(f"{where}: empty data-author")
        elif looks_like_initials(author):
            warnings.append(f"{where}: author is initials ({author}) - search cannot find it")

        cover = (fragment.parent / src).resolve()
        if not cover.is_file():
            errors.append(f"{where}: cover missing at {src}")
        elif cover.stat().st_size > MAX_COVER_BYTES:
            errors.append(
                f"{where}: cover is {cover.stat().st_size} bytes at {src}, "
                f"over the {MAX_COVER_BYTES}-byte budget"
            )
        elif cover.suffix.lower() != ".webp":
            warnings.append(f"{where}: cover is {cover.suffix}, not .webp")
        else:
            if cover.stat().st_size > WARN_COVER_BYTES:
                warnings.append(
                    f"{where}: cover is {cover.stat().st_size} bytes at {src}, "
                    f"over the {WARN_COVER_BYTES}-byte warning threshold"
                )
            size = webp_size(cover)
            if size is None:
                warnings.append(f"{where}: cannot read the cover size at {src}")
            else:
                # Cropping a cover much further from 2:3 than this eats the title
                # off it: the one that was 0.90 lost its first and last letters.
                width, height = size
                loss = (
                    1 - (2 / 3) / (width / height)
                    if width / height > 2 / 3
                    else 1 - (width / height) / (2 / 3)
                )
                if loss > 0.15:
                    warnings.append(
                        f"{where}: cover is {width}x{height}, {loss:.0%} off 2:3, "
                        "so the shelf crops its edges away"
                    )

        expected_alt = f"{title} by {author}"
        if alt != expected_alt:
            errors.append(f'{where}: alt is "{alt}", expected "{expected_alt}"')

        if (m.group("width"), m.group("height")) != ("150", "225"):
            warnings.append(
                f"{where}: {m.group('width')}x{m.group('height')} declared, "
                "expected 150x225 to hold the row height before the cover loads"
            )

    return errors, warnings, len(matches)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="fail on warnings too")
    parser.add_argument("-v", "--verbose", action="store_true", help="list every warning")
    args = parser.parse_args()

    fragments = sorted(BOOKS.glob("[0-9][0-9][0-9][0-9].html"))
    if not fragments:
        print(f"no fragments found in {BOOKS}", file=sys.stderr)
        return 2

    total = 0
    errors: list[str] = []
    warnings: list[str] = []
    for fragment in fragments:
        file_errors, file_warnings, count = check_file(fragment)
        total += count
        errors += file_errors
        warnings += file_warnings

    for line in errors:
        print(f"error   {line}")
    shown = warnings if args.verbose else warnings[:3]
    for line in shown:
        print(f"warning {line}")
    if len(shown) < len(warnings):
        print(f"warning ... and {len(warnings) - len(shown)} more (-v to list them)")

    annual = "fragment" if len(fragments) == 1 else "fragments"
    print(
        f"\n{total} entries in {len(fragments)} {annual}: "
        f"{len(errors)} error(s), {len(warnings)} warning(s)"
    )
    if errors:
        return 1
    if args.strict and warnings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
