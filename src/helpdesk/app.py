"""The web app: staff page, HR page and the API."""
import logging
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .db import Question, Ticket, connect, now, stats
from .law import load_chunks, load_sections

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("helpdesk")
PAGES = Path(__file__).parent / "static"
login = HTTPBasic(auto_error=False)


def build_desk(engine):
    from .embedder import Embedder
    from .engine import HelpDesk
    from .llm import make_llm
    from .search import LawSearch, law_key, law_vectors
    from .topics import TopicModel

    embedder = Embedder()
    store = None
    if engine.dialect.name == "postgresql":
        from .vectors import PgVectors
        chunks = load_chunks()
        store = PgVectors(engine, law_vectors(embedder, chunks), law_key(chunks))
    return HelpDesk(embedder, TopicModel(), LawSearch(embedder, store), make_llm())


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class Feedback(BaseModel):
    helpful: bool


class Reply(BaseModel):
    reply: str = Field(min_length=2, max_length=3000)
    right_section: int | None = Field(default=None, ge=0, le=183)


def get_db(request: Request):
    with Session(request.app.state.engine) as session:
        yield session


Db = Annotated[Session, Depends(get_db)]


def hr_only(who: Annotated[HTTPBasicCredentials | None, Depends(login)]):
    if not config.HR_PASSWORD:
        return
    if not who or not secrets.compare_digest(who.password.encode(), config.HR_PASSWORD.encode()):
        raise HTTPException(401, "HR login needed", {"WWW-Authenticate": "Basic"})


def create_app(desk=None, database_url=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.engine = connect(database_url or config.DATABASE_URL)
        app.state.desk = desk or build_desk(app.state.engine)
        if not config.HR_PASSWORD:
            log.warning("HR_PASSWORD is empty, so anyone can open the HR page")
        yield
        app.state.engine.dispose()

    app = FastAPI(title="HR Help Desk", description="Answers staff questions from Nepal's labour law", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=PAGES), name="static")

    @app.middleware("http")
    async def write_log(request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        # only the path is logged, never the question
        log.info("%s %s %s %dms", request.method, request.url.path, response.status_code,
                 (time.perf_counter() - start) * 1000)
        return response

    @app.get("/", include_in_schema=False)
    def staff_page():
        return FileResponse(PAGES / "staff.html")

    @app.get("/hr", include_in_schema=False, dependencies=[Depends(hr_only)])
    def hr_page():
        return FileResponse(PAGES / "hr.html")

    @app.get("/api/health")
    def health(request: Request):
        return {"ok": True, "database": request.app.state.engine.dialect.name,
                "llm": getattr(request.app.state.desk, "llm", None) is not None}

    @app.post("/api/ask")
    def ask(body: Ask, request: Request, db: Db):
        answer = request.app.state.desk.ask(body.question)
        row = Question(text=body.question, language=answer.language, status=answer.status,
                       topic=answer.topic, confidence=answer.confidence, section=answer.section,
                       answer=answer.text, written_by=answer.written_by, reason=answer.reason,
                       related=answer.related, ms=answer.ms)
        db.add(row)
        db.flush()
        code = open_ticket(db, row) if answer.status == "hr" else None
        db.commit()
        return {"id": row.id, "ticket_code": code, **answer.as_dict()}

    def open_ticket(db, question):
        ticket = Ticket(question_id=question.id, code=secrets.token_hex(5))
        db.add(ticket)
        db.flush()
        return ticket.code

    def find(db, question_id):
        row = db.get(Question, question_id)
        if not row:
            raise HTTPException(404, "Question not found")
        return row

    @app.post("/api/questions/{question_id}/feedback")
    def feedback(question_id: int, body: Feedback, db: Db):
        row = find(db, question_id)
        row.helpful = body.helpful
        db.commit()
        return {"ok": True}

    @app.post("/api/questions/{question_id}/send-to-hr")
    def send_to_hr(question_id: int, db: Db):
        """Staff can ask for a person even when the app gave an answer."""
        row = find(db, question_id)
        if row.ticket:
            raise HTTPException(409, "This question is already with HR")
        code = open_ticket(db, row)
        db.commit()
        return {"ticket_code": code}

    @app.get("/api/tickets/{code}")
    def read_ticket(code: str, db: Db):
        ticket = db.scalar(select(Ticket).where(Ticket.code == code))
        if not ticket:
            raise HTTPException(404, "Ticket not found")
        return {"question": ticket.question.text, "reply": ticket.reply}

    @app.get("/api/sections/{number}")
    def section(number: int):
        s = load_sections().get(number)
        if not s:
            raise HTTPException(404, "The Act has sections 1 to 183")
        return s

    @app.get("/api/hr/tickets", dependencies=[Depends(hr_only)])
    def tickets(db: Db, done: bool = False):
        rows = db.scalars(select(Ticket).where(
            Ticket.reply.is_not(None) if done else Ticket.reply.is_(None))
            .order_by(Ticket.opened_at.desc() if done else Ticket.opened_at).limit(100))
        return [{"id": t.id, "opened_at": t.opened_at, "question": t.question.text,
                 "topic": t.question.topic, "reason": t.question.reason or "staff asked for a person",
                 "bot_answer": t.question.answer if t.question.status == "answered" else "",
                 "section": t.question.section, "related": t.question.related,
                 "reply": t.reply} for t in rows]

    @app.post("/api/hr/tickets/{ticket_id}/reply", dependencies=[Depends(hr_only)])
    def reply(ticket_id: int, body: Reply, db: Db):
        ticket = db.get(Ticket, ticket_id)
        if not ticket:
            raise HTTPException(404, "Ticket not found")
        ticket.reply, ticket.replied_at = body.reply.strip(), now()
        ticket.right_section = body.right_section
        db.commit()
        return {"ok": True}

    @app.get("/api/hr/stats", dependencies=[Depends(hr_only)])
    def numbers(db: Db):
        return stats(db)

    return app


app = create_app()
