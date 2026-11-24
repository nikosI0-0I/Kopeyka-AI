"""LLM Client supporting Google Gemini and OpenAI/Groq compatible HTTP APIs."""

import logging
from typing import Dict, Any, Optional
import httpx

from backend.core.config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Configurable client communicating with external Large Language Model APIs via HTTP."""

    def __init__(
        self,
        provider: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        self.provider = (provider or settings.LLM_PROVIDER).lower()
        self.api_key = api_key or settings.LLM_API_KEY
        self.model = model or settings.LLM_MODEL
        self.base_url = base_url or settings.LLM_BASE_URL
        self.timeout = timeout or settings.LLM_TIMEOUT_SECONDS

    def generate(self, user_prompt: str, system_instruction: str) -> str:
        """Sends the prompt and system instruction to the configured LLM provider."""
        if not self.api_key or self.api_key == "your_llm_api_key_here":
            raise ValueError(
                "LLM API key is not configured. Please set a valid LLM_API_KEY in backend/.env."
            )

        if self.provider == "gemini":
            return self._generate_gemini(user_prompt, system_instruction)
        elif self.provider in ("openai", "groq", "custom"):
            return self._generate_openai_compatible(user_prompt, system_instruction)
        else:
            raise ValueError(f"Unsupported LLM provider: '{self.provider}'. Supported: gemini, openai, groq, custom.")

    def _generate_gemini(self, user_prompt: str, system_instruction: str) -> str:
        """Invokes the Google Gemini REST API endpoint using secure header-based authentication."""
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }

        payload: Dict[str, Any] = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": user_prompt}],
                }
            ],
            "systemInstruction": {
                "parts": [{"text": system_instruction}],
            },
            "generationConfig": {
                "temperature": settings.LLM_TEMPERATURE,
                "maxOutputTokens": settings.LLM_MAX_TOKENS,
            },
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, json=payload, headers=headers)

            if response.status_code == 200:
                data = response.json()
                try:
                    candidates = data.get("candidates", [])
                    if not candidates:
                        return "I received no response from the language model service."
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts and "text" in parts[0]:
                        return parts[0]["text"].strip()
                    return "No textual response content was returned by the language model."
                except (KeyError, IndexError) as err:
                    logger.error(f"Failed to parse Gemini response payload structure: {type(err).__name__}")
                    raise RuntimeError("Unexpected response structure from Gemini API.") from err

            elif response.status_code in (401, 403):
                logger.error("Gemini API authentication failed.")
                raise RuntimeError("Gemini API authentication failed. Please verify your LLM_API_KEY.")
            elif response.status_code == 429:
                logger.warning("Gemini API rate limit or quota exceeded.")
                raise RuntimeError("Gemini API rate limit or quota exceeded. Please try again later.")
            else:
                logger.error(f"Gemini API returned unexpected HTTP status: {response.status_code}")
                raise RuntimeError(f"Gemini API service error (HTTP {response.status_code}).")

        except httpx.TimeoutException as err:
            logger.error(f"Gemini API request timed out after {self.timeout}s.")
            raise TimeoutError(f"Gemini API request timed out after {self.timeout} seconds.") from err
        except httpx.RequestError as err:
            logger.error("Gemini API network connection error.")
            raise RuntimeError("Failed to establish network connection to Gemini API service.") from err

    def _generate_openai_compatible(self, user_prompt: str, system_instruction: str) -> str:
        """Invokes OpenAI/Groq or custom OpenAI-compatible endpoint."""
        if self.provider == "groq":
            url = self.base_url or "https://api.groq.com/openai/v1/chat/completions"
        else:
            url = self.base_url or "https://api.openai.com/v1/chat/completions"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": settings.LLM_TEMPERATURE,
            "max_tokens": settings.LLM_MAX_TOKENS,
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, headers=headers, json=payload)

            if response.status_code == 200:
                data = response.json()
                choices = data.get("choices", [])
                if choices:
                    return choices[0].get("message", {}).get("content", "").strip()
                return "No response choices returned by provider."
            elif response.status_code in (401, 403):
                raise RuntimeError("LLM authentication failed. Please check your LLM_API_KEY.")
            elif response.status_code == 429:
                raise RuntimeError("LLM rate limit or quota exceeded.")
            else:
                raise RuntimeError(f"LLM API error (HTTP {response.status_code}): {response.text[:200]}")

        except httpx.TimeoutException as err:
            raise TimeoutError(f"LLM API request timed out after {self.timeout}s.") from err
        except httpx.RequestError as err:
            raise RuntimeError(f"Network error connecting to LLM provider: {err}") from err
