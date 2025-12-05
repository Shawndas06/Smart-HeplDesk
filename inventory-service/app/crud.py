from typing import List, Optional, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase
import redis.asyncio as redis
from .models import LocationCreate, LocationUpdate, LocationOut, LocationType, LocationSearchResult, LocationTree
from .database import locations_collection, redis_client
from datetime import datetime
from bson import ObjectId
import json

class LocationCRUD:
    def __init__(self, db: AsyncIOMotorDatabase, redis: redis.Redis):
        self.db = db
        self.redis = redis
        self.collection = locations_collection

    async def create_location(self, location_data: LocationCreate) -> LocationOut:
        location_dict = location_data.dict()
        location_dict["is_active"] = True
        location_dict["created_at"] = datetime.now()
        location_dict["updated_at"] = datetime.now()
        
        location_dict["full_path"] = await self._build_full_path(location_dict["parent_id"], location_dict["name"])
        
        result = await self.collection.insert_one(location_dict)
        location_dict["id"] = str(result.inserted_id)
        
        await self._cache_location(location_dict["id"], location_dict)
        
        return LocationOut(**location_dict)

    async def get_location_by_id(self, location_id: str) -> Optional[LocationOut]:
        cached_location = await self._get_cached_location(location_id)
        if cached_location:
            return LocationOut(**cached_location)
        
        # Support both string and ObjectId stored _id
        query_id = ObjectId(location_id) if ObjectId.is_valid(location_id) else location_id
        location_doc = await self.collection.find_one({"_id": query_id})
        if not location_doc:
            return None
        
        location_dict = self._convert_doc_to_dict(location_doc)
        
        await self._cache_location(location_id, location_dict)
        
        return LocationOut(**location_dict)

    async def get_locations(
        self, 
        skip: int = 0, 
        limit: int = 25, 
        location_type: Optional[LocationType] = None,
        parent_id: Optional[str] = None,
        is_active: bool = True
    ) -> List[LocationOut]:
        filter_dict = {"is_active": is_active}
        if location_type:
            filter_dict["type"] = location_type.value
        if parent_id:
            filter_dict["parent_id"] = parent_id
        
        cursor = self.collection.find(filter_dict).skip(skip).limit(limit)
        locations = []
        async for doc in cursor:
            location_dict = self._convert_doc_to_dict(doc)
            locations.append(LocationOut(**location_dict))
        
        return locations

    async def search_locations(self, query: str, limit: int = 10) -> List[LocationSearchResult]:
        search_filter = {
            "$or": [
                {"name": {"$regex": query, "$options": "i"}},
                {"full_path": {"$regex": query, "$options": "i"}}
            ],
            "is_active": True
        }
        
        cursor = self.collection.find(search_filter).limit(limit)
        results = []
        async for doc in cursor:
            results.append(LocationSearchResult(
                id=str(doc["_id"]),
                name=doc["name"],
                type=doc["type"],
                full_path=doc["full_path"],
                is_active=doc["is_active"]
            ))
        
        return results

    async def get_location_tree(self, parent_id: Optional[str] = None) -> List[LocationTree]:
        filter_dict = {"is_active": True}
        if parent_id:
            filter_dict["parent_id"] = parent_id
        else:
            filter_dict["parent_id"] = None
        
        cursor = self.collection.find(filter_dict).sort("name", 1)
        locations = []
        async for doc in cursor:
            location_dict = self._convert_doc_to_dict(doc)
            location_out = LocationOut(**location_dict)
            
            children = await self.get_location_tree(str(doc["_id"]))
            
            locations.append(LocationTree(
                location=location_out,
                children=children
            ))
        
        return locations

    async def get_children(self, parent_id: str) -> List[LocationOut]:
        cursor = self.collection.find({"parent_id": parent_id, "is_active": True}).sort("name", 1)
        children = []
        async for doc in cursor:
            location_dict = self._convert_doc_to_dict(doc)
            children.append(LocationOut(**location_dict))
        
        return children

    async def update_location(self, location_id: str, location_update: LocationUpdate) -> Optional[LocationOut]:
        update_data = location_update.dict(exclude_unset=True)
        if not update_data:
            return await self.get_location_by_id(location_id)
        
        update_data["updated_at"] = datetime.now()
        
        query_id = ObjectId(location_id) if ObjectId.is_valid(location_id) else location_id
        result = await self.collection.update_one(
            {"_id": query_id},
            {"$set": update_data}
        )
        # Если по ObjectId не найдено, пробуем строковый _id (случаи, когда _id сохранен строкой)
        if result.matched_count == 0 and ObjectId.is_valid(location_id):
            result = await self.collection.update_one(
                {"_id": location_id},
                {"$set": update_data}
            )
        
        if result.matched_count == 0:
            return None
        
        await self._invalidate_location_cache(location_id)
        
        return await self.get_location_by_id(location_id)

    async def delete_location(self, location_id: str) -> bool:
        query_id = ObjectId(location_id) if ObjectId.is_valid(location_id) else location_id
        result = await self.collection.update_one(
            {"_id": query_id},
            {"$set": {"is_active": False, "updated_at": datetime.now()}}
        )
        if result.matched_count == 0 and ObjectId.is_valid(location_id):
            result = await self.collection.update_one(
                {"_id": location_id},
                {"$set": {"is_active": False, "updated_at": datetime.now()}}
            )
        # Возвращаем успех, если документ существует (matched), даже если уже был is_active=False
        if result.matched_count > 0:
            await self._invalidate_location_cache(location_id)
            return True
        return False

    async def _build_full_path(self, parent_id: Optional[str], name: str) -> str:
        if not parent_id:
            return name
        
        parent = await self.get_location_by_id(parent_id)
        if not parent:
            return name
        
        return f"{parent.full_path} / {name}"

    async def _cache_location(self, location_id: str, location_dict: Dict[str, Any]):
        cache_key = f"location:{location_id}"
        await self.redis.setex(cache_key, 3600, json.dumps(location_dict, default=str))

    async def _get_cached_location(self, location_id: str) -> Optional[Dict[str, Any]]:
        cache_key = f"location:{location_id}"
        cached_data = await self.redis.get(cache_key)
        if cached_data:
            return json.loads(cached_data)
        return None

    async def _invalidate_location_cache(self, location_id: str):
        cache_key = f"location:{location_id}"
        await self.redis.delete(cache_key)

    def _convert_doc_to_dict(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        doc["id"] = str(doc["_id"])
        del doc["_id"]
        return doc

location_crud = LocationCRUD(None, redis_client)

