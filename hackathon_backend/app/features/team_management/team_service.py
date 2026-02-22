# Join code logic & capacity checks
import random
import string
from fastapi import HTTPException
from app.core.config import supabase


class TeamService:

    @staticmethod
    def generate_team_code() -> str:
        """Generates a random 6-character alphanumeric team code."""
        return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

    @staticmethod
    def get_user(user_id: str) -> dict:
        """Fetches user and checks they exist and are verified."""
        res = (
            supabase.table("users")
            .select("id, full_name, is_verified")
            .eq("id", user_id)
            .single()
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=404, detail="User not found.")
        if not res.data["is_verified"]:
            raise HTTPException(status_code=403, detail="User is not verified. Complete identity verification first.")
        return res.data

    @staticmethod
    def get_hackathon(hackathon_id: str) -> dict:
        """Fetches hackathon and checks it is active."""
        res = (
            supabase.table("hackathons")
            .select("id, min_team_size, max_team_size, is_active")
            .eq("id", hackathon_id)
            .single()
            .execute()
        )
        if not res.data:
            raise HTTPException(status_code=404, detail="Hackathon not found.")
        if not res.data["is_active"]:
            raise HTTPException(status_code=400, detail="Hackathon is not active.")
        return res.data

    @staticmethod
    def check_user_not_in_team(user_id: str, hackathon_id: str):
        """Makes sure user isn't already in a team for this hackathon."""
        # Get all teams for this hackathon
        teams_res = (
            supabase.table("teams")
            .select("id")
            .eq("hackathon_id", hackathon_id)
            .execute()
        )
        team_ids = [t["id"] for t in teams_res.data]

        if not team_ids:
            return  # No teams yet, user is free to create/join

        # Check if user is in any of those teams
        member_res = (
            supabase.table("team_members")
            .select("team_id")
            .eq("user_id", user_id)
            .in_("team_id", team_ids)
            .execute()
        )
        if member_res.data:
            raise HTTPException(status_code=400, detail="User is already in a team for this hackathon.")

    @staticmethod
    def update_team_eligibility(team_id: str, min_team_size: int):
        """Sets is_eligible_for_submission to TRUE if team meets min size."""
        count_res = (
            supabase.table("team_members")
            .select("user_id")
            .eq("team_id", team_id)
            .execute()
        )
        current_size = len(count_res.data)

        if current_size >= min_team_size:
            supabase.table("teams").update(
                {"is_eligible_for_submission": True}
            ).eq("id", team_id).execute()

    @staticmethod
    async def create_team(payload) -> dict:
        """Creates a new team with the user as captain."""

        # 1. Verify user exists and is verified
        user = TeamService.get_user(payload.user_id)

        # 2. Check hackathon is active
        hackathon = TeamService.get_hackathon(payload.hackathon_id)

        # 3. Check user isn't already in a team for this hackathon
        TeamService.check_user_not_in_team(payload.user_id, payload.hackathon_id)

        # 4. Check problem statement belongs to this hackathon
        ps_res = (
            supabase.table("problem_statements")
            .select("id")
            .eq("id", payload.problem_statement_id)
            .eq("hackathon_id", payload.hackathon_id)
            .single()
            .execute()
        )
        if not ps_res.data:
            raise HTTPException(status_code=404, detail="Problem statement not found for this hackathon.")

        # 5. Generate unique team code
        while True:
            team_code = TeamService.generate_team_code()
            existing = (
                supabase.table("teams")
                .select("id")
                .eq("team_code", team_code)
                .execute()
            )
            if not existing.data:
                break  # Code is unique

        # 6. Create the team
        team_res = supabase.table("teams").insert({
            "hackathon_id": payload.hackathon_id,
            "team_name": payload.team_name,
            "team_code": team_code,
            "problem_statement_id": payload.problem_statement_id,
            "captain_id": payload.user_id,
            "is_eligible_for_submission": False,
            "current_round": 0
        }).execute()

        team = team_res.data[0]

        # 7. Add captain to team_members
        supabase.table("team_members").insert({
            "team_id": team["id"],
            "user_id": payload.user_id
        }).execute()

        # 8. Check eligibility after adding captain
        TeamService.update_team_eligibility(team["id"], hackathon["min_team_size"])

        return {
            "message": "Team created successfully.",
            "team_id": team["id"],
            "team_name": team["team_name"],
            "team_code": team_code,
            "captain": user["full_name"]
        }

    @staticmethod
    async def join_team(payload) -> dict:
        """Lets a verified user join a team via team code."""

        # 1. Verify user exists and is verified
        user = TeamService.get_user(payload.user_id)

        # 2. Find team by code
        team_res = (
            supabase.table("teams")
            .select("*, hackathons(min_team_size, max_team_size, is_active)")
            .eq("team_code", payload.team_code)
            .single()
            .execute()
        )
        if not team_res.data:
            raise HTTPException(status_code=404, detail="Invalid team code. Team not found.")

        team = team_res.data
        hackathon = team["hackathons"]

        # 3. Check hackathon is active
        if not hackathon["is_active"]:
            raise HTTPException(status_code=400, detail="Hackathon is not active.")

        # 4. Check user isn't already in a team for this hackathon
        TeamService.check_user_not_in_team(payload.user_id, team["hackathon_id"])

        # 5. Check team capacity
        members_res = (
            supabase.table("team_members")
            .select("user_id")
            .eq("team_id", team["id"])
            .execute()
        )
        current_size = len(members_res.data)

        if current_size >= hackathon["max_team_size"]:
            raise HTTPException(
                status_code=400,
                detail=f"Team is full. Maximum size is {hackathon['max_team_size']} members."
            )

        # 6. Add user to team
        supabase.table("team_members").insert({
            "team_id": team["id"],
            "user_id": payload.user_id
        }).execute()

        # 7. Update eligibility
        TeamService.update_team_eligibility(team["id"], hackathon["min_team_size"])

        return {
            "message": f"Successfully joined team '{team['team_name']}'.",
            "team_id": team["id"],
            "team_name": team["team_name"],
            "team_code": team["team_code"],
            "current_size": current_size + 1,
            "max_size": hackathon["max_team_size"]
        }