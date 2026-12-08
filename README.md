# pchaganti.github.io

The site behind <https://pchaganti.github.io>, served by GitHub Pages from
`main`. Everything is static: plain HTML, a little CSS, and two Python
generators that write their output straight into the repo.

## Pages

| Path | What it is |
|---|---|
| `index.html` | Hand-written project index, self-contained (inline CSS and JS) |
| `books.html`, `books/` | Reading log by year; cover images in `images/books/` |
| `authors.html` | Every author on the shelf, by surname, linking to their books |
| `vellum.html` | Daily essay index — the newest twenty, numbered |
| `essays/*.html` | One permalink per essay, with prev/next navigation |
| `vellum-archive.html` | Every essay in the same numbered ledger, grouped by year |
| `seijaku.html` | Daily haiku |
| `orfeo.html` | Standalone meditation piece (`scripts/orfeo.js`) |

`feed.xml` covers the Vellum essays; `sitemap.xml` lists every page on the
site, with a `lastmod` only where this repo knows the date.

## Phones

Below 641px the shelf and the author index drop their controls: no search box,
no author filter, no year buttons, no A–Z rail. Nothing is left unreachable
with them gone — the shelf lays out every year in order instead of the newest
alone, and the author index opens on its alphabet. Above 641px both pages work
as before. `biblio.css` hides the controls and the scripts stop at the same
width, which `tests/test_build.py` checks, so the two cannot drift apart.

## Generators

Both write their data and their rendered pages into this repo; a workflow then
commits and publishes them.

| | Vellum | Seijaku |
|---|---|---|
| Entry point | `python -m vellum.main` | `python -m haiku.main` |
| Data | `posts/*.md` | `misc/haikus.txt` |
| Renders | `vellum.html`, `essays/*.html`, `vellum-archive.html`, `feed.xml`, `sitemap.xml` | `seijaku.html` |

Rebuilding the pages from existing data, without calling the model:

```bash
python -m vellum.build
python -m haiku.build
```

Both builders are deterministic — an unchanged corpus produces byte-identical
output, so a rebuild commit only carries real changes.

## Share cards

Every page points `og:image` at a 1200×630 card in `images/`. They are rendered
from each page's own type and palette, then committed:

```bash
python scripts/share_cards.py                      # every card
python scripts/share_cards.py --essays             # only images/share/*.png
python scripts/share_cards.py --essays --missing   # only the new ones
```

That script needs Playwright (`pip install playwright && playwright install
chromium`), so locally it runs by hand. `vellum.yml` renders just the missing
essay cards before it publishes, and that step is allowed to fail — an essay
without a card simply falls back to `images/og-vellum.png`.

`scripts/check_share_cards.py` walks the built HTML and fails if any page
points `og:image` at a file that is not in the repo, or at a PNG that is not
1200×630. With `--essays` it also fails when a published essay has no card of
its own. The rebuild workflow runs it before it commits; the vellum workflow
runs the `--essays` form *after* publishing, so a card that silently failed to
render turns the run red without costing the day's essay.

## Workflows

| Workflow | Trigger |
|---|---|
| `vellum.yml` | Daily 11:10 UTC, or manual |
| `haiku.yml` | Daily 15:30 UTC, or manual |
| `rebuild-pages.yml` | Push touching the generators, templates, styles or tests |

Pushes made with the built-in `GITHUB_TOKEN` do not start a Pages build, so each
workflow asks for one explicitly through the Pages API.

Secrets: `DEEPSEEK_API_KEY` (required) and `NEWS_API_KEY` (optional; the haiku
falls back to curated themes). Commits use the repository's own
`GITHUB_TOKEN`, so no personal access token is involved.

## Local development

```bash
pip install -r vellum/requirements.txt -r haiku/requirements.txt
python -m unittest discover -s tests    # builder output, links, feed and sitemap
python3 -m http.server 8765             # then open http://127.0.0.1:8765/
```

The tests build into a scratch directory, so they never touch the checked-in
pages. All three workflows run them before they publish anything, which is what
makes the feed, the sitemap and the links part of the contract rather than
decoration.
