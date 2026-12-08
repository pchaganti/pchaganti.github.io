import os
import random
import re
from datetime import datetime, timedelta
from pathlib import Path

from pocketflow import Node

from llm.deepseek import call_llm

POST_FILENAME = re.compile(r"(.+?)_(\d{8}T\d{6})\.md$")
RECENT_DAYS = 30


def normalize_word(word: str) -> str:
    """Normalise a word/topic for comparison across filenames and lists."""
    return re.sub(r"[^a-z0-9]", "", word.lower())


class ReadWordsNode(Node):
    """Read the topic list."""

    def prep(self, shared):
        return shared["words_file"]

    def exec(self, filepath):
        with open(filepath, encoding="utf-8") as f:
            words = [line.strip() for line in f if line.strip()]
        return list(dict.fromkeys(words))  # de-dupe, keep order

    def post(self, shared, prep_res, exec_res):
        shared["words"] = exec_res
        return "default"


class SelectWordNode(Node):
    """Pick a random topic, avoiding anything used in the last 30 days."""

    def prep(self, shared):
        return shared["words"], Path(shared["posts_dir"])

    def exec(self, inputs):
        words, posts_dir = inputs
        cutoff = datetime.now() - timedelta(days=RECENT_DAYS)
        recent = set()

        if posts_dir.is_dir():
            for entry in posts_dir.iterdir():
                match = POST_FILENAME.match(entry.name)
                if not match:
                    continue
                try:
                    posted = datetime.strptime(match.group(2), "%Y%m%dT%H%M%S")
                except ValueError:
                    continue
                if posted >= cutoff:
                    recent.add(normalize_word(match.group(1)))

        available = [w for w in words if normalize_word(w) not in recent]
        return random.choice(available or words)

    def post(self, shared, prep_res, exec_res):
        shared["selected_word"] = exec_res
        return "default"


class GeneratePostNode(Node):
    """Write a short contemplative essay about the selected topic."""

    def prep(self, shared):
        return shared["selected_word"]

    def exec(self, word):
        prompt = f"""Write an original, short contemplative essay (400–520 words) in markdown on the subject: '{word}'.

### Craft & Demeanor:
1. Tone & Modality:
   - Match the register to the subject:
     * If the subject has wit, irony, or absurdity (e.g., P.G. Wodehouse, Buster Keaton, Sherlock Holmes), write with agility, wry humor, and dry observation rather than cosmic solemnity.
     * If the subject concerns silence or restraint (e.g., Zen, Wabi-sabi, Seneca, Stoicism), write with austere economy and quiet precision.
     * If the subject concerns logic or science (e.g., Alan Turing, Neural Networks), write with architectural curiosity and exactitude.
     * If the subject is historical or tragic (e.g., Achilles, French Revolution, Sophocles), write with unsparing human clarity.
   - Anchor thoughts in tactile, physical reality (the smell of damp lime, the click of a wooden gate, the grain of oak, dry salt, ink on vellum) rather than floating abstractions.

2. Banned Habits & Clichés (Strict Compliance):
   - BANNED WORDS: tapestry, resonance, resonant, vibration, crucible, loom, weaver, threshold, symphony, conduit, testament, cacophony, gossamer.
   - BANNED OPENINGS: Do NOT open with "[Subject] is not [X]; it is [Y]" or "To understand [Subject] is to...". Enter the thought or scene immediately.
   - BANNED PERSONAS: Do NOT announce your metaphorical job (never write "As a cartographer of...", "As a weaver of...", "I am a worker of..."). Embody the sensibility through your prose, never through an explicit label.
   - BANNED TURNS: Do NOT write "Yet here is the turn", "The turn arrives", or announce a shift. Let paradox or tension evolve naturally in the cadence of your thought.
   - BANNED ENDINGS: Do NOT conclude with "In the end", "Ultimately", or package the essay into a neat moral summary. End on a lingering image, question, or unresolved observation.
   - AVOID rhetorical tripartite clauses ("the X, the Y, and the Z") and constant symmetrical antitheses.

3. Structure & Markdown:
   - Begin with an evocative, unique title formatted as a top-level heading: # Title
   - Write 3 to 5 paragraphs of varied rhythm and sentence length.
   - Do NOT include a standalone blockquote unless there is an authentic, memorable aphorism that genuinely demands isolation.
   - Output ONLY the markdown document. Do not wrap in code blocks (no ```markdown) and do not include conversational preamble."""

        cleaned = call_llm(prompt, temperature=0.85, max_tokens=1200).strip()
        # Strip an accidental code fence if the model ignores the instruction.
        if cleaned.startswith("```markdown"):
            cleaned = cleaned[len("```markdown"):].strip()
        elif cleaned.startswith("```"):
            cleaned = cleaned[len("```"):].strip()
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3].strip()
        return cleaned

    def post(self, shared, prep_res, exec_res):
        posts_dir = Path(shared["posts_dir"])
        posts_dir.mkdir(parents=True, exist_ok=True)

        safe_word = re.sub(r"[^A-Za-z0-9_]", "_", shared["selected_word"].replace(" ", "_"))
        stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
        path = posts_dir / f"{safe_word}_{stamp}.md"
        path.write_text(exec_res, encoding="utf-8")

        shared["post_file"] = str(path)
        return "default"
