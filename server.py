import os
import threading
import time
from typing import List
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv

from src.services.email_services import EmailService
from src.db.database import (
    fetch_applicants_last_n_days,
    fetch_all_applicants,
    create_table,
    delete_all_applicants,
)

load_dotenv()

app = FastAPI(title="Palmmind Email Automation API", version="1.0.0")

gmail_service = EmailService(
    os.getenv("GMAIL_IMAP_SERVER"),
    os.getenv("GMAIL_EMAIL"),
    os.getenv("GMAIL_PASSWORD"),
)

zoho_service = EmailService(
    os.getenv("ZOHO_IMAP_SERVER"),
    os.getenv("ZOHO_EMAIL"),
    os.getenv("ZOHO_PASSWORD"),
)

stop_event = threading.Event()
running = False


def email_worker(interval: int):
    gmail_service.connect()
    zoho_service.connect()
    try:
        while not stop_event.is_set():
            gmail_service.fetch_unseen()
            zoho_service.fetch_unseen()
            time.sleep(interval)
    finally:
        gmail_service.logout()
        zoho_service.logout()


@app.on_event("startup")
def startup():
    create_table()


class ServiceStartRequest(BaseModel):
    interval: int = 10


class ApplicantResponse(BaseModel):
    id: str | None
    name: str | None
    email: str
    phone: str | None
    linkedin: str | None
    github: str | None
    task_repo: str | None
    created_at: str


@app.get("/health")
def health():
    return {"status": "ok", "service_running": running}


@app.post("/service/start")
def start_service(payload: ServiceStartRequest):
    global running
    if running:
        raise HTTPException(status_code=400, detail="Service already running")

    stop_event.clear()
    threading.Thread(
        target=email_worker,
        args=(payload.interval,),
        daemon=True
    ).start()

    running = True
    return {"message": "Email service started"}


@app.post("/service/stop")
def stop_service():
    global running
    stop_event.set()
    running = False
    return {"message": "Email service stopped"}


@app.get("/applicants", response_model=List[ApplicantResponse])
def get_applicants(days: int = 1):
    rows = fetch_applicants_last_n_days(days)
    return [
        {
            "id": str(r.get("_id")),
            "name": r.get("name"),
            "email": r.get("email"),
            "phone": r.get("phone"),
            "linkedin": r.get("linkedin"),
            "github": r.get("user_github"),
            "task_repo": r.get("task_repo"),
            "experience": r.get("experience"),
            "skills": r.get("skills"),
            "project_topics": r.get("project_topics"),
            "education": r.get("education"),

            "created_at": r.get("created_at").isoformat() if r.get("created_at") else None,
        }
        for r in rows
    ]


@app.get("/applicants/all", response_model=List[ApplicantResponse])
def get_all_applicants():
    rows = fetch_all_applicants()
    return [
        {
            "id": str(r.get("_id")),
            "name": r.get("name"),
            "email": r.get("email"),
            "phone": r.get("phone"),
            "linkedin": r.get("linkedin"),
            "github": r.get("user_github"),
            "task_repo": r.get("task_repo"),
            "created_at": r.get("created_at").isoformat() if r.get("created_at") else None,
        }
        for r in rows
    ]


@app.delete("/applicants/delete")
def delete_applicants():
    delete_all_applicants()
    return {"message": "All applicants deleted"}
