"""The reference notes, and how they are found. No model writes anything here."""

import math

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import OllamaSettings
from app.db.seed_assessment_catalog import SKILLS
from app.services.agents import retrieval
from app.services.agents.contracts import LearningRequest, LearningTurn, Skill, Source
from app.services.agents.references import (
    MAX_WORDS,
    BadReference,
    load_chunks,
    parse,
)
from app.services.agents.retrieval import Retriever, add_references
from app.services.agents.tutor_checks import find_bad_code, find_false_claim
from app.services.ollama_client import (
    LLMResponseError,
    LLMUnavailableError,
    OllamaClient,
)

HTTP, FASTAPI = "HTTP and REST APIs", "FastAPI"
OFFICIAL = (
    "https://www.rfc-editor.org/",
    "https://datatracker.ietf.org/",
    "https://learn.microsoft.com/",
    "https://fastapi.tiangolo.com/",
)
CHUNKS = load_chunks()
WITH_CODE = [chunk for chunk in CHUNKS if chunk.code]


def test_every_note_has_a_known_skill_and_an_official_source():
    names = {skill["name"] for skill in SKILLS}
    assert len(CHUNKS) >= 30
    assert {chunk.covers for chunk in CHUNKS} == {HTTP, FASTAPI}
    for chunk in CHUNKS:
        assert chunk.skills <= names, chunk.title
        assert chunk.source_url.startswith(OFFICIAL), chunk.title
        assert len(chunk.text.split()) <= MAX_WORDS, chunk.title
        assert chunk.questions, chunk.title
        # The notes must pass the checks that the model's text has to pass.
        assert find_false_claim(chunk.text) is None, chunk.title


@pytest.mark.parametrize("chunk", WITH_CODE, ids=lambda chunk: chunk.title)
def test_every_code_example_is_complete_and_runs(chunk):
    assert find_bad_code(f"```python\n{chunk.code}\n```") is None
    scope: dict = {"__name__": "example"}
    exec(compile(chunk.code, chunk.title, "exec"), scope)
    assert isinstance(scope["app"], FastAPI)
    assert TestClient(scope["app"]).get("/openapi.json").status_code == 200
    for name, value in scope.items():
        if name.startswith("test_"):
            value()


def _example(title: str) -> TestClient:
    [code] = [chunk.code for chunk in WITH_CODE if chunk.title == title]
    scope: dict = {"__name__": "example"}
    exec(compile(code, title, "exec"), scope)
    return TestClient(scope["app"])


def test_the_examples_do_what_their_notes_say():
    put = _example("An idempotent update endpoint in FastAPI with PUT")
    body = {"name": "Pencil", "price": 1.5}
    assert put.put("/items/1", json=body).json() == body
    assert put.put("/items/1", json=body).json() == body
    assert put.put("/items/9", json=body).status_code == 404

    patch = _example("A partial update endpoint in FastAPI with PATCH")
    assert patch.patch("/items/1", json={"price": 3}).json() == {"name": "Pen", "price": 3}

    post = _example("A FastAPI endpoint that creates a resource with POST")
    answers = [post.post("/items", json={"name": "Pen"}) for _ in range(2)]
    assert [a.status_code for a in answers] == [201, 201]
    # The same POST twice creates two items.
    assert [a.json()["id"] for a in answers] == [1, 2]

    depends = _example("How Depends and dependency injection work in FastAPI")
    assert depends.get("/items?skip=5").json() == {"skip": 5, "limit": 20}

    cleanup = _example("Cleaning up with a yield dependency in FastAPI")
    assert cleanup.get("/answer").json() == {"answer": 42}

    body_check = _example("Request bodies and validation with Pydantic in FastAPI")
    assert body_check.post("/orders", json={"product": "Pen", "quantity": 0}).status_code == 422

    hidden = _example("Hiding fields with a response model in FastAPI")
    answer = hidden.post("/users", json={"name": "Asha", "password": "x"})
    assert answer.json() == {"name": "Asha"}


NOTE = """# Notes
Covers: Git
Skills: Git

## Undo
Questions: How do I undo? | Can I go back?
Source: Git docs | https://git-scm.com/docs
First part.

Second part.

```bash
git revert HEAD
```
"""


def test_a_file_is_cut_into_chunks_with_their_metadata():
    [chunk] = parse(NOTE)
    assert (chunk.title, chunk.text) == ("Undo", "First part.\n\nSecond part.")
    assert (chunk.skills, chunk.covers) == ({"Git"}, "Git")
    assert (chunk.source_title, chunk.source_url) == ("Git docs", "https://git-scm.com/docs")
    assert chunk.questions == ("How do I undo?", "Can I go back?")
    assert chunk.code == "git revert HEAD"

    long = NOTE.replace("Second part.", "\n\n".join(["word " * 100] * 3))
    parts = parse(long)
    assert len(parts) == 3
    assert all(len(part.text.split()) <= MAX_WORDS for part in parts)
    # The code and the source are not lost or repeated.
    assert [bool(part.code) for part in parts] == [True, False, False]
    assert {part.source_title for part in parts} == {"Git docs"}


@pytest.mark.parametrize(
    "broken",
    [
        NOTE.replace("Source: Git docs | https://git-scm.com/docs\n", ""),
        NOTE.replace("| https://git-scm.com/docs", ""),
        NOTE.replace("Skills: Git\n", ""),
    ],
)
def test_a_note_without_a_source_or_skill_is_refused(broken: str):
    with pytest.raises(BadReference):
        parse(broken)


# --- Retrieval ---------------------------------------------------------------


class FakeEmbedder:
    """Knows three subjects. Texts about the same one point in the same direction."""

    subjects = (("undo", "back", "revert"), ("branch", "merge"), ("cook", "rice"))

    def __init__(self) -> None:
        self.calls: list[int] = []

    def embed(self, texts):
        self.calls.append(len(texts))
        return [
            [float(sum(word in text.lower() for word in words)) for words in self.subjects]
            + [0.1]
            for text in texts
        ]


class BrokenEmbedder:
    def embed(self, texts):
        raise LLMUnavailableError("no model")


GIT_NOTES = (
    NOTE
    + """
## Branches
Source: Git docs | https://git-scm.com/docs
A branch is a line of work, and merge joins two.

## Rice
Skills: Docker
Source: Docker docs | https://docs.docker.com
Cook rice.
"""
)


def test_meaning_finds_a_note_that_shares_no_word():
    retriever = Retriever(parse(GIT_NOTES), FakeEmbedder())
    [found] = retriever.find("revert", "Git")
    assert (found.chunk.title, found.found_by) == ("Undo", "meaning")
    assert found.score > retrieval.MIN_MEANING


def test_only_notes_of_the_chosen_skill_are_found():
    retriever = Retriever(parse(GIT_NOTES), FakeEmbedder())
    assert retriever.find("cook rice", "Git") == []
    assert [f.chunk.title for f in retriever.find("cook rice", "Docker")] == ["Rice"]
    assert retriever.find("cook rice", "Java") == []


def test_the_notes_are_embedded_only_once():
    embedder = FakeEmbedder()
    retriever = Retriever(parse(GIT_NOTES), embedder)
    retriever.find("undo", "Git")
    retriever.find("merge", "Git")
    # Five texts of the three notes, and then one for each question.
    assert embedder.calls == [5, 1, 1]


@pytest.mark.parametrize("embedder", [None, BrokenEmbedder()])
def test_without_embeddings_words_are_compared_and_it_says_so(embedder):
    retriever = Retriever(parse(GIT_NOTES), embedder)
    [found] = retriever.find("Can I undo it?", "Git")
    assert (found.chunk.title, found.found_by) == ("Undo", "words")
    assert retriever.find("revert", "Git") == []
    assert retriever.is_close_to("Can I undo it?", "Git") is None


def test_the_client_asks_for_the_configured_embedding_model():
    seen = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.path, request.read()))
        return httpx.Response(200, json={"embeddings": [[1.0, 0.0]]})

    settings = OllamaSettings(OLLAMA_EMBEDDING_MODEL="tiny")
    http = httpx.Client(transport=httpx.MockTransport(answer), base_url="http://test")
    client = OllamaClient(settings, http)
    assert client.embed(["one"]) == [[1.0, 0.0]]
    assert seen[0][0] == "/api/embed" and b'"model":"tiny"' in seen[0][1].replace(b" ", b"")
    with pytest.raises(LLMResponseError):
        client.embed(["one", "two"])


def test_vectors_are_compared_by_direction_and_not_by_length():
    assert math.isclose(sum(v * v for v in retrieval._unit([3.0, 4.0])), 1)


def _request(question: str | None, skill: str = HTTP, earlier=()) -> LearningRequest:
    [entry] = [s for s in SKILLS if s["name"] == skill]
    return LearningRequest(
        skill=Skill(
            skill_id=1, name=skill, about=entry["description"], status="gap",
            topics=["HTTP Methods & Status Codes"], needed_for=["x"],
        ),
        job_title="Intern",
        sources=[Source(title="About", text="About it.")],
        question=question,
        earlier=[LearningTurn(question=text, answer="An answer.") for text in earlier],
    )


def _titles(request: LearningRequest) -> list[str]:
    return [r.title for r in add_references(request, Retriever(CHUNKS)).references]


def test_a_request_gets_notes_with_their_source():
    request = add_references(
        _request("How do I make an update in FastAPI idempotent?"), Retriever(CHUNKS)
    )
    best = request.references[0]
    assert best.title == "An idempotent update endpoint in FastAPI with PUT"
    assert best.source_url.startswith("https://fastapi.tiangolo.com/")
    assert best.code and best.found_by == "words"
    assert "Which HTTP methods are idempotent" in request.reference_topics


def test_the_first_lesson_gets_one_note_for_each_part_of_the_topic():
    assert "The classes of HTTP status codes" in _titles(_request(None))
    assert len(_titles(_request(None))) == 2


def test_a_follow_up_is_searched_with_the_question_before_it():
    assert _titles(_request("Why?")) == []
    assert "Cross-origin requests and CORS" in _titles(_request("Why?", earlier=["What is CORS?"]))


def test_skills_without_their_own_notes_are_not_called_covered():
    request = add_references(_request("What is a layer?", "Docker"), Retriever(CHUNKS))
    assert (request.references, request.reference_topics) == ([], [])
