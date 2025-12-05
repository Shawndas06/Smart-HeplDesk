from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Dict, Any

class NotificationBase(BaseModel):
    user_id: str
    message: str
    channel: str

class NotificationCreate(NotificationBase):
    pass

class NotificationOut(NotificationBase):
    id: str
    sent: bool
    created_at: datetime
    sent_at: datetime = None

    class Config:
        orm_mode = True

class NotificationTemplate(BaseModel):
    id: str
    event_type: str
    channel: str
    subject: str
    message_template: str
    variables: Dict[str, str] = {}
    is_active: bool = True
    created_at: datetime
    updated_at: datetime

class NotificationTemplateCreate(BaseModel):
    event_type: str
    channel: str
    subject: str
    message_template: str
    variables: Dict[str, str] = {}

class TaskNotificationEvent(BaseModel):
    event_type: str
    task_data: Dict[str, Any]
    user_id: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3