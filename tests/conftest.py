import pytest
from fastapi.testclient import TestClient

from helpdesk import config
from helpdesk.app import create_app
from helpdesk.engine import Answer


class FakeDesk:
    """Stands in for the real models so API tests are fast."""
    llm = None

    def ask(self, question):
        if "sick" in question:
            return Answer("answered", "en", "You get 12 days.", "leave", 0.95, 44, "Sick leave",
                          "(1) twelve days", related=[{"number": 45, "title": "Maternity leave"}])
        if "weather" in question:
            return Answer("off_topic", "en", "Not a work question.", "not_labour_law", 0.9)
        return Answer("hr", "en", "Sent to HR.", "ask_hr", 0.5, reason="not sure")


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(config, "HR_PASSWORD", "test-only")
    with TestClient(create_app(FakeDesk(), "sqlite://")) as c:
        yield c


@pytest.fixture
def hr():
    return ("hr", "test-only")
