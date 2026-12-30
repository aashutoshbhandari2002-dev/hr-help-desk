"""Load the law, the updates and the plain notes."""
import json
import re
from functools import lru_cache

from .config import DATA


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


@lru_cache
def load_chunks(with_notes=True):
    """Small pieces of law used for search: (section number, text)."""
    chunks = []
    for n, s in load_sections().items():
        for part in split_parts(s["text"]):
            chunks.append((n, f"{s['title']}. {part[:1200]}"))
        if s["update"]:
            chunks.append((n, f"{s['title']}. {s['update']['note']}"))
        if with_notes:
            chunks += [(n, note) for note in (s["english"], s["nepali"]) if note]
    return chunks
