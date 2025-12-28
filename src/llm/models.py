import os
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.output_parsers import StrOutputParser,JsonOutputParser,PydanticOutputParser

load_dotenv()

OPEN_API_KEY = os.getenv("OPENAI_API_KEY")
HOST = os.getenv("HOST")
PORT = os.getenv("PORT")

llm = init_chat_model(
    openai_api_key=OPEN_API_KEY,
    temperature=0,
    model="gpt-4o-mini"
)

str_output_parser = StrOutputParser()
json_output_parser = JsonOutputParser()

# __all__ = ["llm", "str_output_parser","json_output_parser"]