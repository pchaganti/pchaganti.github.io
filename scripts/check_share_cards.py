"""Check the share cards a page points at.

Three things can go wrong with an `og:image` and none of them break the page
itself, so nothing else would notice:

  * the file was renamed or never rendered
  * the card is not the 1200x630 the metadata claims
  * an essay shipped with no card of its own

    python scripts/check_share_cards.py            # existence and size
    python scripts/check_share_cards.py --essays   # also require a card per essay
"""

from __future__ import annotations

import argparse
import re
import struct
import sys
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[1]
SITE_URL = "https://pchaganti.github.io"
ESSAYS = REPO_ROOT / "essays"
POSTS = REPO_ROOT / "posts"
SHARE = REPO_ROOT / "images" / "share"

CARD_SIZE = (1200, 630)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

META_TAG = re.compile(r"<meta\b[^>]*>", re.IGNORECASE)
CONTENT = re.compile(r'content="([^"]*)"', re.IGNORECASE)


def og_image(page: Path) -> str | None:
    """Return the page's og:image URL, if it declares one."""
    for tag in META_TAG.findall(page.read_text(encoding="utf-8", errors="replace")):
        if re.search(r'property="og:image"', tag, re.IGNORECASE):
            found = CONTENT.search(tag)
            return found.group(1) if found else None
    return None


def local_path(page: Path, url: str) -> Path | None:
    """Map an og:image URL onto a file in this repo, or None if it is remote."""
    parsed = urlparse(url)
    if parsed.scheme and f"{parsed.scheme}://{parsed.netloc}" != SITE_URL.rstrip("/"):
        return None
    if parsed.scheme:
        return REPO_ROOT / parsed.path.lstrip("/")
    return (page.parent / parsed.path).resolve()


def png_size(path: Path) -> tuple[int, int] | None:
    """Width and height from a PNG's IHDR chunk, or None if it is not a PNG."""
    with path.open("rb") as handle:
        head = handle.read(24)
    if len(head) < 24 or head[:8] != PNG_SIGNATURE:
        return None
    return struct.unpack(">II", head[16:24])


def essay_cards_missing() -> list[str]:
    """Every published essay should have its own card, not the section fallback."""
    problems = []
    for post in sorted(POSTS.glob("*.md")):
        essay = ESSAYS / f"{post.stem}.html"
        card = SHARE / f"{post.stem}.png"
        if essay.is_file() and not card.is_file():
            problems.append(
                f"MISSING CARD  {essay.relative_to(REPO_ROOT)}: "
                f"no {card.relative_to(REPO_ROOT)}"
            )
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--essays",
        action="store_true",
        help="also fail when a published essay has no card of its own",
    )
    args = parser.parse_args()

    pages = sorted(
        page
        for page in REPO_ROOT.rglob("*.html")
        if not any(part.startswith(".") for part in page.relative_to(REPO_ROOT).parts)
    )

    problems: list[str] = []
    missing_tags: list[Path] = []
    remote: list[Path] = []
    cards: dict[Path, list[Path]] = {}

    for page in pages:
        rel_page = page.relative_to(REPO_ROOT)
        url = og_image(page)
        if not url:
            missing_tags.append(rel_page)
            continue

        target = local_path(page, url)
        if target is None:
            remote.append(rel_page)
            continue
        if not target.is_file():
            problems.append(f"MISSING  {rel_page}: og:image {url} does not exist")
            continue
        cards.setdefault(target, []).append(rel_page)

    # One card can back several pages, so measure each file once.
    for card, used_by in sorted(cards.items()):
        rel_card = card.relative_to(REPO_ROOT)
        size = png_size(card)
        if size is None:
            # The metadata claims 1200x630; a file that is not a PNG cannot be
            # measured, so this is a failure rather than a note.
            problems.append(
                f"NOT PNG  {rel_card}: not a PNG, so its size is unverified "
                f"(used by {used_by[0]})"
            )
        elif size != CARD_SIZE:
            problems.append(
                f"SIZE  {rel_card}: {size[0]}x{size[1]}, expected "
                f"{CARD_SIZE[0]}x{CARD_SIZE[1]} (used by {used_by[0]})"
            )

    if args.essays:
        problems += essay_cards_missing()

    for problem in problems:
        print(problem)

    if problems:
        print(f"\n{len(problems)} problem(s) with the share cards.")
        return 1

    checked = len(pages) - len(missing_tags) - len(remote)
    print(
        f"{checked} page(s) checked, {len(cards)} card(s) at "
        f"{CARD_SIZE[0]}x{CARD_SIZE[1]}"
        + (", every essay has its own" if args.essays else "")
    )
    if remote:
        print(
            f"{len(remote)} page(s) use a remote card, not checked: "
            + ", ".join(str(p) for p in remote)
        )
    if missing_tags:
        print(
            f"{len(missing_tags)} page(s) declare no og:image: "
            + ", ".join(str(p) for p in missing_tags)
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
