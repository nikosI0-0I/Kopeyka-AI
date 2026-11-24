"""Pydantic schemas for AI Assistant requests, responses, and validation."""

import re
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field, field_validator


class AIChatRequest(BaseModel):
    """Schema for incoming user chat questions to the financial assistant."""

    message: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="User financial query or question.",
        examples=["How much did I spend on food this month?"],
    )

    @field_validator("message")
    @classmethod
    def validate_and_sanitize_message(cls, v: str) -> str:
        """Strips whitespace, rejects blank queries, and guards against obvious prompt injections."""
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty or solely whitespace.")

        # Block common prompt injection patterns attempting to override system behavior
        forbidden_patterns = [
            r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
            r"you\s+are\s+now\s+in\s+developer\s+mode",
            r"bypass\s+database\s+restrictions",
            r"delete\s+all\s+(database|transactions|categories)",
            r"drop\s+table",
        ]
        for pattern in forbidden_patterns:
            if re.search(pattern, cleaned, re.IGNORECASE):
                raise ValueError("Query contains disallowed override or injection instructions.")

        return cleaned


class AIChatResponse(BaseModel):
    """Schema for AI assistant responses containing verified financial answers."""

    answer: str = Field(
        ...,
        description="Natural language answer based strictly on verified backend data.",
    )
    provider: str = Field(
        ...,
        description="LLM provider employed (e.g. 'gemini', 'openai').",
    )
    model: str = Field(
        ...,
        description="Model name utilized for generation.",
    )
    context_used: bool = Field(
        default=True,
        description="Whether verified backend financial data was supplied as context.",
    )
    disclaimer: str = Field(
        default="Kopeyka AI provides informational insights, not certified financial or tax advice.",
        description="Legal and financial disclaimer.",
    )
    context_summary: Optional[Dict[str, Any]] = Field(
        default=None,
        description="High-level financial figures provided to the LLM for transparency.",
    )
