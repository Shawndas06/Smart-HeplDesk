from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from .models import LocationCreate, LocationUpdate, LocationOut, LocationType, LocationSearchResult, LocationTree
from .crud import location_crud
from .dependencies import verify_internal_token

router = APIRouter()

@router.post("/", response_model=LocationOut)
async def create_location(location: LocationCreate, current_user: dict = Depends(verify_internal_token)):
    return await location_crud.create_location(location)

@router.get("/{location_id}", response_model=LocationOut)
async def get_location(location_id: str, current_user: dict = Depends(verify_internal_token)):
    location = await location_crud.get_location_by_id(location_id)
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    return location

@router.get("/", response_model=List[LocationOut])
async def get_locations(
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    location_type: Optional[LocationType] = Query(None),
    parent_id: Optional[str] = Query(None),
    is_active: bool = Query(True),
    current_user: dict = Depends(verify_internal_token)
):
    return await location_crud.get_locations(skip, limit, location_type, parent_id, is_active)

@router.get("/search/{query}", response_model=List[LocationSearchResult])
async def search_locations(
    query: str,
    limit: int = Query(10, ge=1, le=50),
    current_user: dict = Depends(verify_internal_token)
):
    return await location_crud.search_locations(query, limit)

@router.get("/tree/", response_model=List[LocationTree])
async def get_location_tree(
    parent_id: Optional[str] = Query(None),
    current_user: dict = Depends(verify_internal_token)
):
    return await location_crud.get_location_tree(parent_id)

@router.get("/{location_id}/children", response_model=List[LocationOut])
async def get_location_children(
    location_id: str,
    current_user: dict = Depends(verify_internal_token)
):
    children = await location_crud.get_children(location_id)
    return children

@router.put("/{location_id}", response_model=LocationOut)
async def update_location(
    location_id: str, 
    location_update: LocationUpdate, 
    current_user: dict = Depends(verify_internal_token)
):
    location = await location_crud.update_location(location_id, location_update)
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    return location

@router.delete("/{location_id}")
async def delete_location(location_id: str, current_user: dict = Depends(verify_internal_token)):
    success = await location_crud.delete_location(location_id)
    if not success:
        raise HTTPException(status_code=404, detail="Location not found")
    return {"message": "Location deleted successfully"}
