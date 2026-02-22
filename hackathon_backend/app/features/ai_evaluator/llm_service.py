import os
import json
import base64
from io import BytesIO
from groq import AsyncGroq
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from fastapi import HTTPException
from PIL import Image

client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))

class LLMService:

    @staticmethod
    def extract_multimodal_ppt_content(ppt_path: str) -> dict:
        """Extracts raw text and slide images (as base64) from a .pptx file."""
        try:
            prs = Presentation(ppt_path)
            all_text = []
            all_images = []

            for slide in prs.slides:
                slide_text = []

                for shape in slide.shapes:
                    # Extract text
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            line = " ".join([run.text for run in para.runs]).strip()
                            if line:
                                slide_text.append(line)

                    # Extract images embedded in slides
                    if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                        try:
                            image_bytes = shape.image.blob
                            img = Image.open(BytesIO(image_bytes)).convert("RGB")
                            buffer = BytesIO()
                            img.save(buffer, format="JPEG", quality=75)
                            encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
                            all_images.append(encoded)
                        except Exception:
                            pass  # Skip unreadable images silently

                all_text.append(" ".join(slide_text))

            return {
                "text": "\n\n".join(all_text),
                "images": all_images
            }

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"PPT extraction failed: {str(e)}")

    @staticmethod
    async def evaluate_submission(
        ps_title: str,
        ps_description: str,
        criteria: list[dict],
        ppt_text: str,
        base64_images: list[str]
    ) -> dict:

        # Fix: schema has criteria_name not name, and no description column
        criteria_str = "\n".join([
            f"- ID: {c['id']} | Name: {c['criteria_name']} (Max Score: {c['max_score']})"
            for c in criteria
        ])

        system_prompt = f"""
        You are an elite hackathon judge evaluating a team's submission against a Problem Statement.
        
        PROBLEM STATEMENT: {ps_title}
        DESCRIPTION: {ps_description}
        
        JUDGING CRITERIA:
        {criteria_str}
        
        INSTRUCTIONS:
        1. Evaluate the presentation text and images strictly based on the Judging Criteria.
        2. You MUST return your evaluation as a valid JSON object.
        3. Do NOT invent criteria IDs. Use the exact UUIDs provided above.
        4. Score must be an integer between 0 and the max_score for that criteria.
        
        REQUIRED JSON STRUCTURE:
        {{
            "evaluations": [
                {{
                    "criteria_id": "<exact UUID from the prompt>",
                    "score": <integer>,
                    "feedback_notes": "1-2 sentences of reasoning based on evidence from the presentation."
                }}
            ]
        }}
        """

        user_content = [
            {"type": "text", "text": f"Extracted Presentation Text:\n\n{ppt_text}\n\nEvaluate this submission."}
        ]

        # Cap at 10 images to stay within token limits
        max_images = min(len(base64_images), 10)
        for i in range(max_images):
            user_content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{base64_images[i]}"}
            })

        try:
            response = await client.chat.completions.create(
                model="meta-llama/llama-4-scout-17b-16e-instruct",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}
            )

            return json.loads(response.choices[0].message.content)

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"LLM Evaluation failed: {str(e)}")