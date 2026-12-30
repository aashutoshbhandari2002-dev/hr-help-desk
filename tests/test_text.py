import csv

from helpdesk.config import DATA
from helpdesk.engine import made_up_numbers, numbers_in
from helpdesk.language import detect, to_search_text
from helpdesk.search import KeywordSearch, words


def test_language():
    assert detect("How many sick days?") == "en"
    assert detect("बिरामी बिदा कति दिन?") == "ne"
    assert detect("birami bida kati din?") == "rom"


def test_roman_nepali_becomes_devanagari():
    assert to_search_text("birami bida kati din?") == "बिरामी बिदा कति दिन?"
    assert to_search_text("How do I resign?") == "How do I resign?"


def test_numbers():
    assert numbers_in("fourteen weeks, 60 days") == {"14", "60"}
    assert numbers_in("६० दिन") == {"60"}
    assert numbers_in("Rs 100,000") == {"100000"}
    assert numbers_in("twenty-one days") == {"21"}


def test_made_up_numbers_are_caught():
    law = "A labour shall get paid sick leave of twelve days a year."
    assert made_up_numbers("You get 12 days.", law) == set()
    assert made_up_numbers("You get 15 days.", law) == {"15"}


def test_keyword_search_finds_the_matching_text():
    search = KeywordSearch(["paid sick leave", "overtime work pay", "trade union"])
    assert search.scores("overtime rules").argmax() == 1
    assert words("the leaves") == words("leave")


def test_test_questions_are_not_in_training():
    def read(name):
        with open(DATA / name, encoding="utf-8") as f:
            return {r["question"].strip().lower() for r in csv.DictReader(f)}
    train, dev, test = (read(f) for f in ("topic_train.csv", "dev_questions.csv", "test_questions.csv"))
    assert not train & test and not dev & test and not train & dev
