import os
import cv2
import pytesseract

from openai import AsyncOpenAI
from fastapi import HTTPException

# Initialize the OpenAI client (Groq-compatible)
openai = AsyncOpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key=os.getenv("GROQ_API_KEY")
)


class VisionService:

    @staticmethod
    def run_local_ocr(image_path: str) -> str:
        """Extracts raw, messy text from the image locally."""
        try:
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError("Image not found or unreadable")

            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

            # Simple thresholding to help Tesseract read blurry IDs
            _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)

            # Extract text
            raw_text = pytesseract.image_to_string(thresh)
            return raw_text.strip()

        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Local OCR failed: {str(e)}"
            )

    @staticmethod
    async def parse_name_with_ai(raw_ocr_text: str) -> str:
        """Uses an LLM call to find the name inside messy OCR text."""
        if not raw_ocr_text:
            return ""

        try:
            response = await openai.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a data extraction assistant. "
                            "I will give you messy OCR text from an Indian ID card or college ID. "
                            "Extract ONLY the full name of the person. "
                            "Do not include titles, DOB, or other labels. "
                            "Just return the name in lowercase. "
                            "If no name is found, return 'unknown'."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Here is the OCR text:\n\n{raw_ocr_text}",
                    },
                ],
                max_tokens=20,
                temperature=0.0,
            )

            return response.choices[0].message.content.strip().lower()

        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"AI Parsing failed: {str(e)}"
            )

    @staticmethod
    async def compare_names_with_ai(name1: str, name2: str) -> bool:
        """Uses an LLM to decide if two names refer to the same person."""
        try:
            response = await openai.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a name matching assistant. "
                            "I will give you two names extracted from Indian ID cards. "
                            "They may have different word orders, missing middle names, or slight OCR errors. "
                            "Decide if they likely refer to the SAME person. "
                            "Return ONLY 'true' or 'false'. Nothing else."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Name 1: {name1}\nName 2: {name2}",
                    },
                ],
                max_tokens=5,
                temperature=0.0,
            )
            result = response.choices[0].message.content.strip().lower()
            return result == "true"

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Name comparison failed: {str(e)}")

    @staticmethod
    async def verify_and_update_user(
        # user_id: str,
        college_id_path: str,
        aadhaar_path: str,
    ) -> bool:
        # 1. OCR → LLM Pipeline
        college_text = VisionService.run_local_ocr(college_id_path)
        aadhaar_text = VisionService.run_local_ocr(aadhaar_path)

        print(college_text)
        print(aadhaar_text)

        college_name = await VisionService.parse_name_with_ai(college_text)
        aadhaar_name = await VisionService.parse_name_with_ai(aadhaar_text)

        print(college_name)
        print(aadhaar_name)

        # 2. Name matching via LLM
        is_match = False
        if college_name != "unknown" and aadhaar_name != "unknown":
            is_match = await VisionService.compare_names_with_ai(college_name, aadhaar_name)

        print(f"Name match result: {is_match}")

        # 3. Database update
        # if is_match:
        #     try:
        #         response = (
        #             supabase
        #             .table("users")
        #             .update({"is_verified": True})
        #             .eq("id", user_id)
        #             .execute()
        #         )

        #         if not response.data:
        #             raise HTTPException(
        #                 status_code=404,
        #                 detail="User verified, but ID not found in database."
        #             )

        #     except Exception as db_error:
        #         print(f"Database error: {db_error}")
        #         raise HTTPException(
        #             status_code=500,
        #             detail="Database update failed."
        #         )

        return is_match