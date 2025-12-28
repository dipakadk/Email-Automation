import os
import threading
import queue
import time
import logging
import streamlit as st
import pandas as pd
from dotenv import load_dotenv
from src.services.email_services import EmailService
from src.db.database import fetch_applicants_last_n_days
from streamlit_autorefresh import st_autorefresh


# Load env
load_dotenv()
IMAP_SERVER = os.getenv("IMAP_SERVER")
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
PASSWORD = os.getenv("PASSWORD")

st.title("24-Hour Email Service & Applicants")
st.image("Palm Mind Logo.jpg")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

check_interval = st.number_input("Check Interval (seconds)", value=20, min_value=5, step=5)

# Session state
if "df_applicants" not in st.session_state:
    st.session_state.df_applicants = None

# Thread controls
stop_event = threading.Event()
service_running = False
log_queue = queue.Queue()
service_thread = None

service = EmailService(IMAP_SERVER, EMAIL_ADDRESS, PASSWORD)


def fetch_emails_loop():
    global service_running
    service_running = True
    while not stop_event.is_set():
        try:
            new_emails = service.fetch_unseen()
            if new_emails:
                log_queue.put(f"Found {len(new_emails)} new emails")
                for e in new_emails:
                    log_queue.put(f"{e['from']} | {e['subject']}")
            else:
                log_queue.put("No new emails")
        except Exception as e:
            log_queue.put(f"Error: {e}")
        time.sleep(check_interval)

    service.logout()
    service_running = False
    log_queue.put("Email service stopped")


# Start / Stop buttons
col1, col2 = st.columns(2)
with col1:
    if st.button("Start Email Service") and not service_running:
        stop_event.clear()
        service_thread = threading.Thread(target=fetch_emails_loop, daemon=True)
        service_thread.start()
        st.success("Email service started!")

with col2:
    if st.button("Stop Email Service") and service_running:
        stop_event.set()
        st.warning("Stopping email service...")


# Logs
st.subheader("Logs")
log_area = st.empty()
logs_to_show = []
while not log_queue.empty():
    logs_to_show.append(log_queue.get())

for log in logs_to_show[-50:]:
    log_area.write(log)



# Applicants Section (UPDATED)

st.subheader("Applicants")

day_option = st.selectbox(
    "Show applicants from",
    options=[1, 2, 3, 4, 5, 6, 7],
    index=0,
    format_func=lambda x: f"Last {x} day(s)"
)

applicants = fetch_applicants_last_n_days(day_option)

if applicants:
    st.session_state.df_applicants = pd.DataFrame(
        applicants,
        columns=["ID", "Name", "Email", "Phone", "Created At"]
    )
else:
    st.session_state.df_applicants = None
    st.info("No applicants found for selected range.")


if st.session_state.df_applicants is not None:
    st.dataframe(
        st.session_state.df_applicants,
        width="stretch"
    )



# Auto refresh
st_autorefresh(interval=3000, key="refresh")
