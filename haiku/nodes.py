import random
import re
from pathlib import Path

from pocketflow import Node

from .utils.api_client import (
    FALLBACK_THEMES,
    cache_is_fresh,
    cache_is_usable,
    fetch_news_headlines,
    load_headline_cache,
    save_headline_cache,
)
from .utils.call_llm import call_haiku_llm


# ---------------------------------------------------------------------------
# Syllable counting — a lightweight pure-Python implementation.
# Based on the standard heuristic: count vowel groups, handle silent 'e', etc.
# Good enough for 5-7-5 validation without a heavyweight dependency.
# ---------------------------------------------------------------------------

VOWELS = "aeiouy"

# Words the vowel-group heuristic cannot get right. Keep this list short: it is
# for words that show up in poetry, not a general pronunciation dictionary.
IRREGULAR = {
    "poem": 2, "poems": 2, "poet": 2, "poets": 2, "poetry": 3,
    "being": 2, "doing": 2, "seeing": 2, "freeing": 2,
    "every": 2, "rhythm": 2, "rhythms": 2,
    "people": 2, "choir": 2, "choirs": 2, "colonel": 2,
    "business": 2, "science": 2, "idea": 3, "cafe": 2, "café": 2,
}


def _vowel_groups(word: str) -> int:
    """Count runs of adjacent vowels."""
    count = 0
    previous_was_vowel = False
    for char in word:
        is_vowel = char in VOWELS
        if is_vowel and not previous_was_vowel:
            count += 1
        previous_was_vowel = is_vowel
    return count


def count_syllables(word: str) -> int:
    """Estimate syllables for one English word.

    Vowel groups, corrected for silent final 'e', plural '-es', syllabic '-le'
    ("gamble", "whistle") and silent '-ed'. A miscount here makes the model
    regenerate a poem that was already correct, so the cases that actually
    occur in poetry are handled explicitly.
    """
    word = word.lower().strip(".,!?;:\"'—-")
    # Possessive "'s" is not a syllable; drop it before anything else.
    word = re.sub(r"['’]s$", "", word)
    if not word:
        return 0
    if word in IRREGULAR:
        return IRREGULAR[word]
    if len(word) == 1:
        return 1 if word in VOWELS else 0

    # '-man' / '-men' always carries its own syllable: line-man, fire-man,
    # po-lice-man. Deciding the prefix separately avoids the silent 'e' in
    # "line" inflating the count.
    if word.endswith(("man", "men")) and len(word) > 3:
        return count_syllables(word[:-3]) + 1

    # Plural / third-person '-s': judge the base word, except where '-es' is a
    # syllable of its own ("roses", "boxes", "watches", "dragonflies").
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        stem = word[:-1]
        sounded_es = stem.endswith("e") and len(stem) > 2 and (
            stem[-2] in "sxzcgi" or stem.endswith(("che", "she"))
        )
        if sounded_es:
            return _vowel_groups(stem)
        word = stem

    count = _vowel_groups(word)

    # A consonant followed by '-le' is its own syllable: gam-ble, whis-tle.
    syllabic_le = word.endswith("le") and len(word) > 2 and word[-3] not in VOWELS

    # Silent final 'e' ("stone", "pale").
    if word.endswith("e") and count > 1:
        count -= 1

    if syllabic_le:
        count += 1

    # Silent '-ed' ("walked") unless preceded by t/d ("painted", "wanted").
    if (
        word.endswith("ed")
        and len(word) > 3
        and word[-3] not in VOWELS
        and not word.endswith(("ted", "ded"))
    ):
        count -= 1

    return max(1, count)


def count_line_syllables(line: str) -> int:
    """Count total syllables across all words in a line.

    Split on anything that is not a letter, so "down—the" and "crowd's"
    tokenise correctly; a plain str.split() glued words across em dashes.
    """
    words = re.findall(r"[A-Za-z]+(?:['’][A-Za-z]+)?", line)
    return sum(count_syllables(w) for w in words)


def validate_syllable_structure(haiku_text: str):
    """
    Check that the haiku has exactly three lines with 5, 7, 5 syllables.
    Returns (is_valid: bool, breakdown: list[tuple[str, int, int]])
    where breakdown is [(line, actual_count, expected_count), ...].
    """
    lines = [l.strip() for l in haiku_text.strip().splitlines() if l.strip()]
    if len(lines) != 3:
        return False, []

    expected = [5, 7, 5]
    breakdown = []
    valid = True
    for line, exp in zip(lines, expected):
        actual = count_line_syllables(line)
        breakdown.append((line, actual, exp))
        if actual != exp:
            valid = False

    return valid, breakdown


# ---------------------------------------------------------------------------
# PocketFlow Nodes
# ---------------------------------------------------------------------------


def _recent_haiku(archive: Path, limit: int = 3) -> str:
    """The newest poems' first lines and shapes, for variation.

    Without this the model repeats its last move: for weeks every poem
    ended line one with an em dash. Naming the recent shape lets it dress
    the same scene or cut differently on purpose.
    """
    try:
        text = archive.read_text(encoding="utf-8")
    except OSError:
        return ""
    blocks = [b.strip() for b in text.split("---") if b.strip()]
    snippets = []
    for block in blocks[:limit]:
        poem = [l.strip() for l in block.splitlines()[2:] if l.strip()]
        shape = []
        for line in poem:
            if line.endswith(("\u2014", "\u2013", "-")):
                shape.append("ends line with dash")
            if "\u2014" in line or "\u2013" in line:
                shape.append("dash inside line")
        note = "; ".join(dict.fromkeys(shape)) or "no dash"
        if poem:
            snippets.append(f"- {poem[0]} … ({note})")
    return "\n".join(snippets)


class FetchHeadlinesNode(Node):
    """Fetch today's news headlines; fall back to curated themes on failure."""

    def prep(self, shared):
        return shared

    def exec(self, shared):
        cache_path = shared.get("headlines_cache")
        cache_date, cached = load_headline_cache(cache_path) if cache_path else ("", [])

        if cached and cache_is_fresh(cache_date):
            # A re-run on the same day should not spend NewsAPI quota again.
            print(f"Reusing {len(cached)} headlines cached today.")
            headlines, source = cached, "cache"
        else:
            headlines = fetch_news_headlines(
                {"language": "en", "pageSize": 20, "sortBy": "publishedAt"}
            )
            if headlines:
                print(f"Fetched {len(headlines)} headlines from NewsAPI.")
                if cache_path:
                    save_headline_cache(cache_path, headlines)
                source = "newsapi"
            elif cached and cache_is_usable(cache_date):
                print("NewsAPI unavailable — reusing the last cached headlines.")
                headlines, source = cached, "stale-cache"
            else:
                headlines, source = [], "fallback"

        if headlines:
            selected = random.choice(headlines)
        else:
            print("No headlines available — using curated fallback themes.")
            selected = random.choice(FALLBACK_THEMES)
            source = "fallback"

        shared["source"] = source
        shared["headline"] = selected
        print(f"Selected theme: {selected}")
        return "default"

    def post(self, shared, prep_res, exec_res):
        return exec_res


class GenerateHaiku(Node):
    """Generate a haiku from a news headline or fallback theme."""

    def prep(self, shared):
        return shared

    def exec(self, shared):
        headline = shared.get("headline", "")
        attempt = shared.get("generate_attempts", 0) + 1
        shared["generate_attempts"] = attempt
        print(f"GenerateHaiku: attempt {attempt}…")

        repo_root = Path(__file__).resolve().parents[1]
        recent = _recent_haiku(repo_root / "misc" / "haikus.txt")
        recent_block = (
            "Recent poems — do not reuse their image or their cut:\n"
            + recent
            + "\n\n"
            if recent
            else ""
        )

        hint = shared.get("syllable_hint", "")
        hint_block = (
            f"Note on the previous attempt: {hint}. Fix only those lines.\n\n"
            if hint
            else ""
        )

        prompt = f"""Today's news headline: "{headline}"

{recent_block}{hint_block}Write a single haiku inspired by this headline.

Requirements:
- Exactly three lines.
- Line 1: exactly 5 syllables.
- Line 2: exactly 7 syllables.
- Line 3: exactly 5 syllables.
- Do NOT include a title, label, attribution, or any explanation — only the three lines.
- Do NOT mention counts or syllables in your answer.
- Ground the poem in a vivid, concrete image (a sound, a texture, a colour, a movement). One scene, one strong detail. Do not dress the same scene twice.
- Let the connection to the headline be felt, not stated.
- Vary the cut. The line break alone can be the pause. Do not end line 1 with an em dash unless this poem truly needs it. A comma, a full stop, or nothing also work.
- Use plain words. One concrete thing is enough; do not add a second image to explain the first.

Write only the haiku:"""

        raw = call_haiku_llm(prompt)
        # Strip any markdown fences or leading/trailing whitespace
        cleaned = re.sub(r"```[a-z]*\n?", "", raw).strip("`").strip()
        shared["haiku"] = cleaned
        print(f"Generated:\n{cleaned}")
        return "default"

    def post(self, shared, prep_res, exec_res):
        return exec_res


class ValidateHaiku(Node):
    """
    Validate the 5-7-5 syllable structure.
    If invalid, bump the attempt counter and loop back to GenerateHaiku.
    After MAX_VALIDATE_FAILURES, accept the best available poem.
    """

    MAX_VALIDATE_FAILURES = 2  # the first poem plus one retry

    def prep(self, shared):
        return shared

    def exec(self, shared):
        haiku_text = shared.get("haiku", "")
        validate_failures = shared.get("validate_failures", 0)

        is_valid, breakdown = validate_syllable_structure(haiku_text)

        for line, actual, expected in breakdown:
            marker = "✓" if actual == expected else "✗"
            print(f"  {marker} '{line}' → {actual} syllables (expected {expected})")

        if is_valid:
            print("ValidateHaiku: ✓ Structure valid (5-7-5).")
            shared["validated"] = True
            return "valid"

        # The counter is a heuristic. A line that is off by one syllable is
        # more likely a miscount than a bad poem, and regenerating costs a
        # model call and usually lands in the same place.
        close_enough = bool(breakdown) and all(
            abs(actual - expected) <= 1 for _, actual, expected in breakdown
        )
        if close_enough:
            print("ValidateHaiku: within one syllable on every line; accepting.")
            shared["validated"] = False
            return "valid"

        validate_failures += 1
        shared["validate_failures"] = validate_failures
        print(f"ValidateHaiku: invalid (attempt {validate_failures}/{self.MAX_VALIDATE_FAILURES}).")

        # Feedback helps the retry land on the metre instead of guessing
        # again. The breakdown says which lines missed and by how much.
        if validate_failures >= self.MAX_VALIDATE_FAILURES:
            print("ValidateHaiku: accepting best-effort poem after the retry.")
            shared["validated"] = False
            return "valid"

        hint = ", ".join(
            f"line {i + 1} has {actual}, needs {expected}"
            for i, (_, actual, expected) in enumerate(breakdown)
            if actual != expected
        )
        if hint:
            shared["syllable_hint"] = hint
            print(f"ValidateHaiku: retry hint → {hint}")

        return "invalid"

    def post(self, shared, prep_res, exec_res):
        return exec_res


class EndNode(Node):
    """Final node — sets the output for main.py to consume."""

    def prep(self, shared):
        return shared

    def exec(self, shared):
        validated = shared.get("validated", False)
        status = "validated" if validated else "best-effort"
        print(f"Haiku finalised ({status}).")
        return "default"

    def post(self, shared, prep_res, exec_res):
        return exec_res
