from langchain_core.prompts import PromptTemplate
from src.llm.models import llm 
from src.app.schema import classification_parser
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)




PROMPT_TEMPLATE = """You are a short classifier. Decide if the applicant email is about applying for an ML role, a Full Stack role, or Other.
Use the email subject and body to decide.
Email subject:
{subject}

Email body:
{body}

Label:

Return the result in the following structure JSON format:
{format_instructions}

"""

PROMPT = PromptTemplate.from_template(template=PROMPT_TEMPLATE, partial_variables={"format_instructions":classification_parser.get_format_instructions()})

def classify_email(subject: str, body: str):
    chain = PROMPT |llm | classification_parser
    result = chain.invoke({"subject": subject, "body": body})
    logger.info("The result is: %s", result)
    return result