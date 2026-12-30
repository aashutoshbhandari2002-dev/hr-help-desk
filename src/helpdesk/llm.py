"""Talk to a small LLM running on this computer. Swap it by changing LLM_URL."""
import logging
import re

import httpx

from .config import LLM_TIMEOUT, LLM_URL

log = logging.getLogger("helpdesk")

RULES = (
    "You help office staff in Nepal. Answer the question from the LAW text only, "
    "in one short, simple sentence. Copy numbers exactly. "
    "If the LAW text is about something else, reply NOT FOUND."
)

# two examples work better than long rules for such a small model
EXAMPLES = [
    ("LAW:\nWorkers who travel for the office get a daily travel allowance of 700 rupees. "
     "The claim must be made in 5 days.\n\nQUESTION: How soon do I ask for my trip money?",
     "You must claim your travel allowance within 5 days."),
    ("LAW:\nWorkers who travel for the office get a daily travel allowance of 700 rupees. "
     "The claim must be made in 5 days.\n\nQUESTION: Can I bring my dog to the office?",
     "NOT FOUND"),
]


def make_prompt(question, law, update=""):
    messages = [{"role": "system", "content": RULES}]
    for asked, answered in EXAMPLES:
        messages += [{"role": "user", "content": asked}, {"role": "assistant", "content": answered}]
    text = f"LAW:\n{update}\n{law}" if update else f"LAW:\n{law}"
    return messages + [{"role": "user", "content": f"{text}\n\nQUESTION: {question}"}]


class LocalLLM:
    """Works with any server that follows the OpenAI chat format, like llama.cpp."""

    def __init__(self, url=LLM_URL):
        self.url = url.rstrip("/")

    def write(self, question, law, update=""):
        body = {
            "messages": make_prompt(question, law, update),
            "temperature": 0, "max_tokens": 80,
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
