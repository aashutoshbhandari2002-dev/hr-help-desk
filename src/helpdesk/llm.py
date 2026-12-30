"""Talk to a small LLM running on this computer. Swap it by changing LLM_URL."""
import logging
import re

import httpx

from .config import LLM_TIMEOUT, LLM_URL

log = logging.getLogger("helpdesk")

RULES = (
    "You help office staff in Nepal. Answer the question using only the LAW given. "
    "Use one or two short, simple sentences. Copy numbers exactly. "
    "A line that starts with NEWEST is a change to the law, so use it and ignore the old text. "
    "If the LAW does not answer the question, reply only: NOT FOUND"
)


class LocalLLM:
    """Works with any server that follows the OpenAI chat format, like llama.cpp."""

    def __init__(self, url=LLM_URL):
        self.url = url.rstrip("/")

    def write(self, question, law, update=""):
        text = "LAW:\n" + (f"NEWEST: {update}\n" if update else "") + law + "\n"
        text += f"\nQUESTION: {question}"
        body = {
            "messages": [{"role": "system", "content": RULES}, {"role": "user", "content": text}],
            "temperature": 0, "max_tokens": 120,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        try:
            reply = httpx.post(self.url + "/v1/chat/completions", json=body, timeout=LLM_TIMEOUT)
            reply.raise_for_status()
            answer = reply.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, ValueError) as error:
            log.warning("LLM did not answer: %s", error)
            return None
        return re.sub(r"<think>.*?</think>", "", answer, flags=re.S).strip()


def make_llm():
    return LocalLLM() if LLM_URL else None
