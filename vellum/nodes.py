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


def _first_title(markdown: str) -> str:
    """Return the first h1/h2 heading text, or "" when there is none."""
    match = re.search(r"(?m)^#{1,2}\s+(.+?)\s*$", markdown)
    return match.group(1).strip() if match else ""


def _recent_context(posts_dir: Path, limit: int = 5) -> str:
    """Titles and first lines of the newest essays, newest first.

    The model repeats its last shape unless it can see it. Showing the
    recent openings and closings lets each essay differ on purpose.
    """
    if not posts_dir.is_dir():
        return ""
    stamps = []
    for entry in posts_dir.glob("*.md"):
        match = POST_FILENAME.match(entry.name)
        if match:
            stamps.append((match.group(2), entry))
    lines = []
    for _, entry in sorted(stamps, reverse=True)[:limit]:
        try:
            body = [
                line.strip()
                for line in entry.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
        except OSError:
            continue
        title = _first_title("\n".join(body))
        opening = next((l for l in body if not l.startswith("#")), "")
        closing = body[-1] if len(body) > 1 else ""
        if title:
            lines.append(f"- Title: {title}")
            if opening:
                lines.append(f"  Opens: {opening[:110]}")
            if closing:
                lines.append(f"  Closes: …{closing[-90:]}")
    return "\n".join(lines)


# The voice, kept apart from the task so it reads as a standing instruction
# rather than one more line in a long user prompt.
ESSAY_SYSTEM = """You write short essays for a quiet personal site (Vellum). One unnamed narrator, plain and curious, writing for one reader. Sound like a person thinking, not a magazine performing thoughtfulness.

Hold to this voice on every essay:
- Have a view. Judge sparingly and admit uncertainty when it is real. A small aside or a dry joke is welcome where the subject allows it; solemn subjects stay plain.
- Prefer simple verbs (is, has, made, went) to dressed-up ones (serves as, stands as, features).
- Mix rhythm by hand: some short plain sentences, some longer ones. Do not end several sentences in a row with the same subject.
- Keep stock filler down. Dust, light, quiet and shadow earn their place only when this subject truly needs them."""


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
        return shared["selected_word"], _recent_context(Path(shared["posts_dir"]))

    def exec(self, inputs):
        word, recent = inputs
        context_block = (
            "Recent essays to differ from — do not reuse their title shape, "
            "opening move, or closing move:\n" + recent + "\n\n"
            if recent
            else ""
        )
        prompt = f"""Write a short, original essay (450–650 words) in markdown on the subject: '{word}'.

{context_block}1. Choose an angle before you write.
   The subject is a starting point, not the thesis. Find one true, concrete thing about it that most people do not know, or one question it actually raises. Build the essay on that. Do not summarise the subject from top to bottom; choose an angle and stay with it.

2. Tone. Match the register to the subject.
   - Wit, irony, or absurdity (P.G. Wodehouse, Buster Keaton, Sherlock Holmes): agility, wry humour, dry observation. No cosmic solemnity.
   - Silence or restraint (Zen, Wabi-sabi, Seneca, Stoicism): austere economy. Short sentences. Little decoration.
   - Logic or science (Alan Turing, neural networks, quantum computing): exactitude and plain mechanism. Say how the thing works before you say what it means.
   - History or tragedy (Achilles, French Revolution, Akhenaten): unsparing clarity. Name costs and agents; do not float above the event.

3. Ground it in true, checkable detail.
   - Use at least two specific, verifiable facts, dates, names, or numbers drawn from real knowledge of the subject. Prefer the odd true detail to a general claim.
   - Physical detail is welcome when it is true or clearly general (the grain of oak, dry salt). Do NOT invent an eyewitness scene: no made-up visit, room, weather, or conversation presented as fact. If you imagine, mark it as imagined ("Picture…", "Suppose…").
   - No invented quotations from real people. Say what a person did or wrote in your own words, or use a saying you are sure they said.

4. Structure. Vary it; do not follow a recipe.
   - 3 to 5 paragraphs, varied in length. The middle is the argument or the scene, not filler.
   - Openings to avoid repeating the recent ones above. Vary yours: a plain statement, a question, a date, a small true anecdote, a definition, or a scene only when it is true.
   - Endings to vary as well. You may end on an image, but not every time. A judgement, a question, an unfinished thought, or a flat plain sentence are all fine endings.
   - Do NOT announce the structure ("Yet here is the turn", "The turn arrives"). Let tension or paradox build in the prose itself.

5. Sound human. Cut these habits.
   - "Not X but Y" constructions and split versions ("It is not … It is …"). State the point directly. Keep a contrast only when both halves carry information.
   - A short closing sentence that only repeats the paragraph before it ("That is the real win", "That distinction matters"). One short sentence may carry emphasis only when it adds a new fact.
   - Deep-sounding sayings with no detail under them ("at its core", "the real question is", "X is the language of Y"). Say the specific claim instead.
   - Forced triads ("the X, the Y, and the Z") unless the subject truly has three parts. Prefer one strong example to three parallel ones.
   - Em dashes used as the default connector. At most one or two per essay. Use a full stop, a comma, or brackets instead.
   - Stock AI vocabulary: delve, furthermore, moreover, intricate, pivotal, crucial, landscape (abstract), tapestry, testament, resonate, underscore, showcase, vibrant. Use plain words.
   - Metaphor jobs announced in the text ("As a cartographer of…", "As a weaver of…"). Embody the voice; never label it.
   - Neat moral conclusions ("In the end…", "Ultimately…"). Do not package the essay into a lesson.
   - Short fragments in a row for drama. One fragment can work; a row of them reads as staged.

6. Title. Plain, specific, and not templated.
   - Do NOT begin with The, A, or An. Name the thing itself: "Hill of Salt and Light", not "The Hill of Salt and Light".
   - Plain nouns and place names usually beat clever constructions: "Salt and Light", "Amarna Dust", "Low Lamp".
   - Do NOT write "The [noun] That [verb]s" or "The [noun] of [noun]". That shape repeats across essays and gives the game away.
   - Strong titles already proven here: "Sixth Shelf, Third Gallery" and "Where the Future Stops Sending Postcards". Aim for that plain, specific kind.
   - Vary the title shape against the recent titles above. If a recent title was a metaphor, this one can be plain.
   - Prefer a title you could defend in conversation. If it sounds like a generated headline, rewrite it plainer.

7. Format.
   - Begin with the title as a top-level heading: # Title
   - No standalone blockquote unless a real, memorable saying demands it.
   - Output ONLY the markdown document. No code fences, no preamble, no closing note.
"""
        cleaned = call_llm(
            prompt, system_instruction=ESSAY_SYSTEM, temperature=0.8, max_tokens=1350
        ).strip()
        # Strip an accidental code fence if the model ignores the instruction.
        if cleaned.startswith("```markdown"):
            cleaned = cleaned[len("```markdown"):].strip()
        elif cleaned.startswith("```"):
            cleaned = cleaned[len("```"):].strip()
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3].strip()
        # Second pass: cut AI tells the first draft still carries. The
        # system voice applies here too, so the rewrite stays in register.
        edit_prompt = (
            "Edit the essay below to sound like a person. Keep every true "
            "fact, the title, and the meaning. Change only the surface:\n"
            "- Remove 'not X but Y' constructions and split versions. State "
            "the point directly.\n"
            "- Remove short closing sentences that only repeat the paragraph "
            "before them.\n"
            "- Replace deep-sounding sayings ('at its core', 'the real "
            "question is', 'X is the language of Y') with the specific claim.\n"
            "- Cut forced triads to one strong example.\n"
            "- Cut em dashes to at most two; use a full stop, comma, or "
            "brackets instead.\n"
            "- Replace stock words (delve, furthermore, moreover, intricate, "
            "pivotal, crucial, tapestry, testament, resonate, underscore, "
            "showcase, vibrant) with plain words.\n"
            "- Remove neat moral conclusions ('In the end…', 'Ultimately…') "
            "and rows of short fragments.\n"
            "Output ONLY the edited essay in markdown.\n\n---\n" + cleaned
        )
        edited = call_llm(
            edit_prompt, system_instruction=ESSAY_SYSTEM, temperature=0.8, max_tokens=1350
        ).strip()
        if edited.startswith("```markdown"):
            edited = edited[len("```markdown"):].strip()
        elif edited.startswith("```"):
            edited = edited[len("```"):].strip()
        if edited.endswith("```"):
            edited = edited[:-3].strip()
        # Keep the edit only when it keeps the heading and roughly the length.
        if _first_title(edited) and len(edited) > 0.6 * len(cleaned):
            cleaned = edited
        # One retry if the title still leads with an article. The build drops
        # the article in the common frames, but a rewrite chosen by the model
        # reads better than a mechanical cut.
        title = _first_title(cleaned)
        attempts = 0
        while title and re.match(r"(?i)^(the|a|an)\s", title) and attempts < 2:
            attempts += 1
            retry = (
                f"Rewrite ONLY the title of the essay below. The new title must "
                f"not begin with The, A, or An, and must keep the plain, "
                f"specific sense of the old one. Name the thing itself. "
                f"Reply with ONLY the new title as one markdown heading, "
                f"like: # Hill of Salt and Light\n\n---\n{cleaned}"
            )
            rewritten = call_llm(retry, temperature=0.7, max_tokens=80).strip()
            new_title = _first_title(rewritten)
            if not new_title:
                break
            cleaned = re.sub(
                r"^#{1,2}\s+.*$", f"# {new_title}", cleaned, count=1, flags=re.MULTILINE
            )
            title = new_title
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
