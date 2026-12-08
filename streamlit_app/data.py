import json
import re
from datetime import date, datetime
from typing import Any

import streamlit as st

from src.db.database import collection
from streamlit_app.config import MAX_FIELD_CHARS, SEARCH_FIELDS


def json_default(value: Any) -> str:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def dump(payload: Any) -> str:
    return json.dumps(payload, default=json_default, ensure_ascii=True)


def projection() -> dict[str, int]:
    proj = {field: 1 for field in SEARCH_FIELDS}
    proj["created_at"] = 1
    return proj


def load_applicants() -> tuple[int, list[dict[str, Any]]]:
    count = collection.count_documents({})
    applicants = list(
        collection.find({}, projection()).sort("created_at", -1).limit(50)
    )
    return count, applicants


@st.cache_data(ttl=30, show_spinner=False)
def overall_stats() -> dict[str, Any]:
    total = collection.count_documents({})
    by_role = {
        (row["_id"] or "Unspecified"): row["count"]
        for row in collection.aggregate(
            [
                {"$group": {"_id": "$applied_role", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}},
            ]
        )
    }
    return {"total_applicants": total, "applicants_by_role": by_role}


def clean(record: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in record.items():
        if key == "_id" or value in (None, "", [], {}):
            continue
        if isinstance(value, str) and len(value) > MAX_FIELD_CHARS:
            value = value[:MAX_FIELD_CHARS] + "..."
        elif isinstance(value, list):
            value = value[:25]
        cleaned[key] = value
    return cleaned


def search_terms(query: str) -> list[str]:
    return [w for w in re.findall(r"[\w@.+-]+", query) if len(w) > 2][:8]