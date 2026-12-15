from fastapi import FastAPI 
from fastapi.middleware.cors import CORSMiddleware 

from app.db.session import engine 
from sqlalchemy import text 
from app.routers.assessments import router as assessments_router
from app.routers.auth import router as auth_router
from app.routers.catalog import router as catalog_router
from app.routers.intelligence import router as intelligence_router
from app.routers.profiles import router as profiles_router


app = FastAPI(
    title ="Growwise API",
    description="Backend API for the Growwise learning platform",
    version="0.1.0"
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

