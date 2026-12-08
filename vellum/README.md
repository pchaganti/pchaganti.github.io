# Vellum

A daily contemplative essay. Picks a topic from `words.txt` (skipping anything
used in the last 30 days), writes 400–520 words with DeepSeek, saves it to
`posts/`, and rebuilds the page, the archive and the RSS feed.

## Layout

| Path | Purpose |
|---|---|
| `main.py` | Runs the flow, then rebuilds the pages |
| `nodes.py` | `ReadWordsNode` → `SelectWordNode` → `GeneratePostNode` |
| `build.py` | Renders the pages, the essay permalinks, `feed.xml` and `sitemap.xml` |
| `template.html` | Page shell: masthead and the essay list |
| `words.txt` | Topic list (one per line) |

## Output

| File | Contents |
|---|---|
| `posts/*.md` | The corpus — one markdown essay per day, `Topic_YYYYMMDDTHHMMSS.md` |
| `essays/*.html` | One standalone page per essay, with prev/next navigation |
| `vellum.html` | Newest `MAX_POSTS` (20) essays as a numbered link list |
| `vellum-archive.html` | Every essay in the same numbered ledger, grouped by year |
| `feed.xml` | RSS 2.0, newest 30, summary-only descriptions |
| `sitemap.xml` | Every page on the site, for crawlers |
| `images/og-vellum.png` | 1200×630 share card for the index and archive |
| `images/share/*.png` | One card per essay, rendered by `scripts/share_cards.py` |
| `styles/vellum.css` | Shared stylesheet for the index, archive and essay pages |

Essays are never duplicated: the index, the archive and the feed all link to
the standalone page under `essays/`. Pages are only rewritten when their
content changes, so a normal run touches just the new files.

## Running it

From the repository root:

```bash
pip install -r vellum/requirements.txt
export DEEPSEEK_API_KEY=...
python -m vellum.main
```

Rebuild the pages from existing posts, with no model call:

```bash
python -m vellum.build
```
