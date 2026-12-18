"""The tests must never reach a database that is not made for them.

Every PostgreSQL address here is fake, and the driver is replaced or pointed at a
port where nothing listens. No test in this file opens a real connection.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.db.session import engine
from tests import database_guard
from tests.database_guard import (
    UnsafeTestDatabase,
    check_address,
    choose_address,
    development_database,
)

BACKEND = Path(__file__).resolve().parents[1]
GOOD = "postgresql+psycopg://growwise_test:hidden-word@localhost:5432/growwise_test"
DEVELOPMENT = "postgresql+psycopg://postgres:hidden-word@127.0.0.1:1/growwise"


class FakeConnection:
    """Answers the two questions that the guard asks PostgreSQL."""

    def __init__(self, name: str, reachable: list[str]) -> None:
        self.name, self.reachable, self.closed = name, reachable, False

    def execute(self, query: str) -> "FakeConnection":
        self.rows = (
            [(self.name,)]
            if "current_database" in query
            else [(name,) for name in self.reachable]
        )
        return self

    def fetchone(self):
        return self.rows[0]

    def fetchall(self):
        return self.rows

    def rollback(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


@pytest.fixture()
def driver(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    """Replace the PostgreSQL driver and return every call that reaches it."""
    calls: list[dict] = []

    def connect(*_arguments, **options):
        calls.append(options)
        raise psycopg.OperationalError("reached the driver")

    monkeypatch.setattr(psycopg, "connect", connect)
    return calls


def _approve(monkeypatch: pytest.MonkeyPatch, address: str = GOOD) -> None:
    monkeypatch.setattr(database_guard, "_approved", make_url(address))
    monkeypatch.setattr(database_guard, "_development", "growwise")


def _env_file(folder: Path, content: str) -> Path:
    file = folder / ".env"
    file.write_text(content, encoding="utf-8")
    return file


def test_sqlite_is_the_default_whatever_else_is_set(tmp_path):
    env_file = _env_file(tmp_path, f"DATABASE_URL = {DEVELOPMENT}\n")
    assert choose_address({}, env_file) == "sqlite://"
    assert choose_address({"DATABASE_URL": DEVELOPMENT}, env_file) == "sqlite://"


def test_a_local_test_database_is_accepted(tmp_path):
    env_file = _env_file(tmp_path, f"DATABASE_URL={DEVELOPMENT}\n")
    assert choose_address({"TEST_DATABASE_URL": GOOD}, env_file) == GOOD


@pytest.mark.parametrize(
    "address",
    [
        "",
        "nonsense",
        "sqlite://",
        "postgresql://growwise_test:hidden-word@localhost/growwise_test",
        "postgresql+psycopg://growwise_test:hidden-word@localhost:port/growwise_test",
        "postgresql+psycopg://growwise_test:hidden-word@localhost",
        "postgresql+psycopg://localhost/growwise_test",
        GOOD.replace("localhost", "db.example.com"),
        GOOD.replace("localhost", "localhost,db.example.com"),
        GOOD.replace("localhost:5432", ""),
        GOOD.replace("/growwise_test", "/growwise"),
        GOOD.replace("/growwise_test", "/growwise_test_copy"),
        GOOD.replace("/growwise_test", "/dbname=growwise user=x_test"),
        GOOD + "?dbname=growwise",
        GOOD + "?host=db.example.com",
        GOOD + "?service=growwise",
    ],
)
def test_any_other_address_is_refused_without_showing_the_password(address, tmp_path):
    with pytest.raises(UnsafeTestDatabase) as refusal:
        choose_address({"TEST_DATABASE_URL": address}, tmp_path / ".env")
    assert "hidden-word" not in str(refusal.value)


def test_the_database_in_env_is_refused_even_with_a_test_name(tmp_path):
    env_file = _env_file(
        tmp_path, "database_url='postgresql+psycopg://me:x@127.0.0.1/growwise_test'\n"
    )
    assert development_database(env_file) == "growwise_test"
    with pytest.raises(UnsafeTestDatabase, match="development database"):
        choose_address({"TEST_DATABASE_URL": GOOD}, env_file)


def test_an_unreadable_address_in_env_is_refused_not_ignored(tmp_path):
    env_file = _env_file(tmp_path, "DATABASE_URL=hidden-word\n")
    with pytest.raises(UnsafeTestDatabase) as refusal:
        choose_address({"TEST_DATABASE_URL": GOOD}, env_file)
    assert "hidden-word" not in str(refusal.value)


@pytest.mark.parametrize("name", ["PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE"])
def test_variables_that_redirect_a_connection_are_refused(name):
    with pytest.raises(UnsafeTestDatabase, match=name):
        check_address(GOOD, None, {name: "anything"})


def test_ci_never_skips_the_postgresql_tests_silently(tmp_path):
    with pytest.raises(UnsafeTestDatabase, match="would be skipped"):
        choose_address({"CI": "true"}, tmp_path / ".env")


def test_the_app_itself_uses_the_approved_database():
    if database_guard.postgres_is_approved():
        assert engine.url.database.endswith("_test")
    else:
        assert str(engine.url) == "sqlite://"


@pytest.mark.parametrize("is_approved", [False, True])
@pytest.mark.parametrize(
    "address",
    [
        DEVELOPMENT,
        GOOD.replace("/growwise_test", "/growwise"),
        GOOD + "?dbname=growwise",
        GOOD + "?hostaddr=203.0.113.1",
        GOOD.replace("localhost", "db.example.com"),
        GOOD.replace("5432", "5433"),
        GOOD.replace("growwise_test:", "postgres:"),
    ],
)
def test_other_databases_are_refused_before_the_driver_is_reached(
    address, is_approved, driver, monkeypatch
):
    monkeypatch.setattr(database_guard, "_approved", None)
    if is_approved:
        _approve(monkeypatch)
    with pytest.raises(UnsafeTestDatabase):
        create_engine(address).connect()
    assert driver == []


def test_code_that_catches_every_exception_cannot_hide_a_refusal(driver, monkeypatch):
    monkeypatch.setattr(database_guard, "_approved", None)
    with pytest.raises(UnsafeTestDatabase):
        try:
            create_engine(DEVELOPMENT).connect()
        except Exception:
            pass
    assert driver == []


def test_only_the_approved_database_reaches_the_driver(driver, monkeypatch):
    _approve(monkeypatch)
    with pytest.raises(Exception, match="reached the driver"):
        create_engine(GOOD).connect()
    assert [call["dbname"] for call in driver] == ["growwise_test"]


@pytest.mark.parametrize(
    ("name", "reachable", "message"),
    [
        ("growwise", ["growwise_test"], "this is 'growwise'"),
        ("growwise_test", ["growwise", "growwise_test"], "also connect to growwise"),
        ("growwise_test", ["growwise_restored", "postgres"], "growwise_restored"),
    ],
)
def test_a_login_that_can_open_development_data_is_refused(
    name, reachable, message, monkeypatch
):
    _approve(monkeypatch)
    connection = FakeConnection(name, reachable)
    monkeypatch.setattr(psycopg, "connect", lambda *_args, **_options: connection)
    with pytest.raises(UnsafeTestDatabase, match=message):
        create_engine(GOOD).connect()
    assert connection.closed


def test_an_isolated_login_passes_the_check(monkeypatch):
    monkeypatch.setattr(database_guard, "_development", "growwise")
    isolated = FakeConnection("growwise_test", ["growwise_test", "postgres", "template1"])
    database_guard._check_isolation(isolated, "growwise_test")


def test_sqlite_still_works():
    with create_engine("sqlite://").connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar() == 1


def _run(arguments: list[str], folder: Path, **changes: str) -> subprocess.CompletedProcess:
    """Run Python as a developer would, with only fake addresses."""
    environment = {
        name: value
        for name, value in os.environ.items()
        if name not in ("CI", "DATABASE_URL", "TEST_DATABASE_URL")
        and not name.startswith("PYTEST")
    }
    environment |= {"JWT_SECRET_KEY": "x" * 40, "PYTHONPATH": str(BACKEND)} | changes
    return subprocess.run(
        [sys.executable, *arguments],
        cwd=folder,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_the_address_in_env_is_never_given_to_the_app(tmp_path):
    _env_file(tmp_path, f"DATABASE_URL = {DEVELOPMENT}\n")
    show = "from app.db.session import engine; print(engine.url.database)"
    # Without the guard the app does read this file, so the test is a real one.
    assert _run(["-c", show], tmp_path).stdout.split() == ["growwise"]
    assert _run(["-c", f"import tests.conftest; {show}"], tmp_path).stdout.split() == ["None"]


def test_postgresql_tests_are_skipped_when_no_test_database_is_named():
    # test_agents.py loads files that set DATABASE_URL. That once turned these on.
    result = _run(
        ["-m", "pytest", "-q", "-p", "no:cacheprovider", "-k", "postgresql_",
         "tests/test_agents.py", "tests/test_pg_concurrency.py"],
        BACKEND,
        DATABASE_URL=DEVELOPMENT,
    )
    assert result.returncode == 0, result.stdout
    assert re.search(r"\b6 skipped", result.stdout)
    assert "passed" not in result.stdout


@pytest.mark.parametrize(
    "changes",
    [{"TEST_DATABASE_URL": DEVELOPMENT}, {"TEST_DATABASE_URL": ""}, {"CI": "true"}],
)
def test_an_unsafe_run_stops_before_any_test(changes):
    result = _run(
        ["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_pg_concurrency.py"],
        BACKEND,
        **changes,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 4, output
    assert "No test was run." in output
    assert "hidden-word" not in output
    assert not re.search(r"\d+ (?:passed|failed|skipped)", output)


def test_normalize_database_url_adds_psycopg_driver():
    from app.db.session import normalize_database_url

    assert (
        normalize_database_url("postgres://u:p@ep-x.neon.tech/neondb?sslmode=require")
        == "postgresql+psycopg://u:p@ep-x.neon.tech/neondb?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://u:p@ep-x.neon.tech/neondb?sslmode=require")
        == "postgresql+psycopg://u:p@ep-x.neon.tech/neondb?sslmode=require"
    )
    assert normalize_database_url("postgresql+psycopg://u:p@localhost/db") == "postgresql+psycopg://u:p@localhost/db"
    assert normalize_database_url("sqlite:///test.db") == "sqlite:///test.db"
