"""Fails when a route, table, column or setting is missing from the documents."""

import re
from pathlib import Path

import pytest

import app.models  # noqa: F401 - registers every table
from app.core.config import AppSettings, AuthSettings, LLMSettings, OllamaSettings
from app.db.session import Base, Settings
from app.main import app

ROOT = Path(__file__).resolve().parents[2]


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_every_route_is_documented_and_no_removed_route_remains():
    routes = {
        f"{method.upper()} {path}"
        for path, methods in app.openapi()["paths"].items()
        for method in methods
    }
    documented = set(
        re.findall(r"^\| `((?:GET|POST|PUT|DELETE) [^`]+)` \|", _read("API_REFERENCE.md"), re.M)
    )
    assert documented == routes


def test_every_table_and_column_is_documented():
    rows = dict(
        re.findall(r"^\| `(\w+)` \| ([^|]+) \|", _read("DATABASE_SCHEMA.md"), re.M)
    )
    for table in Base.metadata.sorted_tables:
        documented = {name.strip() for name in rows[table.name].split(",")}
        actual = {
            column.name + ("?" if column.nullable else "")
            for column in table.columns
            if column.name != "id"
        }
        assert documented == actual, table.name


@pytest.mark.parametrize(
    "settings", [Settings, AppSettings, AuthSettings, OllamaSettings, LLMSettings]
)
def test_every_setting_is_documented(settings):
    for name in settings.model_fields:
        assert f"`{name}`" in _read("SETUP.md"), name
        assert name in _read("backend/.env.example"), name


def test_every_migration_is_documented():
    schema = _read("DATABASE_SCHEMA.md")
    for migration in (ROOT / "backend/alembic/versions").glob("*.py"):
        assert f"`{migration.name.split('_')[0]}`" in schema, migration.name
