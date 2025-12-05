from typing import List, Optional, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase
import redis
from .models import Task, Status, Priority
from .schemas import TaskCreate, TaskUpdate, TaskAssign, TaskRating, TaskEventOut
from .database import tasks_collection, redis_client
from datetime import datetime, timedelta
import uuid
import json
import httpx
import os
import logging
from bson import ObjectId
from pydantic import ValidationError

logger = logging.getLogger(__name__)

class TaskCRUD:
    def __init__(self, db: AsyncIOMotorDatabase, redis: redis.Redis):
        self.db = db
        self.redis = redis
        self.collection = tasks_collection

        self.STATUS_LEGACY_MAP = {
            "open": "new",
            "opened": "new",
            "new": "new",
            "in progress": "in_progress",
            "in-progress": "in_progress",
            "in_progress": "in_progress",
            "assigned": "assigned",
            "resolved": "resolved",
            "closed": "closed",
            "rejected": "rejected",
        }

        self.valid_transitions = {
            Status.NEW.value: [Status.ASSIGNED.value, Status.REJECTED.value],
            Status.ASSIGNED.value: [Status.IN_PROGRESS.value, Status.RESOLVED.value, Status.REJECTED.value],
            Status.IN_PROGRESS.value: [Status.RESOLVED.value, Status.REJECTED.value],
            Status.RESOLVED.value: [Status.CLOSED.value, Status.IN_PROGRESS.value],
            Status.CLOSED.value: [],
            Status.REJECTED.value: [Status.NEW.value]
        }

        # SLA по категориям
        self.sla_by_category = {
            'electrical': 4,    # Электрика - 4 часа
            'plumbing': 6,      # Сантехника - 6 часов
            'repair': 8,        # Ремонт - 8 часов
            'stationery': 24,   # Канцелярия - 24 часа
            'cleaning': 12,     # Уборка - 12 часов
            'other': 24         # Другое - 24 часа
        }

    async def create_task(self, task: TaskCreate, user_id: str) -> Task:
        task_id = f"T-{datetime.now().year}-{uuid.uuid4().hex[:6].upper()}"
        due_date = self._calculate_due_date(task.priority)
        sla_hours = self.sla_by_category.get(task.category, 24)
        task_dict = {
            "id": task_id,
            "title": task.title,
            "description": task.description,
            "category": task.category,
            "location_id": task.location_id,
            "priority": task.priority.value,
            "status": Status.NEW.value,
            "created_by": user_id,
            "assigned_to": None,
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
            "due_date": due_date,
            "rating": None,
            "rating_comment": None,
            "attachments": [],
            "history": [],
            "sla_hours": sla_hours,
            "assigned_at": None,
            "started_at": None,
            "completed_at": None
        }

        result = await self.collection.insert_one(task_dict)
        task_dict["_id"] = result.inserted_id
        await self._cache_task(task_id, task_dict)

        await self._send_notification("task_created", self._convert_doc_to_dict(task_dict))

        return Task(**self._convert_doc_to_dict(task_dict))

    async def get_task(self, task_id: str) -> Optional[Task]:
        cached_task = await self._get_cached_task(task_id)
        if cached_task:
            cached_task = self._normalize_status_in_dict(cached_task)
            try:
                return Task(**cached_task)
            except ValidationError as e:
                logger.error("Cached task failed validation for id=%s: %s", task_id, e)

        task_doc = await self.collection.find_one({"id": task_id})
        if not task_doc:
            return None

        task_dict = self._convert_doc_to_dict(task_doc)

        await self._cache_task(task_id, task_dict)

        try:
            return Task(**task_dict)
        except ValidationError as e:
            logger.error("DB task failed validation for id=%s: %s; task_dict=%s", task_id, e, task_dict)
            task_dict = self._normalize_status_in_dict(task_dict)
            try:
                return Task(**task_dict)
            except ValidationError as e2:
                logger.error("Failed again after normalization for id=%s: %s", task_id, e2)
                return None

    async def update_task(self, task_id: str, task_update: TaskUpdate, user_id: str) -> Optional[Task]:
        update_data = task_update.dict(exclude_unset=True)
        if not update_data:
            return await self.get_task(task_id)

        if "priority" in update_data:
            update_data["priority"] = update_data["priority"].value

        update_data["updated_at"] = datetime.now()

        result = await self.collection.update_one(
            {"id": task_id},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            return None

        await self._add_task_history(task_id, user_id, "updated", None, None, f"Updated: {', '.join(update_data.keys())}")

        await self._invalidate_task_cache(task_id)

        return await self.get_task(task_id)

    async def assign_task(self, task_id: str, assign_data: TaskAssign, user_id: str) -> Optional[Task]:
        """Assign task to user"""
        current_task = await self.get_task(task_id)
        if not current_task:
            return None

        if not self._is_valid_transition(current_task.status, Status.ASSIGNED):
            raise ValueError(f"Invalid status transition from {current_task.status} to {Status.ASSIGNED.value}")

        update_data = {
            "assigned_to": assign_data.assigned_to,
            "status": Status.ASSIGNED.value,
            "assigned_at": datetime.now(),
            "updated_at": datetime.now()
        }

        result = await self.collection.update_one(
            {"id": task_id},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            return None

        await self._add_task_history(task_id, user_id, "assigned", current_task.status, Status.ASSIGNED.value, f"Assigned to {assign_data.assigned_to}")

        await self._invalidate_task_cache(task_id)

        task = await self.get_task(task_id)
        if task:
            await self._send_notification("task_assigned", task.dict())

        return task

    async def update_task_status(self, task_id: str, status: Status, user_id: str, comment: Optional[str] = None) -> Optional[Task]:
        old_task = await self.get_task(task_id)
        if not old_task:
            return None

        if not self._is_valid_transition(old_task.status, status):
            raise ValueError(f"Invalid status transition from {old_task.status} to {status.value}")

        update_data = {
            "status": status.value,
            "updated_at": datetime.now()
        }

        if status == Status.IN_PROGRESS and old_task.status != Status.IN_PROGRESS.value:
            update_data["started_at"] = datetime.now()
        elif status == Status.RESOLVED:
            update_data["completed_at"] = datetime.now()

        result = await self.collection.update_one(
            {"id": task_id},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            return None

        await self._add_task_history(task_id, user_id, "status_changed", old_task.status, status.value, comment)

        await self._invalidate_task_cache(task_id)

        task = await self.get_task(task_id)
        if task:
            await self._send_notification("task_status_changed", task.dict())

        return task

    async def rate_task(self, task_id: str, rating_data: TaskRating, user_id: str) -> Optional[Task]:
        update_data = {
            "rating": rating_data.rating,
            "rating_comment": rating_data.comment,
            "updated_at": datetime.now()
        }

        result = await self.collection.update_one(
            {"id": task_id},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            return None

        await self._add_task_history(task_id, user_id, "rated", None, None, f"Rated {rating_data.rating}/5")

        await self._invalidate_task_cache(task_id)

        return await self.get_task(task_id)

    async def get_user_tasks(self, user_id: str, status: Optional[Status] = None) -> List[Task]:
        filter_dict = {"created_by": user_id}
        if status:
            filter_dict["status"] = status.value

        cursor = self.collection.find(filter_dict).sort("created_at", -1)
        tasks = []
        async for doc in cursor:
            task_dict = self._convert_doc_to_dict(doc)
            task_dict = self._normalize_status_in_dict(task_dict)
            try:
                tasks.append(Task(**task_dict))
            except ValidationError as e:
                logger.error("Skipping user task id=%s due to validation error: %s", task_dict.get("id"), e)
                continue

        return tasks

    async def list_tasks(
        self,
        skip: int = 0,
        limit: int = 25,
        status: Optional[Status] = None,
        assigned_to: Optional[str] = None,
        category: Optional[str] = None
    ) -> List[Task]:
        filter_dict = {}
        if status:
            filter_dict["status"] = status.value
        if assigned_to:
            filter_dict["assigned_to"] = assigned_to
        if category:
            filter_dict["category"] = category

        cursor = self.collection.find(filter_dict).sort("created_at", -1).skip(skip).limit(limit)
        tasks = []
        async for doc in cursor:
            task_dict = self._convert_doc_to_dict(doc)
            task_dict = self._normalize_status_in_dict(task_dict)
            try:
                tasks.append(Task(**task_dict))
            except ValidationError as e:
                logger.error("Skipping listed task id=%s due to validation error: %s", task_dict.get("id"), e)
                continue

        return tasks

    async def get_task_history(self, task_id: str) -> List[TaskEventOut]:
        task_doc = await self.collection.find_one({"id": task_id})
        if not task_doc:
            return []

        history = task_doc.get("history", [])
        return [TaskEventOut(**event) for event in history]

    def _calculate_due_date(self, priority: Priority) -> datetime:
        now = datetime.now()
        if priority == Priority.LOW:
            return now + timedelta(days=7)
        elif priority == Priority.MEDIUM:
            return now + timedelta(days=3)
        elif priority == Priority.HIGH:
            return now + timedelta(days=1)
        else:
            return now + timedelta(hours=4)

    def _is_valid_transition(self, from_status: Any, to_status: Any) -> bool:
        if isinstance(from_status, Status):
            from_val = from_status.value
        else:
            from_val = str(from_status)

        from_val = self.STATUS_LEGACY_MAP.get(from_val.lower(), from_val)

        if isinstance(to_status, Status):
            to_val = to_status.value
        else:
            to_val = str(to_status)
        to_val = self.STATUS_LEGACY_MAP.get(to_val.lower(), to_val)

        if from_val == to_val:
            return True

        allowed = self.valid_transitions.get(from_val, [])
        return to_val in allowed

    def _calculate_sla_status(self, task: Task) -> dict:
        if not task.sla_hours:
            return {"status": "unknown", "color": "gray", "hours_remaining": None}

        now = datetime.now()
        created_at = task.created_at if isinstance(task.created_at, datetime) else datetime.fromisoformat(task.created_at.replace('Z', '+00:00'))

        hours_elapsed = (now - created_at).total_seconds() / 3600
        hours_remaining = task.sla_hours - hours_elapsed

        if hours_remaining <= 0:
            return {"status": "overdue", "color": "red", "hours_remaining": 0}
        elif hours_remaining <= task.sla_hours * 0.25:
            return {"status": "critical", "color": "orange", "hours_remaining": hours_remaining}
        elif hours_remaining <= task.sla_hours * 0.5:
            return {"status": "warning", "color": "yellow", "hours_remaining": hours_remaining}
        else:
            return {"status": "normal", "color": "green", "hours_remaining": hours_remaining}

    async def _add_task_history(
        self,
        task_id: str,
        user_id: str,
        action: str,
        from_state: Optional[str],
        to_state: Optional[str],
        comment: Optional[str]
    ):
        """Add event to task history"""
        event = {
            "timestamp": datetime.now(),
            "user_id": user_id,
            "action": action,
            "from_state": from_state,
            "to_state": to_state,
            "comment": comment
        }

        await self.collection.update_one(
            {"id": task_id},
            {"$push": {"history": event}}
        )

    async def _cache_task(self, task_id: str, task_dict: Dict[str, Any]):
        cache_key = f"task:{task_id}"
        serializable_dict = self._make_serializable(task_dict)
        await self.redis.setex(cache_key, 3600, json.dumps(serializable_dict, default=str))

    async def _get_cached_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        cache_key = f"task:{task_id}"
        cached_data = await self.redis.get(cache_key)
        if cached_data:
            return json.loads(cached_data)
        return None

    async def _invalidate_task_cache(self, task_id: str):
        cache_key = f"task:{task_id}"
        await self.redis.delete(cache_key)

    def _convert_doc_to_dict(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        doc_copy = dict(doc)
        if "_id" in doc_copy:
            del doc_copy["_id"]
        serializable = self._make_serializable(doc_copy)
        serializable = self._normalize_status_in_dict(serializable)
        return serializable

    def _normalize_status_in_dict(self, task_dict: Dict[str, Any]) -> Dict[str, Any]:
        status = task_dict.get("status")
        if status is None:
            return task_dict

        mapped = self.STATUS_LEGACY_MAP.get(str(status).lower())
        if mapped:
            if mapped != status:
                logger.debug("Normalizing task status: %s -> %s for task id=%s", status, mapped, task_dict.get("id"))
            task_dict["status"] = mapped
        else:
            logger.warning("Unknown task status encountered: %s for task id=%s", status, task_dict.get("id"))
        return task_dict

    def _make_serializable(self, obj: Any) -> Any:
        if isinstance(obj, datetime):
            return obj.isoformat()
        elif isinstance(obj, ObjectId):
            return str(obj)
        elif isinstance(obj, dict):
            return {k: self._make_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._make_serializable(item) for item in obj]
        else:
            return obj
    async def _send_notification(self, event_type: str, payload: Dict[str, Any]):
        try:
            notification_service_url = os.getenv("NOTIFICATION_SERVICE_URL", "http://notification-service:8000")
            target_url = f"{notification_service_url.rstrip('/')}/notifications/api/v1/notifications"
            headers = {
                "Authorization": f"Bearer {os.getenv('INTERNAL_TOKEN', '')}",
                "Content-Type": "application/json",
            }
            # Сериализуем значения для JSON
            status_val = payload.get("status")
            if hasattr(status_val, "value"):
                status_val = status_val.value
            priority_val = payload.get("priority")
            if hasattr(priority_val, "value"):
                priority_val = priority_val.value
            created_at_val = payload.get("created_at")
            if isinstance(created_at_val, datetime):
                created_at_val = created_at_val.isoformat()
            due_date_val = payload.get("due_date")
            if isinstance(due_date_val, datetime):
                due_date_val = due_date_val.isoformat()

            body = {
                "type": event_type,
                "task_id": payload.get("id"),
                "message": payload.get("title", "Заявка"),
                "assigned_to": payload.get("assigned_to"),
                "status": status_val,
                "priority": priority_val,
                "category": payload.get("category"),
                "created_at": created_at_val,
                "due_date": due_date_val,
                "description": payload.get("description", "")
            }
            logger.info("[TASK-SERVICE] → POST %s body=%s", target_url, body)
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(target_url, json=body, headers=headers)
            logger.info("[TASK-SERVICE] ← %s notif body=%s", resp.status_code, resp.text)
        except Exception as e:
            logger.exception("Failed to send notification: %s", e)


task_crud = TaskCRUD(None, redis_client)

def create_task(task: TaskCreate, user_id: str) -> Task:
    import asyncio
    return asyncio.run(task_crud.create_task(task, user_id))

def get_task(task_id: str) -> Optional[Task]:
    import asyncio
    return asyncio.run(task_crud.get_task(task_id))

def update_task(task_id: str, task_update: TaskUpdate, user_id: str) -> Optional[Task]:
    import asyncio
    return asyncio.run(task_crud.update_task(task_id, task_update, user_id))

def assign_task(task_id: str, assign_data: TaskAssign, user_id: str) -> Optional[Task]:
    import asyncio
    return asyncio.run(task_crud.assign_task(task_id, assign_data, user_id))

def update_task_status(task_id: str, status: Status, user_id: str, comment: Optional[str] = None) -> Optional[Task]:
    import asyncio
    return asyncio.run(task_crud.update_task_status(task_id, status, user_id, comment))

def rate_task(task_id: str, rating_data: TaskRating, user_id: str) -> Optional[Task]:
    import asyncio
    return asyncio.run(task_crud.rate_task(task_id, rating_data, user_id))

def get_user_tasks(user_id: str, status: Optional[Status] = None) -> List[Task]:
    import asyncio
    return asyncio.run(task_crud.get_user_tasks(user_id, status))

def list_tasks(skip: int = 0, limit: int = 25, status: Optional[Status] = None, 
               assigned_to: Optional[str] = None, category: Optional[str] = None) -> List[Task]:
    import asyncio
    return asyncio.run(task_crud.list_tasks(skip, limit, status, assigned_to, category))
