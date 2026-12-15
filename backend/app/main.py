from fastapi import FastAPI 
from fastapi.middleware.cors import CORSMiddleware 

from app.db.session import engine 
from sqlalchemy import text 
from app.routers.users import router as users_router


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
app.include_router(users_router)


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

