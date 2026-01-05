# import os
# import threading
# import time
# import streamlit as st
# import pandas as pd
# from dotenv import load_dotenv
# from streamlit_autorefresh import st_autorefresh

# from src.services.email_services import EmailService
# from src.db.database import (
#     fetch_applicants_last_n_days,
#     fetch_all_applicants,
#     create_table,
#     delete_all_applicants
# )

# load_dotenv()

# # ---------------- EMAIL SERVICES ---------------- #

# gmail_service = EmailService(
#     os.getenv("GMAIL_IMAP_SERVER"),
#     os.getenv("GMAIL_EMAIL"),
#     os.getenv("GMAIL_PASSWORD"),
# )

# zoho_service = EmailService(
#     os.getenv("ZOHO_IMAP_SERVER"),
#     os.getenv("ZOHO_EMAIL"),
#     os.getenv("ZOHO_PASSWORD"),
# )

# # ---------------- UTILITIES ---------------- #

# def make_clickable(url: str, label_type: str = None) -> str:
#     """
#     Convert a URL into a clickable HTML link.
    
#     Automatically labels it as:
#       - 'LinkedIn' for LinkedIn URLs
#       - 'GitHub' for general GitHub URLs
#       - 'Task Repo' if explicitly specified
#       - 'Link' otherwise
    
#     Args:
#         url (str): URL to convert
#         label_type (str, optional): Override label; e.g., 'Task Repo'
#     """
#     if not url:
#         return ""
    
#     url = url.strip()
#     if not url.startswith("http"):
#         url = "https://" + url

#     if label_type:
#         label = label_type
#     elif "linkedin.com" in url.lower():
#         label = "LinkedIn"
#     elif "github.com" in url.lower():
#         label = "GitHub"
#     else:
#         label = "Link"

#     return f'<a href="{url}" target="_blank">{label}</a>'




# st.set_page_config(
#     page_title="Palmmind Email Automation",
#     layout="wide"
# )

# @st.cache_resource
# def init_db():
#     create_table()

# init_db()

# if "running" not in st.session_state:
#     st.session_state.running = False

# stop_event = threading.Event()

# # ---------------- BACKGROUND WORKER ---------------- #

# def email_worker(interval):
#     gmail_service.connect()
#     zoho_service.connect()

#     while not stop_event.is_set():
#         gmail_service.fetch_unseen()
#         zoho_service.fetch_unseen()
#         time.sleep(interval)

#     gmail_service.logout()
#     zoho_service.logout()

# # ---------------- UI ---------------- #

# st.title("📨 Palmmind Email Automation")

# interval = st.number_input(
#     "Check Interval (seconds)",
#     value=10,
#     min_value=5
# )

# col_start, col_stop = st.columns(2)

# with col_start:
#     if st.button("Start Service", disabled=st.session_state.running):
#         stop_event.clear()
#         threading.Thread(
#             target=email_worker,
#             args=(interval,),
#             daemon=True
#         ).start()
#         st.session_state.running = True

# with col_stop:
#     if st.button("Stop Service", disabled=not st.session_state.running):
#         stop_event.set()
#         st.session_state.running = False

# _, right_col = st.columns([4, 1])

# with right_col:
#     if st.button("Delete Applicants"):
#         st.session_state.confirm_delete = True

#     if st.session_state.get("confirm_delete"):
#         if st.button("Confirm Delete"):
#             delete_all_applicants()
#             st.success("All applicants deleted")
#             st.session_state.confirm_delete = False


# days = st.selectbox(
#     "Show applicants from last",
#     [1, 2, 3, 4, 5, 6, 7],
#     format_func=lambda x: f"{x} day(s)"
# )

# rows = fetch_applicants_last_n_days(days)

# df = pd.DataFrame(
#     rows,
#     columns=["ID", "Name", "Email", "Phone", "LinkedIn", "User Github","Task Repo", "Created At"]
# )

# # Make LinkedIn clickable
# df["LinkedIn"] = df["LinkedIn"].apply(make_clickable)
# df["User Github"] = df["User Github"].apply(make_clickable)
# df["Task Repo"] = df["Task Repo"].apply(lambda x: make_clickable(x, label_type="Task Repo"))

# st.subheader("Applicants")

# st.markdown(
#     df.to_html(index=False, escape=False),
#     unsafe_allow_html=True
# )

# st.metric(" Total Applicants", len(fetch_all_applicants()))

# st_autorefresh(interval=3000)
