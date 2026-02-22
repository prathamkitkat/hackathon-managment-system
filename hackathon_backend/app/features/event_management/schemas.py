from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class HackathonCreate(BaseModel):
    title: str
    description: Optional[str] = None
    banner_url: Optional[str] = None
    start_date: datetime
    round_0_deadline: datetime
    round_1_deadline: datetime
    round_2_deadline: datetime
    end_date: datetime
    min_team_size: int = 3
    max_team_size: int = 4

class ProblemStatementCreate(BaseModel):
    title: str
    description: str

class JudgingCriterion(BaseModel):
    id: Optional[str] = None 
    criteria_name: str
    max_score: int

class JudgingCriteriaUpsertRequest(BaseModel):
    criteria: List[JudgingCriterion] = Field(..., min_length=1, description="Criteria list cannot be empty")