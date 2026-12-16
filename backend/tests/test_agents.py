"""The four agents and their orchestrator. Every model reply here is a fake."""

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core import rate_limit
from app.db.session import get_session_factory
from app.main import app
from app.models.agent_run import AgentRun, AgentStep
from app.models.catalog import Question, Skill
from app.models.intelligence import (
    LearningEvidence,
    SkillProgressHistory,
    StudentSkillState,
)
from app.services.agents import interview, orchestrator
from app.services.agents.contracts import Source
from app.services.agents.context import read_sources
from app.services.agents.model import AgentError, AgentModel
from app.services.agents.words import shared_words
from app.services.llm_service import LLMService, build_local_llm_service
from app.services.ollama_client import (
    LLMConcurrencyError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from evaluation import interview_benchmark
from tests.test_extraction import FakeProvider
from tests.test_requirements import _add, _login, _opportunity, _set_skill
from tests.test_targeted_assessments import _add_skill

TODAY = date(2026, 12, 16)

NOTES = {
    "summary": "This job builds small services with Alpha and Beta.",
    "skill_1": "An engineer uses Alpha to build the service.",
    "skill_2": "An engineer uses Beta to store the data.",
}
ACTIVITIES = {
    "activities": [
        {"topic": "Alpha: Alpha topic", "kind": "read", "text": "Read the Alpha guide."},
        {"topic": "Alpha: Alpha topic", "kind": "build", "text": "Build an Alpha demo."},
    ],
    "advice": "Study Alpha a little every day.",
}
LESSON = {"explanation": "Alpha keeps the newest value in front of the old ones."}
QUESTION = {
    "question": "How does Alpha keep the newest value?",
    "key_points": [
        "Alpha stores the newest value first",
        "Old values are deleted every night",
        "Readers never wait for writers",
    ],
}
ALL_REPLIES = (NOTES, ACTIVITIES, LESSON, QUESTION)


@pytest.fixture()
def catalog(db_session: Session) -> dict[str, int]:
    for name in ("Alpha", "Beta"):
        _add_skill(db_session, name)
    db_session.commit()
    return {skill.slug: skill.id for skill in db_session.query(Skill)}


@pytest.fixture()
def model(client):
    """Give the agents a fake model with the queued replies."""

    def use(*replies) -> FakeProvider:
        provider = FakeProvider(*replies)
        app.dependency_overrides[build_local_llm_service] = lambda: LLMService(
            primary_provider=provider
        )
        return provider

    return use


@pytest.fixture()
def job(client: TestClient, db_session: Session, catalog) -> tuple[dict, str]:
    """A job with one gap, one unverified skill, and one thing no skill covers."""
    headers = _login(client)
    url = _opportunity(client, headers)
    _add(client, headers, url, "Know Alpha well", skill_ids=[catalog["alpha"]])
    _add(client, headers, url, "Know Beta", skill_ids=[catalog["beta"]])
    _add(client, headers, url, "Know cobol", skill_ids=[])
    _set_skill(db_session, catalog["alpha"], score=20.0)
    return headers, url


def _read(client: TestClient, headers: dict, url: str) -> dict:
    response = client.get(f"{url}/agents?today={TODAY}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _run(client: TestClient, headers: dict, url: str) -> dict:
    """Start a run. The test client finishes background work before returning."""
    started = client.post(f"{url}/agents/runs?today={TODAY}", headers=headers)
    assert started.status_code == 202, started.text
    assert [step["status"] for step in started.json()["steps"]] == ["pending"] * 4
    return _read(client, headers, url)["run"]


def _step(client, headers, url, path: str, **body) -> dict:
    started = client.post(f"{url}/agents/{path}", headers=headers, json=body)
    assert started.status_code == 202, started.text
    assert started.json()["status"] == "pending"
    return next(
        step
        for step in _read(client, headers, url)["run"]["steps"]
        if step["id"] == started.json()["id"]
    )


def _outcomes(run: dict) -> list[tuple]:
    return [(step["agent"], step["status"], step["error"]) for step in run["steps"]]


# --- The coordinated run -------------------------------------------------------


def test_four_agents_run_in_order_and_build_on_each_other(client, model, job):
    provider = model(*ALL_REPLIES)
    headers, url = job
    assert _read(client, headers, url) == {"run": None, "is_outdated": False}
    run = _run(client, headers, url)

    assert run["status"] == "completed"
    assert _outcomes(run) == [
        ("opportunity", "completed", None),
        ("planning", "completed", None),
        ("learning", "completed", None),
        ("interview", "completed", None),
    ]
    insights, plan, lesson, question = (step["output"] for step in run["steps"])

    # Statuses come from the rules, and the model only explains.
    assert [(f["text"], f["status"]) for f in insights["facts"]["findings"]] == [
        ("Know Alpha well", "gap"),
        ("Know Beta", "unverified"),
        ("Know cobol", "unmapped"),
    ]
    assert insights["summary"] == NOTES["summary"]
    assert [note["skill_name"] for note in insights["focus"]] == ["Alpha", "Beta"]

    # An unverified skill is assessed, never studied as if it were a gap.
    assert [(t["priority"], t["kind"], t["title"]) for t in plan["tasks"]] == [
        (1, "assess", "Take an assessment on Beta"),
        (2, "study", "Study Alpha"),
        (3, "check", "Know cobol"),
    ]
    study = plan["tasks"][1]
    assert study["starts_on"] == TODAY.isoformat()
    assert study["activities"][0] == {
        "topic": "Alpha topic", "kind": "read", "text": "Read the Alpha guide."
    }

    # The first agent's note reaches the second, and the plan picks the skill.
    assert NOTES["skill_1"] in provider.prompts[1]
    assert lesson["skill_name"] == question["skill_name"] == "Alpha"
    assert lesson["explanation"] == LESSON["explanation"]
    assert lesson["sources"][0]["title"] == "About Alpha"
    assert question["topic"] == "Alpha topic"
    assert len(provider.prompts) == 4


def test_the_key_points_stay_hidden_until_there_is_feedback(client, model, job):
    model(*ALL_REPLIES)
    headers, url = job
    run = _run(client, headers, url)
    assert "key_points" not in run["steps"][3]["output"]
    assert QUESTION["key_points"][0] not in json.dumps(run)


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        (LLMTimeoutError("slow"), "timeout"),
        (LLMConcurrencyError("busy"), "busy"),
        ("this is not JSON", "invalid_output"),
        ({"summary": "You have a 90% chance.", "skill_1": "x", "skill_2": ""},
         "invalid_output"),
    ],
)
def test_one_failing_agent_does_not_hide_facts_or_stop_others(
    client, model, job, failure, code
):
    attempts = {"timeout": 1, "busy": 6, "invalid_output": 2}[code]
    model(*[failure] * attempts, ACTIVITIES, LESSON, QUESTION)
    headers, url = job
    run = _run(client, headers, url)
    assert run["status"] == "partial"
    assert _outcomes(run)[0] == ("opportunity", "partial", code)
    assert [step["status"] for step in run["steps"][1:]] == ["completed"] * 3
    insights = run["steps"][0]["output"]
    assert len(insights["facts"]["findings"]) == 3
    # Nothing is made up in place of the model's text.
    assert (insights["summary"], insights["focus"]) == (None, [])
    assert run["steps"][0]["model"] is None


def test_an_unreachable_model_is_tried_once_and_reported(client, model, job):
    provider = model(LLMUnavailableError("down"))
    headers, url = job
    run = _run(client, headers, url)
    assert _outcomes(run) == [
        ("opportunity", "partial", "unavailable"),
        ("planning", "partial", "unavailable"),
        ("learning", "partial", "unavailable"),
        # Without a model there is no question, so nothing is shown.
        ("interview", "failed", "unavailable"),
    ]
    assert len(provider.prompts) == 1
    assert run["steps"][1]["output"]["tasks"][1]["title"] == "Study Alpha"
    assert run["steps"][2]["output"]["explanation"] is None
    assert run["steps"][3]["output"] is None


def test_unexpected_errors_end_the_run(client, model, job, monkeypatch):
    model(LLMTimeoutError("slow"))
    headers, url = job

    def crash(*_args):
        raise RuntimeError("secret student text")

    monkeypatch.setattr(orchestrator.opportunity, "run", crash)
    monkeypatch.setattr(orchestrator, "read_sources", crash)
    run = _run(client, headers, url)
    assert run["status"] == "partial"  # The plan needs no model reply to exist.
    assert _outcomes(run)[0] == ("opportunity", "failed", "error")
    assert _outcomes(run)[3] == ("interview", "failed", "error")
    assert "secret" not in json.dumps(run)


def test_teaching_is_skipped_without_skills(client, model):
    headers = _login(client)
    url = _opportunity(client, headers)
    _add(client, headers, url, "Know cobol", skill_ids=[])
    model({"summary": "This job asks for old systems knowledge."})
    run = _run(client, headers, url)
    assert run["status"] == "completed"
    assert [s["status"] for s in run["steps"]] == [
        "completed", "completed", "skipped", "skipped",
    ]
    # The plan came from rules alone, and says so.
    assert run["steps"][1]["model"] is None


def test_a_job_without_requirements_is_refused(client, model):
    model()
    headers = _login(client)
    url = _opportunity(client, headers)
    response = client.post(f"{url}/agents/runs", headers=headers)
    assert response.status_code == 409
    assert "requirements" in response.json()["detail"]
    assert _read(client, headers, url)["run"] is None


def test_a_changed_requirement_marks_the_run_as_outdated(client, model, job, catalog):
    model(*ALL_REPLIES)
    headers, url = job
    _run(client, headers, url)
    assert _read(client, headers, url)["is_outdated"] is False
    _add(client, headers, url, "More Beta", skill_ids=[catalog["beta"]])
    assert _read(client, headers, url)["is_outdated"] is True


# --- Learning --------------------------------------------------------------------


def test_a_follow_up_question_remembers_the_conversation(client, model, job, catalog):
    reply = {"explanation": "Because readers look at the front first."}
    provider = model(*ALL_REPLIES, reply)
    headers, url = job
    _run(client, headers, url)
    step = _step(
        client, headers, url, "explanations",
        skill_id=catalog["alpha"], question="  Why in front?  ",
    )
    assert step["status"] == "completed"
    assert step["output"]["question"] == "Why in front?"
    assert step["output"]["explanation"] == reply["explanation"]
    assert "Why in front?" in provider.prompts[-1]
    assert LESSON["explanation"] in provider.prompts[-1]


def test_only_answers_the_student_has_seen_are_sources(
    db_session, catalog, monkeypatch, client
):
    _login(client)
    facts = orchestrator.Skill(
        skill_id=catalog["alpha"], name="Alpha", about="All about Alpha.",
        status="gap", topics=["Alpha topic"], needed_for=["x"],
    )
    assert [s.title for s in read_sources(db_session, 1, facts)] == ["About Alpha"]

    ids = [i for (i,) in db_session.query(Question.id).filter_by(skill_id=facts.skill_id)]
    db_session.get(Question, ids[0]).explanation = "Alpha keeps order."
    db_session.get(Question, ids[1]).explanation = "An unseen answer."
    db_session.commit()
    monkeypatch.setattr(
        "app.services.agents.context.revealed_question_ids", lambda *a, **k: {ids[0]}
    )
    assert read_sources(db_session, 1, facts) == [
        Source(title="About Alpha", text="All about Alpha. Topics: Alpha topic."),
        Source(
            title="From a question you answered: Alpha topic", text="Alpha keeps order."
        ),
    ]


# --- Interview -------------------------------------------------------------------

ANSWER = (
    "Alpha always stores the newest value first because people want it. "
    "Old values are kept forever, and that is why the list grows with every change "
    "that the program makes."
)
ADVICE = {"advice": "Say early that readers never wait for writers."}


def _question_id(run: dict) -> int:
    return run["steps"][3]["id"]


def test_an_answer_gets_feedback_and_changes_no_evidence(
    client, db_session, model, job
):
    provider = model(
        *ALL_REPLIES, {"result": "same_idea"}, {"result": "opposite"}, ADVICE
    )
    headers, url = job
    run = _run(client, headers, url)

    def evidence() -> list:
        db_session.expire_all()
        state = db_session.query(StudentSkillState).one()
        return [
            db_session.query(LearningEvidence).count(),
            db_session.query(SkillProgressHistory).count(),
            state.proficiency_score,
            client.get(f"{url}/gap-report", headers=headers).json(),
        ]

    before = evidence()
    step = _step(
        client, headers, url, "interview/answers",
        question_step_id=_question_id(run), answer=ANSWER,
    )
    feedback = step["output"]
    assert step["status"] == "completed"
    assert [point["is_covered"] for point in feedback["points"]] == [True, False, False]
    assert [(r["criterion"], r["points"], r["maximum"], r["judged_by"])
            for r in feedback["rubric"]] == [
        ("Key ideas", 1, 3, "ai"),
        ("Reason or example", 1, 1, "rule"),
        ("Enough detail", 1, 1, "rule"),
    ]
    assert feedback["missing_concepts"] == QUESTION["key_points"][1:]
    assert feedback["advice"] == ADVICE["advice"]
    # The third point shares too few words, so the model was not asked about it.
    assert len(provider.prompts) == 7
    assert evidence() == before

    again = client.post(
        f"{url}/agents/interview/answers",
        headers=headers,
        json={"question_step_id": _question_id(run), "answer": "Again"},
    )
    assert again.status_code == 409


def test_a_failed_check_can_be_repeated(client, model, job):
    model(*ALL_REPLIES, LLMTimeoutError("slow"))
    headers, url = job
    run = _run(client, headers, url)
    body = {"question_step_id": _question_id(run), "answer": ANSWER}
    step = _step(client, headers, url, "interview/answers", **body)
    # No half-finished judgement is shown.
    assert (step["status"], step["error"], step["output"]) == ("failed", "timeout", None)

    model({"result": "same_idea"}, {"result": "same_idea"}, LLMTimeoutError("slow"))
    step = _step(client, headers, url, "interview/answers", **body)
    assert (step["status"], step["output"]["advice"]) == ("partial", None)
    assert step["output"]["missing_concepts"] == QUESTION["key_points"][2:]


def test_the_next_question_must_be_different(client, model, job, catalog):
    other = {**QUESTION, "question": "When would you avoid Alpha in a project?"}
    provider = model(*ALL_REPLIES, QUESTION, other)
    headers, url = job
    _run(client, headers, url)
    step = _step(
        client, headers, url, "interview/questions", skill_id=catalog["alpha"]
    )
    assert step["output"]["question"] == other["question"]
    # One repair, with the reason why the repeated question was refused.
    assert "different from the earlier questions" in provider.prompts[-1]


def test_a_point_is_judged_by_the_closest_sentence():
    provider = FakeProvider({"result": "same_idea"})
    agent_model = AgentModel(LLMService(primary_provider=provider), 5, 60)
    answer = "I like databases. An index makes writes slower. It is popular."
    assert interview.is_covered("An index slows down writes", answer, agent_model)
    assert provider.prompts == [
        "Idea: An index slows down writes\nAnswer: An index makes writes slower."
    ]
    assert not interview.is_covered("A lock blocks readers", answer, agent_model)
    assert not interview.is_covered("A lock blocks readers", "...", agent_model)


def test_the_interview_benchmark_reads_answers_and_counts_mistakes(
    monkeypatch, tmp_path
):
    # The real answers are private. This made-up one only shows their format.
    example = {
        "question": "What is a cup for?",
        "points": ["It holds a drink", "It can be washed"],
        "answers": [{"text": "You drink from it.", "covered": [1, 0]}],
    }
    path = tmp_path / "answers.json"
    path.write_text(json.dumps([example]), encoding="utf-8")
    monkeypatch.setattr(interview_benchmark, "ANSWERS", path)
    assert interview_benchmark.load_examples() == [
        ("It holds a drink", "You drink from it.", True),
        ("It can be washed", "You drink from it.", False),
    ]
    assert interview_benchmark.score(
        [True, True, False, False], [True, False, True, False]
    ) == {
        "points": 4,
        "judged_correctly": 2,
        "said_and_found": 1,
        "said_but_missed": 1,
        "not_said_but_credited": 1,
    }


# --- Limits and access -----------------------------------------------------------


def test_calls_and_time_are_bounded():
    from pydantic import BaseModel

    class Reply(BaseModel):
        text: str

    def ask(agent_model: AgentModel) -> Reply:
        return agent_model.ask(
            task="t", version="1", instructions="i", prompt="p", answer=Reply,
            max_tokens=5,
        )

    service = LLMService(primary_provider=FakeProvider({"text": "a"}, {"text": "b"}))
    limited = AgentModel(service, max_calls=1, seconds=60)
    assert ask(limited).text == "a"
    with pytest.raises(AgentError):
        ask(limited)

    now = [0.0]
    late = AgentModel(service, max_calls=5, seconds=60, clock=lambda: now[0])
    now[0] = 61
    with pytest.raises(AgentError) as error:
        ask(late)
    assert error.value.code == "timeout"


def test_only_one_thing_runs_at_a_time(client, db_session, model, job, catalog):
    model(*ALL_REPLIES)
    headers, url = job
    _run(client, headers, url)
    db_session.query(AgentStep).filter_by(action="plan").update({"status": "running"})
    db_session.commit()
    for path, body in (
        ("runs", None),
        ("explanations", {"skill_id": catalog["alpha"]}),
        ("interview/questions", {"skill_id": catalog["alpha"]}),
    ):
        response = client.post(f"{url}/agents/{path}", headers=headers, json=body)
        assert response.status_code == 409, path


def test_a_restart_closes_unfinished_work(db_session, model, job, client):
    model(*ALL_REPLIES)
    headers, url = job
    _run(client, headers, url)
    db_session.query(AgentRun).update({"status": "running"})
    db_session.query(AgentStep).filter_by(agent="interview").update(
        {"status": "running", "output_json": None}
    )
    db_session.commit()
    orchestrator.fail_interrupted(db_session)
    run = _read(client, headers, url)["run"]
    assert run["status"] == "partial"
    assert _outcomes(run)[3] == ("interview", "failed", "interrupted")


def test_other_students_cannot_see_or_use_the_agents(client, model, job, catalog):
    model(*ALL_REPLIES)
    headers, url = job
    run = _run(client, headers, url)
    other = _login(client, "ravi@example.com")
    assert client.get(f"{url}/agents", headers=other).status_code == 404
    for path, body in (
        ("runs", None),
        ("explanations", {"skill_id": catalog["alpha"]}),
        ("interview/questions", {"skill_id": catalog["alpha"]}),
        ("interview/answers", {"question_step_id": _question_id(run), "answer": "x"}),
    ):
        refused = client.post(f"{url}/agents/{path}", headers=other, json=body)
        assert refused.status_code == 404, path
    # Nor can a question be answered through a job that does not own it.
    own = _opportunity(client, headers)
    body = {"question_step_id": _question_id(run), "answer": "x"}
    assert (
        client.post(
            f"{own}/agents/interview/answers", headers=headers, json=body
        ).status_code
        == 404
    )


def test_a_login_is_required(client, job):
    _, url = job
    client.cookies.clear()
    assert client.get(f"{url}/agents").status_code == 401
    assert client.post(f"{url}/agents/runs").status_code == 401


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("explanations", {"skill_id": 1, "question": "x" * 501}),
        ("explanations", {"skill_id": 0}),
        ("interview/answers", {"question_step_id": 1, "answer": "   "}),
        ("interview/answers", {"question_step_id": 1, "answer": "x" * 3001}),
        ("interview/questions", {"skill_id": 1, "extra": True}),
    ],
)
def test_bad_input_is_refused(client, job, path, body):
    headers, url = job
    response = client.post(f"{url}/agents/{path}", headers=headers, json=body)
    assert response.status_code == 422


def test_skills_outside_the_run_are_refused(client, model, job):
    model(*ALL_REPLIES)
    headers, url = job
    _run(client, headers, url)
    response = client.post(
        f"{url}/agents/explanations", headers=headers, json={"skill_id": 999}
    )
    assert response.status_code == 404


def test_runs_are_limited(client, model, job):
    headers, url = job
    for _ in range(10):
        rate_limit.agent_runs.hit("1")
    model()
    assert client.post(f"{url}/agents/runs", headers=headers).status_code == 429


def test_deleting_the_job_deletes_its_runs(client, db_session, model, job):
    model(*ALL_REPLIES)
    headers, url = job
    run = _run(client, headers, url)
    assert client.delete(url, headers=headers).status_code == 204
    assert db_session.query(AgentStep).count() == 0
    # Work that was still going on then has nowhere to save, and just stops.
    open_session = app.dependency_overrides[get_session_factory]()
    provider = LLMService(primary_provider=FakeProvider())
    orchestrator.perform_run(run["id"], 1, TODAY, open_session, provider)
    orchestrator.perform_step(run["steps"][0]["id"], 1, open_session, provider)
    assert db_session.query(AgentRun).count() == 0


def test_shared_words_ignore_endings_and_common_words():
    assert shared_words("Caching the pages", "it caches many pages") == 1
    assert shared_words("Locks block readers", "It is fast") == 0
    assert shared_words("the", "anything") == 0
