import sys
from pathlib import Path

# Make `src` and `streamlit_app` importable when run via `streamlit run streamlit_app/app.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
from pymongo.errors import PyMongoError

from src.core.config.settings import settings
from streamlit_app.chat_widget import render_chat_widget
from streamlit_app.config import DISPLAY_FIELDS
from streamlit_app.data import load_applicants
from streamlit_app.styles import inject_css
from src.db.database import retrieve_cv_file

st.set_page_config(page_title="Applicant Database", page_icon="A", layout="wide")
inject_css()


@st.dialog("Applicant CV", width="large")
def show_cv(filename: str, pdf_data: bytes) -> None:
    st.caption(filename)
    st.pdf(pdf_data)


st.markdown(
    """
    <div class="hero">
        <div class="hero-kicker">Talent operations</div>
        <h1>Applicant Database</h1>
        <p>A current view of candidate records and submitted CVs.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

try:
    applicant_count, applicant_rows = load_applicants()
except PyMongoError as error:
    st.error(f"Could not connect to MongoDB: {error}")
    st.stop()

metric, model_metric = st.columns(2)
metric.metric("Applicants", applicant_count)
model_metric.metric("Chat model", settings.OLLAMA_MODEL)

section_title, section_count = st.columns([3, 1])
section_title.subheader("Recent applicants")
section_count.markdown(
    f'<div class="record-count">Showing {len(applicant_rows)} recent</div>',
    unsafe_allow_html=True,
)

if applicant_rows:
    display_rows = [
        {field: applicant.get(field) for field in DISPLAY_FIELDS}
        for applicant in applicant_rows
    ]
    with st.container(key="applicant_table"):
        header_columns = st.columns([1.5, 2, 1.5, 1.25, 1.5, 1])
        for column, field in zip(header_columns[:-1], DISPLAY_FIELDS):
            column.markdown(f"**{field.replace('_', ' ').title()}**")
        header_columns[-1].markdown("**CV**")

        for index, (applicant, row) in enumerate(zip(applicant_rows, display_rows)):
            with st.container(key=f"applicant_row_{index}"):
                row_columns = st.columns([1.5, 2, 1.5, 1.25, 1.5, 1])
                for column, field in zip(row_columns[:-1], DISPLAY_FIELDS):
                    column.write(row.get(field) or "N/A")

                if row_columns[-1].button(
                    "View CV",
                    icon=":material/picture_as_pdf:",
                    key=f"view_cv_{index}",
                ):
                    email = applicant.get("email")
                    if not email:
                        st.warning("This applicant record has no email address.")
                        continue

                    try:
                        cv_file = retrieve_cv_file(email)
                    except PyMongoError as error:
                        st.error(f"Could not retrieve this CV: {error}")
                        continue

                    if not cv_file:
                        st.warning("No CV is stored for this applicant.")
                    elif not cv_file["data"].startswith(b"%PDF-"):
                        st.error("The stored CV is not a valid PDF file.")
                    else:
                        show_cv(cv_file["filename"], cv_file["data"])
else:
    st.info("No applicant records found in the configured MongoDB collection.")

render_chat_widget()