from fastapi import APIRouter
from app.features.team_management.team_service import TeamService
from app.features.team_management.schemas import CreateTeamRequest, JoinTeamRequest

router = APIRouter()

@router.post("/create")
async def create_team(payload: CreateTeamRequest):
    return await TeamService.create_team(payload)

@router.post("/join")
async def join_team(payload: JoinTeamRequest):
    return await TeamService.join_team(payload)