from pymongo import MongoClient, ASCENDING
from contextlib import contextmanager
import os
from datetime import datetime

#  CONFIG  #

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("MONGO_DB_NAME", "palmmind")
COLLECTION_NAME = "applicants"

#  CONNECTION  #

client = MongoClient(MONGO_URI)
db = client[DB_NAME]
collection = db[COLLECTION_NAME]

#  INDEX  #

def create_table():
    """
    Mongo equivalent of table creation
    """
    collection.create_index(
        [("email", ASCENDING)],
        unique=True
    )

#  UPSERT  #

def insert_or_update_applicant(
    name: str,
    email: str,
    phone: str = None,
    linkedin: str = None,
    user_github: str = None,
    task_repo: str = None,
    experience: str = None,
    skills: str = None,
    project_topics = None,
    education = None

):
    email = email.lower().strip()

    update_fields = {
        "name": name,
        "updated_at": datetime.utcnow(),
    }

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
    

    collection.update_one(
        {"email": email},
        {
            "$set": update_fields,
            "$setOnInsert": {
                "email": email,
                "created_at": datetime.utcnow(),
            },
        },
        upsert=True,
    )

#  FETCH  #

def fetch_applicants_last_n_days(days: int):
    since = datetime.utcnow().timestamp() - (days * 86400)

    cursor = collection.find(
        {"created_at": {"$gte": datetime.utcfromtimestamp(since)}}
    ).sort("created_at", -1)

    return list(cursor)

def fetch_all_applicants():
    return list(
        collection.find().sort("created_at", -1)
    )

#  DELETE  #

def delete_all_applicants():
    collection.delete_many({})
