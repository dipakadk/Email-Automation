import logging
from typing import Dict, Any

from langchain_core.prompts import PromptTemplate
from src.app.schema import classification_parser
from src.core.config.settings import settings
from src.llm.instructions.prompts import get_instruction


logger = logging.getLogger(__name__)
if not logger.hasHandlers():
    logging.basicConfig(level=logging.INFO)


classify_email_prompt = get_instruction("classify_email")

PROMPT: PromptTemplate = PromptTemplate.from_template(
    template=classify_email_prompt,
    partial_variables={
        "format_instructions": classification_parser.get_format_instructions()
    },
)

async def classify_email(subject: str = "", body: str = "") -> Dict[str, Any]:
    """
    Classify email content using the configured LLM pipeline.

    Args:
        subject (str): Email subject line.
        body (str): Email body content.

    Returns:
        Dict[str, Any]: Structured classification result.
    """
    subject = subject or ""
    body = body or ""

    try:
        chain = PROMPT | settings.llm | classification_parser
        result = await chain.ainvoke({"subject": subject, "body": body})
        logger.info("LLM classification successful.")
        logger.debug("Classification result: %s", result)
        return result

    except Exception as e:
        logger.exception("Failed to classify email: %s", e)
        return {"error": str(e)}