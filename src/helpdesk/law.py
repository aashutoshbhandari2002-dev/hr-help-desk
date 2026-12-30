"""Load the law, the updates and the plain notes."""
import csv
import json
import re
from functools import lru_cache
from typing import NamedTuple

from .config import DATA
from .language import to_search_text


def _read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


@lru_cache
def load_sections():
    updates = {u["section"]: u for u in _read("law_updates.json")["updates"]}
    nepali = _read("nepali_notes.json")["notes"]
    english = _read("english_notes.json")["notes"]
    sections = {}
    for s in _read("sections.json")["sections"]:
        s["update"] = updates.get(s["number"])
        s["nepali"] = nepali.get(str(s["number"]), "")
        s["english"] = english.get(str(s["number"]), "")
        sections[s["number"]] = s
    return sections


def split_parts(text):
    """Cut a section at (1), (2), (3)... so long sections do not hide details."""
    parts, start, number = [], 0, 1
    for m in re.finditer(r"\((\d{1,2})\) ", text):
        before = text[:m.start()].rstrip()
        # skip mentions like "pursuant to sub-section (1)"
        if int(m.group(1)) == number and (not before or before[-1] in ".:"):
            if m.start() > start:
                parts.append(text[start:m.start()].strip())
            start, number = m.start(), number + 1
    parts.append(text[start:].strip())
    return [p for p in parts if p]


class Chunk(NamedTuple):
    section: int
    text: str
    kind: str    # law, note or question


def load_questions(name):
    with open(DATA / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def example_questions():
    """Questions already matched to a section: training ones, and ones HR corrected."""
    rows = load_questions("topic_train.csv") + load_questions("hr_corrections.csv")
    return [r for r in rows if r["section"]]


@lru_cache
def load_chunks(with_notes=True, with_questions=True):
    """Small pieces of text used for search."""
    chunks = []
    for n, s in load_sections().items():
        for part in split_parts(s["text"]):
            chunks.append(Chunk(n, f"{s['title']}. {part[:1200]}", "law"))
        if s["update"]:
            chunks.append(Chunk(n, f"{s['title']}. {s['update']['note']}", "note"))
        if with_notes:
            chunks += [Chunk(n, note, "note") for note in (s["english"], s["nepali"]) if note]
    if with_questions:
        # a new question that looks like an old one should reach the same section
        chunks += [Chunk(int(r["section"]), to_search_text(r["question"]), "question")
                   for r in example_questions()]
    return chunks
