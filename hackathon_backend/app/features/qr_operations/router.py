from fastapi import APIRouter
from app.features.qr_operations.token_service import QRService

router = APIRouter()

@router.post("/generate-entry-qrs")
async def generate_entry_qrs():
    return await QRService.generate_entry_qrs()

@router.post("/generate-food-qrs")
async def generate_food_qrs(meal: str):
    return await QRService.generate_food_qrs(meal)

@router.post("/scan")
async def scan_qr(token: str):
    return await QRService.scan_qr(token)