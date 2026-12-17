import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import app_settings, check_production_settings
from app.core.observability import install_observability
from app.db.session import SessionLocal, get_db
from app.routers.agents import router as agents_router
from app.routers.assessments import router as assessments_router
from app.routers.auth import router as auth_router
from app.routers.catalog import router as catalog_router
from app.routers.intelligence import router as intelligence_router
from app.routers.journey import router as journey_router
from app.routers.opportunities import router as opportunities_router
from app.routers.profiles import router as profiles_router
from app.routers.requirements import router as requirements_router
from app.routers.resume import router as resume_router
from app.routers.suggestions import router as suggestions_router
from app.routers.targeted_assessments import (
    router as targeted_assessments_router,
)
from app.routers.teaching import router as teaching_router
from app.services.agents import orchestrator as agents
from app.services.llm_service import close_llm_service
from app.services.suggestion_service import fail_interrupted_runs, is_enabled

logger = logging.getLogger("growwise")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage application-scoped resources such as reusable HTTP clients."""
    check_production_settings()
    cleanups = [agents.fail_interrupted]
    if is_enabled():
        cleanups.append(fail_interrupted_runs)
    for close_interrupted in cleanups:
        try:
            with SessionLocal() as db:
                close_interrupted(db)
        except Exception:
            # The rest of the app must still start, for example before migrating.
            logger.exception("Could not close work that a restart interrupted")
    yield
    close_llm_service()


app = FastAPI(
    title ="Growwise API",
    description="Backend API for the Growwise learning platform",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if app_settings.is_production else "/docs",
    redoc_url=None,
    openapi_url=None if app_settings.is_production else "/openapi.json",
)

# There is no CORS setup on purpose: the frontend always calls the API through
# its own address, so no other site may read responses.
install_observability(app)

#routers 
app.include_router(auth_router)
app.include_router(profiles_router)
app.include_router(catalog_router)
app.include_router(assessments_router)
app.include_router(intelligence_router)
app.include_router(opportunities_router)
app.include_router(requirements_router)
app.include_router(suggestions_router)
app.include_router(targeted_assessments_router)
app.include_router(journey_router)
app.include_router(resume_router)
app.include_router(agents_router)
app.include_router(teaching_router)


@app.get("/")
def root():
    return {
        "message":"Welcome to Growwise API"
    }

@app.get("/health")
def health_check():
    """The process is running."""
    return {
        "status":"healthy"
    }


@app.get("/health/ready")
def readiness_check(db: Session = Depends(get_db)):
    """The process is running and can reach the database."""
    db.execute(text("SELECT 1"))
    return {"status": "ready"}

