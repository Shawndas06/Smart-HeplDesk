from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
import httpx
import os
import logging
from ..models import Task, Status
from ..schemas import TaskCreate, TaskUpdate, TaskAssign, TaskRating, TaskEventOut
from ..crud import task_crud
from ..dependencies import verify_token

logger = logging.getLogger(__name__)

router = APIRouter()

async def send_notification(task_id: str, message: str, assigned_to: str = None):
    """Отправка уведомления через notification-service"""
    try:
        notification_url = os.getenv("NOTIFICATION_SERVICE_URL", "http://notification-service:8000")
        target_url = f"{notification_url.rstrip('/')}/notifications/api/v1/notifications"

        payload = {
            "task_id": task_id,
            "message": message,
            "assigned_to": assigned_to,
            "type": "task_assigned"
        }

        # 🔍 ДОБАВЬТЕ ЭТО ЛОГИРОВАНИЕ
        logger.info("=" * 80)
        logger.info("🚀 SENDING NOTIFICATION")
        logger.info(f"   Task ID: {task_id}")
        logger.info(f"   Assigned to: {assigned_to}")
        logger.info(f"   Message: {message[:100]}...")
        logger.info(f"   Target URL: {target_url}")
        logger.info(f"   Payload: {payload}")
        logger.info("=" * 80)

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                target_url,
                json=payload,
                headers={"Authorization": f"Bearer {os.getenv('INTERNAL_TOKEN', '')}"}
            )

        logger.info("=" * 80)
        logger.info("📥 NOTIFICATION SERVICE RESPONSE")
        logger.info(f"   Status: {resp.status_code}")
        logger.info(f"   Headers: {dict(resp.headers)}")
        logger.info(f"   Body: {resp.text}")
        logger.info("=" * 80)

        if resp.status_code >= 400:
            logger.error(f"❌ Notification service error: {resp.text}")

    except Exception as e:
        logger.exception(f"❌ Exception in send_notification: {e}")

@router.post("/", response_model=Task)
async def create_task_endpoint(task: TaskCreate, payload: dict = Depends(verify_token)):
    """Создание новой заявки"""
    user_id = payload.get("sub")
    return await task_crud.create_task(task, user_id)

@router.get("/", response_model=List[Task])
async def list_tasks_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    status: Optional[Status] = Query(None),
    assigned_to: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    payload: dict = Depends(verify_token)
):
    return await task_crud.list_tasks(skip, limit, status, assigned_to, category)

@router.get("/{task_id}", response_model=Task)
async def get_task_endpoint(task_id: str, payload: dict = Depends(verify_token)):
    task = await task_crud.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

@router.put("/{task_id}", response_model=Task)
async def update_task_endpoint(
    task_id: str, 
    task_update: TaskUpdate, 
    payload: dict = Depends(verify_token)
):
    """Обновление заявки"""
    user_id = payload.get("sub")
    task = await task_crud.update_task(task_id, task_update, user_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

@router.delete("/{task_id}")
async def delete_task_endpoint(
    task_id: str, 
    payload: dict = Depends(verify_token)
):
    """Удаление заявки"""
    user_id = payload.get("sub")
    success = await task_crud.delete_task(task_id, user_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"message": "Task deleted successfully"}

@router.post("/{task_id}/assign", response_model=Task)
async def assign_task_endpoint(
    task_id: str, 
    assign_data: TaskAssign, 
    payload: dict = Depends(verify_token)
):
    user_id = payload.get("sub")
    task = await task_crud.assign_task(task_id, assign_data, user_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    if assign_data.assigned_to:
        await send_notification(
            task_id, 
            f"Заявка #{task_id} назначена на вас: {task.title}", 
            assign_data.assigned_to
        )
    
    return task

@router.patch("/{task_id}/status", response_model=Task)
async def update_task_status_endpoint(
    task_id: str, 
    status: Status, 
    comment: Optional[str] = Query(None),
    payload: dict = Depends(verify_token)
):
    user_id = payload.get("sub")
    task = await task_crud.update_task_status(task_id, status, user_id, comment)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    if status == Status.RESOLVED and task.assigned_to:
        await send_notification(
            task_id, 
            f"Заявка #{task_id} выполнена исполнителем: {task.title}", 
            task.assigned_to
        )
    
    return task

@router.post("/{task_id}/rate", response_model=Task)
async def rate_task_endpoint(
    task_id: str, 
    rating_data: TaskRating, 
    payload: dict = Depends(verify_token)
):
    user_id = payload.get("sub")
    task = await task_crud.rate_task(task_id, rating_data, user_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

@router.get("/user/{user_id}", response_model=List[Task])
async def get_user_tasks_endpoint(
    user_id: str, 
    status: Optional[Status] = Query(None),
    payload: dict = Depends(verify_token)
):
    return await task_crud.get_user_tasks(user_id, status)

@router.get("/{task_id}/history", response_model=List[TaskEventOut])
async def get_task_history_endpoint(task_id: str, payload: dict = Depends(verify_token)):
    return await task_crud.get_task_history(task_id)

@router.get("/{task_id}/sla", response_model=dict)
async def get_task_sla_endpoint(task_id: str, payload: dict = Depends(verify_token)):
    task = await task_crud.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    sla_status = task_crud._calculate_sla_status(task)
    return {
        "task_id": task_id,
        "sla_hours": task.sla_hours,
        "status": sla_status["status"],
        "color": sla_status["color"],
        "hours_remaining": sla_status["hours_remaining"],
        "created_at": task.created_at,
        "assigned_at": task.assigned_at,
        "started_at": task.started_at,
        "completed_at": task.completed_at
    }