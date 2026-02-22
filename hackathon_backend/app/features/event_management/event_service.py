from app.core.config import supabase
from fastapi import HTTPException
from app.features.event_management.schemas import (
    HackathonCreate, 
    ProblemStatementCreate, 
    JudgingCriteriaUpsertRequest
)

class EventManagementService:
    @staticmethod
    def create_hackathon(data: HackathonCreate) -> dict:
        try:
            res = supabase.table("hackathons").insert({
                "title": data.title,
                "description": data.description,
                "banner_url": data.banner_url,
                "start_date": data.start_date.isoformat(),
                "round_0_deadline": data.round_0_deadline.isoformat(),
                "round_1_deadline": data.round_1_deadline.isoformat(),
                "round_2_deadline": data.round_2_deadline.isoformat(),
                "end_date": data.end_date.isoformat(),
                "min_team_size": data.min_team_size,
                "max_team_size": data.max_team_size,
                "is_active": False
            }).execute()
            return res.data[0]
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to create hackathon: {str(e)}")

    @staticmethod
    def delete_hackathon(hackathon_id: str) -> bool:
        try:
            # Your ON DELETE CASCADE in SQL handles the problem statements and criteria automatically!
            res = supabase.table("hackathons").delete().eq("id", hackathon_id).execute()
            if not res.data:
                raise HTTPException(status_code=404, detail="Hackathon not found.")
            return True
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Delete failed: {str(e)}")

    @staticmethod
    def create_ps(hackathon_id: str, data: ProblemStatementCreate) -> dict:
        try:
            res = supabase.table("problem_statements").insert({
                "hackathon_id": hackathon_id,
                "title": data.title,
                "description": data.description
            }).execute()
            return res.data[0]
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @staticmethod
    def delete_ps(ps_id: str) -> bool:
        try:
            res = supabase.table("problem_statements").delete().eq("id", ps_id).execute()
            if not res.data:
                raise HTTPException(status_code=404, detail="Problem Statement not found.")
            return True
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @staticmethod
    def upsert_judging_criteria(hackathon_id: str, payload: JudgingCriteriaUpsertRequest) -> list:
        records = []
        for c in payload.criteria:
            record = {
                "hackathon_id": hackathon_id,
                "criteria_name": c.criteria_name,
                "max_score": c.max_score
            }
            if c.id:
                record["id"] = c.id
            records.append(record)
            
        try:
            res = supabase.table("judging_criteria").upsert(records).execute()
            return res.data
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
        
    @staticmethod
    def get_all_hackathons() -> list:
        try:
            # Fetch all hackathons, ordering by the newest first
            res = supabase.table("hackathons").select("*").order("created_at", desc=True).execute()
            return res.data
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to fetch hackathons: {str(e)}")