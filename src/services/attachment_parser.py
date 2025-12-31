from io import BytesIO
import logging
import re
import PyPDF2
import docx

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

URL_REGEX = re.compile(
    r'(https?://[^\s]+|www\.[^\s]+|linkedin\.com/[^\s]+|github\.com/[^\s]+)', re.IGNORECASE
)

def extract_attachment_text(filename: str, payload: bytes) -> dict:
    """
    Extract text and URLs from PDF or DOCX attachments.
    Returns a dictionary: {"text": str, "urls": List[str]}
    """
    text = ""
    urls = []

    try:
        if filename.lower().endswith(".pdf"):
            with BytesIO(payload) as f:
                reader = PyPDF2.PdfReader(f)
                # Extract text from pages
                for page in reader.pages:
                    page_text = page.extract_text() or ""
                    text += page_text + "\n"
                # Try to extract annotations (links)
                for page in reader.pages:
                    if "/Annots" in page:
                        for annot in page["/Annots"]:
                            obj = annot.get_object()
                            if "/A" in obj and "/URI" in obj["/A"]:
                                urls.append(obj["/A"]["/URI"])

        elif filename.lower().endswith(".docx"):
            with BytesIO(payload) as f:
                doc = docx.Document(f)
                for para in doc.paragraphs:
                    text += para.text + "\n"
                    # Extract hyperlinks in runs
                    for run in para.runs:
                        if run.hyperlink:
                            urls.append(run.hyperlink.target)

        # Extract URLs from the text using regex
        urls.extend(URL_REGEX.findall(text))

    except Exception as e:
        logger.exception("Failed to extract text from attachment %s: %s", filename, e)

    # Deduplicate URLs
    urls = list(set(urls))
    print("The text=====",text)
    print("The url is====",urls)
    return {"text": text.strip(), "urls": urls}
