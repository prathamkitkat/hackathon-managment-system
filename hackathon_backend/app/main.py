from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import supabase
from app.features.identity_verification.router import router as identity_router

app = FastAPI(title="Hackathon Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 🔑 REGISTER ROUTER
app.include_router(
    identity_router,
    prefix="/identity",
    tags=["Identity Verification"]
)

from app.features.ai_evaluator.router import router as evaluation_router

app.include_router(
    evaluation_router,
    prefix="/evaluation",
    tags=["AI Evaluation"]
)

from app.features.qr_operations.router import router as qr_router

app.include_router(
    qr_router,
    prefix="/qr",
    tags=["QR Operations"]
)

from app.features.team_management.router import router as team_router

app.include_router(
    team_router,
    prefix="/teams",
    tags=["Team Management"]
)

from app.features.event_management.router import router as admin_router
app.include_router(
    admin_router,
    prefix="/admin",
    tags=["Admin & Event Management"]
)

@app.get("/")
def test_connection():
    return {
        "status": "online",
        "database": "Supabase client initialized",
        "message": "Ready to build."
    }