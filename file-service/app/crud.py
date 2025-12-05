from typing import List, Optional, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase
import redis.asyncio as redis
from .models import FileUpload, FileOut, FileType
from .database import files_collection, redis_client
from .s3_client import s3_client
from datetime import datetime
import json
import uuid

class FileCRUD:
    def __init__(self, db: AsyncIOMotorDatabase, redis: redis.Redis):
        self.db = db
        self.redis = redis
        self.collection = files_collection

    async def upload_file(
        self, 
        file_data: bytes, 
        filename: str, 
        content_type: str, 
        uploaded_by: str,
        file_upload: FileUpload
    ) -> FileOut:
        file_id = str(uuid.uuid4())
        file_extension = self._get_file_extension(filename)
        object_key = f"{file_upload.task_id or 'general'}/{file_id}{file_extension}"
        
        import io
        file_stream = io.BytesIO(file_data)
        success = s3_client.upload_file(object_key, file_stream, content_type, len(file_data))
        
        if not success:
            raise Exception("Failed to upload file to S3")
        
        file_dict = {
            "id": file_id,
            "filename": filename,
            "content_type": content_type,
            "size": len(file_data),
            "file_type": file_upload.file_type.value,
            "access": file_upload.access.value,
            "bucket": s3_client.bucket_name,
            "object_key": object_key,
            "uploaded_by": uploaded_by,
            "task_id": file_upload.task_id,
            "metadata": file_upload.metadata,
            "is_active": True,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }
        
        result = await self.collection.insert_one(file_dict)
        file_dict["id"] = str(result.inserted_id)
        
        await self._cache_file(file_dict["id"], file_dict)
        
        return FileOut(**file_dict)

    async def get_file_by_id(self, file_id: str) -> Optional[FileOut]:
        cached_file = await self._get_cached_file(file_id)
        if cached_file:
            return FileOut(**cached_file)
        
        file_doc = await self.collection.find_one({"_id": file_id})
        if not file_doc:
            return None
        
        file_dict = self._convert_doc_to_dict(file_doc)
        
        await self._cache_file(file_id, file_dict)
        
        return FileOut(**file_dict)

    async def get_files_by_task(self, task_id: str) -> List[FileOut]:
        cursor = self.collection.find({"task_id": task_id, "is_active": True})
        files = []
        async for doc in cursor:
            file_dict = self._convert_doc_to_dict(doc)
            files.append(FileOut(**file_dict))
        
        return files

    async def get_files_by_user(self, user_id: str, skip: int = 0, limit: int = 25) -> List[FileOut]:
        cursor = self.collection.find({"uploaded_by": user_id, "is_active": True}).skip(skip).limit(limit)
        files = []
        async for doc in cursor:
            file_dict = self._convert_doc_to_dict(doc)
            files.append(FileOut(**file_dict))
        
        return files

    async def download_file(self, file_id: str) -> Optional[bytes]:
        file_doc = await self.collection.find_one({"_id": file_id, "is_active": True})
        if not file_doc:
            return None
        
        return s3_client.download_file(file_doc["object_key"])

    async def get_download_url(self, file_id: str, expires_in: int = 3600) -> Optional[str]:
        file_doc = await self.collection.find_one({"_id": file_id, "is_active": True})
        if not file_doc:
            return None
        
        return s3_client.get_download_url(file_doc["object_key"], expires_in)

    async def delete_file(self, file_id: str) -> bool:
        file_doc = await self.collection.find_one({"_id": file_id})
        if not file_doc:
            return False
        
        result = await self.collection.update_one(
            {"_id": file_id},
            {"$set": {"is_active": False, "updated_at": datetime.now()}}
        )
        
        if result.modified_count > 0:
            s3_client.delete_file(file_doc["object_key"])
            
            await self._invalidate_file_cache(file_id)
            return True
        
        return False

    async def cleanup_old_files(self, days: int = 30) -> int:
        cutoff_date = datetime.now() - timedelta(days=days)
        
        cursor = self.collection.find({
            "is_active": False,
            "updated_at": {"$lt": cutoff_date}
        })
        
        deleted_count = 0
        async for doc in cursor:
            s3_client.delete_file(doc["object_key"])
            
            await self.collection.delete_one({"_id": doc["_id"]})
            deleted_count += 1
        
        return deleted_count

    def _get_file_extension(self, filename: str) -> str:
        return os.path.splitext(filename)[1]

    def _determine_file_type(self, content_type: str) -> FileType:
        if content_type.startswith("image/"):
            return FileType.IMAGE
        elif content_type.startswith("application/") and "zip" in content_type:
            return FileType.ARCHIVE
        elif content_type in ["application/pdf", "application/msword", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]:
            return FileType.DOCUMENT
        else:
            return FileType.OTHER

    async def _cache_file(self, file_id: str, file_dict: Dict[str, Any]):
        cache_key = f"file:{file_id}"
        await self.redis.setex(cache_key, 3600, json.dumps(file_dict, default=str))

    async def _get_cached_file(self, file_id: str) -> Optional[Dict[str, Any]]:
        cache_key = f"file:{file_id}"
        cached_data = await self.redis.get(cache_key)
        if cached_data:
            return json.loads(cached_data)
        return None

    async def _invalidate_file_cache(self, file_id: str):
        cache_key = f"file:{file_id}"
        await self.redis.delete(cache_key)

    def _convert_doc_to_dict(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        doc["id"] = str(doc["_id"])
        del doc["_id"]
        return doc

file_crud = FileCRUD(None, redis_client)

