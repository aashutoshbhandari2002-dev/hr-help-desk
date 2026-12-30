"""Uses the real search model. Skipped when it is not downloaded."""
import pytest

from helpdesk.config import E5_DIR

pytestmark = [pytest.mark.model, pytest.mark.skipif(
    not (E5_DIR / "model.onnx").exists(), reason="run scripts/download_models.py first")]


@pytest.fixture(scope="module")
def desk():
    from helpdesk.embedder import Embedder
    from helpdesk.engine import HelpDesk
    from helpdesk.search import LawSearch
    from helpdesk.topics import TopicModel
    embedder = Embedder()
    return HelpDesk(embedder, TopicModel(), LawSearch(embedder))


@pytest.mark.parametrize("question, section", [
    ("How is overtime paid?", 31),
    ("How many weeks of maternity leave do I get?", 45),
    ("What is the compulsory retirement age?", 147),
    ("बिरामी बिदा कति दिन पाइन्छ?", 44),
])
def test_finds_the_right_section(desk, question, section):
    a = desk.ask(question)
    assert a.status == "answered" and a.section == section


def test_does_not_answer_other_things(desk):
    assert desk.ask("What is the weather today?").status == "off_topic"
