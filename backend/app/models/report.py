from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, Text, JSON, ForeignKey
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.core.types import GUID, generate_uuid


class Report(Base):
    __tablename__ = "reports"

    id = Column(GUID(), primary_key=True, default=generate_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False)
    analysis_id = Column(GUID(), ForeignKey("analyses.id"), nullable=True)

    title = Column(String(500), nullable=False)
    report_type = Column(String(50), default="full")
    format = Column(String(20), default="pdf")

    executive_summary = Column(Text, nullable=True)
    context_scope = Column(Text, nullable=True)
    descriptive_analysis = Column(Text, nullable=True)
    deep_analysis = Column(Text, nullable=True)
    insights_anomalies = Column(Text, nullable=True)
    recommendations = Column(JSON, nullable=True)
    limitations = Column(Text, nullable=True)
    appendix = Column(JSON, nullable=True)

    file_path = Column(String(500), nullable=True)
    status = Column(String(50), default="pending")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    workspace = relationship("Workspace", back_populates="reports")
