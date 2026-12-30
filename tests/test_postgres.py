"""Runs only when TEST_POSTGRES_URL points to a PostgreSQL with pgvector."""
import os

import numpy as np
import pytest
from sqlalchemy.orm import Session

from helpdesk.db import Question, connect, stats
from helpdesk.vectors import PgVectors

URL = os.getenv("TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_POSTGRES_URL is not set")


def test_pgvector_gives_the_same_scores_as_numpy():
    vectors = np.random.default_rng(1).normal(size=(20, 384))
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    store = PgVectors(connect(URL), vectors, "test")
    np.testing.assert_allclose(store.scores(vectors[3]), vectors @ vectors[3], atol=1e-4)


def test_question_is_saved():
    with Session(connect(URL)) as db:
        before = stats(db)["questions"]
        db.add(Question(text="test", language="en", status="answered", topic="leave",
                        confidence=1, section=44, answer="12 days"))
        db.flush()
        assert stats(db)["questions"] == before + 1
        db.rollback()
