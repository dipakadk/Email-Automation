from pymongo import MongoClient, ASCENDING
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
    # Ensure no two applicants share the same email
    collection.create_index(
        [("email", ASCENDING)],
        unique=True,
    )


# Upsert 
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
    # Normalise email before storing
    email = email.lower().strip()

    # Always update name and timestamp
    update_fields = {
        "name": name,
        "updated_at": utcnow(),
    }

    # Only set fields that were actually provided
    if phone:
        update_fields["phone"] = phone
    if linkedin:
        update_fields["linkedin"] = linkedin
    if user_github:
        update_fields["user_github"] = user_github
    if task_repo:
        update_fields["task_repo"] = task_repo
    if experience:
        update_fields["experience"] = experience
    if skills:
        update_fields["skills"] = skills
    if project_topics:
        update_fields["project_topics"] = project_topics
    if education:
        update_fields["education"] = education

    # Insert if new, update if email already exists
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


# Fetch 
def fetch_applicants_last_n_days(days: int):
    # Calculate the cutoff timestamp
    since = utcnow().timestamp() - (days * 86400)

    # Return applicants created after the cutoff, newest first
    cursor = collection.find(
        {"created_at": {"$gte": datetime.fromtimestamp(since, tz=timezone.utc)}}
    ).sort("created_at", -1)

    return list(cursor)


def fetch_all_applicants():
    # Return every applicant, newest first
    return list(
        collection.find().sort("created_at", -1)
    )


# Delete 
def delete_all_applicants():
    collection.delete_many({})