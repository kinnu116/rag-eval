import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Boolean, Integer, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def get_utc_now() -> datetime:
    return datetime.now(timezone.utc)


# Allowed lifecycle states for a RAG subprocess
RAG_PROCESS_STATES = {
    "preparing",   # installing venv / pip installing
    "starting",    # process was launched, waiting for health check to pass
    "ready",       # health check passed - can accept queries
    "stopping",    # SIGTERM was sent, waiting for process to exit
    "stopped",     # process has exited cleanly
    "failed",      # process failed to start or crashed unexpectedly
    "timeout",     # health check / boot timed out
}

class RagProcess(Base):
    """
    Tracks the lifecycle of an uploaded RAG project running as a subprocess.

    RAGLens NEVER imports the uploaded Python code.
    It only communicates with it via HTTP (via the adapter).
    """
    __tablename__ = "rag_processes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, unique=True)

    # --- Lifecycle state ---
    state = Column(String(20), default="preparing", nullable=False)
    pid = Column(Integer, nullable=True)        # OS process id (null until launched)
    port = Column(Integer, nullable=True)       # bound port (null until allocated)

    # --- Paths on disk ---
    extracted_path = Column(Text, nullable=True)    # where the ZIP was extracted
    venv_path = Column(Text, nullable=True)         # isolated venv for the RAG
    log_path = Column(Text, nullable=True)          # stdout+stderr captured here

    # --- Diagnostics ---
    error_message = Column(Text, nullable=True)     # human-readable error if failed
    install_log = Column(Text, nullable=True)       # pip install output (truncated)

    # --- Timing ---
    started_at = Column(DateTime, nullable=True)
    ready_at = Column(DateTime, nullable=True)
    stopped_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=get_utc_now, nullable=False)
    updated_at = Column(DateTime, default=get_utc_now, onupdate=get_utc_now, nullable=False)

    project = relationship("Project", back_populates="rag_process")
