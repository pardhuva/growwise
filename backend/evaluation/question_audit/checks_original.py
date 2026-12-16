"""Run the Python, FastAPI, SQLAlchemy and SQL answers of the original questions.

Needs a disposable PostgreSQL database in AUDIT_DATABASE_URL. Prints JSON:
question id -> whether running the code gave the keyed answer.
"""

import asyncio
import base64
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import ForeignKey, create_engine, event, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    selectinload,
)

results: dict[str, bool] = {}
engine = create_engine(os.environ["AUDIT_DATABASE_URL"])


def sql_checks() -> None:
    with engine.begin() as db:
        db.execute(text("DROP TABLE IF EXISTS audit_events"))
        db.execute(
            text("CREATE TABLE audit_events (user_id int, created_at timestamp, note text)")
        )
        db.execute(
            text(
                "INSERT INTO audit_events SELECT n % 1000, "
                "timestamp '2025-06-01' + n * interval '5 minutes', repeat('x', 50) "
                "FROM generate_series(1, 100000) n"
            )
        )

    def plan(where: str) -> tuple[str, float]:
        with engine.connect() as db:
            rows = db.execute(text(f"EXPLAIN SELECT * FROM audit_events WHERE {where}"))
            lines = "\n".join(row[0] for row in rows)
        return lines, float(lines.split("..")[1].split(" ")[0])

    by_user = "user_id = 42 AND created_at > '2026-01-01'"
    _, slow = plan(by_user)
    with engine.begin() as db:
        db.execute(text("CREATE INDEX ON audit_events (user_id, created_at)"))
        db.execute(text("ANALYZE audit_events"))
    with_index, fast = plan(by_user)
    only_date, date_cost = plan("created_at > '2026-01-01'")
    results["O4"] = "Index" in with_index and fast < slow / 10
    results["O6"] = "Index Cond" in with_index and fast < date_cost / 10

    try:
        with engine.begin() as db:
            db.execute(text("DELETE FROM audit_events WHERE user_id = 1"))
            db.execute(text("SELECT 1 / 0"))
    except Exception:
        pass
    with engine.connect() as db:
        left = db.execute(text("SELECT count(*) FROM audit_events WHERE user_id = 1"))
        results["O5"] = left.scalar() == 100


def token_checks() -> None:
    secret = "a-long-enough-secret-for-this-check"
    token = jwt.encode({"sub": "1"}, secret, algorithm="HS256")
    header, _, signature = token.split(".")
    other = base64.urlsafe_b64encode(b'{"sub":"2"}').rstrip(b"=").decode()
    try:
        jwt.decode(f"{header}.{other}.{signature}", secret, algorithms=["HS256"])
    except jwt.InvalidSignatureError:
        results["O8"] = True
    past = datetime.now(timezone.utc) - timedelta(minutes=1)
    try:
        jwt.decode(jwt.encode({"exp": past}, secret), secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        results["O9"] = True


def python_checks() -> None:
    def add_item(x, items=[]):  # noqa: B006
        items.append(x)
        return items

    add_item(1)
    results["O20"] = add_item(2) == [1, 2]

    class OnlyEnter:
        def __enter__(self): ...

    class Both(OnlyEnter):
        def __exit__(self, *error): ...

    with Both():
        pass
    try:
        with OnlyEnter():
            pass
    except TypeError as error:
        results["O21"] = "__exit__" in str(error)

    class Probe:
        compared = 0

        def __init__(self, n):
            self.n = n

        def __hash__(self):
            return hash(self.n)

        def __eq__(self, other):
            Probe.compared += 1
            return self.n == other.n

    def comparisons(kind) -> int:
        items = kind(Probe(n) for n in range(2000))
        Probe.compared = 0
        assert Probe(1999) in items
        return Probe.compared

    results["O19"] = comparisons(set) < 10 and comparisons(list) == comparisons(tuple) == 2000


def fastapi_checks() -> None:
    app = FastAPI()
    order: list[str] = []
    threads: dict[str, int] = {}

    class Item(BaseModel):
        price: int

    def resource():
        order.append("before")
        try:
            yield "resource"
        finally:
            order.append("after")

    @app.post("/items")
    def create(item: Item):
        return item.price

    @app.get("/works")
    def works(value=Depends(resource)):
        order.append("handler")
        return value

    @app.get("/fails")
    def fails(_value=Depends(resource)):
        order.append("handler")
        raise RuntimeError

    @app.get("/sync")
    def sync():
        threads["sync"] = threading.get_ident()

    @app.get("/async")
    async def asynchronous():
        threads["async"] = threading.get_ident()

    async def trace(path: str) -> list[str]:
        """Call the application directly, to see when the response leaves it."""
        order.clear()

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            if message["type"] == "http.response.body":
                order.append("sent")

        scope = {
            "type": "http", "method": "GET", "path": path, "raw_path": path.encode(),
            "query_string": b"", "headers": [], "http_version": "1.1", "scheme": "http",
            "server": ("test", 80), "client": ("test", 1), "root_path": "",
        }  # fmt: skip
        try:
            await app(scope, receive, send)
        except RuntimeError:
            pass
        return list(order)

    with TestClient(app) as client:
        results["O22"] = (
            client.post("/items", json={"price": "3"}).json() == 3
            and client.post("/items", json={"price": "x"}).status_code == 422
        )
        results["O23"] = client.get("/works").json() == "resource"
        client.get("/sync")
        client.get("/async")
    # The key holds for a successful request. After an error the cleanup still
    # runs, but before the response: see the review note on this question.
    results["O24"] = (
        asyncio.run(trace("/works")) == ["before", "handler", "sent", "after"]
        and asyncio.run(trace("/fails")) == ["before", "handler", "after", "sent"]
    )
    results["O30"] = threads["sync"] != threads["async"]


def sqlalchemy_checks() -> None:
    class Base(DeclarativeBase): ...

    class Parent(Base):
        __tablename__ = "parent"
        id: Mapped[int] = mapped_column(primary_key=True)
        children = relationship("Child")

    class Child(Base):
        __tablename__ = "child"
        id: Mapped[int] = mapped_column(primary_key=True)
        parent_id = mapped_column(ForeignKey("parent.id"))

    class Profile(Base):
        __tablename__ = "profile"
        id: Mapped[int] = mapped_column(primary_key=True)
        parent_id = mapped_column(ForeignKey("parent.id"), unique=True)

    memory = create_engine("sqlite://")
    Base.metadata.create_all(memory)
    statements: list[str] = []
    event.listen(
        memory, "before_cursor_execute", lambda c, cu, sql, *rest: statements.append(sql)
    )
    with Session(memory) as db:
        db.add_all(Parent(id=n, children=[Child(), Child()]) for n in range(1, 6))
        db.commit()

        statements.clear()
        for parent in db.scalars(select(Parent)):
            _ = parent.children
        results["O26"] = len(statements) == 6
        db.expunge_all()

        statements.clear()
        for parent in db.scalars(select(Parent).options(selectinload(Parent.children))):
            _ = parent.children
        results["O27"] = len(statements) == 2 and " IN (" in statements[1]

        db.add_all([Profile(parent_id=1), Profile(parent_id=1)])
        try:
            db.commit()
        except IntegrityError:
            results["O25"] = True


def async_checks() -> None:
    async def both(pause) -> list[str]:
        order = []

        async def one():
            order.append("one starts")
            await pause()
            order.append("one ends")

        async def two():
            order.append("two")

        await asyncio.gather(one(), two())
        return order

    async def polite():
        await asyncio.sleep(0.05)

    async def blocking():
        time.sleep(0.05)

    results["O28"] = asyncio.run(both(polite)) == ["one starts", "two", "one ends"]
    results["O29"] = asyncio.run(both(blocking)) == ["one starts", "one ends", "two"]


for check in (
    sql_checks, token_checks, python_checks, fastapi_checks, sqlalchemy_checks,
    async_checks,
):  # fmt: skip
    check()
print(json.dumps(results))
