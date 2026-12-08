# Book fragments

`books.html` fetches one fragment per year — `2026.html`, `2025.html`, and so
on — and shows them one year at a time. Each fragment is hand-written: to add
a book, put a cover in `images/books/` and add one `<div class="book">` at the
top of the current year.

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
  its edges rather than stretching. Lazy and async. The file name does not
  matter, but the path is relative to the fragment, so it starts `../images/`.
- **Order** — newest first. The shelf renders in document order.

A new year is a new fragment plus its year in `books/years.js`, which both
`books.html` and `authors.html` read. The shelf opens on the first entry and
lists no year it is not told about: Pages serves no directory index, so a
fragment on its own is invisible.

The shelf can also file by author surname initial, which it takes from the
last word of the first credit, keeping a lowercase particle with it: Ursula
K. Le Guin files under L, Chris van Tulleken under V, and "Mark Tully and
Satish Jacob" under T because Tully is the first credit.

`width` and `height` are not decoration: they hold the row's height before the
image loads, so the page does not jump as covers arrive.

## Before committing

```
python3 scripts/check_book_data.py
```

It reports a missing cover, a broken `alt`, wrong declared dimensions, a cover
that is more than 15% off 2:3, or an author written as initials. The shape is
read from the WebP header, since the shelf crops every cover to 2:3 and a
squarer one loses its title. The workflow runs it with `--strict`, so any of
those stops the build.
