"""Graph-specific unit and integration tests for LangGraph orchestration."""

from datetime import date

from sqlalchemy.orm import Session

from app.models.llm_call import LLMCall
from app.services.agents.context import JobContext
from app.services.agents.contracts import (
    Finding,
    OpportunityFacts,
    PlanFacts,
    Skill,
    Source,
    StudyStep,
)
from app.services.agents.graph import (
    WORKSPACE_GRAPH,
    PipelineRuntime,
    route_after_learning,
    route_after_planning,
    run_workspace_pipeline,
)
from app.services.agents.model import AgentModel
from app.services.agents.references import load_chunks
from app.services.agents.retrieval import Retriever, add_references
from app.services.llm_service import LLMService
from app.services.ollama_client import LLMUnavailableError
from tests.test_agents import ALL_REPLIES, catalog, job, model  # noqa: F401
from tests.test_extraction import FakeProvider


class _MemoryWorker:
    """In-memory worker double that records step runs and skips."""

    def __init__(self) -> None:
        self.ran: list[int] = []
        self.skipped: list[int] = []

    def run(self, step_id: int, work):
        self.ran.append(step_id)
        try:
            return work()
        except Exception as exc:
            return getattr(exc, "partial", None)

    def skip(self, step_id: int) -> None:
        self.skipped.append(step_id)


def _job_context(*, with_skill: bool = True, topics: list[str] | None = None) -> JobContext:
    skill_topics = topics if topics is not None else ["Alpha topic"]
    skills = (
        [
            Skill.model_construct(
                skill_id=1,
                name="Alpha",
                about="Alpha service engineering.",
                status="gap",
                topics=skill_topics,
                needed_for=["Know Alpha well"],
            )
        ]
        if with_skill
        else []
    )
    steps = (
        [
            StudyStep(
                skill_id=1,
                skill_name="Alpha",
                importance="required",
                minutes=120,
                starts_on=date(2026, 12, 19),
                ends_on=date(2026, 12, 20),
                fits=True,
                topics=skill_topics or ["Alpha"],
                about="Alpha service engineering.",
            )
        ]
        if with_skill
        else []
    )
    return JobContext(
        opportunity=OpportunityFacts(
            title="Backend Intern",
            state="has_gaps" if with_skill else "unverified",
            coverage_percentage=50.0 if with_skill else 0.0,
            readiness_percentage=0.0 if with_skill else None,
            findings=[
                Finding(
                    requirement_id=1,
                    text="Know Alpha well" if with_skill else "Know COBOL",
                    kind="skill",
                    importance="required",
                    status="gap" if with_skill else "unmapped",
                    is_checkable=True,
                    skill_match="all",
                    skills=["Alpha"] if with_skill else [],
                )
            ],
            skills=skills,
        ),
        plan=PlanFacts(
            deadline=date(2027, 1, 10),
            daily_minutes=60,
            needed_minutes=120 if with_skill else 0,
            available_minutes=600,
            steps=steps,
            skills_to_assess=[],
            can_assess=True,
            uncovered_requirements=[] if with_skill else ["Know COBOL"],
        ),
    )


class _DummySession:
    def __enter__(self):
        return None

    def __exit__(self, *_args):
        return False


def _runtime(model: AgentModel, worker: _MemoryWorker) -> PipelineRuntime:
    return PipelineRuntime(
        worker=worker,
        model=model,
        open_session=lambda: _DummySession(),  # type: ignore[return-value]
        read_sources=lambda _db, _uid, skill: [Source(title=skill.name, text="Notes.")],
        read_practised_questions=lambda _db, _uid: [],
        read_asked_questions=lambda _db, _uid, _sid: [],
        add_references=lambda req, retriever: add_references(req, retriever),
        get_retriever=lambda: Retriever(load_chunks()),
    )


def test_langgraph_topology_and_conditional_routers():
    drawable = WORKSPACE_GRAPH.get_graph()
    assert {
        "__start__",
        "opportunity",
        "planning",
        "skip_teaching",
        "learning",
        "skip_interview",
        "interview",
        "__end__",
    } <= set(drawable.nodes)

    skill = Skill(
        skill_id=1,
        name="FastAPI",
        about=None,
        status="gap",
        topics=["Dependencies"],
        needed_for=["Build APIs"],
    )
    assert route_after_planning({"selected_skill": None}) == "skip_teaching"
    assert route_after_planning({"selected_skill": skill}) == "learning"
    assert route_after_learning({"selected_skill": None}) == "skip_interview"
    assert (
        route_after_learning(
            {"selected_skill": skill.model_copy(update={"topics": []})}
        )
        == "skip_interview"
    )
    assert route_after_learning({"selected_skill": skill}) == "interview"


def test_langgraph_executes_four_nodes_and_shares_typed_state():
    provider = FakeProvider(*ALL_REPLIES)
    model = AgentModel(LLMService(primary_provider=provider), max_calls=12, seconds=60.0)
    worker = _MemoryWorker()

    final_state = run_workspace_pipeline(
        run_id=10,
        user_id=1,
        job=_job_context(with_skill=True),
        step_ids=(101, 102, 103, 104),
        runtime=_runtime(model, worker),
    )

    assert final_state["completed_nodes"] == [
        "opportunity",
        "planning",
        "learning",
        "interview",
    ]
    assert final_state["route_decisions"] == [
        "planning->learning:has_skill",
        "learning->interview:ready",
    ]
    assert worker.ran == [101, 102, 103, 104]
    assert worker.skipped == []
    assert final_state["insights"].summary == ALL_REPLIES[0]["summary"]
    assert final_state["plan"] is not None
    assert final_state["lesson"] is not None
    assert final_state["interview_question"] is not None


def test_langgraph_skips_teaching_and_interview_when_job_has_no_skills():
    provider = FakeProvider({"summary": "This job asks for COBOL experience."})
    model = AgentModel(LLMService(primary_provider=provider), max_calls=12, seconds=60.0)
    worker = _MemoryWorker()

    final_state = run_workspace_pipeline(
        run_id=11,
        user_id=1,
        job=_job_context(with_skill=False),
        step_ids=(201, 202, 203, 204),
        runtime=_runtime(model, worker),
    )

    assert final_state["completed_nodes"] == [
        "opportunity",
        "planning",
        "skip_teaching",
    ]
    assert final_state["route_decisions"] == ["planning->skip_teaching:no_skills"]
    assert worker.ran == [201, 202]
    assert worker.skipped == [203, 204]


def test_langgraph_skips_interview_when_selected_skill_has_no_topics():
    provider = FakeProvider(*ALL_REPLIES[:3])
    model = AgentModel(LLMService(primary_provider=provider), max_calls=12, seconds=60.0)
    worker = _MemoryWorker()

    ctx = _job_context(with_skill=True, topics=[])
    final_state = run_workspace_pipeline(
        run_id=12,
        user_id=1,
        job=ctx,
        step_ids=(301, 302, 303, 304),
        runtime=_runtime(model, worker),
    )

    assert final_state["completed_nodes"] == [
        "opportunity",
        "planning",
        "learning",
        "skip_interview",
    ]
    assert final_state["route_decisions"] == [
        "planning->learning:has_skill",
        "learning->skip_interview:no_topics",
    ]
    assert worker.ran == [301, 302, 303]
    assert worker.skipped == [304]


def test_langgraph_preserves_llm_call_audit_and_offline_fallback(
    client, db_session: Session, model, job
):
    from app.main import app
    from app.services.llm_service import build_local_llm_service

    provider = FakeProvider(*ALL_REPLIES)
    recorded_calls: list[LLMCall] = []

    def save_to_db(call: LLMCall) -> None:
        recorded_calls.append(call)
        db_session.add(call)
        db_session.commit()

    app.dependency_overrides[build_local_llm_service] = lambda: LLMService(
        primary_provider=provider, on_call=save_to_db
    )
    headers, url = job

    started = client.post(f"{url}/agents/runs?today=2026-12-16", headers=headers)
    assert started.status_code == 202
    workspace = client.get(f"{url}/agents?today=2026-12-16", headers=headers).json()
    run = workspace["run"]
    assert run["status"] == "completed"
    assert [step["agent"] for step in run["steps"]] == [
        "opportunity",
        "planning",
        "learning",
        "interview",
    ]
    assert len(provider.prompts) == 4
    calls = db_session.query(LLMCall).order_by(LLMCall.id.asc()).all()
    assert len(calls) == 4
    assert [c.task for c in calls] == [
        "agent.opportunity",
        "agent.planning",
        "agent.learning",
        "agent.interview_question",
    ]

    # Offline Ollama fails fast after 1 attempt while preserving facts and plan.
    down_provider = model(LLMUnavailableError("offline"))
    restarted = client.post(f"{url}/agents/runs?today=2026-12-16", headers=headers)
    assert restarted.status_code == 202
    offline_ws = client.get(f"{url}/agents?today=2026-12-16", headers=headers).json()
    offline_run = offline_ws["run"]
    assert offline_run["status"] == "partial"
    assert [s["error"] for s in offline_run["steps"]] == ["unavailable"] * 4
    assert len(down_provider.prompts) == 1
    assert offline_run["steps"][0]["output"]["facts"]["title"]
    assert len(offline_run["steps"][1]["output"]["tasks"]) >= 1
