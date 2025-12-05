from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
from enum import Enum
import uuid

class Status(str, Enum):
    NEW = "new"           # Новая
    ASSIGNED = "assigned" # Назначена
    IN_PROGRESS = "in_progress"  # В работе
    RESOLVED = "resolved" # Выполнена
    CLOSED = "closed"     # Закрыта
    REJECTED = "rejected" # Отклонена

class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class Task(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    category: str
    location_id: str
    priority: Priority = Priority.MEDIUM
    status: Status = Status.NEW
    created_by: str
    assigned_to: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    due_date: Optional[datetime] = None
    rating: Optional[int] = None
    rating_comment: Optional[str] = None
    attachments: list[str] = Field(default_factory=list)  # Список ID файлов
    history: list[dict] = Field(default_factory=list)     # История изменений
    # SLA поля
    sla_hours: Optional[int] = None  # SLA в часах для категории
    assigned_at: Optional[datetime] = None  # Время назначения
    started_at: Optional[datetime] = None  # Время начала работы
    completed_at: Optional[datetime] = None  # Время завершения
    rejected_at: Optional[datetime] = None  # Время отклонения