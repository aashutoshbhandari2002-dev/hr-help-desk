"""Find the language, and change Nepali typed in English letters to Devanagari."""
import json
import re
from functools import lru_cache

from .config import DATA

# small words that show the sentence is Nepali
HINTS = {"kati", "kasari", "huncha", "hunchha", "cha", "chha", "ma", "ko", "garna", "garne",
         "paincha", "painchha", "milcha", "milchha", "malai", "mero", "ke", "kaha", "kahile",
         "din", "bida", "parcha", "kasle", "le", "ra", "ho"}


@lru_cache
def roman_words():
    return json.loads((DATA / "roman_nepali.json").read_text(encoding="utf-8"))


def detect(question):
    if re.search("[\u0900-\u097f]", question):
        return "ne"
    if len(HINTS & set(re.findall(r"[a-z]+", question.lower()))) >= 2:
        return "rom"
    return "en"


def to_search_text(question):
    """Romanised Nepali is changed word by word. Unknown words stay as they are."""
    if detect(question) != "rom":
        return question
    table = roman_words()
    return re.sub(r"[A-Za-z]+", lambda m: table.get(m.group().lower(), m.group()), question)
