"""Write one essay, then rebuild vellum.html, the archive and feed.xml.

Everything lives in this repo: posts/*.md is the corpus, vellum.html is the
page. The workflow stages and commits the results.
"""
import sys
from pathlib import Path

from pocketflow import Flow

from .build import build_html, get_post_data
from .nodes import GeneratePostNode, ReadWordsNode, SelectWordNode

REPO_ROOT = Path(__file__).resolve().parents[1]
POSTS_DIR = REPO_ROOT / "posts"
WORDS_FILE = Path(__file__).resolve().parent / "words.txt"


def create_blog_flow():
    read_words = ReadWordsNode()
    select_word = SelectWordNode()
    generate_post = GeneratePostNode()

    read_words >> select_word >> generate_post
    return Flow(start=read_words)


def main() -> int:
    shared = {
        "words_file": str(WORDS_FILE),
        "posts_dir": str(POSTS_DIR),
    }
    create_blog_flow().run(shared)

    print(f"Selected word: {shared['selected_word']}")
    print(f"Blog post saved to: {shared['post_file']}")

    post_data = get_post_data()
    if not post_data:
        print("No posts found; nothing to build.")
        return 1

    build_html(post_data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
