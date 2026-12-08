import re

from langchain_core.tools import tool
from pymongo.errors import PyMongoError

from src.db.database import collection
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


TOOLS = [search_applicants, get_applicant_stats, get_recent_applicants]