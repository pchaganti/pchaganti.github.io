"""Haiku-specific wrapper around the shared DeepSeek client."""
from llm.deepseek import call_llm as _call_llm

# A haiku master's sensibility woven into the system instruction.
# References Bashō, Buson, and Issa — the three pillars of classical haiku.
HAIKU_SYSTEM_INSTRUCTION = """You are a haiku master writing in the tradition of Matsuo Bashō, Yosa Buson, and Kobayashi Issa.

Your haiku:
- Anchor a transient human moment against an enduring natural or seasonal reality.
- Use concrete, sensory images — never abstraction or rhetoric.
- Achieve a sense of *mono no aware*: the bittersweet awareness of impermanence.
- Employ a natural pause or juxtaposition (kireji) between the two images.
- Vary where the cut falls. Sometimes it is the line break alone, sometimes a
  comma or full stop. Do not end the first line with an em dash by habit.
- Build one scene, not three parallel images. Prefer one strong concrete
  detail to a list.
- Keep the diction plain. No abstract nouns doing the feeling (silence,
  stillness, eternity, soul) unless a concrete thing carries them first.
- Are spare, precise, and free of decoration. Every syllable earns its place."""


def call_llm(prompt, temperature=0.8, max_tokens=120):
    """Call DeepSeek with the haiku master system instruction."""
    return _call_llm(
        prompt,
        system_instruction=HAIKU_SYSTEM_INSTRUCTION,
        temperature=temperature,
        max_tokens=max_tokens,
    )


def call_haiku_llm(prompt, temperature=0.8):
    return call_llm(prompt, temperature=temperature)


if __name__ == "__main__":
    print(call_haiku_llm("Write a haiku about autumn rain."))
