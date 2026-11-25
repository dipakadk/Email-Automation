import logging
import re
from io import BytesIO
import io
import PyPDF2
import docx


class AttachmentParserService:
    URL_REGEX = re.compile(
        r"(https?://[^\s]+|www\.[^\s]+|linkedin\.com/[^\s]+|github\.com/[^\s]+)",
        re.IGNORECASE,
    )

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def extract_attachment_text(self, filename: str, payload: bytes) -> dict:
        """
        Extract text and URLs from a PDF or DOCX attachment.
        Returns {"text": str, "urls": List[str]}
        """
        text = ""
        urls = []

        try:
            if filename.lower().endswith(".pdf"):
                text, urls = self._extract_pdf(payload)

            elif filename.lower().endswith(".docx"):
                text, urls = self._extract_docx(payload)

            # Extract inline URLs from text
            urls.extend(self.URL_REGEX.findall(text))

        except Exception:
            self.logger.exception(
                "Failed to extract text from attachment: %s", filename
            )

        # Remove duplicates
        seen = set()
        unique_urls = [u for u in urls if not (u in seen or seen.add(u))]

        return {"text": text.strip(), "urls": unique_urls}

    def process_pdf_bytes(self, file_name: str, pdf_bytes: bytes) -> str:
        """
        Extract full text from PDF.
        """
        self.logger.info(f"Processing PDF: {file_name}")
        self.logger.debug(f"Size       : {len(pdf_bytes)} bytes")
        self.logger.debug(f"Starts with: {pdf_bytes[:10]}")

        try:
            pdf_reader = PyPDF2.PdfReader(io.BytesIO(pdf_bytes))

            total_pages = len(pdf_reader.pages)
            self.logger.info(f"Total Pages: {total_pages}")

            full_text = ""

            for page_num, page in enumerate(pdf_reader.pages):
                page_text = page.extract_text() or ""
                full_text += page_text

                self.logger.debug(
                    f"Page {page_num + 1}/{total_pages}: {len(page_text)} chars"
                )

            self.logger.info(f"Total extracted: {len(full_text)} chars")
            self.logger.debug(f"Preview: {full_text[:500]}")

            return full_text

        except PyPDF2.errors.PdfReadError as e:
            self.logger.error(f"PyPDF2 read error: {str(e)}")
            return ""

        except Exception as e:
            self.logger.exception(
                f"Unexpected error while processing PDF: {str(e)}"
            )
            return ""

    def _extract_pdf(self, payload: bytes) -> tuple[str, list]:
        text = ""
        urls = []

        with BytesIO(payload) as f:
            reader = PyPDF2.PdfReader(f)

            for page in reader.pages:
                text += (page.extract_text() or "") + "\n"

            for page in reader.pages:
                if "/Annots" in page:
                    for annot in page["/Annots"]:
                        obj = annot.get_object()
                        if "/A" in obj and "/URI" in obj["/A"]:
                            urls.append(obj["/A"]["/URI"])

        return text, urls

    def _extract_docx(self, payload: bytes) -> tuple[str, list]:
        text = ""
        urls = []

        with BytesIO(payload) as f:
            doc = docx.Document(f)

            for para in doc.paragraphs:
                text += para.text + "\n"
                for run in para.runs:
                    if hasattr(run, "hyperlink") and run.hyperlink:
                        urls.append(run.hyperlink.target)

        return text, urls