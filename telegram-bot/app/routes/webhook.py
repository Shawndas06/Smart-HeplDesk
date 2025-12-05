from fastapi import APIRouter, Request, HTTPException
from app.bot import bot_instance
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/webhook")
async def handle_webhook(request: Request):
    try:
        update_data = await request.json()
        await bot_instance.process_update(update_data)
        return {"status": "ok"}
    except Exception as e:
        logger.error(f"Error processing webhook: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post("/notify")
async def handle_notification(request: Request):
    """Обработка уведомлений о заявках"""
    try:
        data = await request.json()
        logger.info(f"📨 TELEGRAM NOTIFICATION RECEIVED")
        logger.info(f"   Data: {data}")
        
        task_data = data.get('task_data', {})
        event_type = data.get('event_type', '')
        message = data.get('message', '')
        user_id = data.get('user_id')
        
        if message and user_id:
            await bot_instance.send_simple_notification(message, user_id)
        elif event_type in ['task_assigned', 'task_resolved', 'task_status_changed']:
            await bot_instance.notify_task_status_change(task_data, event_type)
        else:
            logger.warning(f"Invalid notification: no message/user_id or unsupported event_type {event_type}")
            return {"status": "skipped"}
        
        return {"status": "ok"}
    except Exception as e:
        logger.error(f"Error processing notification: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")