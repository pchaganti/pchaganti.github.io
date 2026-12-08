import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List

import requests

# Curated fallback themes for when NewsAPI is unavailable or rate-limited.
# These are timeless human concerns that produce strong, grounded haiku.
FALLBACK_THEMES = [
    "Diplomatic talks stall as world leaders gather",
    "Markets close mixed amid uncertainty",
    "Scientists announce unexpected climate findings",
    "Wildfires spread across drought-stricken regions",
    "Space agency reveals new discoveries",
    "Harvest season begins across the northern hemisphere",
    "A long-running conflict reaches a fragile ceasefire",
    "Migration patterns shift as seasons change",
    "A historic election draws record turnout",
    "Floods displace thousands along a river delta",
]

# How long a cached headline pool stays usable when the API is down.
CACHE_MAX_AGE_DAYS = 7


def fetch_news_headlines(api_params: Dict) -> List[str]:
    """Fetch current headlines from NewsAPI.org. Returns an empty list on failure."""
    api_key = os.getenv("NEWS_API_KEY")
    if not api_key:
        return []

    url = "https://newsapi.org/v2/top-headlines"
    headers = {"X-Api-Key": api_key}

    try:
        response = requests.get(url, headers=headers, params=api_params, timeout=10)
        response.raise_for_status()
        articles = response.json().get("articles", [])
        return [
            article["title"]
            for article in articles
            if article.get("title") and "[Removed]" not in article["title"]
        ]
    except requests.exceptions.RequestException as e:
        print(f"NewsAPI fetch failed: {e}")
        return []


def load_headline_cache(path: str) -> tuple[str, List[str]]:
    """Return (date, headlines) from the cache file, or ("", []) if unusable."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "", []

    headlines = [h for h in data.get("headlines", []) if isinstance(h, str) and h.strip()]
    return str(data.get("date", "")), headlines


def save_headline_cache(path: str, headlines: List[str]) -> None:
    if not headlines:
        return
    payload = {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "headlines": headlines,
    }
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")


def cache_is_fresh(cache_date: str) -> bool:
    """True when the cache was written today (UTC)."""
    return cache_date == datetime.now(timezone.utc).strftime("%Y-%m-%d")


def cache_is_usable(cache_date: str) -> bool:
    """True when the cache is recent enough to stand in for a failed fetch."""
    try:
        stamp = datetime.strptime(cache_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return datetime.now(timezone.utc) - stamp <= timedelta(days=CACHE_MAX_AGE_DAYS)
