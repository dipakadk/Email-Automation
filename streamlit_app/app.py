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

st.set_page_config(page_title="Applicant Database", page_icon="A", layout="wide")
inject_css()

st.markdown(
    """
    <div class="hero">
        <h1>Applicant Database</h1>
        <p>Applicant records stored in MongoDB</p>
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

st.subheader("Recent applicants")
if applicant_rows:
    display_rows = [
        {field: applicant.get(field) for field in DISPLAY_FIELDS}
        for applicant in applicant_rows
    ]
    st.dataframe(display_rows, hide_index=True, width="stretch")
else:
    st.info("No applicant records found in the configured MongoDB collection.")

render_chat_widget()