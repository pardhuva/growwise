"""Keep the tests away from every database that is not made for them.

Tests use SQLite in memory. Only `TEST_DATABASE_URL` turns on the tests that need
PostgreSQL. `DATABASE_URL` and the address in `.env` are never used for a test.

This file must not import the app, because that already reads `.env`.
"""

import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import event
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.exc import ArgumentError

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
SQLITE = "sqlite://"
_LOCAL = ("localhost", "127.0.0.1", "::1")
# Other letters are refused, because PostgreSQL reads a name such as
# "host=other dbname=growwise" as a whole address.
_TEST_NAME = re.compile(r"[a-z0-9_]+_test")
# With these, PostgreSQL's client library can go somewhere else than the address says.
_REDIRECTS = ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE")


class UnsafeTestDatabase(BaseException):
    """Not an `Exception`, so no code under test can catch it and carry on."""


# The only PostgreSQL database that may be used, and the one that never may be.
_approved: URL | None = None
_development: str | None = None


def development_database(env_file: Path = ENV_FILE) -> str | None:
    """Return the name of the database in `.env`. It is only ever used to refuse."""
    if not env_file.exists():
        return None
    values = {
        name.upper(): value
        for name, value in dotenv_values(env_file, encoding="utf-8").items()
    }
    address = values.get("DATABASE_URL")
    if not address:
        return None
    try:
        return make_url(address).database
    except (ArgumentError, ValueError):
        raise UnsafeTestDatabase(
            "The database address in .env cannot be read, so it cannot be ruled out."
        ) from None


def is_development(name: str, development: str | None) -> bool:
    """Say whether a database may hold real data, including copies of Growwise."""
    return name == development or (
        name.startswith("growwise") and not name.endswith("_test")
    )


def check_address(
    address: str, development: str | None, environment: Mapping[str, str]
) -> URL:
    """Return the address if it can only be a local test database, or refuse it.

    No message repeats the address, because it holds a password.
    """
    try:
        url = make_url(address)
    except (ArgumentError, ValueError):
        raise UnsafeTestDatabase("TEST_DATABASE_URL is not a valid address.") from None
    if url.drivername != "postgresql+psycopg":
        problem = "must start with postgresql+psycopg://"
    elif url.host not in _LOCAL:
        problem = "must be on this computer: localhost, 127.0.0.1 or ::1"
    elif not url.username:
        problem = "must name a login"
    elif url.query:
        problem = "must not have options after a '?'"
    elif not _TEST_NAME.fullmatch(url.database or ""):
        problem = "must name a database that ends in _test"
    elif is_development(url.database, development):
        problem = "names the development database from .env"
    elif found := [name for name in _REDIRECTS if environment.get(name)]:
        problem = f"cannot be trusted while {found[0]} is set"
    else:
        return url
    raise UnsafeTestDatabase(f"TEST_DATABASE_URL {problem}.")


def choose_address(environment: Mapping[str, str], env_file: Path = ENV_FILE) -> str:
    """Return the address the app gets during the tests."""
    address = environment.get("TEST_DATABASE_URL")
    if address is not None:
        check_address(address, development_database(env_file), environment)
        return address
    if environment.get("CI"):
        raise UnsafeTestDatabase(
            "TEST_DATABASE_URL is missing, so the PostgreSQL tests would be skipped."
        )
    return SQLITE


def protect() -> None:
    """Choose the database for this run. Call it before importing the app."""
    global _approved, _development
    if "app.db.session" in sys.modules:
        raise UnsafeTestDatabase("The app was imported before its database was chosen.")
    event.listen(Engine, "do_connect", _connect_safely)
    address = choose_address(os.environ)
    if address != SQLITE:
        _approved, _development = make_url(address), development_database()
    os.environ["DATABASE_URL"] = address


def postgres_is_approved() -> bool:
    return _approved is not None


def _connect_safely(dialect, _record, arguments, options):
    """Run before SQLAlchemy opens any connection, whoever made the engine."""
    if dialect.name == "sqlite":
        return None
    wanted = _approved and _approved.translate_connect_args(username="user", database="dbname")
    names = ("host", "port", "user", "dbname")
    if (
        not wanted
        or arguments
        or any(options.get(name) != wanted.get(name) for name in names)
        or options.keys() & {"hostaddr", "service", "options"}
    ):
        raise UnsafeTestDatabase(
            f"Refused to connect to the database {options.get('dbname')!r} during tests."
        )
    connection = dialect.connect(*arguments, **options)
    try:
        _check_isolation(connection, wanted["dbname"])
    except BaseException:
        connection.close()
        raise
    return connection


def _check_isolation(connection, expected: str) -> None:
    """Ask PostgreSQL itself where this is, and what else this login could open."""
    (name,) = connection.execute("SELECT current_database()").fetchone()
    if name != expected:
        raise UnsafeTestDatabase(f"Expected {expected!r}, but this is {name!r}.")
    rows = connection.execute(
        "SELECT datname FROM pg_database "
        "WHERE datallowconn AND has_database_privilege(oid, 'CONNECT')"
    ).fetchall()
    connection.rollback()
    reachable = sorted(name for (name,) in rows if is_development(name, _development))
    if reachable:
        raise UnsafeTestDatabase(
            f"The test login can also connect to {', '.join(reachable)}. "
            "Remove that permission first: see SETUP.md."
        )
