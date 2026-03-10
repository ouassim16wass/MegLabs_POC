from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, Text, JSON, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.core.types import GUID, generate_uuid


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    __table_args__ = (
        Index("ix_chat_sessions_workspace_id", "workspace_id"),
        Index("ix_chat_sessions_user_id", "user_id"),
    )

    id = Column(GUID(), primary_key=True, default=generate_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False)
    user_id = Column(String, nullable=False)
    title = Column(String(255), nullable=True)
    context = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    workspace = relationship("Workspace", back_populates="chat_sessions")
    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan", order_by="ChatMessage.created_at")


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        Index("ix_chat_messages_session_id", "session_id"),
    )

    id = Column(GUID(), primary_key=True, default=generate_uuid)
    session_id = Column(GUID(), ForeignKey("chat_sessions.id"), nullable=False)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)

    sql_query = Column(Text, nullable=True)
    python_code = Column(Text, nullable=True)
    visualizations = Column(JSON, nullable=True)
    analysis_id = Column(GUID(), ForeignKey("analyses.id"), nullable=True)

    agent_trace = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    session = relationship("ChatSession", back_populates="messages")
