from pydantic import BaseModel

class CertRequest(BaseModel):
    event_id: str
