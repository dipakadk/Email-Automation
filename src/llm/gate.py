import asyncio

# Only one specialist LLM call at a time (local Ollama).
llm_gate = asyncio.Lock()