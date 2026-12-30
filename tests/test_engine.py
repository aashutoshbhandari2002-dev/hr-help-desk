import numpy as np
import pytest

from helpdesk.engine import HelpDesk
from helpdesk.law import load_chunks, load_sections


class Topics:
    def __init__(self, topic="leave"):
        self.topic = topic

    def predict(self, vector):
        return {self.topic: 0.9}


class Embedder:
    def questions(self, texts):
        return np.ones((len(texts), 2))


class Search:
    """Always finds the section it is told to find."""

    def __init__(self, number, score=0.95):
        self.sections, self.chunks = load_sections(), load_chunks()
        self.numbers = np.array([c.section for c in self.chunks])
        self.store = self
        self.found = [(number, score), (1, 0.5), (2, 0.4)]

    def scores(self, vector):
        return np.zeros(len(self.chunks))

    def rank(self, *args):
        return self.found


class LLM:
    def __init__(self, reply):
        self.reply = reply

    def write(self, question, law, update=""):
        self.law, self.update = law, update
        return self.reply


def desk(number=44, topic="leave", score=0.95, llm=None):
    return HelpDesk(Embedder(), Topics(topic), Search(number, score), llm)


def test_good_llm_answer_is_used():
    a = desk(llm=LLM("You get 12 days of paid sick leave.")).ask("How many sick days?")
    assert (a.status, a.section, a.written_by) == ("answered", 44, "llm")


def test_llm_answer_with_a_made_up_number_is_thrown_away():
    a = desk(llm=LLM("You get 25 days.")).ask("How many sick days?")
    assert a.written_by == "note"
    assert "12 days" in a.text


def test_llm_not_found_goes_to_hr():
    assert desk(llm=LLM("NOT FOUND")).ask("Can I work from home?").status == "hr"


@pytest.mark.parametrize("llm", [None, LLM(None)])
def test_works_without_the_llm(llm):
    a = desk(llm=llm).ask("How many sick days?")
    assert a.status == "answered" and a.section == 44 and "twelve days" in a.section_text


def test_low_score_goes_to_hr():
    assert desk(score=0.5).ask("something odd").status == "hr"


def test_topics_that_are_never_answered():
    assert desk(topic="not_labour_law").ask("What is the weather?").status == "off_topic"
    assert desk(topic="ask_hr").ask("Where is my payslip?").status == "hr"


def test_nepali_question_gets_the_nepali_note():
    a = desk(llm=LLM("should not be used")).ask("बिरामी बिदा कति दिन?")
    assert a.language == "ne" and "१२ दिन" in a.text


def test_retirement_answer_uses_the_newer_law():
    llm = LLM("The retirement age is 60.")
    a = desk(147, llm=llm).ask("When do I retire?")
    assert "SIXTY" in llm.update and "60" in a.text and a.update
