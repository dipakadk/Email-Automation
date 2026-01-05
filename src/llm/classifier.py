from langchain_core.prompts import PromptTemplate
from src.llm.models import llm
from src.app.schema import classification_parser
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

PROMPT_TEMPLATE = """
You are an accurate and strict email classifier.

Classify the email into exactly ONE role:
- ML Intern
- ML Junior
- MERN Intern
- MERN Junior
- OTHER

Rules:
- ML / AI / Data Science → ML
- MERN / Full Stack / React / Node → MERN
- >= 1 year experience → Junior
- < 1 year experience → Intern
- Not an application → OTHER

Subject:
{subject}

Body:
{body}

Return JSON only:
{format_instructions}

IMPORTANT:
- If a field value is missing, return it as null (JSON null), NOT "null" (string)
- Do NOT quote null
- linkedin must contain ONLY the LinkedIn URL or null
- If the user just emailed just to check the result of the interview strictly categorize the role as OTHER.
"""

PROMPT = PromptTemplate.from_template(
    PROMPT_TEMPLATE,
    partial_variables={
        "format_instructions": classification_parser.get_format_instructions()
    },
)

def classify_email(subject: str, body: str):
    chain = PROMPT | llm | classification_parser
    result = chain.invoke({
        "subject": subject or "",
        "body": body or ""
    })
    logger.info("LLM classification result: %s", result)
    return result
