"""FastAPI router for AI Financial Assistant endpoints."""

import logging
import re
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.schemas.ai import AIChatRequest, AIChatResponse
from backend.services.ai_service import AIService

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["AI Assistant"],
)


@router.post(
    "/ai/chat",
    response_model=AIChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Ask financial question to AI Assistant",
    description="Answers user queries regarding personal finances, categories, spending, and budgets using verified database context.",
)
@router.post(
    "/assistant/chat",
    response_model=AIChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Ask financial question to AI Assistant (specification alias)",
    include_in_schema=True,
)
def chat_with_assistant(
    payload: AIChatRequest,
    db: Session = Depends(get_db),
):
    try:
        return AIService.answer_query(db, user_message=payload.message)
    except ValueError as err:
        err_msg = str(err)
        if "API key is not configured" in err_msg:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=err_msg,
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=err_msg,
        )
    except TimeoutError as err:
        logger.warning(f"AI Assistant timed out: {err}")
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="AI Assistant request timed out. Please try again.",
        )
    except RuntimeError as err:
        err_msg = str(err)
        logger.error(f"AI Assistant provider error: {err_msg}")
        if "rate limit" in err_msg.lower() or "quota" in err_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="AI service quota or rate limit exceeded. Please try again later.",
            )
        # Sanitize error message to ensure no sensitive credentials or URLs leak
        clean_msg = re.sub(r"https?://\S+", "", err_msg)
        clean_msg = re.sub(r"key=[^\s&]+", "key=***", clean_msg).strip()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=clean_msg or "AI service is currently unavailable. Please try again later.",
        )
