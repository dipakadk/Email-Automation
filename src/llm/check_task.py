from langchain_core.prompts import PromptTemplate
from src.llm.models import llm 
from src.app.schema import classification_parser,check_task_parser
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


PROMPT_TEMPLATE = """
You are an accurate and strict github url checker.

Your task is to extract user information and determine github url.

Email subject:
{subject}

Email body:
{body}

Return the result strictly in the following JSON format:
{format_instructions}

Do not extract the user_name from the github url else you will be penalized. If the user only explicitly mention the name then only assign it to the user_name else assign None.
"""



PROMPT = PromptTemplate.from_template(template=PROMPT_TEMPLATE, partial_variables={"format_instructions":check_task_parser.get_format_instructions()})

def check_task_email(subject: str, body: str):
    chain = PROMPT | llm | check_task_parser
    result = chain.invoke({"subject": subject, "body": body})
    logger.info("The result is: %s", result)
    return result