"""Run the Python, FastAPI, SQLAlchemy, SQL, Git and algorithm answers.

Needs a disposable PostgreSQL database in AUDIT_DATABASE_URL. Prints JSON:
question number -> whether running the code gave the keyed answer.
"""

import asyncio
import json
import os
import random
import subprocess
import tempfile
import time
from collections import Counter
from functools import wraps

from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import ForeignKey, create_engine, event, select, text
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    joinedload,
    mapped_column,
    relationship,
)

results: dict[int, bool] = {}
engine = create_engine(os.environ["AUDIT_DATABASE_URL"])


def sql_checks() -> None:
    with engine.begin() as db:
        db.execute(text("DROP TABLE IF EXISTS audit_accounts"))
        db.execute(text("CREATE TABLE audit_accounts (id int, balance int)"))
        db.execute(text("INSERT INTO audit_accounts VALUES (1, 100), (2, 100)"))
        joined = db.execute(
            text(
                "SELECT c.id, o.total FROM (VALUES (1)) c(id) "
                "LEFT JOIN (VALUES (2, 50)) o(customer_id, total) ON c.id = o.customer_id"
            )
        ).all()
        results[4] = [tuple(row) for row in joined] == [(1, None)]
        rows = "FROM (VALUES (1, NULL), (2, 7)) e(id, manager_id) WHERE manager_id"
        results[5] = (
            db.execute(text(f"SELECT * {rows} = NULL")).all() == []
            and len(db.execute(text(f"SELECT * {rows} IS NULL")).all()) == 1
        )

    # Two transactions overlap: first with the bug, then with the keyed fix.
    read = text("SELECT balance FROM audit_accounts WHERE id = 1")
    with engine.connect() as a, engine.connect() as b:
        seen_a, seen_b = a.execute(read).scalar(), b.execute(read).scalar()
        write = text("UPDATE audit_accounts SET balance = :v WHERE id = 1")
        a.execute(write, {"v": seen_a - 10})
        a.commit()
        b.execute(write, {"v": seen_b - 10})
        b.commit()
        lost = a.execute(read).scalar() == 90
    subtract = text("UPDATE audit_accounts SET balance = balance - 10 WHERE id = 2")
    from threading import Thread

    with engine.connect() as a:
        a.execute(subtract)

        def second() -> None:
            with engine.begin() as b:
                b.execute(subtract)

        thread = Thread(target=second)
        thread.start()
        time.sleep(0.5)
        was_waiting = thread.is_alive()
        a.commit()
        thread.join()
        final = a.execute(
            text("SELECT balance FROM audit_accounts WHERE id = 2")
        ).scalar()
    results[6] = lost and was_waiting and final == 80


def python_checks() -> None:
    results[10] = 850 / 1000 * 100 == 85

    # 1,000 entries cached at once: how many expire in the same second?
    chance = random.Random(1)
    same = Counter(300 for _ in range(1000))
    jittered = Counter(300 + int(chance.uniform(0, 60)) for _ in range(1000))
    results[12] = max(same.values()) == 1000 and max(jittered.values()) < 50

    a = [1, 2]
    b = a
    b.append(3)
    results[19] = a == [1, 2, 3]
    gen = (n * n for n in range(3))
    results[20] = (list(gen), list(gen)) == ([0, 1, 4], [])
    t = ([1],)
    try:
        t[0] += [2]
    except TypeError:
        results[21] = t == ([1, 2],)

    ran = []

    def returns():
        try:
            return 1
        finally:
            ran.append("return")

    returns()
    try:
        try:
            raise ValueError
        finally:
            ran.append("raise")
    except ValueError:
        pass
    results[22] = ran == ["return", "raise"]

    def plain(fn):
        def inner():
            """Inner."""

        return inner

    def wrapped(fn):
        @wraps(fn)
        def inner():
            """Inner."""

        return inner

    def original():
        """Original."""

    results[23] = (
        plain(original).__name__ == "inner"
        and wrapped(original).__name__ == "original"
        and wrapped(original).__doc__ == "Original."
    )

    def memo(fn):
        cache = {}

        def inner(x):
            cache[x] = fn(x)
            return cache

        return inner

    one, two = memo(abs), memo(str)
    results[24] = one(1) is one(2) and one(1) is not two(1)


def fastapi_checks() -> None:
    app = FastAPI()
    calls = []

    class Item(BaseModel):
        price: int

    class UserOut(BaseModel):
        id: int
        name: str

    class Patch(BaseModel):
        a: int | None = None
        b: int | None = None

    def get_settings():
        calls.append(1)

    def first(_s=Depends(get_settings)): ...

    def second(_s=Depends(get_settings)): ...

    @app.post("/items")
    def create(item: Item): ...

    @app.get("/out", response_model=UserOut)
    def out():
        return {"id": 1, "name": "n", "password_hash": "x"}

    @app.get("/people/{user_id}")
    def by_id(user_id: int): ...

    @app.get("/people/me")
    def me(): ...

    @app.get("/twice")
    def twice(_a=Depends(first), _b=Depends(second)): ...

    router = APIRouter(prefix="/users")

    @router.get("/{user_id}")
    def user(user_id: str):
        return user_id

    app.include_router(router, prefix="/api")
    client = TestClient(app)
    results[25] = client.post("/items", json={"price": "x"}).status_code == 422
    results[26] = client.get("/out").json() == {"id": 1, "name": "n"}
    sent = Patch.model_validate({"a": None})
    results[27] = (
        sent.model_dump(exclude_unset=True) == {"a": None}
        and sent.model_dump(exclude_none=True) == {}
        and sent.model_dump(exclude_defaults=True) == {}
    )
    results[28] = client.get("/api/users/5").json() == "5"
    results[29] = client.get("/people/me").status_code == 422
    client.get("/twice")
    once = len(calls) == 1
    client.get("/twice")
    results[30] = once and len(calls) == 2


def sqlalchemy_checks() -> None:
    class Base(DeclarativeBase): ...

    class Parent(Base):
        __tablename__ = "parent"
        id: Mapped[int] = mapped_column(primary_key=True)
        name: Mapped[str]
        xs = relationship("X")
        ys = relationship("Y")

    class X(Base):
        __tablename__ = "x"
        id: Mapped[int] = mapped_column(primary_key=True)
        parent_id = mapped_column(ForeignKey("parent.id"))

    class Y(Base):
        __tablename__ = "y"
        id: Mapped[int] = mapped_column(primary_key=True)
        parent_id = mapped_column(ForeignKey("parent.id"))

    memory = create_engine("sqlite://")
    Base.metadata.create_all(memory)
    statements = []
    event.listen(
        memory, "before_cursor_execute", lambda c, cu, sql, *rest: statements.append(sql)
    )
    with Session(memory) as db:
        parent = Parent(name="p")
        db.add(parent)
        db.flush()
        had_id = parent.id is not None
        db.rollback()
        results[31] = had_id and db.query(Parent).count() == 0

        db.add(Parent(name="p", xs=[X() for _ in range(50)], ys=[Y() for _ in range(40)]))
        db.commit()
        parent = db.scalars(select(Parent)).one()
        db.commit()
        statements.clear()
        _ = parent.name
        results[32] = len(statements) == 1 and statements[0].startswith("SELECT")
        query = select(Parent).options(joinedload(Parent.xs), joinedload(Parent.ys))
        results[33] = len(db.connection().execute(text(str(query))).all()) == 2000


def async_checks() -> None:
    ran = []

    async def fetch():
        ran.append(1)

    coroutine = fetch()
    results[34] = asyncio.iscoroutine(coroutine) and ran == []
    coroutine.close()

    async def three():
        started = time.perf_counter()
        await asyncio.gather(asyncio.sleep(1), asyncio.sleep(1), asyncio.sleep(1))
        return time.perf_counter() - started

    results[35] = 0.9 < asyncio.run(three()) < 1.9


def algorithm_checks() -> None:
    def steps(n: int) -> int:
        count = 0
        for _ in range(n):
            j = n
            while j > 0:
                j //= 2
                count += 1
        return count

    results[68] = all(steps(2**k) == 2**k * (k + 1) for k in range(1, 14))

    import heapq

    numbers = [random.Random(1).random() for _ in range(1)] + [
        random.Random(seed).random() for seed in range(5000)
    ]
    heap: list[float] = []
    largest = 0
    for number in numbers:
        if len(heap) < 10:
            heapq.heappush(heap, number)
        elif number > heap[0]:
            heapq.heapreplace(heap, number)
        largest = max(largest, len(heap))
    results[69] = sorted(heap) == sorted(numbers)[-10:] and largest == 10

    # A direct edge exists, but depth-first search can take the long way round.
    graph = {"a": ["b", "d"], "b": ["c"], "c": ["d"], "d": []}

    def search(take: int) -> list[str]:
        paths, seen = [["a"]], set()
        while paths:
            path = paths.pop(take)
            if path[-1] == "d":
                return path
            if path[-1] in seen:
                continue
            seen.add(path[-1])
            neighbours = graph[path[-1]]
            paths += [[*path, n] for n in (neighbours if take == 0 else neighbours[::-1])]
        return []

    results[66] = len(search(0)) == 2 and len(search(-1)) == 4

    class Bad:
        compared = 0

        def __init__(self, n):
            self.n = n

        def __hash__(self):
            return 1

        def __eq__(self, other):
            Bad.compared += 1
            return self.n == other.n

    table = {Bad(n): n for n in range(200)}
    Bad.compared = 0
    _ = table.get(Bad(-1))
    results[67] = Bad.compared == 200

    def binary(items, wanted):
        low, high = 0, len(items) - 1
        while low <= high:
            mid = (low + high) // 2
            if items[mid] == wanted:
                return True
            low, high = (mid + 1, high) if items[mid] < wanted else (low, mid - 1)
        return False

    shuffled = [9, 1, 8, 2, 7, 2]
    results[65] = (
        all(binary(sorted(shuffled), n) for n in shuffled)
        and not all(binary(shuffled, n) for n in shuffled)
    )


def git_checks() -> None:
    with tempfile.TemporaryDirectory() as folder:

        def git(*args, cwd=folder):
            done = subprocess.run(
                ["git", "-c", "user.name=a", "-c", "user.email=a@example.com",
                 "-c", "init.defaultBranch=main", "-c", "core.autocrlf=false",
                 "-c", "commit.gpgsign=false", *args],
                cwd=cwd, capture_output=True, text=True, check=True,
            )  # fmt: skip
            return done.stdout.strip()

        def write(name, content, cwd=folder):
            with open(os.path.join(cwd, name), "w") as file:
                file.write(content)

        git("init")
        write("app.py", "one")
        git("add", "app.py")
        write("app.py", "two")
        staged = git("show", ":app.py")
        git("commit", "-m", "first")
        results[70] = staged == "one" and git("show", "HEAD:app.py") == "one"

        git("checkout", "--", "app.py")
        write("bad.py", "bad")
        git("add", ".")
        git("commit", "-m", "bad")
        bad = git("rev-parse", "HEAD")
        git("revert", "--no-edit", "HEAD")
        log = git("log", "--format=%H").splitlines()
        results[72] = bad in log and len(log) == 3 and "bad.py" not in os.listdir(folder)

        lost = git("rev-parse", "HEAD")
        git("reset", "--hard", "HEAD~1")
        results[74] = (
            lost not in git("log", "--format=%H") and lost[:7] in git("reflog")
        )

        git("checkout", "-b", "feature", "HEAD~1")
        write("f.py", "f")
        git("add", ".")
        git("commit", "-m", "feature")
        before = git("rev-parse", "HEAD")
        git("rebase", "main")
        results[73] = git("rev-parse", "HEAD") != before

        write("key.txt", "SECRET123")
        git("add", ".")
        git("commit", "-m", "key")
        git("rm", "key.txt")
        git("commit", "-m", "remove key")
        results[75] = "SECRET123" in git("log", "-p")

        with tempfile.TemporaryDirectory() as clone:
            git("clone", folder, clone, cwd=clone)
            write("new.py", "new")
            git("add", ".")
            git("commit", "-m", "new")
            git("fetch", cwd=clone)
            after_fetch = "new.py" in os.listdir(clone)
            git("pull", cwd=clone)
            results[71] = not after_fetch and "new.py" in os.listdir(clone)


for check in (
    sql_checks, python_checks, fastapi_checks, sqlalchemy_checks,
    async_checks, algorithm_checks, git_checks,
):  # fmt: skip
    check()
print(json.dumps(results))
