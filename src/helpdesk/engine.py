"""One question in, one answer out."""
import re
import time
from dataclasses import asdict, dataclass, field

import numpy as np

from .language import detect, to_search_text

# below this score we do not trust the search and ask a human
# picked with the dev questions
MIN_SCORE = 0.90

TEXT = {
    "off_topic": {
        "en": "This does not look like a question about work rules, so I cannot help with it.",
        "ne": "यो कामसम्बन्धी नियमको प्रश्न जस्तो लागेन, त्यसैले म मद्दत गर्न सक्दिनँ।"},
    "hr": {
        "en": "I am not sure about this one, so I have sent your question to HR. A person will reply.",
        "ne": "यसको पक्का उत्तर मसँग छैन, त्यसैले तपाईंको प्रश्न मानव संसाधन (HR) लाई पठाएको छु। एक जनाले जवाफ दिनुहुनेछ।"},
    "no_note": {
        "en": "",
        "ne": "यसको छोटो नेपाली सार तयार छैन। कृपया तलको कानुनको दफा हेर्नुहोस्।"},
}

NUMBER_WORDS = {w: str(i) for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
NUMBER_WORDS |= {"twenty": "20", "twenty-one": "21", "twenty-four": "24", "thirty": "30",
                 "thirty-five": "35", "forty-five": "45", "forty-eight": "48", "fifty": "50",
                 "fifty-eight": "58", "sixty": "60", "ninety": "90"}


@dataclass
class Answer:
    status: str              # answered, hr or off_topic
    language: str
    text: str
    topic: str
    confidence: float
    section: int | None = None
    section_title: str = ""
    section_text: str = ""
    update: str = ""
    note: str = ""           # plain note, shown under an llm answer
    written_by: str = ""     # llm, note or law
    related: list = field(default_factory=list)
    reason: str = ""
    ms: int = 0

    def as_dict(self):
        return asdict(self)


def plain_digits(text):
    return text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))


def numbers_in(text):
    text = plain_digits(text.lower().replace(",", ""))
    found = set(re.findall(r"\d+(?:\.\d+)?", text))
    for w in re.findall(r"[a-z]+(?:-[a-z]+)?", text):
        for part in (w, *w.split("-")):
            if part in NUMBER_WORDS:
                found.add(NUMBER_WORDS[part])
                if part == w:
                    break
    return found


def made_up_numbers(answer, source):
    """Numbers the answer uses that are not in the law text it was given."""
    return numbers_in(answer) - numbers_in(source)


class HelpDesk:
    def __init__(self, embedder, topics, search, llm=None):
        self.embedder, self.topics, self.search, self.llm = embedder, topics, search, llm

    def law_for_llm(self, number, vector):
        """The plain note, then the two closest parts of the section."""
        s = self.search.sections[number]
        where = np.flatnonzero(self.search.numbers == number)
        where = [i for i in where if self.search.chunks[i].kind == "law"]
        scores = self.search.store.scores(vector)
        closest = sorted(sorted(where, key=lambda i: -scores[i])[:2])
        return "\n".join(filter(None, [s["english"], *(self.search.chunks[i].text for i in closest)]))

    def ask(self, question):
        start = time.perf_counter()
        answer = self._ask(question.strip())
        answer.ms = round((time.perf_counter() - start) * 1000)
        return answer

    def _ask(self, question):
        language = detect(question)
        show = "en" if language == "en" else "ne"
        text = to_search_text(question)
        vector = self.embedder.questions([text])[0]
        topics = self.topics.predict(vector)
        topic = next(iter(topics))

        def stop(status, reason, score=0.0, **more):
            return Answer(status, language, TEXT[status][show], topic, round(score, 3),
                          reason=reason, **more)

        if topic == "not_labour_law":
            return stop("off_topic", "topic model: not a work question", topics[topic])

        ranked = self.search.rank(text, vector, topics)
        number, score = ranked[0]
        related = [{"number": n, "title": self.search.sections[n]["title"]} for n, _ in ranked[1:3]]
        if topic == "ask_hr":
            return stop("hr", "topic model: only HR can answer this", topics[topic])
        if score < MIN_SCORE:
            return stop("hr", "no section is close enough", score, related=related)

        s = self.search.sections[number]
        update = s["update"]["note"] if s["update"] else ""
        words, writer = self._write(question, show, number, s, update, vector)
        if words is None:
            return stop("hr", "the section found does not answer this", score, related=related)
        note = s["nepali" if show == "ne" else "english"]
        return Answer("answered", language, words, topic, round(score, 3), number, s["title"],
                      s["text"], update, note if writer == "llm" else "", writer, related)

    def _write(self, question, show, number, s, update, vector):
        if show == "ne":
            # the small LLM is weak in Nepali, so use the written note
            if s["nepali"]:
                return s["nepali"], "note"
            return TEXT["no_note"]["ne"], "law"
        if self.llm:
            law = self.law_for_llm(number, vector)
            if not (s["update"] and s["update"]["changes_answer"]):
                update = ""
            words = self.llm.write(question, law, update)
            if words and "NOT FOUND" in words.upper():
                return None, ""
            # throw the answer away if it has a number that is not in the law
            if words and not made_up_numbers(words, f"{law} {update} {question}"):
                return words, "llm"
        if s["english"]:
            return s["english"], "note"
        return s["text"], "law"
