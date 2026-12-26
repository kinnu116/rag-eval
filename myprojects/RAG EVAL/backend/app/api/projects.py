import shutil
from pathlib import Path
from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.models.project import Project
from backend.app.models.analysis import ProjectAnalysis
from backend.app.schemas.project import ProjectCreate, ProjectUpdate, ProjectResponse
from backend.app.services.zip_service import safe_extract_zip, ZipSecurityError
from backend.app.services.analyzer.static_analyzer import static_analyzer

router = APIRouter(prefix="/projects", tags=["projects"])

@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(data: ProjectCreate, db: Session = Depends(get_db)):
    project = Project(
        name=data.name.strip(),
        description=data.description.strip() if data.description else None,
        status="created"
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project

@router.get("", response_model=List[ProjectResponse])
def list_projects(db: Session = Depends(get_db)):
    return db.query(Project).filter(Project.is_archived == False).order_by(Project.created_at.desc()).all()

@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: str, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id, Project.is_archived == False).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project

@router.delete("/{project_id}", status_code=status.HTTP_200_OK)
def archive_project(project_id: str, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id, Project.is_archived == False).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    project.is_archived = True
    project.status = "archived"
    db.commit()
    return {"message": "Project archived successfully", "project_id": project_id}

@router.post("/{project_id}/upload", response_model=ProjectResponse)
def upload_project_zip(
    project_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(Project.id == project_id, Project.is_archived == False).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    if not file.filename.lower().endswith(".zip"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format. Only .zip archives are supported."
        )

    # Prepare storage paths
    storage_root = Path(settings.STORAGE_DIR).resolve()
    uploads_dir = storage_root / "uploads"
    extracted_dir = storage_root / "extracted" / project_id
    uploads_dir.mkdir(parents=True, exist_ok=True)
    extracted_dir.mkdir(parents=True, exist_ok=True)

    archive_path = uploads_dir / f"{project_id}.zip"

    # Save uploaded archive stream while enforcing upload size limit
    max_upload_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    total_uploaded = 0

    try:
        with open(archive_path, "wb") as f_out:
            while chunk := file.file.read(1024 * 64):
                total_uploaded += len(chunk)
                if total_uploaded > max_upload_bytes:
                    f_out.close()
                    archive_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Upload exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB."
                    )
                f_out.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save uploaded file: {str(e)}"
        )

    # Clean existing extracted contents if re-uploading
    if extracted_dir.exists():
        shutil.rmtree(extracted_dir, ignore_errors=True)
    extracted_dir.mkdir(parents=True, exist_ok=True)

    # Unpack safely
    try:
        project.status = "extracting"
        db.commit()

        safe_extract_zip(archive_path, extracted_dir)

    except ZipSecurityError as e:
        project.status = "failed"
        db.commit()
        raise e
    except Exception as e:
        project.status = "failed"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to safely unpack ZIP archive: {str(e)}"
        )

    # Run Static Architecture Analysis
    try:
        project.status = "analyzing"
        db.commit()

        analysis_result = static_analyzer.analyze_project(extracted_dir)

        # Upsert ProjectAnalysis
        existing_analysis = db.query(ProjectAnalysis).filter(ProjectAnalysis.project_id == project_id).first()
        if existing_analysis:
            for k, v in analysis_result.items():
                setattr(existing_analysis, k, v)
        else:
            new_analysis = ProjectAnalysis(
                project_id=project_id,
                **analysis_result
            )
            db.add(new_analysis)

        project.source_archive_path = str(archive_path)
        project.extracted_path = str(extracted_dir)
        project.status = "ready"
        db.commit()
        db.refresh(project)

        return project

    except Exception as e:
        project.status = "failed"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Static analysis failed: {str(e)}"
        )
