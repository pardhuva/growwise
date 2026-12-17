from collections.abc import Callable
from typing import NoReturn

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core import rate_limit
from app.db.session import get_db, get_session_factory
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.routers.journey import Today
from app.routers.opportunities import OpportunityId
from app.schemas.agents import (
    AgentRunResponse,
    AgentStepResponse,
    AgentWorkspaceResponse,
    ExplanationRequest,
    InterviewAnswerRequest,
    NextQuestionRequest,
)
from app.services.agents import orchestrator
from app.services.agents.context import NoRequirementsError
from app.services.llm_service import LLMService, build_local_llm_service
from app.services.opportunity_service import OpportunityNotFoundError

router = APIRouter(
    prefix="/opportunities/{opportunity_id}/agents", tags=["AI Preparation"]
)

HTTP_STATUS_BY_ERROR = {
    OpportunityNotFoundError: status.HTTP_404_NOT_FOUND,
    orchestrator.AgentRunNotFoundError: status.HTTP_404_NOT_FOUND,
    orchestrator.AgentsBusyError: status.HTTP_409_CONFLICT,
    orchestrator.AlreadyAnsweredError: status.HTTP_409_CONFLICT,
    NoRequirementsError: status.HTTP_409_CONFLICT,
}
AGENT_ERRORS = tuple(HTTP_STATUS_BY_ERROR)


def _raise_http(exc: Exception) -> NoReturn:
    raise HTTPException(
        status_code=HTTP_STATUS_BY_ERROR[type(exc)],
        detail=str(exc).removesuffix("."),
    )


class _Workspace:
    """What every request needs to start one step in the background."""

    def __init__(
        self,
        opportunity_id: OpportunityId,
        background_tasks: BackgroundTasks,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
        open_session: Callable[[], Session] = Depends(get_session_factory),
        llm: LLMService = Depends(build_local_llm_service),
    ) -> None:
        self.opportunity_id = opportunity_id
        self.user_id = current_user.id
        self._db = db
        self._tasks = background_tasks
        self._open_session = open_session
        self._llm = llm

    def start_step(self, start: Callable[..., dict], **values) -> dict:
        try:
            step = start(
                self._db,
                self.user_id,
                self.opportunity_id,
                count_attempt=rate_limit.agent_steps.hit,
                **values,
            )
        except AGENT_ERRORS as exc:
            _raise_http(exc)
        self._tasks.add_task(
            orchestrator.perform_step,
            step["id"],
            self.user_id,
            self._open_session,
            self._llm,
        )
        return step

    def start_run(self, today) -> dict:
        try:
            run = orchestrator.start_run(
                self._db,
                self.user_id,
                self.opportunity_id,
                today,
                rate_limit.agent_runs.hit,
            )
        except AGENT_ERRORS as exc:
            _raise_http(exc)
        self._tasks.add_task(
            orchestrator.perform_run,
            run["id"],
            self.user_id,
            today,
            self._open_session,
            self._llm,
        )
        return run


@router.get("", response_model=AgentWorkspaceResponse)
def read_workspace(
    opportunity_id: OpportunityId,
    today: Today,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Show the latest run for this job, and what each agent produced."""
    try:
        return orchestrator.get_workspace(db, current_user.id, opportunity_id, today)
    except AGENT_ERRORS as exc:
        _raise_http(exc)


@router.post(
    "/runs", response_model=AgentRunResponse, status_code=status.HTTP_202_ACCEPTED
)
def start_agents(today: Today, workspace: _Workspace = Depends()):
    """Start all four agents, one after another."""
    return workspace.start_run(today)


@router.post(
    "/explanations",
    response_model=AgentStepResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def explain_skill(payload: ExplanationRequest, workspace: _Workspace = Depends()):
    """Ask the Learning Agent about one of the job's skills."""
    return workspace.start_step(
        orchestrator.start_explanation,
        skill_id=payload.skill_id,
        question=payload.question,
    )


@router.post(
    "/interview/questions",
    response_model=AgentStepResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def ask_next_question(payload: NextQuestionRequest, workspace: _Workspace = Depends()):
    """Ask the Interview Agent for a new question on one skill."""
    return workspace.start_step(
        orchestrator.start_question, skill_id=payload.skill_id
    )


@router.post(
    "/interview/answers",
    response_model=AgentStepResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def answer_question(payload: InterviewAnswerRequest, workspace: _Workspace = Depends()):
    """Give an answer to the Interview Agent, and get feedback. Practice only."""
    return workspace.start_step(
        orchestrator.start_evaluation,
        question_step_id=payload.question_step_id,
        answer=payload.answer,
    )
