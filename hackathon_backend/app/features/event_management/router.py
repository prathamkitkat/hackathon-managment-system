from fastapi import APIRouter
from app.features.event_management.schemas import (
    HackathonCreate, 
    ProblemStatementCreate, 
    JudgingCriteriaUpsertRequest
)
from app.features.event_management.event_service import EventManagementService

router = APIRouter()

# --- HACKATHON CONTROLS ---

@router.post("/hackathons")
async def create_hackathon(payload: HackathonCreate):
    data = EventManagementService.create_hackathon(payload)
    return {"message": "Hackathon created successfully!", "data": data}

@router.delete("/hackathons/{hackathon_id}")
async def delete_hackathon(hackathon_id: str):
    success = EventManagementService.delete_hackathon(hackathon_id)
    return {"message": "Hackathon and all related data completely removed.", "success": success}

# --- PROBLEM STATEMENT CONTROLS ---

@router.post("/hackathons/{hackathon_id}/ps")
async def create_problem_statement(hackathon_id: str, payload: ProblemStatementCreate):
    data = EventManagementService.create_ps(hackathon_id, payload)
    return {"message": "Problem statement added.", "data": data}

@router.delete("/hackathons/{hackathon_id}/ps/{ps_id}")
async def delete_problem_statement(hackathon_id: str, ps_id: str):
    success = EventManagementService.delete_ps(ps_id)
    return {"message": "Problem statement deleted.", "success": success}

# --- JUDGING CRITERIA CONTROLS ---

@router.post("/hackathons/{hackathon_id}/judging-criteria")
async def upsert_judging_criteria(hackathon_id: str, payload: JudgingCriteriaUpsertRequest):
    data = EventManagementService.upsert_judging_criteria(hackathon_id, payload)
    return {"message": "Judging criteria successfully saved.", "data": data}


@router.get("/hackathons")
async def get_all_hackathons():
    data = EventManagementService.get_all_hackathons()
    return {"message": "Hackathons retrieved successfully.", "data": data}