from fastapi import APIRouter, Depends, HTTPException, Request
from app import crud, schemas
from app.dependencies import verify_internal_token
from app.email_service import email_service
import httpx
import os
import logging

logger = logging.getLogger(__name__)
router = APIRouter()

async def get_user_info(user_id: str) -> dict:
    """Получить Telegram ID и email по Keycloak user_id через user-service"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{os.getenv('USER_SERVICE_URL', 'http://user-service:8000')}/users/{user_id}",
                headers={
                    "Authorization": f"Bearer {os.getenv('INTERNAL_TOKEN')}",
                    "X-User-ID": "internal",
                }
            )
            if response.status_code == 200:
                user_data = response.json()
                return {
                    "telegram_id": user_data.get("attributes", {}).get("telegram_id"),
                    "email": user_data.get("email")
                }
            logger.error(f"Failed to fetch user {user_id}: {response.status_code}")
            return {}
    except Exception as e:
        logger.error(f"Error fetching user {user_id}: {e}")
        return {}

@router.post("/api/v1/notifications")
async def create_simple_notification(request: Request, internal: str = Depends(verify_internal_token)):
    """Простой endpoint для создания уведомлений"""
    try:
        data = await request.json()
        task_id = data.get("task_id")
        message = data.get("message")
        assigned_to = data.get("assigned_to")
        event_type = data.get("type", "task_assigned")
        # Убираем случайные кавычки из event_type, приходящие из других сервисов
        if isinstance(event_type, str):
            event_type = event_type.strip("'\"")
        
        logger.info(f"Creating notification for task {task_id}: {message}")
        
        user_info = await get_user_info(assigned_to or "system")
        telegram_id = user_info.get("telegram_id") or user_info.get("telegram_chat_id")
        email = user_info.get("email") or email_service.email_to

        notification_event = schemas.TaskNotificationEvent(
            event_type=event_type,
            task_data={
                "id": task_id,
                "title": message or f"Заявка #{task_id}",
                "description": data.get("description", "N/A"),
                "category": data.get("category", "N/A"),
                "priority": data.get("priority", "MEDIUM"),
                "status": data.get("status", "OPEN"),
                "assigned_to": assigned_to,
                "created_at": data.get("created_at"),
                "due_date": data.get("due_date")
            },
            user_id=assigned_to
        )
        
        crud.add_to_notification_queue(notification_event)
        
        # Попытка немедленной отправки, если есть данные
        email_template = crud.get_notification_template(event_type, "email")
        telegram_template = crud.get_notification_template(event_type, "telegram")
        
        success = False
        if email_template and email:
            subject, message = crud.render_template(email_template, notification_event.task_data)
            success |= await email_service.send_custom_notification(
                to_email=email,
                subject=subject,
                message=message,
                is_html=True
            )
        
        if telegram_template and telegram_id:
            subject, message = crud.render_template(telegram_template, notification_event.task_data)
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{os.getenv('TELEGRAM_BOT_URL', os.getenv('TELEGRAM_BOT_API_URL', 'http://telegram-bot:8000'))}/webhook/notify",
                    json={
                        "event_type": event_type,
                        "task_data": notification_event.task_data,
                        "message": message,
                        "user_id": telegram_id
                    }
                )
                success |= resp.status_code == 200
        
        if success:
            crud.mark_notification_processed(notification_event, True)
        else:
            crud.mark_notification_processed(notification_event, False)
        
        return {"status": "success" if success else "queued", "notification_id": f"N-{task_id}"}
        
    except Exception as e:
        logger.error(f"Error creating notification: {e}")
        raise HTTPException(status_code=500, detail="Failed to create notification")

@router.get("/templates")
async def get_notification_templates(internal: str = Depends(verify_internal_token)):
    """Получить все шаблоны уведомлений"""
    return crud.get_all_templates()

@router.post("/templates")
async def create_notification_template(
    template_data: schemas.NotificationTemplateCreate,
    internal: str = Depends(verify_internal_token)
):
    """Создать новый шаблон уведомления"""
    return crud.create_notification_template(template_data)

@router.put("/templates/{template_id}")
async def update_notification_template(
    template_id: str,
    template_data: schemas.NotificationTemplateCreate,
    internal: str = Depends(verify_internal_token)
):
    """Обновить шаблон уведомления"""
    template = crud.update_notification_template(template_id, template_data)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    return template

@router.delete("/templates/{template_id}")
async def delete_notification_template(
    template_id: str,
    internal: str = Depends(verify_internal_token)
):
    """Удалить шаблон уведомления"""
    success = crud.delete_notification_template(template_id)
    if not success:
        raise HTTPException(status_code=404, detail="Template not found")
    return {"message": "Template deleted successfully"}

@router.get("/queue")
async def get_notification_queue(internal: str = Depends(verify_internal_token)):
    """Получить очередь уведомлений"""
    return crud.get_pending_notifications()

@router.post("/process-queue")
async def process_notification_queue(internal: str = Depends(verify_internal_token)):
    """Обработать очередь уведомлений"""
    pending = crud.get_pending_notifications()
    results = []
    
    for event in pending:
        success = await process_notification_with_retry(event)
        results.append({
            "event_type": event.event_type,
            "task_id": event.task_data.get('id'),
            "success": success,
            "retry_count": event.retry_count
        })
    
    return {"processed": len(results), "results": results}

async def process_notification_with_retry(event: schemas.TaskNotificationEvent) -> bool:
    try:
        user_info = await get_user_info(event.user_id or event.task_data.get('assigned_to', ''))
        telegram_id = user_info.get('telegram_id')
        email = user_info.get('email') or email_service.email_to
        
        email_template = crud.get_notification_template(event.event_type, "email")
        telegram_template = crud.get_notification_template(event.event_type, "telegram")
        
        email_sent = False
        telegram_sent = False
        
        if email_template and email:
            subject, message = crud.render_template(email_template, event.task_data)
            email_sent = await email_service.send_custom_notification(
                to_email=email,
                subject=subject,
                message=message,
                is_html=True
            )
        
        if telegram_template and telegram_id:
            subject, message = crud.render_template(telegram_template, event.task_data)
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{os.getenv('TELEGRAM_BOT_URL', os.getenv('TELEGRAM_BOT_API_URL', 'http://telegram-bot:8000'))}/webhook/notify",
                    json={
                        "event_type": event.event_type,
                        "task_data": event.task_data,
                        "message": message,
                        "user_id": telegram_id
                    }
                )
                telegram_sent = response.status_code == 200
        
        success = email_sent or telegram_sent
        crud.mark_notification_processed(event, success)
        
        return success
        
    except Exception as e:
        logger.error(f"Error processing notification: {e}")
        crud.mark_notification_processed(event, False)
        return False

async def send_telegram_notification_for_task(task_data: dict, event_type: str, message: str = None):
    """Отправка уведомления в Telegram"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{os.getenv('TELEGRAM_BOT_URL', 'http://telegram-bot:8000')}/webhook/notify",
                json={
                    "event_type": event_type,
                    "task_data": task_data,
                    "message": message or f"Уведомление: {task_data.get('title', 'Заявка')}",
                    "user_id": task_data.get('assigned_to')
                }
            )
        logger.info(f"Telegram notification sent: {response.status_code}")
        return response.status_code == 200
    except Exception as e:
        logger.error(f"Failed to send Telegram notification: {e}")
        return False