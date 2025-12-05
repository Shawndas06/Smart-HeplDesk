from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum

class UserRole(str, Enum):
    EMPLOYEE = "employee"
    DISPATCHER = "dispatcher"
    EXECUTOR = "executor"
    ADMIN = "admin"

class UserStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    BLOCKED = "blocked"

class NotificationSettings(BaseModel):
    telegram: bool = True
    email: bool = False
    working_hours: str = "09:00-18:00"

class User(BaseModel):
    id: str = Field(..., description="User ID")
    username: str = Field(..., description="Username")
    email: str = Field(..., description="Email address")
    full_name: str = Field(..., description="Full name")
    phone: Optional[str] = Field(None, description="Phone number")
    role: UserRole = Field(UserRole.EMPLOYEE, description="User role")
    department: Optional[str] = Field(None, description="Department")
    telegram_chat_id: Optional[str] = Field(None, description="Telegram chat ID")
    status: UserStatus = Field(UserStatus.ACTIVE, description="User status")
    notification_settings: NotificationSettings = Field(default_factory=NotificationSettings)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    last_login: Optional[datetime] = None

class UserCreate(BaseModel):
    username: str
    email: str
    full_name: str
    phone: Optional[str] = None
    role: UserRole = UserRole.EMPLOYEE
    department: Optional[str] = None
    telegram_chat_id: Optional[str] = None

class UserUpdate(BaseModel):
    email: Optional[str] = None
    full_name: Optional[str] = None
    phone: Optional[str] = None
    role: Optional[UserRole] = None
    department: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    status: Optional[UserStatus] = None
    notification_settings: Optional[NotificationSettings] = None

class UserOut(BaseModel):
    id: str
    username: str
    email: str
    full_name: str
    phone: Optional[str]
    role: UserRole
    department: Optional[str]
    telegram_chat_id: Optional[str]
    status: UserStatus
    notification_settings: NotificationSettings = Field(default_factory=NotificationSettings)
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime]

    class Config:
        from_attributes = True

