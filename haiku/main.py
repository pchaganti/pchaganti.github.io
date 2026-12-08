"""Generate a haiku, archive it, and rebuild seijaku.html.

Data and page live in this repo: the archive is misc/haikus.txt and the
rendered page is seijaku.html. The workflow stages and commits both.
"""
import datetime as dt
import os
import sys
from pathlib import Path

import requests

from .build import build
from .flow import create_haiku_flow

REPO_ROOT = Path(__file__).resolve().parents[1]
HAIKU_FILE = REPO_ROOT / "misc" / "haikus.txt"
HEADLINES_FILE = REPO_ROOT / "misc" / "headlines.json"
SEIJAKU_FILE = REPO_ROOT / "seijaku.html"
NOTIFY_TOPIC = os.getenv("NTFY_TOPIC", "__seijaku")


def prepend_haiku(haiku_text: str) -> str:
    """Prepend a timestamped entry to the archive and return the new text."""
    current = HAIKU_FILE.read_text(encoding="utf-8") if HAIKU_FILE.exists() else ""
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    entry = f"{stamp}\n\n{haiku_text}\n\n---\n"
    updated = f"{entry}\n{current}" if current else entry
    HAIKU_FILE.parent.mkdir(parents=True, exist_ok=True)
    HAIKU_FILE.write_text(updated, encoding="utf-8")
    return updated


def send_notification(haiku_text: str, headline: str = "") -> None:
    """Push the haiku to ntfy.sh. Best effort: never fails the run."""
    title = "seijaku"
    if headline:
        # HTTP headers are latin-1 encoded — keep the title strictly ASCII.
        safe = headline.encode("ascii", errors="replace").decode("ascii")
        title = f"seijaku - {safe[:60]}" + ("..." if len(safe) > 60 else "")

    try:
        requests.post(
            f"https://ntfy.sh/{NOTIFY_TOPIC}",
            data=haiku_text.encode("utf-8"),
            headers={"Title": title},
            timeout=10,
        ).raise_for_status()
        print("ntfy.sh: notification sent.")
    except requests.RequestException as exc:
        print(f"ntfy.sh notification failed: {exc}")


def main() -> int:
    shared = {"headlines_cache": str(HEADLINES_FILE)}
    create_haiku_flow().run(shared)

    haiku_text = shared.get("haiku", "").strip()
    if not haiku_text:
        print("No haiku was generated.")
        return 1

    print(f"\n{haiku_text}\n")

    updated = prepend_haiku(haiku_text)
    build(updated, output_path=str(SEIJAKU_FILE))
    send_notification(haiku_text, shared.get("headline", ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
