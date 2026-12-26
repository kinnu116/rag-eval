from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.project import Project
from backend.app.models.analysis import ProjectAnalysis
from backend.app.schemas.analysis import ProjectAnalysisResponse

router = APIRouter(prefix="/projects", tags=["analysis"])

@router.get("/{project_id}/analysis", response_model=ProjectAnalysisResponse)
def get_project_analysis(project_id: str, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id, Project.is_archived == False).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    analysis = db.query(ProjectAnalysis).filter(ProjectAnalysis.project_id == project_id).first()
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis not found. Upload a ZIP archive to analyze this project."
        )

    return analysis
