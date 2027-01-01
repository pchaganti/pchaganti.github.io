# Working in this repo

Static site. GitHub Pages serves `main`. `README.md` is only an introduction for readers; this file owns the working rules.

## Generated files: edit inputs, then rebuild

| Output | Built by | From |
|---|---|---|
| `seijaku.html` | `python3 -m haiku.build` | `misc/haikus.txt`, `haiku/build.py` |
| `vellum.html`, `vellum-archive.html`, `essays/*.html`, `feed.xml`, `sitemap.xml` | `~/Dev/global-env/bin/python3 -m vellum.build` | `posts/*.md`, `vellum/build.py`, `vellum/template.html` |
| `books.html`, `authors.html` | `python3 scripts/build_library.py` | `books/[0-9][0-9][0-9][0-9].html`, `books/years.js`, `books/template.html`, `books/authors-template.html`, `scripts/build_library.py` |

Never edit generated HTML. Builds are deterministic: an unchanged corpus gives no diff. If you see a diff, find what moved above it.

`python3 -m haiku.build` needs only the standard library. Vellum needs `markdown-it-py`, which is only in `~/Dev/global-env`. Playwright, `pytest`, and share-card rendering also live there. A fresh checkout needs `pip install -r haiku/requirements.txt -r vellum/requirements.txt` plus `playwright install chromium` for browser checks.

Fonts: Vellum pages use Instrument Serif for display and Newsreader for text. Seijaku loads Spectral Light italic for the poem lines (`haiku/build.py` sets the preload; `styles/seijaku.css` sets `.poem-lines`). Their matching Latin WOFF2 files, Roboto Mono for the terminal and Orfeo, `styles/fonts.css`, and the SIL licenses live in `fonts/`. Typography must not depend on a runtime third-party font stylesheet.

Vellum and Haiku prompts carry voice rules: no leading `The`/`A`/`An` in essay titles, no em dashes by habit, no "not X but Y". Each prompt sees the newest outputs. A retry states the exact failure. The title guard in `vellum/build.py` keeps the article on real names such as "The Louvre". Keep these rules when you edit a prompt.

## Hand-written files

`index.html`, `orfeo.html`, `404.html`, `books/years.js`, `books/template.html`, `books/authors-template.html`, `styles/*.css`, `scripts/*.js`.

The library pages are generated from `books/template.html` and
`books/authors-template.html` alongside the annual fragments. The library
builder uses only the standard library.

`scripts/biblio.js` holds the shared shelf and author helpers. It is wrapped in an IIFE and exposes only `window.biblioFold` and `window.biblioSurnameOf`. Do not redeclare those helpers in page scope, and do not copy them into pages.

Books: add a cover in `images/books/` and one `<div class="book">` at the top of the current year fragment. Run `python3 scripts/build_library.py` to update the shelf and the alphabetical author index. Both indexes ship their whole library in static HTML; the external scripts only add search and filters. `styles/biblio.css` hides those controls until they initialize. `books/README.md` has the contract. `scripts/check_book_data.py --strict` enforces it, including a 180,000-byte ceiling per cover.

## Styles

`styles/vellum.css` owns the tokens (paper, ink, muted, faint, rule, accent) and the shared chrome. `biblio.css`, `seijaku.css`, and `orfeo.css` add one page family each. Do not restyle shared chrome in a page sheet.

A page sheet may override a token for its own surface. Seijaku darkens `--faint` so its small date stamp clears 4.5:1 on the tinted paper.

`color-scheme` follows the theme. `vellum.css` sets `light dark` on `:root`; `index.html` sets `dark`; Orfeo sets it per `data-theme` and has a `prefers-color-scheme: light` fallback on `html:not([data-theme])` so the first paint matches the OS before the script runs. This keeps native controls and scrollbars in step with the page.

Display headings use `text-wrap: balance` and reading text uses `text-wrap: pretty`. `vellum.css` turns on cross-document view transitions (`@view-transition`) and smooth anchor scrolling only under `prefers-reduced-motion: no-preference`.

The footer rule is a shared `.site-footer::before` (and `.essay-nav::before`), inset to `24px`/`20px` so it lands on the content column. A plain `border-top` runs wide. Seijaku turns the pseudo-element off with `display: none`.

Hit areas are painted, not padded: `.mark`, `.topnav a`, `.site-footer a`, and Orfeo's controls carry a transparent `::after` of `max(100%, 44px)`. Leave them at 44px or above. Leave the two 41px ones alone: the top bar's mark is held by the screen edge and the nav (or the hint, in Orfeo) below it. Orfeo's two toggles sit a pixel off centre each way so their areas abut rather than overlap.

Below 641px the shelf and author index retain their slim search fields, but drop the author filter, year buttons, and letter rail. With JavaScript the shelf shows all years unfiltered on a phone and the active year on desktop; its script listens for that media query to change, so rotation retains the search. Both complete collections are already present without JavaScript, and the controls appear only once their handlers are ready. Author links and query-string filters survive reloads and can be shared. While a shelf filter is on, the masthead reads `N of M books`. On touch screens author names carry a faint underline because there is no hover. `tests/test_layout.py` checks both scripted and non-scripted behavior.

## Checks

```bash
python3 scripts/check_book_data.py --strict       # only when books changed
python3 scripts/check_share_cards.py              # og:image exists, 1200x630
python3 scripts/check_share_cards.py --essays    # after a new or retitled essay
~/Dev/global-env/bin/python3 -m pytest tests -q   # builders, feed, sitemap, links, layout
```

Tests build into a scratch directory, so they never touch the checked-in pages.

`tests/test_layout.py` loads every phone page in Chromium and fails if one scrolls sideways: at a phone width, at the 195px a phone lays out at under 200% zoom, on a small phone, and with text enlarged. It skips when Playwright is missing, so run the suite with the global venv when layout changed, and read the failure: it names the page, the condition, and the boxes that crossed the edge. It also loads each page at desktop width and fails if a script throws.

The sweep measures overflow only. It does not check spacing or how a page looks. A duplicate top-level name between `scripts/biblio.js` and a page once left the shelf empty while the suite passed. After a script change, load the page and check the console and the visible count. A spacing change needs a screenshot at 390px and desktop widths.

`.github/workflows/layout.yml` runs that sweep on pushes that touch a page, stylesheet, script, or test, with `REQUIRE_BROWSER=1`. It is the only job there, so a red run names one thing. Two pushes it never sees: a scheduled Vellum or Haiku run commits with `GITHUB_TOKEN`, which triggers no other workflow; and a push with an unchanged tree (history rewrite, amend) matches no path. Sweep locally after a scheduled publish when the template moved.

A scheduled run commits regenerated output straight to `main`. A local commit that touches a generator and its output will diverge and conflict on the generated file at push time. Rebase onto the remote, then rebuild from the merged input. Do not hand-edit conflict markers.

Share cards: `scripts/share_cards.py --essays` re-renders per-essay cards. Their headline is the essay title, so a retitled essay needs a re-render too.

Bare `python3 -m unittest discover -s tests` skips the layout sweep when Playwright is missing. It is not a green layout check.

## Conventions

- Smallest change that fixes the request. No new dependencies. No restyling pages the request did not name. Keep the site quiet.
- Commit messages carry no AI attribution. No `Generated with`, no `Co-Authored-By`. Subject in the imperative, then a body that says what was measured and why. Keep apostrophes out of heredocs. If a message needs an apostrophe, write it to a temp file and use `git commit -F`.
- `images/favicon.png` (192×192) and `apple-touch-icon.png` (180×180) are real PNGs. Check them with Pillow, not by extension.
- Text colour is a contrast decision. Small text needs 4.5:1 against its actual background. Seijaku's paper is a `color-mix`, so measure in the browser, not by eye. Chromium reports `color-mix` as `color(srgb r g b)` with 0–1 floats; scale by 255 before computing luminance.
- Head metadata is the same on every page: `description`, `canonical`, `og:title`, `og:description`, `og:url`, `og:site_name` (`pchaganti`), and a 1200x630 `og:image`. `404.html` is the one exception, being `noindex`. The page title is the bare name, and `og:title` matches it or adds a short `·` clarifier; it never repeats the author, which the card already shows. A hand-written page may drop the author from `og:description` where the search `description` keeps it.
- Keep absolute `https://pchaganti.github.io` URLs for canonical, Open Graph, sitemap, and feed links.

## Preview and publish

```bash
python3 -m http.server 8773 --bind 127.0.0.1   # stop with: pkill -f "http.server 8773"
python3 -m haiku.build                         # or the Vellum build above
git push origin main
gh api repos/pchaganti/pchaganti.github.io/pages/builds/latest --jq '.status + " " + .commit'
```

Pages builds on push; the poll shows `building` then `built` with the commit you pushed.

CSS and JS are served with a cache lifetime, so a just-pushed change can still answer with the old file. Local stylesheets and scripts carry a `?v=N` query; bump `N` in the hand-written pages, `vellum/template.html`, `vellum/build.py`, and `haiku/build.py`, then rebuild, when one of those assets changes. Hard-reload, or curl the asset, before you decide a rule did not apply.

## Workflows

| Workflow | Trigger |
|---|---|
| `vellum.yml` | Daily 11:10 UTC, or manual |
| `haiku.yml` | Daily 15:30 UTC, or manual |
| `rebuild-pages.yml` | Push touching generators, templates, styles, or tests |
| `layout.yml` | Push touching pages, styles, scripts, or tests |

Pushes made with the built-in `GITHUB_TOKEN` do not start a Pages build, so each publishing workflow asks for one through the Pages API.

Live generation needs `DEEPSEEK_API_KEY`. It is a GitHub secret, not a local shell variable. Use the workflow on a branch to test a prompt change live; do not paste the key into chat or shell history.
