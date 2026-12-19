"""LangGraph StateGraph orchestration for Growwise's four-agent pipeline."""

from collections.abc import Callable
from dataclasses import dataclass
from operator import add
from typing import Annotated, Any, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.services.agents import interview, learning, opportunity, planning
from app.services.agents.context import JobContext
from app.services.agents.contracts import (
    InterviewQuestion,
    InterviewRequest,
    LearningRequest,
    Lesson,
    OpportunityInsights,
    Plan,
    Skill,
    Source,
)
from app.services.agents.model import AgentModel


class AgentPipelineState(TypedDict, total=False):
    """Typed shared state passed between LangGraph agent nodes."""

    run_id: int
    user_id: int
    job: JobContext
    step_ids: tuple[int, int, int, int]
    insights: OpportunityInsights
    plan: Plan | None
    selected_skill: Skill | None
    lesson: Lesson | None
    interview_question: InterviewQuestion | None
    model_unavailable: bool
    completed_nodes: Annotated[list[str], add]
    route_decisions: Annotated[list[str], add]


@dataclass(frozen=True)
class PipelineRuntime:
    """Non-serializable runtime dependencies supplied via RunnableConfig."""

    worker: Any
    model: AgentModel
    open_session: Callable[[], Session]
    read_sources: Callable[[Session, int, Skill], list[Source]]
    read_practised_questions: Callable[[Session, int], list[str]]
    read_asked_questions: Callable[[Session, int, int], list[str]]
    add_references: Callable[[LearningRequest, Any], LearningRequest]
    get_retriever: Callable[[], Any]


def select_first_skill(
    insights: OpportunityInsights, plan: Plan | None
) -> Skill | None:
    """Start with the plan's first study skill, or the first skill still to prove."""
    skills = insights.facts.skills
    planned = (
        next((task.skill_id for task in plan.tasks if task.skill_id), None)
        if plan
        else None
    )
    return next(
        (skill for skill in skills if skill.skill_id == planned),
        skills[0] if skills else None,
    )


def _runtime(config: RunnableConfig) -> PipelineRuntime:
    return config["configurable"]["runtime"]


def _opportunity_node(
    state: AgentPipelineState, config: RunnableConfig
) -> AgentPipelineState:
    runtime = _runtime(config)
    analyse_id = state["step_ids"][0]
    job = state["job"]
    insights = runtime.worker.run(
        analyse_id, lambda: opportunity.run(job.opportunity, runtime.model)
    ) or OpportunityInsights(facts=job.opportunity)
    return {
        "insights": insights,
        "model_unavailable": runtime.model._is_down,
        "completed_nodes": ["opportunity"],
    }


def _planning_node(
    state: AgentPipelineState, config: RunnableConfig
) -> AgentPipelineState:
    runtime = _runtime(config)
    plan_id = state["step_ids"][1]
    job = state["job"]
    insights = state["insights"]
    plan = runtime.worker.run(
        plan_id, lambda: planning.run(job.plan, insights, runtime.model)
    )
    selected_skill = select_first_skill(insights, plan)
    return {
        "plan": plan,
        "selected_skill": selected_skill,
        "model_unavailable": runtime.model._is_down,
        "completed_nodes": ["planning"],
    }


def route_after_planning(state: AgentPipelineState) -> str:
    """Route to Learning when a target skill exists, otherwise skip teaching steps."""
    if state.get("selected_skill") is None:
        return "skip_teaching"
    return "learning"


def _skip_teaching_node(
    state: AgentPipelineState, config: RunnableConfig
) -> AgentPipelineState:
    runtime = _runtime(config)
    _, _, explain_id, ask_id = state["step_ids"]
    runtime.worker.skip(explain_id)
    runtime.worker.skip(ask_id)
    return {
        "completed_nodes": ["skip_teaching"],
        "route_decisions": ["planning->skip_teaching:no_skills"],
    }


def _learning_node(
    state: AgentPipelineState, config: RunnableConfig
) -> AgentPipelineState:
    runtime = _runtime(config)
    explain_id = state["step_ids"][2]
    skill = state["selected_skill"]
    user_id = state["user_id"]
    title = state["job"].opportunity.title
    assert skill is not None

    with runtime.open_session() as db:
        sources = runtime.read_sources(db, user_id, skill)

    lesson = runtime.worker.run(
        explain_id,
        lambda: learning.run(
            runtime.add_references(
                LearningRequest(skill=skill, job_title=title, sources=sources),
                runtime.get_retriever(),
            ),
            runtime.model,
        ),
    )
    return {
        "lesson": lesson,
        "model_unavailable": runtime.model._is_down,
        "completed_nodes": ["learning"],
        "route_decisions": ["planning->learning:has_skill"],
    }


def route_after_learning(state: AgentPipelineState) -> str:
    """Route to Interview when the selected skill has topics to practice."""
    skill = state.get("selected_skill")
    if skill is None or not skill.topics:
        return "skip_interview"
    return "interview"


def _skip_interview_node(
    state: AgentPipelineState, config: RunnableConfig
) -> AgentPipelineState:
    runtime = _runtime(config)
    ask_id = state["step_ids"][3]
    runtime.worker.skip(ask_id)
    return {
        "completed_nodes": ["skip_interview"],
        "route_decisions": ["learning->skip_interview:no_topics"],
    }


def _interview_node(
    state: AgentPipelineState, config: RunnableConfig
) -> AgentPipelineState:
    runtime = _runtime(config)
    ask_id = state["step_ids"][3]
    skill = state["selected_skill"]
    user_id = state["user_id"]
    title = state["job"].opportunity.title
    assert skill is not None

    with runtime.open_session() as db:
        sources = runtime.read_sources(db, user_id, skill)
        practised = runtime.read_practised_questions(db, user_id)
        previously_asked = runtime.read_asked_questions(db, user_id, skill.skill_id)

    question = runtime.worker.run(
        ask_id,
        lambda: interview.next_question(
            InterviewRequest(
                job_title=title,
                skill=skill,
                topic=skill.topics[len(previously_asked) % len(skill.topics)],
                notes=sources,
                previously_asked=previously_asked,
                practised=practised,
            ),
            runtime.model,
        ),
    )
    return {
        "interview_question": question,
        "model_unavailable": runtime.model._is_down,
        "completed_nodes": ["interview"],
        "route_decisions": ["learning->interview:ready"],
    }


def build_workspace_graph():
    """Compile the four-agent LangGraph StateGraph with conditional routing."""
    builder = StateGraph(AgentPipelineState)
    builder.add_node("opportunity", _opportunity_node)
    builder.add_node("planning", _planning_node)
    builder.add_node("skip_teaching", _skip_teaching_node)
    builder.add_node("learning", _learning_node)
    builder.add_node("skip_interview", _skip_interview_node)
    builder.add_node("interview", _interview_node)

    builder.add_edge(START, "opportunity")
    builder.add_edge("opportunity", "planning")
    builder.add_conditional_edges(
        "planning",
        route_after_planning,
        {"skip_teaching": "skip_teaching", "learning": "learning"},
    )
    builder.add_edge("skip_teaching", END)
    builder.add_conditional_edges(
        "learning",
        route_after_learning,
        {"skip_interview": "skip_interview", "interview": "interview"},
    )
    builder.add_edge("skip_interview", END)
    builder.add_edge("interview", END)
    return builder.compile()


WORKSPACE_GRAPH = build_workspace_graph()


def run_workspace_pipeline(
    *,
    run_id: int,
    user_id: int,
    job: JobContext,
    step_ids: tuple[int, int, int, int],
    runtime: PipelineRuntime,
) -> AgentPipelineState:
    """Execute the compiled LangGraph four-agent pipeline for one run."""
    initial_state: AgentPipelineState = {
        "run_id": run_id,
        "user_id": user_id,
        "job": job,
        "step_ids": step_ids,
        "model_unavailable": runtime.model._is_down,
        "completed_nodes": [],
        "route_decisions": [],
    }
    return WORKSPACE_GRAPH.invoke(
        initial_state,
        config={"configurable": {"runtime": runtime}},
    )
