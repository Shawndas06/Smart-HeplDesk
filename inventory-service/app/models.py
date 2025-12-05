from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum

class LocationType(str, Enum):
    CAMPUS = "campus"
    BUILDING = "building"
    FLOOR = "floor"
    ROOM = "room"
    AREA = "area"

class Location(BaseModel):
    id: str = Field(..., description="Location ID")
    name: str = Field(..., description="Location name")
    type: LocationType = Field(..., description="Location type")
    parent_id: Optional[str] = Field(None, description="Parent location ID")
    full_path: str = Field(..., description="Full hierarchical path")
    capacity: Optional[int] = Field(None, description="Capacity (for rooms)")
    equipment: List[str] = Field(default_factory=list, description="Available equipment")
    description: Optional[str] = Field(None, description="Location description")
    is_active: bool = Field(True, description="Is location active")
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

class LocationCreate(BaseModel):
    name: str
    type: LocationType
    parent_id: Optional[str] = None
    capacity: Optional[int] = None
    equipment: List[str] = Field(default_factory=list)
    description: Optional[str] = None

class LocationUpdate(BaseModel):
    name: Optional[str] = None
    capacity: Optional[int] = None
    equipment: Optional[List[str]] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None

class LocationOut(BaseModel):
    id: str
    name: str
    type: LocationType
    parent_id: Optional[str]
    full_path: str
    capacity: Optional[int]
    equipment: List[str]
    description: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class LocationSearchResult(BaseModel):
    id: str
    name: str
    type: LocationType
    full_path: str
    is_active: bool

class LocationTree(BaseModel):
    location: LocationOut
    children: List['LocationTree'] = Field(default_factory=list)

    class Config:
        from_attributes = True

