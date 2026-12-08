# Haiku · 静寂

A daily haiku generator built on PocketFlow. Each morning it pulls a live news
headline, distils it into a 5-7-5 poem, pushes a notification via ntfy.sh, and
adds it to the top of `misc/haikus.txt`. The workflow then rebuilds
`seijaku.html` and commits both files.

## Flow

```mermaid
graph LR
    F[FetchHeadlinesNode] -->|default| G[GenerateHaiku]
    G -->|default| V[ValidateHaiku]
    V -->|invalid| G
    V -->|valid| E[EndNode]
```

| Node | Responsibility |
|---|---|
| `FetchHeadlinesNode` | NewsAPI fetch, falling back to curated themes |
| `GenerateHaiku` | DeepSeek generation with the haiku-master system instruction |
| `ValidateHaiku` | Pure-Python 5-7-5 check; per-line breakdown in the logs |
| `EndNode` | Finalises shared state for `main.py` |

## Layout

| Path | Purpose |
|---|---|
| `main.py` | Runs the flow, archives the haiku, rebuilds the page |
| `flow.py` | Wires the nodes into the PocketFlow graph |
| `build.py` | Parses `misc/haikus.txt` and renders `seijaku.html` |
| `../styles/seijaku.css` | The centred poem stream (tokens come from `styles/vellum.css`) |
| `nodes.py` | PocketFlow nodes and the syllable counter |
| `utils/call_llm.py` | Haiku wrapper around `llm/deepseek.py` |
| `utils/api_client.py` | NewsAPI client with an on-disk headline cache |

## Running it

From the repository root:

```bash
pip install -r haiku/requirements.txt
export DEEPSEEK_API_KEY=...     # required
export NEWS_API_KEY=...         # optional; curated themes are used without it
python -m haiku.main
```

Headlines are cached in `misc/headlines.json`. A second run on the same day
reuses that pool instead of spending NewsAPI quota, and a failed fetch falls
back to the most recent pool (up to a week old) before the curated themes.

Validation retries once at most. A poem whose lines are all within one
syllable of 5-7-5 is accepted, because the counter is a heuristic and
regenerating usually lands on the same metre.

To rebuild `seijaku.html` from the existing archive without calling the model:

```bash
python -m haiku.build
```

## The archive

`misc/haikus.txt` is plain text, newest entry first. Each entry is a timestamp,
a blank line, the three lines of the poem, and a `---` separator, which is also
what a hand-written entry needs:

```
2026-12-08 00:05:50

Frozen goalposts gleam
one end zone filled, one empty
snow covers the stripes

---
```

## Secrets

| Secret | Purpose |
|---|---|
| `DEEPSEEK_API_KEY` | Model access |
| `NEWS_API_KEY` | Live headlines (optional) |

`NTFY_TOPIC` is a plain workflow env value, not a secret. Nothing else is
needed: the workflow commits with the repository's own `GITHUB_TOKEN`.
