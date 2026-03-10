from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, Integer, Text, JSON, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.core.types import GUID, generate_uuid


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (
        Index("ix_datasets_workspace_id", "workspace_id"),
        UniqueConstraint("workspace_id", "name", name="uq_dataset_workspace_name"),
    )

    id = Column(GUID(), primary_key=True, default=generate_uuid)
    workspace_id = Column(GUID(), ForeignKey("workspaces.id"), nullable=False)
    name = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_type = Column(String(50), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    row_count = Column(Integer, nullable=True)
    column_count = Column(Integer, nullable=True)

    column_types = Column(JSON, nullable=True)
    profiling_summary = Column(JSON, nullable=True)
    quality_score = Column(JSON, nullable=True)
    natural_summary = Column(Text, nullable=True)

    upload_status = Column(String(50), default="pending")

    # Persisted analysis & dashboard state
    ai_analysis = Column(JSON, nullable=True)
    bi_dashboard_data = Column(JSON, nullable=True)
    last_report = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    workspace = relationship("Workspace", back_populates="datasets")
