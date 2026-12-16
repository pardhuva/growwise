from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.session import engine
from sqlalchemy import text
from app.routers.assessments import router as assessments_router
from app.routers.auth import router as auth_router
from app.routers.catalog import router as catalog_router
from app.routers.intelligence import router as intelligence_router
from app.routers.opportunities import router as opportunities_router
from app.routers.profiles import router as profiles_router
from app.routers.requirements import router as requirements_router
from app.routers.targeted_assessments import (
    router as targeted_assessments_router,
)
from app.routers.teaching import router as teaching_router
from app.services.llm_service import close_llm_service


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage application-scoped resources such as reusable HTTP clients."""
    yield
    close_llm_service()


app = FastAPI(
    title ="Growwise API",
    description="Backend API for the Growwise learning platform",
    version="0.1.0",
    lifespan=lifespan,
)

#middlewares
app.add_middleware(
    CORSMiddleware, 
    allow_origins = ["http://localhost:5173"],
    allow_credentials =True,
    allow_methods=["*"],
    allow_headers=["*"],
    )

#routers 
app.include_router(auth_router)
app.include_router(profiles_router)
app.include_router(catalog_router)
app.include_router(assessments_router)
app.include_router(intelligence_router)
app.include_router(opportunities_router)
app.include_router(requirements_router)
app.include_router(targeted_assessments_router)
app.include_router(teaching_router)


@app.get("/")
def root():
    return {
        "message":"Welcome to Growwise API"
    }

@app.get("/health")
def health_check():
    return {
        "status":"healthy"
    }

