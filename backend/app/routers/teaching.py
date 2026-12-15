from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.teaching import TeachingHealthResponse
from app.services.llm_service import LLMService, build_llm_service
from app.services.ollama_client import (
    LLMConcurrencyError,
    LLMResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
    OllamaClient,
    get_ollama_client,
)

router = APIRouter(prefix="/teaching", tags=["AI Teaching"])


def get_llm_service(
    ollama_client: OllamaClient = Depends(get_ollama_client),
) -> LLMService:
    """Resolve the provider-agnostic `LLMService` for AI route handlers."""
    return build_llm_service(ollama_client=ollama_client)


@router.get("/health", response_model=TeachingHealthResponse)
def check_teaching_health(
    current_user: User = Depends(get_current_user),
    llm_service: LLMService = Depends(get_llm_service),
):
    """Verify configured LLM provider availability and model readiness."""
    try:
        health = llm_service.check_health()
    except LLMConcurrencyError:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Local AI service is busy; please try again shortly.",
        )
    except LLMTimeoutError:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Local AI service timed out.",
        )
    except LLMUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local AI service is unavailable.",
        )
    except LLMResponseError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Local AI service returned an invalid response.",
        )

    return TeachingHealthResponse(
        status="available" if health.model_available else "model_unavailable",
        available=health.available,
        model=health.model,
        model_available=health.model_available,
    )
