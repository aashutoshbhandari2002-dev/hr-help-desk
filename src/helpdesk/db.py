"""Tables for questions, HR hand-offs and feedback."""
from datetime import datetime, timezone

from sqlalchemy import (JSON, DateTime, Float, ForeignKey, Integer, String, Text, create_engine,
                        func, select)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship
from sqlalchemy.pool import StaticPool


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[int] = mapped_column(primary_key=True)
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    text: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(5))
    status: Mapped[str] = mapped_column(String(20), index=True)
    topic: Mapped[str] = mapped_column(String(30), index=True)
    confidence: Mapped[float] = mapped_column(Float)
    section: Mapped[int | None] = mapped_column(Integer)
    answer: Mapped[str] = mapped_column(Text)
    written_by: Mapped[str] = mapped_column(String(10), default="")
    reason: Mapped[str] = mapped_column(String(100), default="")
    related: Mapped[list] = mapped_column(JSON, default=list)
    ms: Mapped[int] = mapped_column(Integer, default=0)
    helpful: Mapped[bool | None] = mapped_column(default=None)
    ticket: Mapped["Ticket | None"] = relationship(back_populates="question")


class Ticket(Base):
    """A question waiting for a person in HR."""
    __tablename__ = "tickets"
    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"), unique=True)
    # the person who asked uses this secret code to read the reply
    code: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    reply: Mapped[str | None] = mapped_column(Text)
    # HR can say which section was the right one, 0 means the Act has no answer
    right_section: Mapped[int | None] = mapped_column(Integer)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    question: Mapped[Question] = relationship(back_populates="ticket")


def connect(url):
    options = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False}
        if url == "sqlite://":
            options["poolclass"] = StaticPool
    engine = create_engine(url, **options)
    Base.metadata.create_all(engine)
    return engine


def stats(session: Session):
    total = session.scalar(select(func.count(Question.id))) or 0
    by_status = dict(session.execute(
        select(Question.status, func.count()).group_by(Question.status)).all())
    by_topic = session.execute(
        select(Question.topic, func.count().label("n")).group_by(Question.topic)
        .order_by(func.count().desc())).all()
    helpful = dict(session.execute(
        select(Question.helpful, func.count()).where(Question.helpful.is_not(None))
        .group_by(Question.helpful)).all())
    return {
        "questions": total,
        "answered": by_status.get("answered", 0),
        "sent_to_hr": by_status.get("hr", 0),
        "off_topic": by_status.get("off_topic", 0),
        "waiting": session.scalar(
            select(func.count(Ticket.id)).where(Ticket.reply.is_(None))) or 0,
        "helpful": helpful.get(True, 0),
        "not_helpful": helpful.get(False, 0),
        "average_ms": round(session.scalar(select(func.avg(Question.ms))) or 0),
        "topics": [{"topic": t, "count": n} for t, n in by_topic],
    }
