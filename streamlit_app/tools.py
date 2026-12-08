from datetime import date, datetime
from html import escape
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from langchain_core.tools import tool
from pymongo.errors import PyMongoError

from src.core.config.settings import settings
from src.db.database import collection
from src.services.email_sender import send_email
from streamlit_app.config import MAX_MATCHES, SEARCH_FIELDS
from streamlit_app.data import clean, dump, overall_stats, projection, search_terms


@tool
def search_applicants(query: str) -> str:
    """Search applicants by keywords such as a name, skill, role, email, education or
    project topic. Returns the total number of matches and up to 10 newest records.
    Pass only the meaningful keywords (e.g. "python", "data analyst", "John")."""
    words = search_terms(query)
    if not words:
        return dump({"total_matches": 0, "records": [], "note": "No usable keywords."})

    mongo_query = {
        "$or": [
            {field: {"$regex": re.escape(word), "$options": "i"}}
            for word in words
            for field in SEARCH_FIELDS
        ]
    }
    try:
        total = collection.count_documents(mongo_query)
        rows = list(
            collection.find(mongo_query, projection())
            .sort("created_at", -1)
            .limit(MAX_MATCHES)
        )
    except PyMongoError as error:
        return dump({"error": f"Database error: {error}"})

    return dump(
        {
            "total_matches": total,
            "returned": len(rows),
            "records": [clean(r) for r in rows],
        }
    )


@tool
def get_applicant_stats() -> str:
    """Get the total number of applicants and how many applied for each role.
    Use this for any counting question."""
    try:
        return dump(overall_stats())
    except PyMongoError as error:
        return dump({"error": f"Database error: {error}"})


@tool
def get_recent_applicants(limit: int = 5) -> str:
    """Get the most recently added applicants (newest first). Max 10."""
    limit = max(1, min(int(limit), MAX_MATCHES))
    try:
        rows = list(
            collection.find({}, projection()).sort("created_at", -1).limit(limit)
        )
    except PyMongoError as error:
        return dump({"error": f"Database error: {error}"})
    return dump({"returned": len(rows), "records": [clean(r) for r in rows]})


@tool
def schedule_interview(
    candidate: str,
    interview_date: str,
    interview_time: str,
    time_zone: str,
) -> str:
    """Send an interview invitation only after the user explicitly asks to schedule.

    Candidate must be the applicant's exact full name or email. Use an ISO date
    (YYYY-MM-DD), 24-hour time (HH:MM), and IANA time zone (e.g. America/New_York).
    The invitation is sent to the email address stored in the applicant record.
    """
    candidate = candidate.strip()
    if not candidate:
        return dump({"error": "Provide the applicant's exact full name or email. No email was sent."})

    try:
        parsed_date = date.fromisoformat(interview_date.strip())
        parsed_time = datetime.strptime(interview_time.strip(), "%H:%M").time()
        zone = ZoneInfo(time_zone.strip())
    except (ValueError, ZoneInfoNotFoundError):
        return dump({
            "error": (
                "A valid future date (YYYY-MM-DD), time (HH:MM), and IANA time zone "
                "are required. No email was sent."
            )
        })

    interview_at = datetime.combine(parsed_date, parsed_time, tzinfo=zone)
    if interview_at <= datetime.now(zone):
        return dump({"error": "The interview date and time must be in the future. No email was sent."})

    if not settings.ZOHO_EMAIL or not settings.ZOHO_PASSWORD:
        return dump({"error": "Outgoing email is not configured. No email was sent."})

    applicant_fields = {"name": 1, "email": 1, "applied_role": 1}
    if "@" in candidate:
        applicant_query = {"email": candidate.lower()}
    else:
        applicant_query = {
            "name": {"$regex": f"^{re.escape(candidate)}$", "$options": "i"}
        }

    try:
        applicants = list(collection.find(applicant_query, applicant_fields).limit(2))
    except PyMongoError:
        return dump({"error": "Could not reach the applicant database. No email was sent."})

    if not applicants:
        return dump({"error": "No exact applicant match was found. No email was sent."})
    if len(applicants) > 1:
        return dump({"error": "More than one applicant matches. Specify their exact email. No email was sent."})

    applicant = applicants[0]
    recipient = applicant.get("email")
    if not recipient:
        return dump({"error": "The applicant has no email address on record. No email was sent."})

    full_name = applicant.get("name") or "Candidate"
    first_name = escape(full_name.split()[0])
    role = applicant.get("applied_role")
    role_line = f"<p>Role: {escape(str(role))}</p>" if role else ""
    formatted_date = parsed_date.strftime("%A, %B %d, %Y").replace(" 0", " ")
    formatted_time = parsed_time.strftime("%I:%M %p").lstrip("0")
    html_body = (
        f"<html><body><p>Dear {first_name},</p>"
        "<p>We would like to invite you to an interview.</p>"
        f"{role_line}"
        f"<p><strong>Date:</strong> {formatted_date}<br>"
        f"<strong>Time:</strong> {formatted_time} ({escape(zone.key)})</p>"
        "<p>Please reply to confirm your availability.</p>"
        "<p>Best regards,<br>Palm Mind Technology</p></body></html>"
    )

    try:
        send_email(
            to_email=recipient,
            html_body=html_body,
            subject="Interview invitation",
        )
    except Exception as error:
        return dump({
            "error": f"The interview invitation could not be sent ({type(error).__name__})."
        })

    return dump({
        "status": "sent",
        "candidate": full_name,
        "email": recipient,
        "date": parsed_date.isoformat(),
        "time": parsed_time.strftime("%H:%M"),
        "time_zone": zone.key,
    })


TOOLS = [search_applicants, get_applicant_stats, get_recent_applicants, schedule_interview]