import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Boolean, Integer, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.app.core.database import Base

def generate_uuid() -> str:
    return str(uuid.uuid4())

def get_utc_now() -> datetime:
    return datetime.now(timezone.utc)

class RagAdapter(Base):
    __tablename__ = "rag_adapters"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, unique=True)
    adapter_type = Column(String(50), default="http_post", nullable=False)
    endpoint = Column(String(500), nullable=False)
    http_method = Column(String(10), default="POST", nullable=False)
    request_schema = Column(JSON, nullable=False, default=lambda: {"question_key": "question"})
    response_mapping = Column(JSON, nullable=False, default=lambda: {"answer_path": "answer", "contexts_path": "contexts"})
    headers = Column(JSON, nullable=False, default=dict)
    timeout_seconds = Column(Integer, default=30, nullable=False)
    is_configured = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=get_utc_now, nullable=False)
    updated_at = Column(DateTime, default=get_utc_now, onupdate=get_utc_now, nullable=False)

    project = relationship("Project", back_populates="adapter")
