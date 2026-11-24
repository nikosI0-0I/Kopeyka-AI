"""Real live integration test against an external LLM API (Gemini / OpenAI / Groq).

Skips automatically if LLM_API_KEY is not configured in backend/.env.
When LLM_API_KEY is present, executes genuine network calls to verify end-to-end integration.
"""

import os
import pytest
from backend.core.config import settings
from backend.core.llm_client import LLMClient
from backend.database.connection import SessionLocal
from backend.services.ai_service import AIService


@pytest.mark.skipif(
    not settings.LLM_API_KEY or settings.LLM_API_KEY == "your_llm_api_key_here",
    reason="LLM_API_KEY is not configured in backend/.env. Skipping live LLM integration test.",
)
def test_real_llm_live_api_query():
    """Executes a real network request against the configured external LLM provider."""
    client = LLMClient()
    answer = client.generate(
        user_prompt="Reply with the exact word 'CONFIRMED' and nothing else.",
        system_instruction="You are a test agent. Follow prompt instructions precisely.",
    )
    assert answer is not None
    assert len(answer) > 0
    assert "CONFIRMED" in answer.upper()


@pytest.mark.skipif(
    not settings.LLM_API_KEY or settings.LLM_API_KEY == "your_llm_api_key_here",
    reason="LLM_API_KEY is not configured in backend/.env. Skipping live LLM integration test.",
)
def test_real_llm_financial_query_with_db():
    """Executes a live financial question using real database context against the LLM."""
    with SessionLocal() as db:
        response = AIService.answer_query(
            db=db,
            user_message="Summarize my current financial standing in one brief sentence.",
        )
        assert response.answer is not None
        assert len(response.answer) > 10
        assert response.context_used is True
        assert response.provider == settings.LLM_PROVIDER
