import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.app.core.database import Base

def generate_uuid() -> str:
    return str(uuid.uuid4())

def get_utc_now() -> datetime:
    return datetime.now(timezone.utc)

class ProjectAnalysis(Base):
    __tablename__ = "project_analyses"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, unique=True)
    compatibility = Column(String(50), default="needs_config", nullable=False)
    language = Column(String(50), default="unknown", nullable=False)
    framework = Column(String(50), default="unknown", nullable=False)
    entry_point = Column(String(500), nullable=True)
    llm_provider = Column(String(100), default="not detected", nullable=False)
    embedding_model = Column(String(100), default="not detected", nullable=False)
    vector_db = Column(String(100), default="not detected", nullable=False)
    chunking_strategy = Column(String(100), default="not detected", nullable=False)
    reranker = Column(String(100), default="not detected", nullable=False)
    report_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime, default=get_utc_now, nullable=False)

    project = relationship("Project", back_populates="analysis")
