from fastapi import APIRouter

router = APIRouter()

@router.post("/upload-round-0")
async def upload_round_0():
    return {"status": "not_implemented"}
