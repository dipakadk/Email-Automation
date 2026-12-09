import json
import logging
import re
from datetime import date, datetime
from html import escape
from typing import Any
from zoneinfo import ZoneInfo

from langchain_core.tools import tool
from pymongo.errors import PyMongoError

from src.core.config.settings import settings
from src.db.database import collection
from src.services.email_sender import send_email
from src.services.attachment_parser import AttachmentParserService
from streamlit_app.config import MAX_CV_SCAN, MAX_MATCHES, SEARCH_FIELDS
from streamlit_app.data import clean, dump, overall_stats, projection

logger = logging.getLogger(__name__)

MAX_CV_TEXT_CHARS = 14000
QUERY_TIMEOUT_MS = 5000
SMALL_DB_LIMIT = 5  # include applicant names in stats when the total is this small
SNIPPET_RADIUS = 90

ALLOWED_FIELDS = set(SEARCH_FIELDS) | {"created_at"}
ALLOWED_OPS = {
    "$and", "$or", "$nor", "$not", "$eq", "$ne", "$gt", "$gte", "$lt", "$lte",
    "$in", "$nin", "$regex", "$options", "$exists", "$size",
}

FIELD_ALIASES = {
    "role": "applied_role", "position": "applied_role", "job": "applied_role",
    "job_title": "applied_role", "title": "applied_role", "full_name": "name",
}

# CV text cache: (applicant id, cv upload time) -> extracted text
_CV_TEXT_CACHE: dict[tuple[str, str], str] = {}
_parser: AttachmentParserService | None = None


def _extract_cv_text(applicant: dict[str, Any]) -> str:
    """Return extracted CV text for an applicant document (cached). Empty if none."""
    global _parser
    cv_file = applicant.get("cv") or {}
    data = cv_file.get("data")
    if not data:
        return ""
    key = (str(applicant.get("_id")), str(cv_file.get("uploaded_at")))
    if key in _CV_TEXT_CACHE:
        return _CV_TEXT_CACHE[key]
    if _parser is None:
        _parser = AttachmentParserService()
    try:
        text = _parser.extract_attachment_text(
            cv_file.get("filename") or "resume.pdf", bytes(data)
        )["text"] or ""
    except Exception:
        text = ""
    _CV_TEXT_CACHE[key] = text
    return text


def _name_query(candidate: str, exact: bool = True) -> dict[str, Any]:
    if "@" in candidate:
        return {"email": candidate.lower()}
    pattern = f"^{re.escape(candidate)}$" if exact else re.escape(candidate)
    return {"name": {"$regex": pattern, "$options": "i"}}


def _validate_filter(node: Any, depth: int = 0) -> Any:
    """Allow only whitelisted fields/operators. Converts {"$date": "YYYY-MM-DD"} to datetime."""
    if depth > 6:
        raise ValueError("Filter is nested too deeply.")
    if isinstance(node, dict):
        if set(node) == {"$date"}:
            return datetime.fromisoformat(str(node["$date"]))
        out = {}
        for key, value in node.items():
            key = FIELD_ALIASES.get(key, key)
            if key.startswith("$"):
                if key not in ALLOWED_OPS:
                    raise ValueError(f"Operator {key} is not allowed.")
            elif key not in ALLOWED_FIELDS:
                raise ValueError(
                    f"Field '{key}' is not allowed. Allowed: {sorted(ALLOWED_FIELDS)}. "
                    "Skills, education, experience and projects are only in the CV: "
                    "use search_cvs or get_applicant_cv."
                )
            out[key] = _validate_filter(value, depth + 1)
        return out
    if isinstance(node, list):
        return [_validate_filter(item, depth + 1) for item in node]
    if isinstance(node, str) and len(node) > 100:
        raise ValueError("String value too long.")
    return node


@tool
def query_applicants(
    filter_json: str | dict = "{}",
    sort_by: str = "created_at",
    sort_order: str = "desc",
    limit: int = 10,
    count_only: bool = False,
    group_by: str = "",
) -> str:
    """Query applicant records with a MongoDB filter you write.

    Use this for: names, emails, phones, applied role, application dates, counts.
    NOT for skills, education, experience, projects or hobbies: those exist only
    inside the CV, so use search_cvs or get_applicant_cv for them.

    filter_json: a JSON string with a MongoDB find filter. "{}" matches everyone.
    Fields: name, email, phone, linkedin, user_github, applied_role, created_at.
    Operators: $and $or $nor $not $eq $ne $gt $gte $lt $lte $in $nin $regex $options
    $exists $size. For text matching always use case-insensitive regex.
    Dates: {"$date": "YYYY-MM-DD"}.

    Examples:
    - Name contains Dipak: {"name": {"$regex": "dipak", "$options": "i"}}
    - ML interns: {"applied_role": {"$regex": "ml intern", "$options": "i"}}
    - Applied since Dec 1: {"created_at": {"$gte": {"$date": "2026-12-01"}}}
    - Everyone (to see names): {}

    count_only=true returns only the number of matches (use for "how many").
    group_by: a field name to get counts per value (e.g. "applied_role").
    limit: max records returned (1-10). sort_order: "asc" or "desc".
    """
    try:
        if isinstance(filter_json, dict):
            parsed = filter_json
        else:
            parsed = json.loads(filter_json) if filter_json.strip() else {}
        if not isinstance(parsed, dict):
            raise ValueError("filter_json must be a JSON object.")
        mongo_filter = _validate_filter(parsed)
        if sort_by not in ALLOWED_FIELDS:
            raise ValueError(f"sort_by must be one of {sorted(ALLOWED_FIELDS)}")
        if group_by and group_by not in ALLOWED_FIELDS:
            raise ValueError(f"group_by must be one of {sorted(ALLOWED_FIELDS)}")
    except (ValueError, json.JSONDecodeError) as error:
        logger.warning("query_applicants rejected: %s | input=%r", error, filter_json)
        return dump({"error": f"Invalid query: {error} Fix the filter and try again."})

    limit = max(1, min(int(limit), MAX_MATCHES))
    direction = 1 if sort_order.lower() == "asc" else -1

    try:
        if group_by:
            rows = collection.aggregate(
                [
                    {"$match": mongo_filter},
                    {"$group": {"_id": f"${group_by}", "count": {"$sum": 1}}},
                    {"$sort": {"count": -1}},
                    {"$limit": 25},
                ],
                maxTimeMS=QUERY_TIMEOUT_MS,
            )
            groups = {str(r["_id"] or "Unspecified"): r["count"] for r in rows}
            return dump({"group_by": group_by, "groups": groups})

        total = collection.count_documents(mongo_filter, maxTimeMS=QUERY_TIMEOUT_MS)
        if count_only:
            return dump({"total_matches": total})

        rows = list(
            collection.find(mongo_filter, projection())
            .sort(sort_by, direction)
            .limit(limit)
            .max_time_ms(QUERY_TIMEOUT_MS)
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
def find_applicants(
    role: str = "",
    name: str = "",
    email: str = "",
    applied_after: str = "",
    applied_before: str = "",
    count_only: bool = False,
    limit: int = 10,
) -> str:
    """Find applicants with simple filters. Default tool for listing or counting
    applicants. All filters are optional, partial, case-insensitive, and combined.

    role: part of the applied role, e.g. "ml", "ML Intern", "backend".
    name / email: part of the name or email.
    applied_after / applied_before: dates as YYYY-MM-DD.
    count_only=true returns only the number of matches (for "how many").
    Leave everything empty to list the newest applicants. limit: 1-10.
    """
    conditions: list[dict[str, Any]] = []
    for field, value in (("applied_role", role), ("name", name), ("email", email)):
        value = value.strip()
        if value:
            conditions.append({field: {"$regex": re.escape(value), "$options": "i"}})

    date_range: dict[str, datetime] = {}
    try:
        if applied_after.strip():
            date_range["$gte"] = datetime.fromisoformat(applied_after.strip())
        if applied_before.strip():
            date_range["$lte"] = datetime.fromisoformat(applied_before.strip())
    except ValueError:
        return dump({"error": "Dates must be in YYYY-MM-DD format."})
    if date_range:
        conditions.append({"created_at": date_range})

    mongo_filter = {"$and": conditions} if conditions else {}
    limit = max(1, min(int(limit), MAX_MATCHES))

    try:
        total = collection.count_documents(mongo_filter, maxTimeMS=QUERY_TIMEOUT_MS)
        if count_only:
            return dump({"total_matches": total})
        rows = list(
            collection.find(mongo_filter, projection())
            .sort("created_at", -1)
            .limit(limit)
            .max_time_ms(QUERY_TIMEOUT_MS)
        )
    except PyMongoError as error:
        logger.warning("find_applicants database error: %s", error)
        return dump({"error": f"Database error: {error}"})

    return dump(
        {
            "total_matches": total,
            "returned": len(rows),
            "records": [clean(r) for r in rows],
        }
    )


@tool
def get_applicant_details(candidate: str) -> str:
    """Get the full stored record of ONE applicant: name, email, phone, LinkedIn,
    GitHub, applied role and application date. Pass a name (partial is fine) or an
    email. Use this for any question about a specific person's contact or profile
    details. CV content (skills, education, experience) is not here: use
    get_applicant_cv for that.
    """
    candidate = candidate.strip()
    if not candidate:
        return dump({"error": "Provide a name or email."})
    try:
        rows = list(
            collection.find(_name_query(candidate, exact=False), projection()).limit(3)
        )
    except PyMongoError as error:
        return dump({"error": f"Database error: {error}"})
    if not rows:
        return dump({"error": "No applicant matches that name or email."})
    return dump({"returned": len(rows), "records": [clean(r) for r in rows]})


@tool
def search_cvs(keywords: str, applied_role: str = "") -> str:
    """Find applicants whose CV mentions certain words. Use this for questions about
    who has a skill, tool, degree, employer, university, project or any other CV
    content across applicants (e.g. "python", "python, fastapi", "BSc").

    keywords: comma-separated terms; a CV must contain ALL of them (case-insensitive).
    applied_role: optional role filter (e.g. "ML Intern").
    Returns matching names with a short snippet from each CV. Use get_applicant_cv
    afterwards for the full details of one person.
    """
    terms = [t.strip().lower() for t in keywords.split(",") if t.strip()][:6]
    if not terms:
        return dump({"error": "Provide at least one keyword."})

    mongo_filter: dict[str, Any] = {"cv.data": {"$exists": True}}
    if applied_role.strip():
        mongo_filter["applied_role"] = {
            "$regex": re.escape(applied_role.strip()),
            "$options": "i",
        }

    try:
        with_cv = collection.count_documents(mongo_filter, maxTimeMS=QUERY_TIMEOUT_MS)
        rows = list(
            collection.find(
                mongo_filter,
                {"name": 1, "email": 1, "applied_role": 1, "cv": 1},
            )
            .sort("created_at", -1)
            .limit(MAX_CV_SCAN)
        )
    except PyMongoError as error:
        return dump({"error": f"Database error: {error}"})

    matches = []
    unreadable = 0
    for row in rows:
        text = _extract_cv_text(row)
        if not text:
            unreadable += 1
            continue
        lowered = text.lower()
        if all(term in lowered for term in terms):
            pos = lowered.find(terms[0])
            start = max(0, pos - SNIPPET_RADIUS)
            snippet = " ".join(text[start : pos + SNIPPET_RADIUS].split())
            matches.append(
                {
                    "name": row.get("name"),
                    "email": row.get("email"),
                    "applied_role": row.get("applied_role"),
                    "snippet": snippet,
                }
            )

    return dump(
        {
            "total_matches": len(matches),
            "returned": min(len(matches), MAX_MATCHES),
            "records": matches[:MAX_MATCHES],
            "cvs_scanned": len(rows),
            "cvs_unreadable": unreadable,
            "scan_was_capped": with_cv > len(rows),
        }
    )


@tool
def get_applicant_stats() -> str:
    """Get the total number of applicants and how many applied for each role.
    If there are 5 or fewer applicants, their names and roles are included too.
    Use this for overall counts with no conditions."""
    try:
        stats = dict(overall_stats())
        if stats.get("total_applicants", 0) <= SMALL_DB_LIMIT:
            rows = (
                collection.find({}, {"name": 1, "applied_role": 1})
                .sort("created_at", -1)
                .limit(SMALL_DB_LIMIT)
            )
            stats["applicants"] = [
                {"name": r.get("name"), "applied_role": r.get("applied_role")}
                for r in rows
            ]
        return dump(stats)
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
def get_applicant_cv(candidate: str) -> str:
    """Read the stored CV of ONE applicant. This is the only source for their
    skills, education, work experience, projects, certifications, hobbies, languages
    and any other CV detail. Pass the applicant's name or email.
    """
    candidate = candidate.strip()
    if not candidate:
        return dump({"error": "Provide the applicant's name or email."})

    fields = {"name": 1, "email": 1, "cv": 1}
    try:
        applicants = list(collection.find(_name_query(candidate), fields).limit(2))
        if not applicants:  # fall back to a partial name match
            applicants = list(
                collection.find(_name_query(candidate, exact=False), fields).limit(2)
            )
    except PyMongoError:
        return dump({"error": "Could not reach the applicant database."})

    if not applicants:
        return dump({"error": "No applicant matches that name or email."})
    if len(applicants) > 1:
        return dump({"error": "More than one applicant matches. Specify their exact email."})

    applicant = applicants[0]
    name = applicant.get("name") or candidate
    cv_file = applicant.get("cv") or {}
    if not cv_file.get("data"):
        return dump({"error": f"No CV is stored for {name}."})

    extracted = _extract_cv_text(applicant)
    if not extracted:
        return dump({
            "error": (
                "Could not extract text from this CV. It may be scanned or use an "
                "unsupported file format."
            )
        })

    return dump({
        "candidate": name,
        "cv_filename": cv_file.get("filename") or "resume.pdf",
        "cv_text": extracted[:MAX_CV_TEXT_CHARS],
        "truncated": len(extracted) > MAX_CV_TEXT_CHARS,
    })


@tool
def schedule_interview(
    candidate: str,
    interview_date: str,
    interview_time: str,
) -> str:
    """Send an interview invitation in GMT (UTC+0). Candidate must be the exact full name or email. Use ISO date YYYY-MM-DD and 24-hour time HH:MM."""
    candidate = candidate.strip()
    if not candidate:
        return dump({"error": "Provide the applicant's exact full name or email. No email was sent."})

    try:
        parsed_date = date.fromisoformat(interview_date.strip())
        parsed_time = datetime.strptime(interview_time.strip(), "%H:%M").time()
    except ValueError:
        return dump({
            "error": "A valid future date (YYYY-MM-DD) and time (HH:MM) in GMT (UTC+0) are required. No email was sent."
        })

    zone = ZoneInfo("UTC")
    interview_at = datetime.combine(parsed_date, parsed_time, tzinfo=zone)
    if interview_at <= datetime.now(zone):
        return dump({"error": "The interview date and time must be in the future in GMT (UTC+0). No email was sent."})

    if not settings.GMAIL_EMAIL or not settings.GMAIL_PASSWORD:
        return dump({"error": "Outgoing Gmail SMTP is not configured. No email was sent."})

    try:
        applicants = list(
            collection.find(
                _name_query(candidate), {"name": 1, "email": 1, "applied_role": 1}
            ).limit(2)
        )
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
        f"<strong>Time:</strong> {formatted_time} (GMT/UTC+0)</p>"
        "<p>Please reply to confirm your availability.</p>"
        "<p>Best regards,<br>XYZ Organization</p></body></html>"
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


TOOLS = [
    find_applicants,
    get_applicant_details,
    query_applicants,
    search_cvs,
    get_applicant_stats,
    get_recent_applicants,
    get_applicant_cv,
    schedule_interview,
]