# Book fragments

The annual fragments are the only book data: `2026.html`, `2025.html`, and so
on. To add a book, put a cover in `images/books/` and add one
`<div class="book">` at the top of the current year.

`python3 scripts/build_library.py` assembles `books.html` and `authors.html`
from `books/template.html`, `books/authors-template.html`, and `books/years.js`.
Those two complete pages are generated; do not edit them directly. Runtime
JavaScript only searches and filters the content already in the HTML, so the
library remains readable without JavaScript or a second collection request.
Re-run the builder after changing a fragment, year, or template.

```html
<div class="book" data-title="Dead Lions" data-author="Mick Herron">
    <img
        class="cover"
        src="../images/books/dead_lions.webp"
        alt="Dead Lions by Mick Herron"
        width="150"
        height="225"
        loading="lazy"
        decoding="async"
    />
</div>
```

## The contract

- **`data-title`** — the title as a reader would search for it. This is what
  the search box matches against.
- **`data-author`** — the author's full name, not initials. The search box
  matches this too, so `MH` finds nothing while `Mick Herron` finds the book.
  Where the jacket credits two people, write both (`Mark Tully and Satish
  Jacob`); if one is a "with" credit, keep the "with".
- **`alt`** — `Title by Author`. Screen readers announce it, so it has to
  read as a sentence.
- **The cover** — WebP, 2:3, 360px wide as they stand on disk. The shelf draws
  it in a 150×225 box and crops to that shape, so a cover that is not 2:3 loses
  its edges rather than stretching. Lazy and async. The path is relative to
  the fragment, so it starts `../images/`; the library builder resolves it for
  the root page. Keep each cover under 180,000 bytes. Compare an oversized
  JPEG's WebP conversion against the original at shelf size.
- **Order** — newest first. The shelf renders in document order.

A new year is a new fragment plus its year in `books/years.js`, which both
the builder and the phone/desktop filter read. The shelf opens on the first
entry on a larger screen and lists every year on a phone. A mobile search and
the author letter links are shareable through the URL query. With JavaScript
unavailable, all years remain visible in document order. Fragments are inputs,
not public library pages; Pages has no directory index to discover them.

The shelf can also file by author surname initial, which it takes from the
last word of the first credit, keeping a lowercase particle with it: Ursula
K. Le Guin files under L, Chris van Tulleken under V, and "Mark Tully and
Satish Jacob" under T because Tully is the first credit.

`width` and `height` are not decoration: they hold the row's height before the
image loads, so the page does not jump as covers arrive.

## Before committing

```
python3 scripts/check_book_data.py --strict
python3 scripts/build_library.py
~/Dev/global-env/bin/python3 -m pytest tests -q
```

It reports a missing cover, a broken `alt`, wrong declared dimensions, an
oversized file, a cover that is more than 15% off 2:3, or an author written as
initials. The shape is read from the WebP header, since the shelf crops every
cover to 2:3 and a squarer one loses its title. The workflow runs the strict
check, regenerates the library, and fails if the committed output is stale.
