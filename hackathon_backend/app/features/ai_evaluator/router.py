import os
import aiohttp
from fastapi import APIRouter, HTTPException
from app.core.config import supabase
from app.features.ai_evaluator.llm_service import LLMService

router = APIRouter()

async def download_file_async(url: str, dest_path: str):
    """Downloads the PPT from Supabase Storage locally so python-pptx can read it."""
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            if response.status == 200:
                with open(dest_path, "wb") as f:
                    f.write(await response.read())
            else:
                raise Exception(f"Failed to download file. Status: {response.status}")

@router.post("/run-evaluations")
async def evaluate_all_hackathon_submissions():
    # 1. Fetch Global Judging Criteria
    criteria_res = supabase.table("judging_criteria").select("*").execute()
    global_criteria = criteria_res.data
    
    if not global_criteria:
        raise HTTPException(status_code=400, detail="No judging criteria found in the database.")

    # 2. Fetch all Problem Statements
    ps_res = supabase.table("problem_statements").select("*").execute()
    problem_statements = ps_res.data

    # Setup temp directory for PPT downloads
    temp_dir = "temp_ppts"
    os.makedirs(temp_dir, exist_ok=True)
    results_summary = []

    # 3. THE OUTER LOOP (Group by Problem Statement)
    for ps in problem_statements:
        print(f"--- Starting evaluations for PS: {ps['title']} ---")

        # Fix: submissions has no ps_id, go through teams first
        teams_res = supabase.table("teams").select("id").eq("problem_statement_id", ps["id"]).execute()
        team_ids = [t["id"] for t in teams_res.data]

        if not team_ids:
            print(f"No teams for PS: {ps['title']}, skipping.")
            continue

        # Fetch submissions for those teams
        subs_res = supabase.table("submissions").select("*").in_("team_id", team_ids).execute()
        submissions = subs_res.data

        # 4. THE INNER LOOP (Iterate through Teams)
        for sub in submissions:
            ppt_path = f"{temp_dir}/{sub['team_id']}.pptx"
            
            try:
                # A. Download the PPT asynchronously
                # Fix: column is round_0_ppt_url not file_url
                await download_file_async(sub["round_0_ppt_url"], ppt_path)
                
                # B. Extract Text and Images locally
                content = LLMService.extract_multimodal_ppt_content(ppt_path)
                
                # C. Run the AI Judge
                evaluation_data = await LLMService.evaluate_submission(
                    ps_title=ps["title"],
                    ps_description=ps["description"],
                    criteria=global_criteria,
                    ppt_text=content["text"],
                    base64_images=content["images"]
                )
                
                # D. Insert row-by-row into the relational judging_scores table
                evaluations_list = evaluation_data.get("evaluations", [])
                
                for eval_item in evaluations_list:
                    supabase.table("judging_scores").insert({
                        "team_id": sub["team_id"],
                        "criteria_id": eval_item["criteria_id"],
                        "score": eval_item["score"],
                        "feedback_notes": eval_item["feedback_notes"],
                        "is_ai_generated": True,
                        "round_number": 0
                        # judge_id left NULL since this is AI judging
                    }).execute()
                
                print(f"✅ Successfully graded team: {sub['team_id']}")
                results_summary.append({
                    "team_id": sub["team_id"],
                    "status": "graded successfully",
                    "criteria_scored": len(evaluations_list)
                })
                
            except Exception as e:
                print(f"❌ Failed to evaluate team {sub['team_id']}: {e}")
                results_summary.append({
                    "team_id": sub["team_id"],
                    "status": "failed",
                    "error": str(e)
                })
            finally:
                # E. Always clean up the heavy PPT files to save server space
                if os.path.exists(ppt_path):
                    os.remove(ppt_path)
                    
    return {
        "message": "AI Evaluation Pipeline Finished",
        "summary": results_summary
    }