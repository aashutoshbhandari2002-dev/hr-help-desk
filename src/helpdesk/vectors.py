"""Keep the law vectors in PostgreSQL with pgvector."""
import numpy as np
from sqlalchemy import text


def as_text(vector):
    return "[" + ",".join(f"{x:.7f}" for x in vector) + "]"


class PgVectors:
    def __init__(self, engine, vectors, key):
        self.engine, self.count = engine, len(vectors)
        with engine.begin() as db:
            db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            db.execute(text(
                "CREATE TABLE IF NOT EXISTS law_vectors (law_key text, chunk int, "
                f"embedding vector({vectors.shape[1]}), PRIMARY KEY (law_key, chunk))"))
            saved = db.execute(text("SELECT count(*) FROM law_vectors WHERE law_key = :k"),
                               {"k": key}).scalar()
            if saved != len(vectors):
                db.execute(text("DELETE FROM law_vectors"))
                db.execute(text("INSERT INTO law_vectors VALUES (:k, :c, CAST(:v AS vector))"),
                           [{"k": key, "c": i, "v": as_text(v)} for i, v in enumerate(vectors)])
        self.key = key

    def scores(self, vector):
        # <=> is distance, so 1 - distance is how close the meaning is
        # the law has only a few hundred pieces, so checking all of them is quick
        with self.engine.connect() as db:
            rows = db.execute(text(
                "SELECT chunk, 1 - (embedding <=> CAST(:v AS vector)) FROM law_vectors "
                "WHERE law_key = :k"), {"v": as_text(vector), "k": self.key}).all()
        out = np.zeros(self.count)
        for chunk, score in rows:
            out[chunk] = score
        return out
