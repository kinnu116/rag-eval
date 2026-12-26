from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.dataset import Dataset, DatasetVersion, TestCase, VALID_CATEGORIES
from backend.app.schemas.dataset import (
    DatasetCreate, DatasetResponse, DatasetDetailResponse,
    DatasetVersionCreate, DatasetVersionResponse,
    TestCaseCreate, TestCaseUpdate, TestCaseResponse
)

router = APIRouter(tags=["datasets"])


def _build_dataset_response(ds: Dataset, db: Session) -> DatasetResponse:
    """Build a DatasetResponse with computed counts."""
    tc_all = db.query(TestCase).filter(TestCase.dataset_id == ds.id).count()
    tc_active = db.query(TestCase).filter(TestCase.dataset_id == ds.id, TestCase.is_active == True).count()
    ver_count = db.query(DatasetVersion).filter(DatasetVersion.dataset_id == ds.id).count()
    return DatasetResponse(
        id=ds.id,
        name=ds.name,
        description=ds.description,
        is_archived=ds.is_archived,
        test_case_count=tc_all,
        active_count=tc_active,
        versions_count=ver_count,
        created_at=ds.created_at,
        updated_at=ds.updated_at,
    )


# ---------- Datasets ----------

@router.post("/datasets", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
def create_dataset(data: DatasetCreate, db: Session = Depends(get_db)):
    ds = Dataset(name=data.name.strip(), description=data.description)
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return _build_dataset_response(ds, db)


@router.get("/datasets", response_model=List[DatasetResponse])
def list_datasets(db: Session = Depends(get_db)):
    datasets = db.query(Dataset).filter(Dataset.is_archived == False).order_by(Dataset.created_at.desc()).all()
    return [_build_dataset_response(ds, db) for ds in datasets]


@router.get("/datasets/{dataset_id}", response_model=DatasetDetailResponse)
def get_dataset(dataset_id: str, db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.is_archived == False).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")
    base = _build_dataset_response(ds, db)
    tcs = db.query(TestCase).filter(TestCase.dataset_id == dataset_id).order_by(TestCase.created_at.asc()).all()
    return DatasetDetailResponse(
        **base.model_dump(),
        test_cases=[TestCaseResponse.model_validate(tc) for tc in tcs]
    )


# ---------- Dataset Versions ----------

@router.post("/datasets/{dataset_id}/versions", response_model=DatasetVersionResponse, status_code=status.HTTP_201_CREATED)
def create_dataset_version(dataset_id: str, data: DatasetVersionCreate, db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.is_archived == False).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Count existing versions to get next number
    existing_count = db.query(DatasetVersion).filter(DatasetVersion.dataset_id == dataset_id).count()
    next_version = existing_count + 1

    # Snapshot ALL active test cases at this moment (immutable)
    active_cases = db.query(TestCase).filter(
        TestCase.dataset_id == dataset_id,
        TestCase.is_active == True
    ).order_by(TestCase.created_at.asc()).all()

    if not active_cases:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create a version with zero active test cases. Add test cases first."
        )

    snapshot = [
        {
            "id": tc.id,
            "question": tc.question,
            "reference_answer": tc.reference_answer,
            "category": tc.category,
        }
        for tc in active_cases
    ]

    version = DatasetVersion(
        dataset_id=dataset_id,
        version_number=next_version,
        name=data.name,
        description=data.description,
        snapshot_json=snapshot,
    )
    db.add(version)
    db.commit()
    db.refresh(version)

    return DatasetVersionResponse(
        id=version.id,
        dataset_id=version.dataset_id,
        version_number=version.version_number,
        name=version.name,
        description=version.description,
        is_immutable=version.is_immutable,
        snapshot_json=version.snapshot_json,
        test_case_count=len(version.snapshot_json),
        created_at=version.created_at,
    )


@router.get("/datasets/{dataset_id}/versions", response_model=List[DatasetVersionResponse])
def list_dataset_versions(dataset_id: str, db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")
    versions = db.query(DatasetVersion).filter(DatasetVersion.dataset_id == dataset_id).order_by(DatasetVersion.version_number.desc()).all()
    return [
        DatasetVersionResponse(
            id=v.id,
            dataset_id=v.dataset_id,
            version_number=v.version_number,
            name=v.name,
            description=v.description,
            is_immutable=v.is_immutable,
            snapshot_json=v.snapshot_json,
            test_case_count=len(v.snapshot_json),
            created_at=v.created_at,
        )
        for v in versions
    ]


# ---------- Test Cases ----------

@router.post("/datasets/{dataset_id}/test-cases", response_model=TestCaseResponse, status_code=status.HTTP_201_CREATED)
def create_test_case(dataset_id: str, data: TestCaseCreate, db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.is_archived == False).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")

    tc = TestCase(
        dataset_id=dataset_id,
        question=data.question.strip(),
        reference_answer=data.reference_answer.strip() if data.reference_answer else None,
        category=data.category,
        is_active=data.is_active,
    )
    db.add(tc)
    db.commit()
    db.refresh(tc)
    return TestCaseResponse.model_validate(tc)


@router.get("/datasets/{dataset_id}/test-cases", response_model=List[TestCaseResponse])
def list_test_cases(dataset_id: str, db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")
    tcs = db.query(TestCase).filter(TestCase.dataset_id == dataset_id).order_by(TestCase.created_at.asc()).all()
    return [TestCaseResponse.model_validate(tc) for tc in tcs]


@router.put("/test-cases/{test_case_id}", response_model=TestCaseResponse)
def update_test_case(test_case_id: str, data: TestCaseUpdate, db: Session = Depends(get_db)):
    tc = db.query(TestCase).filter(TestCase.id == test_case_id).first()
    if not tc:
        raise HTTPException(status_code=404, detail="Test case not found")

    if data.question is not None:
        tc.question = data.question.strip()
    if data.reference_answer is not None:
        tc.reference_answer = data.reference_answer.strip() if data.reference_answer.strip() else None
    if data.category is not None:
        tc.category = data.category
    if data.is_active is not None:
        tc.is_active = data.is_active

    db.commit()
    db.refresh(tc)
    return TestCaseResponse.model_validate(tc)


@router.delete("/test-cases/{test_case_id}", status_code=status.HTTP_200_OK)
def delete_test_case(test_case_id: str, db: Session = Depends(get_db)):
    tc = db.query(TestCase).filter(TestCase.id == test_case_id).first()
    if not tc:
        raise HTTPException(status_code=404, detail="Test case not found")
    db.delete(tc)
    db.commit()
    return {"message": "Test case deleted", "id": test_case_id}
