import os
import shutil
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from app.features.identity_verification.vision_service import VisionService

router = APIRouter()

@router.post("/verify")
async def verify_user_documents(
    # user_id: str = Form(...),  # Grab the user's UUID from the frontend
    college_id: UploadFile = File(...), 
    aadhaar_card: UploadFile = File(...)
):
    temp_dir = "temp_uploads"
    os.makedirs(temp_dir, exist_ok=True)
    
    college_path = f"{temp_dir}/{college_id.filename}"
    aadhaar_path = f"{temp_dir}/{aadhaar_card.filename}"

    try:
        # Save files locally
        with open(college_path, "wb") as buffer:
            shutil.copyfileobj(college_id.file, buffer)
        with open(aadhaar_path, "wb") as buffer:
            shutil.copyfileobj(aadhaar_card.file, buffer)

        # Pass the files AND the user_id to the service layer
        is_verified = await VisionService.verify_and_update_user(
            # user_id=user_id,
            college_id_path=college_path, 
            aadhaar_path=aadhaar_path
        )
        
        return {"success": is_verified}
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        # Cleanup
        if os.path.exists(college_path): os.remove(college_path)
        if os.path.exists(aadhaar_path): os.remove(aadhaar_path)