from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from .models import Status, Priority

class TaskBase(BaseModel):
    title: str
    description: str
    category: str
    location_id: str
    priority: Priority = Priority.MEDIUM

class TaskCreate(TaskBase):
    pass

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    location_id: Optional[str] = None
    priority: Optional[Priority] = None

class TaskAssign(BaseModel):
    assigned_to: str

class TaskRating(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = None

class TaskEventOut(BaseModel):
    timestamp: datetime
    user_id: str
    action: str
    from_state: Optional[str] = None
    to_state: Optional[str] = None
    comment: Optional[str] = None

class TaskOut(TaskBase):
    id: str
    status: Status
    created_by: str
    assigned_to: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    due_date: Optional[datetime] = None
    history: List[TaskEventOut] = []
    rating: Optional[int] = None
    rating_comment: Optional[str] = None
    attachments: List[str] = []

    class Config:
        orm_mode = True