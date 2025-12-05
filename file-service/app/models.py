from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum

class FileType(str, Enum):
    IMAGE = "image"
    DOCUMENT = "document"
    ARCHIVE = "archive"
    OTHER = "other"

class FileAccess(str, Enum):
    PUBLIC = "public"
    PRIVATE = "private"
    PROTECTED = "protected"

class File(BaseModel):
    id: str = Field(..., description="File ID")
    filename: str = Field(..., description="Original filename")
    content_type: str = Field(..., description="MIME type")
    size: int = Field(..., description="File size in bytes")
    file_type: FileType = Field(..., description="File type category")
    access: FileAccess = Field(FileAccess.PRIVATE, description="File access level")
    bucket: str = Field(..., description="S3 bucket name")
    object_key: str = Field(..., description="S3 object key")
    uploaded_by: str = Field(..., description="User ID who uploaded")
    task_id: Optional[str] = Field(None, description="Associated task ID")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    is_active: bool = Field(True, description="Is file active")
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

class FileUpload(BaseModel):
    filename: str
    content_type: str
    size: int
    file_type: FileType
    access: FileAccess = FileAccess.PRIVATE
    task_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

class FileOut(BaseModel):
    id: str
    filename: str
    content_type: str
    size: int
    file_type: FileType
    access: FileAccess
    bucket: str
    object_key: str
    uploaded_by: str
    task_id: Optional[str]
    metadata: Dict[str, Any]
    is_active: bool
    created_at: datetime
    updated_at: datetime
    download_url: Optional[str] = None

    class Config:
        from_attributes = True

class FileDownload(BaseModel):
    download_url: str
    expires_in: int  # seconds

