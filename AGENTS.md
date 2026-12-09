# Working in this repo

Static site published from `main` by GitHub Pages. `README.md` owns the map of
pages, generators and workflows — read it first. What follows is only what a
change here has to respect.

## Generated files are not edited

| Output | Built by | From |
|---|---|---|
| `seijaku.html` | `python -m haiku.build` | `misc/haikus.txt`, `haiku/build.py` |
| `vellum.html`, `vellum-archive.html`, `essays/*.html`, `feed.xml`, `sitemap.xml` | `python -m vellum.build` | `posts/*.md`, `vellum/build.py`, `vellum/template.html` |

Edit the input or the template, then rebuild. Builds are deterministic: an
unchanged corpus must produce no diff, so a stray change means something above
it moved. `essays/*.html` and the feed are rebuilt from `posts/*.md`, so a hand
fix there is lost on the next run.

```bash
~/Dev/global-env/bin/python3 -m vellum.build   # markdown-it-py is in that venv
python3 -m haiku.build                         # stdlib only
```

Playwright work (share cards, browser checks) and `pytest` also live in
`~/Dev/global-env`; system `python3` has neither. A fresh checkout needs
`pip install -r vellum/requirements.txt -r haiku/requirements.txt`.

## Hand-written files

`index.html`, `books.html`, `authors.html`, `orfeo.html`, `404.html`,
`books/*.html`, `books/years.js`, `styles/*.css`, `scripts/orfeo.js`.

Books are added by hand: a cover in `images/books/` and one `<div class="book">`
at the top of the current year fragment. `books/README.md` has the contract and
`python3 scripts/check_book_data.py --strict` enforces it.

`styles/vellum.css` owns the tokens (paper, ink, muted, faint, rule, accent) and
the shared chrome; `biblio.css`, `seijaku.css` and `orfeo.css` add one page
family each and may override a token for their own surface — Seijaku does,
darkening `--faint` so its small date stamp clears 4.5:1 on the tinted paper.
Do not restyle shared chrome in a page sheet.

The footer's top rule is a shared `.site-footer::before` (and `.essay-nav::before`),
inset to `24px`/`20px` so it lands on the content column rather than the full box;
a plain `border-top` runs wide of the rule above the content. Seijaku wants no
line there and turns the pseudo-element off with `display: none`.

## Checks before committing

```bash
python3 scripts/check_book_data.py --strict      # only when books changed
python3 scripts/check_share_cards.py             # og:image files exist, 1200x630
~/Dev/global-env/bin/python3 -m pytest tests -q  # builders, feed, sitemap, links
```

`tests/test_layout.py` loads every phone page in Chromium and fails if one
scrolls sideways, at a phone width, at the 195px a phone lays out at under 200%
zoom, and with text enlarged. It skips when Playwright is missing, so run the
suite with the global venv when the change touches layout, and read the failure
it prints: it names the page, the condition and the boxes that crossed the edge.
`.github/workflows/layout.yml` runs that same sweep on every push that touches a
page, a stylesheet, a script or the test, with `REQUIRE_BROWSER=1` so a missing
browser fails the run instead of skipping it. It is the only job there, so a red
run names one thing. Two pushes it never sees: a scheduled Vellum or Haiku run
commits with `GITHUB_TOKEN`, and that triggers no other workflow, so an essay
published that way is not swept; and a push whose tree is unchanged — a history
rewrite, an amend — matches no path. Sweep locally after a scheduled publish
when the template moved.

A scheduled run commits regenerated output straight to `main`, so a local commit
that touches a generator and its output will diverge from the remote and conflict
on the generated file at push time. Rebase onto the remote, then rebuild the
generated file from the merged input rather than hand-editing the conflict
markers — the builder is the source of truth, and a clean rebuild must leave no
further diff.

Run `scripts/check_share_cards.py --essays` after publishing a new essay card.
`scripts/share_cards.py --essays` re-renders the per-essay cards, and their
headline is the essay title, so a retitled essay needs a re-render too.

## Conventions

- Commit messages carry no AI attribution: no `Generated with`, no
  `Co-Authored-By`. A subject in the imperative, then a body that says what was
  measured and why. Heredocs break on apostrophes, so keep them out of the
  message.
- Text colour is a contrast decision. Small text needs 4.5:1 against its actual
  background, and Seijaku's paper is a `color-mix`, so measure in the browser
  rather than by eye. Chromium reports `color-mix` results as
  `color(srgb r g b)` with 0–1 floats; scale by 255 before computing luminance.
- Keep the site quiet. Smallest change that fixes what was asked, no new
  dependencies, no restyling of pages the request did not name.
- Hit areas are painted, not padded: `.mark`, `.topnav a`, `.site-footer a` and
  Orfeo's controls carry a transparent `::after` of `max(100%, 44px)` so a thumb
  gets its target without any type moving. Leave those at 44 or above, and leave
  the two 41px ones alone — the top bar's mark is held by the screen edge and the
  nav (or the hint, in Orfeo) below it. Orfeo's two toggles sit a pixel off
  centre each way so their areas abut rather than overlap.
- Below 641px the shelf and the author index drop their controls on purpose:
  no search box, no author filter, no year buttons, no letter rail. The shelf
  lays out every year in order there instead, so the buttons are not missed.
  `biblio.css` hides the controls and the scripts stop at the same width.
- Head metadata is the same on every page: `description`, `canonical`,
  `og:title`, `og:description`, `og:url`, `og:site_name` (`pchaganti`) and a
  1200x630 `og:image`. `404.html` is the one exception, being `noindex`. The
  page title is the bare name, and `og:title` matches it or adds a short `·`
  clarifier; it never repeats the author, which the card already shows. A
  hand-written page may drop the author from `og:description` where the search
  `description` keeps it.

## Previewing and publishing

```bash
python3 -m http.server 8773 --bind 127.0.0.1   # stop with: pkill -f "http.server 8773"
git push origin main
gh api repos/pchaganti/pchaganti.github.io/pages/builds/latest --jq '.status + " " + .commit'
```

Pages builds on push; the poll above shows `building` then `built` with the
commit you pushed. A push from a workflow's `GITHUB_TOKEN` does not trigger one,
which is why the workflows ask for a build explicitly.

CSS is served with a cache lifetime, so a style change you just pushed can still
answer with the old file. Hard-reload, or curl the asset, before deciding a rule
did not apply.
