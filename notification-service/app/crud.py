from datetime import datetime
from typing import List, Optional, Dict, Any
import uuid
import json
import logging
from .schemas import NotificationTemplate, NotificationTemplateCreate, TaskNotificationEvent

logger = logging.getLogger(__name__)

notifications_db = {}
templates_db = {}
notification_queue = []

class Notification:
    def __init__(self, user_id: str, message: str, channel: str):
        self.id = f"N-{uuid.uuid4().hex[:8].upper()}"
        self.user_id = user_id
        self.message = message
        self.channel = channel
        self.sent = False
        self.created_at = datetime.now()
        self.sent_at = None
        self.retry_count = 0
        self.max_retries = 3

class NotificationTemplateModel:
    def __init__(self, event_type: str, channel: str, subject: str, message_template: str, variables: Dict[str, str] = None):
        self.id = f"T-{uuid.uuid4().hex[:8].upper()}"
        self.event_type = event_type
        self.channel = channel
        self.subject = subject
        self.message_template = message_template
        self.variables = variables or {}
        self.is_active = True
        self.created_at = datetime.now()
        self.updated_at = datetime.now()

def create_notification(notification_data):
    notification = Notification(
        user_id=notification_data.user_id,
        message=notification_data.message,
        channel=notification_data.channel
    )
    notifications_db[notification.id] = notification
    return notification

def get_notification(notification_id):
    return notifications_db.get(notification_id)

def get_user_notifications(user_id):
    return [n for n in notifications_db.values() if n.user_id == user_id]

def mark_notification_sent(notification_id):
    notification = notifications_db.get(notification_id)
    if notification:
        notification.sent = True
        notification.sent_at = datetime.now()
    return notification

def create_notification_template(template_data: NotificationTemplateCreate) -> NotificationTemplateModel:
    """Создать шаблон уведомления"""
    template = NotificationTemplateModel(
        event_type=template_data.event_type,
        channel=template_data.channel,
        subject=template_data.subject,
        message_template=template_data.message_template,
        variables=template_data.variables
    )
    templates_db[template.id] = template
    logger.info(f"Created notification template: {template.id} for event {template.event_type}")
    return template

def get_notification_template(event_type: str, channel: str) -> Optional[NotificationTemplateModel]:
    """Получить шаблон уведомления по типу события и каналу"""
    for template in templates_db.values():
        if template.event_type == event_type and template.channel == channel and template.is_active:
            return template
    return None

def get_all_templates() -> List[NotificationTemplateModel]:
    """Получить все шаблоны"""
    return list(templates_db.values())

def update_notification_template(template_id: str, template_data: NotificationTemplateCreate) -> Optional[NotificationTemplateModel]:
    """Обновить шаблон уведомления"""
    template = templates_db.get(template_id)
    if template:
        template.event_type = template_data.event_type
        template.channel = template_data.channel
        template.subject = template_data.subject
        template.message_template = template_data.message_template
        template.variables = template_data.variables
        template.updated_at = datetime.now()
        logger.info(f"Updated notification template: {template_id}")
    return template

def delete_notification_template(template_id: str) -> bool:
    """Удалить шаблон уведомления"""
    if template_id in templates_db:
        del templates_db[template_id]
        logger.info(f"Deleted notification template: {template_id}")
        return True
    return False

def add_to_notification_queue(event: TaskNotificationEvent):
    """Добавить событие в очередь уведомлений"""
    notification_queue.append(event)
    logger.info(f"Added event {event.event_type} to notification queue")

def get_pending_notifications() -> List[TaskNotificationEvent]:
    """Получить ожидающие уведомления"""
    return [event for event in notification_queue if event.retry_count < event.max_retries]

def mark_notification_processed(event: TaskNotificationEvent, success: bool):
    """Отметить уведомление как обработанное"""
    if success:
        if event in notification_queue:
            notification_queue.remove(event)
        logger.info(f"Successfully processed notification: {event.event_type}")
    else:
        event.retry_count += 1
        logger.warning(f"Failed to process notification: {event.event_type}, retry {event.retry_count}/{event.max_retries}")

def render_template(template: NotificationTemplateModel, task_data: Dict[str, Any]) -> tuple[str, str]:
    """Рендерить шаблон с данными задачи"""
    try:
        variables = {
            'task_id': task_data.get('id', 'N/A'),
            'task_title': task_data.get('title', 'N/A'),
            'task_description': task_data.get('description', 'N/A'),
            'task_category': task_data.get('category', 'N/A'),
            'task_priority': task_data.get('priority', 'N/A'),
            'task_status': task_data.get('status', 'N/A'),
            'assigned_to': task_data.get('assigned_to', 'N/A'),
            'created_by': task_data.get('created_by', 'N/A'),
            'created_at': task_data.get('created_at', 'N/A'),
            'due_date': task_data.get('due_date', 'N/A'),
        }
        
        variables.update(template.variables)
        
        subject = template.subject
        message = template.message_template
        
        for key, value in variables.items():
            placeholder = f"{{{key}}}"
            subject = subject.replace(placeholder, str(value))
            message = message.replace(placeholder, str(value))
        
        return subject, message
        
    except Exception as e:
        logger.error(f"Error rendering template: {e}")
        return template.subject, template.message_template

def initialize_default_templates():
    """Инициализировать базовые шаблоны уведомлений"""
    default_templates = [
        {
            "event_type": "task_created",
            "channel": "email",
            "subject": "Новая заявка #{task_id}",
            "message_template": "Создана новая заявка:\n\nID: {task_id}\nНазвание: {task_title}\nОписание: {task_description}\nКатегория: {task_category}\nПриоритет: {task_priority}\nСоздано: {created_at}"
        },
        {
            "event_type": "task_created",
            "channel": "telegram",
            "subject": "Новая заявка",
            "message_template": "🆕 *Новая заявка #{task_id}*\n\n📋 {task_title}\n📝 {task_description}\n🏷️ Категория: {task_category}\n⚡ Приоритет: {task_priority}"
        },
        {
            "event_type": "task_assigned",
            "channel": "email",
            "subject": "Заявка #{task_id} назначена вам",
            "message_template": "Заявка назначена вам:\n\nID: {task_id}\nНазвание: {task_title}\nОписание: {task_description}\nКатегория: {task_category}\nПриоритет: {task_priority}\nСрок: {due_date}"
        },
        {
            "event_type": "task_assigned",
            "channel": "telegram",
            "subject": "Заявка назначена",
            "message_template": "👤 *Заявка #{task_id} назначена вам*\n\n📋 {task_title}\n📝 {task_description}\n🏷️ Категория: {task_category}\n⚡ Приоритет: {task_priority}\n⏰ Срок: {due_date}"
        },
        {
            "event_type": "task_status_changed",
            "channel": "email",
            "subject": "Статус заявки #{task_id} изменен",
            "message_template": "Статус заявки изменен:\n\nID: {task_id}\nНазвание: {task_title}\nНовый статус: {task_status}\nНазначено: {assigned_to}"
        },
        {
            "event_type": "task_status_changed",
            "channel": "telegram",
            "subject": "Статус изменен",
            "message_template": "🔄 *Статус заявки #{task_id} изменен*\n\n📋 {task_title}\n📊 Новый статус: {task_status}\n👤 Исполнитель: {assigned_to}"
        }
    ]
    
    for template_data in default_templates:
        template = NotificationTemplateCreate(**template_data)
        create_notification_template(template)
    
    logger.info(f"Initialized {len(default_templates)} default notification templates")

initialize_default_templates()