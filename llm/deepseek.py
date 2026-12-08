"""Shared DeepSeek chat client.

DeepSeek exposes an OpenAI-compatible Chat Completions endpoint, so a plain
`requests` call is enough — no SDK dependency. Keep this file free of any
secret: the key is read from the environment and never logged.
"""
import os
import time

import requests

DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
DEFAULT_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")
RETRY_STATUS = {429, 500, 502, 503, 504}


class LLMError(RuntimeError):
    """Raised when the model cannot produce a usable response."""


def call_llm(prompt, system_instruction=None, temperature=0.8, max_tokens=800, model=None):
    """Return the assistant text for a single-turn prompt."""
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise LLMError("DEEPSEEK_API_KEY is not set")

    messages = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": model or DEFAULT_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        # Thinking is enabled by default, and temperature is ignored while it
        # is on. These prompts want fast, plain generation.
        "thinking": {"type": "disabled"},
        "stream": False,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    last_error = ""
    for attempt in range(3):
        response = requests.post(DEEPSEEK_URL, json=payload, headers=headers, timeout=120)
        if response.status_code == 200:
            data = response.json()
            try:
                return data["choices"][0]["message"]["content"].strip()
            except (KeyError, IndexError, TypeError) as exc:
                raise LLMError("Unexpected DeepSeek response shape") from exc

        last_error = f"{response.status_code} {response.text[:300]}"
        if response.status_code not in RETRY_STATUS:
            break
        time.sleep(2 * (attempt + 1))

    raise LLMError(f"DeepSeek request failed: {last_error}")


if __name__ == "__main__":
    print(call_llm("Write one sentence about autumn rain.", max_tokens=60))
