from io import BytesIO
import logging
import PyPDF2
import docx
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def extract_attachment_text(filename: str, payload: bytes) -> str:
        """Extract text from PDF or DOCX attachments."""
        text = ""
        try:
            if filename.lower().endswith(".pdf"):
                with BytesIO(payload) as f:
                    reader = PyPDF2.PdfReader(f)
                    for page in reader.pages:
                        text += page.extract_text() + "\n"

            elif filename.lower().endswith(".docx"):
                with BytesIO(payload) as f:
                    doc = docx.Document(f)
                    for para in doc.paragraphs:
                        text += para.text + "\n"
            else:
                # optionally save other attachments
                pass

        except Exception as e:
            logger.exception("Failed to extract text from attachment %s: %s", filename, e)

        return text.strip()