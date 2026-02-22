from pydantic import BaseModel

class SubmissionCreate(BaseModel):
    team_id: str
    filename: str
