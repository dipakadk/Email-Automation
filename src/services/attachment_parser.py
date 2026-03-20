import logging
import re
from io import BytesIO

import PyPDF2
import docx

logger = logging.getLogger(__name__)

# Matches http/www/linkedin/github URLs in plain text
URL_REGEX = re.compile(
    r"(https?://[^\s]+|www\.[^\s]+|linkedin\.com/[^\s]+|github\.com/[^\s]+)",
    re.IGNORECASE,
)


def extract_attachment_text(filename: str, payload: bytes) -> dict:
    """
    Extract text and URLs from a PDF or DOCX attachment.
    Returns {"text": str, "urls": List[str]}
    """
    text = ""
    urls = []

    try:
        if filename.lower().endswith(".pdf"):
            with BytesIO(payload) as f:
                reader = PyPDF2.PdfReader(f)

                # Extract plain text from every page
                for page in reader.pages:
                    text += (page.extract_text() or "") + "\n"

                # Extract embedded hyperlink annotations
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
                    # Extract hyperlinks from runs
                    for run in para.runs:
                        if run.hyperlink:
                            urls.append(run.hyperlink.target)

        # Also pull URLs found inline in the body text
        urls.extend(URL_REGEX.findall(text))

    except Exception:
        logger.exception("Failed to extract text from attachment: %s", filename)

    seen = set()
    unique_urls = [u for u in urls if not (u in seen or seen.add(u))]

    return {"text": text.strip(), "urls": unique_urls}