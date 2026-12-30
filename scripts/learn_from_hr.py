"""Copy HR's corrections from the database into the training files.

After this, run train_topic_model.py and evaluate.py to see if it helped.
"""
import csv
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from helpdesk.config import DATA, DATABASE_URL  # noqa: E402
from helpdesk.db import Ticket, connect  # noqa: E402
from helpdesk.language import detect  # noqa: E402
from helpdesk.law import load_questions, load_sections  # noqa: E402
from helpdesk.topics import topic_of  # noqa: E402


def as_row(question, section):
    chapter = load_sections()[section]["chapter"] if section else 0
    return {"question": question, "language": detect(question),
            "topic": topic_of(section, chapter), "section": section or ""}


def save(rows):
    known = {r["question"].lower() for r in load_questions("hr_corrections.csv")}
    new = [r for r in rows if r["question"].lower() not in known]
    with open(DATA / "hr_corrections.csv", "a", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, ["question", "language", "topic", "section"],
                       lineterminator="\n").writerows(new)
    return len(new)


def main():
    with Session(connect(DATABASE_URL)) as db:
        tickets = db.scalars(select(Ticket).where(Ticket.right_section.is_not(None)))
        rows = [as_row(t.question.text.strip(), t.right_section) for t in tickets]
    print("Added", save(rows), "corrections")


if __name__ == "__main__":
    main()
