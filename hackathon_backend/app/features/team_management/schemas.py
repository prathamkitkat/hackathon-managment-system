from pydantic import BaseModel

class CreateTeamRequest(BaseModel):
    user_id: str
    hackathon_id: str
    problem_statement_id: str
    team_name: str

class JoinTeamRequest(BaseModel):
    user_id: str
    team_code: str