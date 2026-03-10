from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, Text, JSON, Float, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.core.types import GUID, generate_uuid


class Analysis(Base):
    __tablename__ = "analyses"
    __table_args__ = (
        Index("ix_analyses_workspace_id", "workspace_id"),
        Index("ix_analyses_dataset_id", "dataset_id"),
    )

    id = Column(GUID(), primary_key=True, default=generate_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False)
    dataset_id = Column(GUID(), ForeignKey("datasets.id"), nullable=False)

    analysis_type = Column(String(100), nullable=False)
    status = Column(String(50), default="pending")
    parameters = Column(JSON, nullable=True)

    results = Column(JSON, nullable=True)
    visualizations = Column(JSON, nullable=True)
    narrative = Column(Text, nullable=True)
    recommendations = Column(JSON, nullable=True)
    confidence_score = Column(Float, nullable=True)

    model_type = Column(String(100), nullable=True)
    model_metrics = Column(JSON, nullable=True)
    feature_importance = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    workspace = relationship("Workspace", back_populates="analyses")
