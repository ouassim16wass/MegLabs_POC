from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.chat import ChatSession, ChatMessage
from app.agents.orchestrator import OrchestratorAgent

router = APIRouter()


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    workspace_id: str
    message: str
    dataset_ids: Optional[list[str]] = None
    confirm_action: Optional[bool] = False


@router.post("/send")
async def send_message(body: ChatRequest, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    # Get or create session
    if body.session_id:
        session = await db.get(ChatSession, body.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")
    else:
        session = ChatSession(
            workspace_id=body.workspace_id,
            user_id=user["id"],
            title=body.message[:100],
            context={"dataset_ids": body.dataset_ids or []},
        )
        db.add(session)
        await db.flush()

    # Save user message
    user_msg = ChatMessage(session_id=session.id, role="user", content=body.message)
    db.add(user_msg)
    await db.flush()

    # Get conversation history
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at)
    )
    history = result.scalars().all()

    # Run orchestrator agent
    orchestrator = OrchestratorAgent()
    response = await orchestrator.process(
        message=body.message,
        workspace_id=body.workspace_id,
        dataset_ids=body.dataset_ids or session.context.get("dataset_ids", []),
        history=[{"role": m.role, "content": m.content} for m in history[:-1]],  # exclude current message
        confirm_action=body.confirm_action or False,
    )

    # Save assistant response
    assistant_msg = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=response["content"],
        sql_query=response.get("sql_query"),
        python_code=response.get("python_code"),
        visualizations=response.get("visualizations"),
        agent_trace=response.get("agent_trace"),
    )
    db.add(assistant_msg)

    return {
        "session_id": str(session.id),
        "message": {
            "content": response["content"],
            "sql_query": response.get("sql_query"),
            "python_code": response.get("python_code"),
            "visualizations": response.get("visualizations"),
            "suggestions": response.get("suggestions"),
            "pending_action": response.get("pending_action"),
            "agent_trace": response.get("agent_trace"),
        },
    }


@router.get("/sessions/{workspace_id}")
async def list_sessions(workspace_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.workspace_id == workspace_id, ChatSession.user_id == user["id"])
        .order_by(ChatSession.updated_at.desc())
    )
    sessions = result.scalars().all()
    return [
        {"id": str(s.id), "title": s.title, "created_at": s.created_at.isoformat()}
        for s in sessions
    ]


@router.get("/sessions/{session_id}/messages")
async def get_messages(session_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at)
    )
    messages = result.scalars().all()
    return [
        {
            "id": str(m.id),
            "role": m.role,
            "content": m.content,
            "sql_query": m.sql_query,
            "visualizations": m.visualizations,
            "created_at": m.created_at.isoformat(),
        }
        for m in messages
    ]
