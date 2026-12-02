import logging

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from src.core.config.settings import settings

logger = logging.getLogger(__name__)


def get_chat_model() -> BaseChatModel:
    llm = settings.llm
    return init_chat_model(llm) if isinstance(llm, str) else llm


async def run_structured(schema, parser, system_prompt: str, user_prompt: str):
    """Single LLM call (no agent loop). Native structured output first,
    then falls back to parsing the model's text with the existing parser."""
    llm = get_chat_model()
    messages = [("system", system_prompt), ("user", user_prompt)]

    try:
        result = await llm.with_structured_output(schema).ainvoke(messages)
        if result is not None:
            return result if isinstance(result, schema) else schema.model_validate(result)
        logger.warning("Structured output returned None; falling back to parser")
    except Exception:
        logger.warning("Native structured output failed; falling back to parser", exc_info=True)

    msg = await llm.ainvoke(messages)
    text = msg.content if isinstance(msg.content, str) else str(msg.content)
    return parser.parse(text)