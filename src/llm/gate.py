import asyncio

# Only one specialist LLM call at a time (Gemini API).
llm_gate = asyncio.Lock()