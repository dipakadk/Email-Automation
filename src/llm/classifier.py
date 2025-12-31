from langchain_core.prompts import PromptTemplate
from src.llm.models import llm 
from src.app.schema import classification_parser
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


PROMPT_TEMPLATE = """
    You are an accurate and strict email classifier.

    Your task is to classify an applicant email into **exactly ONE** of the following roles:
    - ML Intern
    - ML Junior
    - MERN Intern
    - MERN Junior
    - OTHER

    Use the **email subject and body** to determine:
    1. The role domain:
    - Machine Learning / Data Science / AI → ML
    - MERN / Full Stack / React / Node / Express / MongoDB → MERN
    2. The experience level:
    - If total professional experience is **1 year or more**, classify as **Junior**
    - If total professional experience is **less than 1 year**, classify as **Intern**
    - If experience is not clearly mentioned, infer from context (keywords like "intern", "fresher", "student", "junior", "1+ years", etc.)

    Classification rules:
    - ML + < 1 year → **ML Intern**
    - ML + ≥ 1 year → **ML Junior**
    - MERN + < 1 year → **MERN Intern**
    - MERN + ≥ 1 year → **MERN Junior**
    - If the email is not an application or does not fit clearly → **OTHER**

    Email subject:
    {subject}

    Email body:
    {body}

    Return the result strictly in the following JSON format:
    {format_instructions}

    **In the linkedin section strictly return the link of the linkedin else you will be penalized.**

    """


PROMPT = PromptTemplate.from_template(template=PROMPT_TEMPLATE, partial_variables={"format_instructions":classification_parser.get_format_instructions()})

def classify_email(subject: str, body: str):
    chain = PROMPT |llm | classification_parser
    result = chain.invoke({"subject": subject, "body": body})
    logger.info("The result is: %s", result)
    return result