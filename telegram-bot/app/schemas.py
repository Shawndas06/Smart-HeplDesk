from pydantic import BaseModel
from typing import Optional

class TelegramMessage(BaseModel):
    chat_id: str
    text: str
    parse_mode: Optional[str] = "HTML"

class WebhookUpdate(BaseModel):
    update_id: int
    message: Optional[dict] = None
    edited_message: Optional[dict] = None
    channel_post: Optional[dict] = None
    edited_channel_post: Optional[dict] = None