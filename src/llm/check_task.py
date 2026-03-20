import logging
from langchain_core.prompts import PromptTemplate

from src.llm.models import llm
from src.app.schema import check_task_parser
from src.llm.instructions.prompts import get_instruction

logger = logging.getLogger(__name__)

# Build prompt once (avoid re-creating on every call)
PROMPT_TEMPLATE = get_instruction("check_github")

PROMPT = PromptTemplate.from_template(
    template=PROMPT_TEMPLATE,
    partial_variables={
        "format_instructions": check_task_parser.get_format_instructions()
    },
)

# Build chain once (better performance)
CHAIN = PROMPT | llm | check_task_parser


def check_task_email(subject: str, body: str) -> dict:
    """
    Process email content and extract structured task info.

    Args:
        subject (str): Email subject
        body (str): Email body

    Returns:
        dict: Parsed result from LLM
    """
    try:
        logger.debug("Invoking LLM chain for email classification")

        result = CHAIN.invoke({
            "subject": subject,
            "body": body
        })

        logger.info("Task extraction successful")
        logger.debug("LLM result: %s", result)

        return result

    except Exception as e:
        logger.error("Failed to process email: %s", str(e), exc_info=True)
        return {}