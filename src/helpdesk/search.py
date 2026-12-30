"""Find the right sections: by keyword, by meaning, or both together."""
import hashlib
import math
import re
from collections import Counter

import numpy as np

from .config import MODELS
from .law import load_chunks, load_sections
from .topics import CHAPTERS

STOP = set("""a an the is are was be been do does did i my me we our you your he she it they them
to of in on for and or if at by from with this that can could will would shall should may must have
has had how what when who which why where many much get got am not no any there after before
as so than then up out into about""".split())


def words(text):
    text = text.lower()
    found = re.findall(r"[a-z0-9.]+|[\u0900-\u097f]+", text)
    out = []
    for w in found:
        w = w.strip(".")
        if not w or w in STOP:
            continue
        # cut simple endings so "leaves" matches "leave"
        if w.isascii():
            for end in ("ing", "ed", "s"):
                if w.endswith(end) and len(w) - len(end) >= 3:
                    w = w[:-len(end)]
                    break
            if len(w) > 3:
                w = w.removesuffix("e")
        out.append(w)
    return out


class KeywordSearch:
    """BM25: rare matching words count more, long texts count less."""

    def __init__(self, chunks, k=1.5, b=0.75):
        self.docs = [Counter(words(text)) for text in chunks]
        self.lengths = np.array([sum(d.values()) for d in self.docs])
        self.average = self.lengths.mean()
        self.k, self.b = k, b
        seen = Counter(w for d in self.docs for w in d)
        n = len(self.docs)
        self.rarity = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in seen.items()}

    def scores(self, question):
        out = np.zeros(len(self.docs))
        for w in set(words(question)):
            if w not in self.rarity:
                continue
            count = np.array([d.get(w, 0) for d in self.docs])
            size = self.k * (1 - self.b + self.b * self.lengths / self.average)
            out += self.rarity[w] * count * (self.k + 1) / (count + size)
        return out


class MemoryVectors:
    """Keep the law vectors in memory. Used with SQLite and in tests."""

    def __init__(self, vectors):
        self.vectors = vectors

    def scores(self, vector):
        return self.vectors @ vector


def law_key(chunks):
    """A short code that changes when the law text changes."""
    return hashlib.sha256("\n".join(c.text for c in chunks).encode()).hexdigest()[:16]


def law_vectors(embedder, chunks):
    """Vectors are saved, so only new text is worked out next time."""
    path = MODELS / "law_vectors.npz"
    keys = [hashlib.sha256(c.text.encode()).hexdigest() for c in chunks]
    saved = {}
    if path.exists():
        with np.load(path) as old:
            saved = dict(zip(old["keys"].tolist(), old["vectors"]))
    new = {k: c.text for k, c in zip(keys, chunks) if k not in saved}
    if new:
        saved |= dict(zip(new, embedder.passages(list(new.values()))))
        np.savez(path, keys=np.array(list(saved)), vectors=np.vstack(list(saved.values())))
    return np.vstack([saved[k] for k in keys])


class LawSearch:
    # these numbers were picked with the dev questions, not the test questions
    keyword_weight = 0.03
    topic_weight = 0.05
    # questions look like each other, so matching an old question counts a bit less
    question_cost = 0.01

    def __init__(self, embedder, store=None, with_notes=True, with_questions=True):
        self.sections = load_sections()
        self.chunks = load_chunks(with_notes, with_questions)
        self.numbers = np.array([c.section for c in self.chunks])
        self.is_question = np.array([c.kind == "question" for c in self.chunks])
        self.keyword = KeywordSearch([c.text for c in self.chunks])
        self.store = store or MemoryVectors(law_vectors(embedder, self.chunks))

    def rank(self, question, vector, topics=None, how="both", limit=5):
        """Return [(section number, score)], best first."""
        meaning = self.store.scores(vector) if how != "keyword" else 0
        word = self.keyword.scores(question) if how != "meaning" else 0
        if how == "keyword":
            total = word
        elif how == "meaning":
            total = meaning
        else:
            total = (meaning + self.keyword_weight * word / (word.max() + 5)
                     - self.question_cost * self.is_question)
        best = {}
        for n, score in zip(self.numbers.tolist(), total):
            best[n] = max(best.get(n, -1), float(score))
        if topics and how == "both":
            for topic, chance in topics.items():
                for n in best:
                    if self.sections[n]["chapter"] in CHAPTERS.get(topic, ()):
                        best[n] += self.topic_weight * chance
        return sorted(best.items(), key=lambda x: -x[1])[:limit]
