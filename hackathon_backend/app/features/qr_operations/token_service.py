import jwt
import qrcode
import io
import os
import base64
from datetime import datetime, timezone, timedelta
from fastapi import HTTPException
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail, Attachment, FileContent, FileName, FileType, Disposition
from app.core.config import supabase

JWT_SECRET = os.getenv("JWT_SECRET", "your-secret-key")
JWT_ALGORITHM = "HS256"


class QRService:

    @staticmethod
    def get_meal_deadline(meal: str, start_date: datetime, end_date: datetime) -> datetime:
        """Returns the expiry datetime for each meal/scan type based on hackathon start_date."""
        day1 = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
        day2 = day1 + timedelta(days=1)

        deadlines = {
            "entry":     end_date,
            "lunch":     day1.replace(hour=14, minute=30),
            "dinner":    day1.replace(hour=22, minute=30),
            "breakfast": day2.replace(hour=11, minute=0),
        }

        if meal not in deadlines:
            raise HTTPException(status_code=400, detail=f"Invalid scan type: {meal}")

        return deadlines[meal]

    @staticmethod
    def get_hackathon_dates(hackathon_id: str) -> tuple[datetime, datetime]:
        """Fetches start_date and end_date from hackathon table."""
        res = (
            supabase.table("hackathons")
            .select("start_date, end_date")
            .eq("id", hackathon_id)
            .single()
            .execute()
        )

        if not res.data:
            raise HTTPException(status_code=404, detail="Hackathon not found.")

        start_date = datetime.fromisoformat(res.data["start_date"]).replace(tzinfo=timezone.utc)
        end_date = datetime.fromisoformat(res.data["end_date"]).replace(tzinfo=timezone.utc)
        return start_date, end_date

    @staticmethod
    def generate_qr_base64(payload: dict, meal: str, start_date: datetime, end_date: datetime) -> tuple[str, str]:
        """Encodes payload as JWT with time-based expiry. Returns (jwt_token, base64_png)."""
        deadline = QRService.get_meal_deadline(meal, start_date, end_date)

        if datetime.now(timezone.utc) > deadline:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot generate {meal} QR — deadline of {deadline.strftime('%Y-%m-%d %H:%M')} has already passed."
            )

        payload["exp"] = int(deadline.timestamp())

        token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data(token)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        buffer.seek(0)

        qr_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
        return token, qr_base64

    @staticmethod
    def send_qr_email(to_email: str, full_name: str, scan_type: str, qr_base64: str):
        """Sends the QR code as an attached inline image via SendGrid."""
        meal_label = scan_type.capitalize()
        deadline_note = {
            "entry":     "Valid for event entry until the hackathon ends. Do not share this QR.",
            "breakfast": "Valid until Day 2, 11:00 AM.",
            "lunch":     "Valid until Day 1, 2:30 PM.",
            "dinner":    "Valid until Day 1, 10:30 PM.",
        }.get(scan_type, "")

        html_content = f"""
        <h2>Hello {full_name}! 👋</h2>
        <p>Here is your <strong>{meal_label} QR Code</strong> for the hackathon.</p>
        <p>{deadline_note}</p>
        <p>Show this QR at the {meal_label} counter. It is valid for <strong>one-time use only</strong>.</p>
        <img src="cid:qrcode" alt="{meal_label} QR Code" width="250" />
        <br/>
        <p>See you there! 🚀</p>
        """

        message = Mail(
            from_email="prathamkitkat@gmail.com",
            to_emails=to_email,
            subject=f"Your {meal_label} QR Code — HackSprint 2025",
            html_content=html_content
        )

        # Attach QR as inline image
        attachment = Attachment(
            FileContent(qr_base64),
            FileName("qrcode.png"),
            FileType("image/png"),
            Disposition("inline"),
        )
        attachment.content_id = "qrcode"
        message.attachment = attachment

        try:
            sg = SendGridAPIClient(os.getenv("SENDGRID_API_KEY"))
            sg.send(message)
        except Exception as e:
            print(f"Email failed for {to_email}: {str(e)}")

    @staticmethod
    async def generate_entry_qrs() -> dict:
        """Generates and emails entry QRs for all members of round 1 teams."""

        teams_res = supabase.table("teams").select("id, hackathon_id").eq("current_round", 1).execute()
        teams = teams_res.data

        if not teams:
            raise HTTPException(status_code=404, detail="No teams found in round 1.")

        results = []

        for team in teams:
            hackathon_id = team["hackathon_id"]
            start_date, end_date = QRService.get_hackathon_dates(hackathon_id)

            members_res = (
                supabase.table("team_members")
                .select("user_id")
                .eq("team_id", team["id"])
                .execute()
            )

            for member in members_res.data:
                user_id = member["user_id"]

                user_res = (
                    supabase.table("users")
                    .select("full_name")
                    .eq("id", user_id)
                    .single()
                    .execute()
                )
                auth_res = supabase.auth.admin.get_user_by_id(user_id)
                email = auth_res.user.email
                full_name = user_res.data["full_name"]

                payload = {
                    "user_id": user_id,
                    "hackathon_id": hackathon_id,
                    "scan_type": "entry"
                }

                token, qr_base64 = QRService.generate_qr_base64(payload, "entry", start_date, end_date)

                QRService.send_qr_email(email, full_name, "entry", qr_base64)

                results.append({
                    "user_id": user_id,
                    "email": email,
                    "scan_type": "entry",
                    "token": token,
                    "qr_base64": qr_base64
                })

        return {
            "message": f"Generated and emailed {len(results)} entry QR codes",
            "qr_codes": results
        }

    @staticmethod
    async def generate_food_qrs(meal: str) -> dict:
        """Generates and emails food QRs for all members of round 1 teams."""

        if meal not in ["breakfast", "lunch", "dinner"]:
            raise HTTPException(status_code=400, detail="meal must be 'breakfast', 'lunch', or 'dinner'")

        teams_res = supabase.table("teams").select("id, hackathon_id").eq("current_round", 1).execute()
        teams = teams_res.data

        if not teams:
            raise HTTPException(status_code=404, detail="No teams found in round 1.")

        results = []

        for team in teams:
            hackathon_id = team["hackathon_id"]
            start_date, end_date = QRService.get_hackathon_dates(hackathon_id)

            members_res = (
                supabase.table("team_members")
                .select("user_id")
                .eq("team_id", team["id"])
                .execute()
            )

            for member in members_res.data:
                user_id = member["user_id"]

                user_res = (
                    supabase.table("users")
                    .select("full_name")
                    .eq("id", user_id)
                    .single()
                    .execute()
                )
                auth_res = supabase.auth.admin.get_user_by_id(user_id)
                email = auth_res.user.email
                full_name = user_res.data["full_name"]

                payload = {
                    "user_id": user_id,
                    "hackathon_id": hackathon_id,
                    "scan_type": meal
                }

                token, qr_base64 = QRService.generate_qr_base64(payload, meal, start_date, end_date)

                QRService.send_qr_email(email, full_name, meal, qr_base64)

                results.append({
                    "user_id": user_id,
                    "email": email,
                    "scan_type": meal,
                    "token": token,
                    "qr_base64": qr_base64
                })

        return {
            "message": f"Generated and emailed {len(results)} {meal} QR codes",
            "qr_codes": results
        }

    @staticmethod
    async def scan_qr(token: str) -> dict:
        """Decodes QR JWT, verifies user, checks expiry, and logs scan."""

        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        except jwt.ExpiredSignatureError:
            return {"valid": False, "reason": "QR code has expired."}
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid QR code.")

        user_id = payload.get("user_id")
        hackathon_id = payload.get("hackathon_id")
        scan_type = payload.get("scan_type")

        if not all([user_id, hackathon_id, scan_type]):
            raise HTTPException(status_code=400, detail="QR payload is incomplete.")

        # Verify user
        user_res = (
            supabase.table("users")
            .select("is_verified, full_name")
            .eq("id", user_id)
            .execute()
        )

        if not user_res.data:
            return {"valid": False, "reason": "User not found."}

        user = user_res.data[0]
        if not user["is_verified"]:
            return {"valid": False, "reason": "User is not verified."}

        # Try inserting — unique constraint handles duplicates
        try:
            supabase.table("scans").insert({
                "hackathon_id": hackathon_id,
                "user_id": user_id,
                "scan_type": scan_type,
                "scanned_at": datetime.now(timezone.utc).isoformat()
            }).execute()

            return {
                "valid": True,
                "message": f"{scan_type.capitalize()} scan logged successfully.",
                "user_id": user_id,
                "full_name": user["full_name"],
                "scan_type": scan_type
            }

        except Exception:
            return {
                "valid": False,
                "reason": f"Already scanned for {scan_type}.",
                "user_id": user_id,
                "full_name": user["full_name"]
            }