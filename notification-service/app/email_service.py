import aiosmtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)

class EmailService:
    def __init__(self):
        self.smtp_host = os.getenv("SMTP_HOST", "mailpit")
        self.smtp_port = int(os.getenv("SMTP_PORT", "1025"))
        self.smtp_username = os.getenv("SMTP_USERNAME", "")
        self.smtp_password = os.getenv("SMTP_PASSWORD", "")
        self.email_from = os.getenv("EMAIL_FROM", "noreply@smart-helpdesk.local")
        self.email_to = os.getenv("EMAIL_TO", "bzurabov@gmail.com")

    async def send_email(
        self, 
        to: str, 
        subject: str, 
        body: str, 
        is_html: bool = False
    ) -> bool:
        try:
            logger.debug(f"Preparing to send email to {to}, subject: {subject}")
            message = MIMEMultipart("alternative")
            message["From"] = self.email_from
            message["To"] = to
            message["Subject"] = subject

            if is_html:
                message.attach(MIMEText(body, "html"))
            else:
                message.attach(MIMEText(body, "plain"))

            logger.debug(f"Connecting to SMTP: {self.smtp_host}:{self.smtp_port}")
            await aiosmtplib.send(
                message,
                hostname=self.smtp_host,
                port=self.smtp_port,
                username=self.smtp_username if self.smtp_username else None,
                password=self.smtp_password if self.smtp_password else None,
                use_tls=False
            )
            
            logger.info(f"Email sent successfully to {to}, subject: {subject}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email to {to}: {e}")
            return False

    async def send_task_notification(
        self, 
        task_data: dict, 
        event_type: str, 
        user_email: Optional[str] = None
    ) -> bool:
        to_email = user_email or self.email_to
        logger.debug(f"Sending task notification to {to_email}, event_type: {event_type}")
        
        if event_type == "task_created":
            subject = f"Новая заявка: {task_data.get('title', 'Без названия')}"
            body = self._create_task_created_email(task_data)
        elif event_type == "task_assigned":
            subject = f"Заявка назначена: {task_data.get('title', 'Без названия')}"
            body = self._create_task_assigned_email(task_data)
        elif event_type == "task_status_changed":
            subject = f"Статус заявки изменен: {task_data.get('title', 'Без названия')}"
            body = self._create_task_status_changed_email(task_data)
        else:
            subject = f"Уведомление о заявке: {task_data.get('title', 'Без названия')}"
            body = self._create_generic_task_email(task_data, event_type)
        
        return await self.send_email(to_email, subject, body, is_html=True)

    async def send_custom_notification(
        self, 
        to_email: str, 
        subject: str, 
        message: str, 
        is_html: bool = False
    ) -> bool:
        logger.debug(f"Sending custom notification to {to_email}, subject: {subject}")
        return await self.send_email(to_email, subject, message, is_html)

    def _create_task_created_email(self, task_data: dict) -> str:
        return f"""
        <html>
        <body>
            <h2>Новая заявка создана</h2>
            <p><strong>Номер заявки:</strong> {task_data.get('id', 'N/A')}</p>
            <p><strong>Название:</strong> {task_data.get('title', 'N/A')}</p>
            <p><strong>Описание:</strong> {task_data.get('description', 'N/A')}</p>
            <p><strong>Категория:</strong> {task_data.get('category', 'N/A')}</p>
            <p><strong>Приоритет:</strong> {task_data.get('priority', 'N/A')}</p>
            <p><strong>Статус:</strong> {task_data.get('status', 'N/A')}</p>
            <p><strong>Создано:</strong> {task_data.get('created_at', 'N/A')}</p>
            <p><strong>Срок выполнения:</strong> {task_data.get('due_date', 'N/A')}</p>
        </body>
        </html>
        """

    def _create_task_assigned_email(self, task_data: dict) -> str:
        return f"""
        <html>
        <body>
            <h2>Заявка назначена</h2>
            <p><strong>Номер заявки:</strong> {task_data.get('id', 'N/A')}</p>
            <p><strong>Название:</strong> {task_data.get('title', 'N/A')}</p>
            <p><strong>Назначена на:</strong> {task_data.get('assigned_to', 'N/A')}</p>
            <p><strong>Статус:</strong> {task_data.get('status', 'N/A')}</p>
            <p><strong>Приоритет:</strong> {task_data.get('priority', 'N/A')}</p>
        </body>
        </html>
        """

    def _create_task_status_changed_email(self, task_data: dict) -> str:
        return f"""
        <html>
        <body>
            <h2>Статус заявки изменен</h2>
            <p><strong>Номер заявки:</strong> {task_data.get('id', 'N/A')}</p>
            <p><strong>Название:</strong> {task_data.get('title', 'N/A')}</p>
            <p><strong>Новый статус:</strong> {task_data.get('status', 'N/A')}</p>
            <p><strong>Исполнитель:</strong> {task_data.get('assigned_to', 'N/A')}</p>
        </body>
        </html>
        """

    def _create_generic_task_email(self, task_data: dict, event_type: str) -> str:
        return f"""
        <html>
        <body>
            <h2>Уведомление о заявке</h2>
            <p><strong>Событие:</strong> {event_type}</p>
            <p><strong>Номер заявки:</strong> {task_data.get('id', 'N/A')}</p>
            <p><strong>Название:</strong> {task_data.get('title', 'N/A')}</p>
            <p><strong>Статус:</strong> {task_data.get('status', 'N/A')}</p>
            <p><strong>Приоритет:</strong> {task_data.get('priority', 'N/A')}</p>
        </body>
        </html>
        """

email_service = EmailService()