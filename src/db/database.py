from pymongo import MongoClient, ASCENDING
from bson import Binary
import os
from datetime import datetime, timezone
from src.utils.datetime_utils import utcnow

# Config
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27018")
DB_NAME = os.getenv("MONGO_DB_NAME", "palmmind")
COLLECTION_NAME = "applicants"

# Connection
client = MongoClient(MONGO_URI)
db = client[DB_NAME]
collection = db[COLLECTION_NAME]


def create_table():
    collection.create_index(
        [("email", ASCENDING)],
        unique=True,
    )


def store_cv_file(
    email: str,
    filename: str,
    file_bytes: bytes,
    content_type: str = "application/pdf",
) -> None:
    """
    Store CV binary directly inside the applicant document.
    No separate GridFS collections — everything lives in `applicants`.
    """
    email = email.lower().strip()

    collection.update_one(
        {"email": email},
        {
            "$set": {
                "cv": {
                    "filename": filename,
                    "content_type": content_type,
                    "data": Binary(file_bytes),      
                    "uploaded_at": utcnow(),
                },
                "updated_at": utcnow(),
            },
            "$setOnInsert": {
                "email": email,
                "created_at": utcnow(),
            },
        },
        upsert=True,
    )


def retrieve_cv_file(email: str) -> dict | None:
    """
    Retrieve CV bytes for a given applicant email.
    Returns dict with 'filename', 'content_type', 'data' (bytes), or None.
    """
    email = email.lower().strip()
    doc = collection.find_one({"email": email}, {"cv": 1})

    if not doc or not doc.get("cv"):
        return None

    return {
        "filename": doc["cv"]["filename"],
        "content_type": doc["cv"]["content_type"],
        "data": bytes(doc["cv"]["data"]),
    }

def insert_or_update_applicant(
    name: str,
    email: str,
    phone: str = None,
    linkedin: str = None,
    user_github: str = None,
    task_repo: str = None,
    experience: str = None,
    skills: str = None,
    project_topics=None,
    education=None,
):
    email = email.lower().strip()

    update_fields = {
        "name": name,
        "updated_at": utcnow(),
    }

    if phone:          update_fields["phone"] = phone
    if linkedin:       update_fields["linkedin"] = linkedin
    if user_github:    update_fields["user_github"] = user_github
    if task_repo:      update_fields["task_repo"] = task_repo
    if experience:     update_fields["experience"] = experience
    if skills:         update_fields["skills"] = skills
    if project_topics: update_fields["project_topics"] = project_topics
    if education:      update_fields["education"] = education

    collection.update_one(
        {"email": email},
        {
            "$set": update_fields,
            "$setOnInsert": {
                "email": email,
                "created_at": utcnow(),
            },
        },
        upsert=True,
    )


def fetch_applicants_last_n_days(days: int):
    since = utcnow().timestamp() - (days * 86400)
    cursor = collection.find(
        {"created_at": {"$gte": datetime.fromtimestamp(since, tz=timezone.utc)}}
    ).sort("created_at", -1)
    return list(cursor)


def fetch_all_applicants():
    return list(collection.find().sort("created_at", -1))


def delete_all_applicants():
    collection.delete_many({})
    
    
    
# ```

# Your applicant document will now look like this — everything in one place:
# ```
# applicants collection
# ├── _id
# ├── email
# ├── name
# ├── phone
# ├── skills
# ├── experience
# ├── education
# ├── linkedin
# ├── user_github
# ├── cv
# │   ├── filename    → "DipakAdhikariCV.pdf"
# │   ├── content_type → "application/pdf"
# │   ├── data        → Binary(bytes) 
# │   └── uploaded_at
# ├── created_at
# └── updated_at