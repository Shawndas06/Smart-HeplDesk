from fastapi import FastAPI
from app.routes import notifications
import asyncio
import logging
from app import crud, email_service
import httpx
import os

app = FastAPI(title="Notification Service")
logger = logging.getLogger(__name__)

app.include_router(notifications.router, prefix="/notifications", tags=["notifications"])

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "notification-service"}

async def get_user_info(user_id: str) -> dict:
    """Получить Telegram ID и email по Keycloak user_id через user-service"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{os.getenv('USER_SERVICE_URL', 'http://user-service:8000')}/users/{user_id}",
                headers={"Authorization": f"Bearer {os.getenv('INTERNAL_TOKEN')}"}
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

@app.on_event("startup")
async def process_notifications():
    """Фоновая задача для обработки очереди уведомлений"""
    async def processor():
        while True:
            pending = crud.get_pending_notifications()
            for event in pending:
                try:
                    user_info = await get_user_info(event.user_id or event.task_data.get('assigned_to', ''))
                    telegram_id = user_info.get('telegram_id')
                    email = user_info.get('email') or email_service.email_service.email_to

                    # Email
                    email_template = crud.get_notification_template(event.event_type, "email")
                    if email_template:
                        subject, message = crud.render_template(email_template, event.task_data)
                        success = await email_service.email_service.send_custom_notification(
                            to_email=email,
                            subject=subject,
                            message=message,
                            is_html=True
                        )
                        if success:
                            logger.info(f"Email sent for event {event.event_type}, task {event.task_data.get('id')}")
                        else:
                            logger.warning(f"Failed to send email for event {event.event_type}")

                    # Telegram
                    telegram_template = crud.get_notification_template(event.event_type, "telegram")
                    if telegram_template and telegram_id:
                        subject, message = crud.render_template(telegram_template, event.task_data)
                        async with httpx.AsyncClient() as client:
                            resp = await client.post(
                                f"{os.getenv('TELEGRAM_BOT_URL', 'http://telegram-bot:8000')}/webhook/notify",
                                json={
                                    'event_type': event.event_type,
                                    'task_data': event.task_data,
                                    'message': message,
                                    'user_id': telegram_id
                                }
                            )
                            success = resp.status_code == 200
                            if success:
                                logger.info(f"Telegram sent for event {event.event_type}, task {event.task_data.get('id')}")
                            else:
                                logger.warning(f"Failed to send Telegram for event {event.event_type}")

                    crud.mark_notification_processed(event, success=email_template and success or telegram_template and success)
                except Exception as e:
                    logger.error(f"Error processing event {event.event_type}: {e}")
                    crud.mark_notification_processed(event, False)
            await asyncio.sleep(5)  # Poll every 5s

    asyncio.create_task(processor())
    logger.info("Started notification queue processor")