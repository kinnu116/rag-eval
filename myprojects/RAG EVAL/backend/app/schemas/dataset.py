from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator
from backend.app.models.dataset import VALID_CATEGORIES

class TestCaseCreate(BaseModel):
    question: str = Field(..., min_length=1, description="Evaluation question string")
    reference_answer: Optional[str] = Field(None, description="Optional ground-truth reference answer")
    category: str = Field("factual", description="Test category")
    is_active: bool = True

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: str) -> str:
        cat = v.strip().lower()
        if cat not in VALID_CATEGORIES:
            raise ValueError(f"Invalid category '{v}'. Allowed: {sorted(list(VALID_CATEGORIES))}")
        return cat

class TestCaseUpdate(BaseModel):
    question: Optional[str] = Field(None, min_length=1)
    reference_answer: Optional[str] = None
    category: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cat = v.strip().lower()
        if cat not in VALID_CATEGORIES:
            raise ValueError(f"Invalid category '{v}'. Allowed: {sorted(list(VALID_CATEGORIES))}")
        return cat

class TestCaseResponse(BaseModel):
    id: str
    dataset_id: str
    question: str
    reference_answer: Optional[str] = None
    category: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class DatasetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Dataset name")
    description: Optional[str] = Field(None, max_length=2000, description="Dataset description")

class DatasetUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None

class DatasetResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    is_archived: bool
    test_case_count: int = 0
    active_count: int = 0
    versions_count: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class DatasetDetailResponse(DatasetResponse):
    test_cases: List[TestCaseResponse] = Field(default_factory=list)

class DatasetVersionCreate(BaseModel):
    name: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None

class DatasetVersionResponse(BaseModel):
    id: str
    dataset_id: str
    version_number: int
    name: Optional[str] = None
    description: Optional[str] = None
    is_immutable: bool
    snapshot_json: List[Dict[str, Any]] = Field(default_factory=list)
    test_case_count: int = 0
    created_at: datetime

    class Config:
        from_attributes = True
