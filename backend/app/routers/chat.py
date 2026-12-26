import logging

from fastapi import APIRouter, Depends, HTTPException, status
from openai import APIConnectionError, APIError, RateLimitError
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import ChatMessage
from app.services.agent_service import run_agent_turn
from app.services.auth_service import create_mcp_access_token
from app.services.rate_limit import rate_limit_by_user
from app.services.security import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["Genie AI Agent"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=64)


@router.post(
    "",
    dependencies=[Depends(rate_limit_by_user("chat_send", limit=20, window_seconds=60))],
)
async def send_chat_message(
    data: ChatRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mcp_token = create_mcp_access_token(user.id)
    try:
        return await run_agent_turn(
            db=db,
            user_id=user.id,
            user_token=mcp_token,
            user_message=data.message.strip(),
            session_id=data.session_id,
        )
    except APIConnectionError:
        logger.warning("LLM provider connection error in /api/chat", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI assistant is temporarily unavailable. Please try again shortly.",
        )
    except RateLimitError:
        logger.warning("LLM provider rate limit reached in /api/chat", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="The AI assistant is currently busy. Please wait a moment and try again.",
        )
    except APIError:
        logger.warning("LLM provider API error in /api/chat", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI assistant encountered an upstream error. Please try again.",
        )
    except RuntimeError:
        logger.warning("Runtime error in /api/chat", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI assistant is temporarily unavailable. Please try again shortly.",
        )
    except ValueError:
        logger.warning("Validation/value error in /api/chat", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not process the chat request. Please check your message and try again.",
        )


@router.get("/sessions")
def list_sessions(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(
            ChatMessage.session_id,
            func.min(ChatMessage.created_at).label("started_at"),
            func.max(ChatMessage.created_at).label("last_message_at"),
            func.count(ChatMessage.id).label("message_count"),
        )
        .filter(ChatMessage.user_id == user.id)
        .group_by(ChatMessage.session_id)
        .order_by(func.max(ChatMessage.created_at).desc())
        .limit(20)
        .all()
    )
    return {
        "sessions": [
            {
                "session_id": row.session_id,
                "started_at": row.started_at.isoformat() if row.started_at else None,
                "last_message_at": (
                    row.last_message_at.isoformat() if row.last_message_at else None
                ),
                "message_count": row.message_count,
            }
            for row in rows
        ]
    }


@router.get("/sessions/{session_id}")
def get_session_history(
    session_id: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.user_id == user.id,
            ChatMessage.session_id == session_id.strip(),
        )
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return {
        "session_id": session_id.strip(),
        "messages": [
            {
                "id": row.id,
                "role": row.role,
                "content": row.content,
                "tool_traces": row.tool_traces or [],
                "metadata": {
                    "pending_confirmation": (
                        row.metadata_json.get("pending_confirmation")
                        if isinstance(row.metadata_json, dict)
                        else None
                    ),
                    "order_placed": (
                        bool(row.metadata_json.get("order_placed"))
                        if isinstance(row.metadata_json, dict)
                        else False
                    ),
                },
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ],
    }


@router.delete("/sessions/{session_id}")
def delete_session(
    session_id: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deleted = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.user_id == user.id,
            ChatMessage.session_id == session_id.strip(),
        )
        .delete()
    )
    db.commit()
    return {"success": True, "deleted_messages": deleted}
