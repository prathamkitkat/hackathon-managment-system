from pydantic import BaseModel

class IdentityVerificationRequest(BaseModel):
    image_base64: str | None = None
    id_image_base64: str | None = None
