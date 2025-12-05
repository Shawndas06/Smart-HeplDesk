from telegram import Update, ReplyKeyboardRemove, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, ConversationHandler, filters
import os
import httpx
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class BotState(Enum):
    AWAITING_CATEGORY = 1
    AWAITING_LOCATION = 2
    AWAITING_DESCRIPTION = 3
    AWAITING_PHOTO = 4
    AWAITING_PRIORITY = 5
    AWAITING_CONFIRMATION = 6

class TelegramBot:
    def __init__(self):
        self.token = os.getenv("TELEGRAM_BOT_TOKEN")
        self.api_gateway_url = os.getenv("API_GATEWAY_URL", "http://api-gateway:8000")
        self.internal_token = os.getenv("INTERNAL_TOKEN")
        self.user_service_url = os.getenv("USER_SERVICE_URL", "http://user-service:8000")
        self.app = Application.builder().token(self.token).build()
        
        conv_handler = ConversationHandler(
            entry_points=[CommandHandler('new', self.new_task_handler)],
            states={
                BotState.AWAITING_CATEGORY: [
                    CallbackQueryHandler(self.category_handler)
                ],
                BotState.AWAITING_LOCATION: [
                    CallbackQueryHandler(self.location_handler)
                ],
                BotState.AWAITING_DESCRIPTION: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.description_handler)
                ],
                BotState.AWAITING_PHOTO: [
                    MessageHandler(filters.PHOTO, self.photo_handler),
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.skip_photo_handler),
                    CallbackQueryHandler(self.add_photo_callback_handler, pattern="^add_photo$"),
                    CallbackQueryHandler(self.skip_photo_callback_handler, pattern="^skip_photo$")
                ],
                BotState.AWAITING_PRIORITY: [
                    CallbackQueryHandler(self.priority_handler)
                ],
                BotState.AWAITING_CONFIRMATION: [
                    CallbackQueryHandler(self.confirmation_handler)
                ],
            },
            fallbacks=[CommandHandler('cancel', self.cancel_handler)]
        )
        
        self.app.add_handler(conv_handler)
        self.app.add_handler(CommandHandler("start", self.start_handler))
        self.app.add_handler(CommandHandler("app", self.open_mini_app_handler))
        self.app.add_handler(CommandHandler("my", self.my_tasks_handler))
        self.app.add_handler(CommandHandler("status", self.status_handler))
        self.app.add_handler(CommandHandler("help", self.help_handler))
        self.app.add_handler(CommandHandler("urgent", self.urgent_task_handler))
        self.app.add_handler(CommandHandler("templates", self.templates_handler))
        self.app.add_handler(CommandHandler("profile", self.profile_handler))
        self.app.add_handler(CommandHandler("settings", self.settings_handler))
        self.app.add_handler(MessageHandler(filters.Regex(r'^/rate_\d+$'), self.rate_task_handler))
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.message_handler))
    
    async def start_polling(self):
        await self.app.initialize()
        await self.app.start()
        await self.app.updater.start_polling()

    async def _ensure_user_binding(self, update: Update):
        user_id = str(update.effective_user.id)
        username = update.effective_user.username or f"tg_{user_id}"
        # Пытаемся найти пользователя по telegram_chat_id; при отсутствии — создать/обновить
        try:
            async with httpx.AsyncClient() as client:
                # Проверка существования по telegram id (не критично если 404)
                resp = await client.get(
                    f"{self.user_service_url}/users/telegram/{user_id}",
                    headers={
                        "Authorization": f"Bearer {self.internal_token}",
                        "X-User-ID": "internal",
                    }
                )
                if resp.status_code == 200:
                    return
        except Exception:
            pass
        # Если пользователя нет, пробуем привязать по username
        try:
            async with httpx.AsyncClient() as client:
                await client.put(
                    f"{self.user_service_url}/users/telegram/{user_id}",
                    json={"username": username},
                    headers={
                        "Authorization": f"Bearer {self.internal_token}",
                        "X-User-ID": "internal",
                    }
                )
        except Exception:
            logger.warning("Auto-bind telegram_chat_id failed; ensure username exists in Keycloak")
    
    async def start_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        welcome_text = """🤖 Добро пожаловать в SMART HELPDESK!

Доступные команды:
/new - Создать новую заявку
/my - Мои заявки
/status - Статус заявок
/app - Открыть мини-приложение"""
        
        keyboard = [
            [InlineKeyboardButton("Открыть мини-приложение", web_app={"url": os.getenv("WEB_APP_URL", "https://mini.smart-helpdesk.local/mini")})]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(welcome_text, reply_markup=reply_markup)
        # Привязать Telegram chat id к пользователю при первом старте
        try:
            await self._ensure_user_binding(update)
            logger.info("Telegram chat id binding ensured on /start")
        except Exception as e:
            logger.error(f"Failed to bind telegram chat id on /start: {e}")

    async def open_mini_app_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        web_url = os.getenv("WEB_APP_URL", "https://mini.smart-helpdesk.local/mini")
        keyboard = [[InlineKeyboardButton("Открыть мини-приложение", web_app={"url": web_url})]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("Откройте мини-приложение для быстрого доступа к заявкам:", reply_markup=reply_markup)
    
    async def new_task_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        logger.info("=" * 80)
        logger.info(f"🤖 NEW TASK REQUEST")
        logger.info(f"   User ID: {update.effective_user.id}")
        logger.info(f"   Username: {update.effective_user.username}")
        logger.info(f"   First Name: {update.effective_user.first_name}")
        logger.info(f"   Chat ID: {update.effective_chat.id}")
        
        keyboard = [
            [InlineKeyboardButton("IT", callback_data="category_it")],
            [InlineKeyboardButton("Хозработы", callback_data="category_housekeeping")],
            [InlineKeyboardButton("Уборка", callback_data="category_cleaning")],
            [InlineKeyboardButton("Другое", callback_data="category_other")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("Выберите категорию заявки:", reply_markup=reply_markup)
        logger.info(f"✅ Category selection sent to user")
        logger.info("=" * 80)
        return BotState.AWAITING_CATEGORY
    
    async def category_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        category = query.data.replace("category_", "")
        context.user_data['category'] = category
        
        keyboard = [
            [InlineKeyboardButton("1️⃣ Хоксмид", callback_data="location_hoxmid")],
            [InlineKeyboardButton("1️⃣ Большой зал", callback_data="location_big_hall")],
            [InlineKeyboardButton("1️⃣ Тайная комната", callback_data="location_secret_room")],
            [InlineKeyboardButton("1️⃣ Женский туалет", callback_data="location_women_toilet_1")],
            [InlineKeyboardButton("1️⃣ Мужской туалет", callback_data="location_men_toilet_1")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.message.reply_text("Выберите расположение:", reply_markup=reply_markup)
        logger.info(f"✅ Location selection sent to user, category: {category}")
        return BotState.AWAITING_LOCATION
    
    async def location_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        location = query.data.replace("location_", "")
        context.user_data['location'] = location
        
        await query.message.reply_text("Опишите проблему:", reply_markup=ReplyKeyboardRemove())
        logger.info(f"✅ Location selected: {location}, awaiting description")
        return BotState.AWAITING_DESCRIPTION
    
    async def description_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        description = update.message.text
        context.user_data['description'] = description
        
        keyboard = [
            [InlineKeyboardButton("Добавить фото", callback_data="add_photo")],
            [InlineKeyboardButton("Пропустить", callback_data="skip_photo")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("Хотите добавить фото?", reply_markup=reply_markup)
        logger.info(f"✅ Description received: {description}")
        return BotState.AWAITING_PHOTO
    
    async def photo_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        photo = update.message.photo[-1]
        context.user_data['photo'] = photo.file_id
        
        keyboard = [
            [InlineKeyboardButton("Высокий", callback_data="priority_high")],
            [InlineKeyboardButton("Средний", callback_data="priority_medium")],
            [InlineKeyboardButton("Низкий", callback_data="priority_low")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("Выберите приоритет:", reply_markup=reply_markup)
        logger.info(f"✅ Photo received, awaiting priority")
        return BotState.AWAITING_PRIORITY

    async def add_photo_callback_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        await query.message.reply_text("Пожалуйста, отправьте фото сообщениям.")
        return BotState.AWAITING_PHOTO

    async def skip_photo_callback_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        context.user_data['photo'] = None
        keyboard = [
            [InlineKeyboardButton("Высокий", callback_data="priority_high")],
            [InlineKeyboardButton("Средний", callback_data="priority_medium")],
            [InlineKeyboardButton("Низкий", callback_data="priority_low")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.message.reply_text("Выберите приоритет:", reply_markup=reply_markup)
        logger.info(f"✅ Photo skipped via button, awaiting priority")
        return BotState.AWAITING_PRIORITY
    
    async def skip_photo_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data['photo'] = None
        
        keyboard = [
            [InlineKeyboardButton("Высокий", callback_data="priority_high")],
            [InlineKeyboardButton("Средний", callback_data="priority_medium")],
            [InlineKeyboardButton("Низкий", callback_data="priority_low")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("Выберите приоритет:", reply_markup=reply_markup)
        logger.info(f"✅ Photo skipped, awaiting priority")
        return BotState.AWAITING_PRIORITY
    
    async def priority_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        priority = query.data.replace("priority_", "").upper()
        context.user_data['priority'] = priority
        
        task_data = {
            "category": context.user_data.get('category'),
            "location": context.user_data.get('location'),
            "description": context.user_data.get('description'),
            "priority": priority,
        }
        
        keyboard = [
            [InlineKeyboardButton("Подтвердить", callback_data="confirm")],
            [InlineKeyboardButton("Отменить", callback_data="cancel")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.message.reply_text(
            f"Подтвердите создание заявки:\n\n"
            f"Категория: {task_data['category']}\n"
            f"Локация: {task_data['location']}\n"
            f"Описание: {task_data['description']}\n"
            f"Приоритет: {task_data['priority']}",
            reply_markup=reply_markup
        )
        logger.info(f"✅ Priority selected: {priority}, awaiting confirmation")
        return BotState.AWAITING_CONFIRMATION
    
    async def confirmation_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        
        if query.data == "confirm":
            # Приводим данные к ожидаемому TaskCreate на бэкенде
            title = f"{context.user_data.get('category', 'Заявка').capitalize()} - {context.user_data.get('location', '')}".strip()
            description = context.user_data.get('description', '')
            # Task service expects lowercase enum values for priority
            priority = (context.user_data.get('priority') or 'MEDIUM').lower()
            # Формируем payload совместимый с TaskCreate
            payload = {
                "title": title or "Заявка",
                "description": description,
                "category": context.user_data.get('category') or "other",
                # Map human-readable location to an id; fallback to a slug
                "location_id": context.user_data.get('location') or "unknown",
                "priority": priority,
            }
            
            try:
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        # Use trailing slash to avoid 307 from FastAPI include_router with prefix
                        f"{self.api_gateway_url}/api/v1/tasks/",
                        json=payload,
                        headers={
                            "Authorization": f"Bearer {self.internal_token}",
                            "X-User-ID": "internal",
                        }
                    )
                    if response.status_code in (200, 201):
                        await query.message.reply_text("✅ Заявка успешно создана!")
                        logger.info(f"Task created successfully: {payload}")
                    else:
                        await query.message.reply_text("❌ Ошибка при создании заявки.")
                        logger.error(f"Failed to create task: {response.status_code}, {response.text}")
            except Exception as e:
                await query.message.reply_text("❌ Ошибка при создании заявки.")
                logger.error(f"Error creating task: {e}")
        
        context.user_data.clear()
        return ConversationHandler.END
    
    async def cancel_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text("Создание заявки отменено.", reply_markup=ReplyKeyboardRemove())
        context.user_data.clear()
        logger.info("Task creation cancelled")
        return ConversationHandler.END
    
    async def send_notification(self, user_id: str, message: str):
        """Send a notification to a specific Telegram user"""
        try:
            await self.app.bot.send_message(chat_id=user_id, text=message, parse_mode="HTML")
            logger.info(f"Notification sent to user {user_id}")
        except Exception as e:
            logger.error(f"Failed to send notification to user {user_id}: {e}")

    async def send_simple_notification(self, message: str, user_id: str = None):
        """Send a simple message to a specific user or admin"""
        target_user_id = user_id or os.getenv("ADMIN_TELEGRAM_CHAT_ID")
        if not target_user_id:
            logger.warning("No user_id or ADMIN_TELEGRAM_CHAT_ID provided")
            return
        await self.send_notification(target_user_id, message)

    async def notify_task_status_change(self, task_data: dict, event_type: str):
        try:
            user_id = task_data.get('assigned_to') if event_type == 'task_assigned' else task_data.get('created_by')
            if not user_id:
                logger.warning("No user_id (assigned_to or created_by) found in task data")
                return
            
            status = task_data.get('status', 'N/A')
            task_id = task_data.get('id', 'N/A')
            title = task_data.get('title', 'N/A')
            
            logger.info(f"Processing task status notification: task_id={task_id}, user_id={user_id}, status={status}, event_type={event_type}")
            
            if event_type == 'task_assigned':
                message = f"""👤 *Заявка #{task_id} назначена вам*\n\n📋 {title}\n📝 {task_data.get('description', 'N/A')}\n🏷️ Категория: {task_data.get('category', 'N/A')}\n⚡ Приоритет: {task_data.get('priority', 'N/A')}\n⏰ Срок: {task_data.get('due_date', 'N/A')}"""
            elif event_type == 'task_resolved':
                message = f"""🎉 Заявка закрыта!\n\n📋 Заявка: #{task_id}\n📝 {title}\n✅ Статус: Решена\n\nСпасибо за обращение!"""
            elif event_type == 'task_status_changed':
                message = f"""🔄 *Статус заявки #{task_id} изменен*\n\n📋 {title}\n📊 Новый статус: {status}\n👤 Исполнитель: {task_data.get('assigned_to', 'N/A')}"""
            else:
                message = f"""📋 Обновление заявки\n\n📋 Заявка: #{task_id}\n📝 {title}\n🔄 Статус: {status}"""
            
            await self.send_simple_notification(message, user_id)
        except Exception as e:
            logger.error(f"Error sending task status notification: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")

    async def my_tasks_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = str(update.effective_user.id)
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.api_gateway_url}/api/v1/tasks/?user_id={user_id}",
                    headers={
                        "Authorization": f"Bearer {self.internal_token}",
                        "X-User-ID": user_id,
                    }
                )
                if response.status_code == 200:
                    tasks = response.json()
                    if not tasks:
                        await update.message.reply_text("У вас нет активных заявок.")
                        return
                    message = "Ваши заявки:\n\n"
                    for task in tasks[:5]:  # Ограничим 5 заявками
                        message += f"📋 #{task['id']} - {task['title']}\nСтатус: {task['status']}\n\n"
                    await update.message.reply_text(message)
                else:
                    await update.message.reply_text("Ошибка при получении заявок.")
                    logger.error(f"Failed to fetch tasks: {response.status_code}, {response.text}")
        except Exception as e:
            await update.message.reply_text("Ошибка при получении заявок.")
            logger.error(f"Error fetching tasks: {e}")

    async def status_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.api_gateway_url}/api/v1/tasks/stats",
                    headers={"Authorization": f"Bearer {self.internal_token}"}
                )
                if response.status_code == 200:
                    stats = response.json()
                    message = (
                        f"📊 Статистика за день:\n"
                        f"Открыто: {stats.get('open', 0)}\n"
                        f"В работе: {stats.get('in_progress', 0)}\n"
                        f"Закрыто: {stats.get('resolved', 0)}"
                    )
                    await update.message.reply_text(message)
                else:
                    await update.message.reply_text("Ошибка при получении статистики.")
                    logger.error(f"Failed to fetch stats: {response.status_code}, {response.text}")
        except Exception as e:
            await update.message.reply_text("Ошибка при получении статистики.")
            logger.error(f"Error fetching stats: {e}")

    async def help_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать список команд"""
        help_text = """
🤖 <b>Команды бота Smart Helpdesk:</b>

<b>Основные команды:</b>
/new - Создать новую заявку
/my - Мои заявки
/status - Статистика дня
/urgent - Срочная заявка

<b>Дополнительные команды:</b>
/help - Показать это меню
/templates - Частые проблемы
/profile - Мои данные
/settings - Настройки уведомлений
/app - Открыть веб-приложение

<b>Оценка заявок:</b>
/rate_123 - Оценить заявку #123

<b>Поиск:</b>
/ticket_123 - Найти заявку #123

<b>Отмена:</b>
/cancel - Отменить текущее действие
        """
        await update.message.reply_text(help_text, parse_mode='HTML')

    async def urgent_task_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Создание срочной заявки"""
        context.user_data['urgent'] = True
        await self.new_task_handler(update, context)

    async def templates_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать шаблоны частых проблем"""
        templates_text = """
📋 <b>Частые проблемы:</b>

<b>Электрика:</b>
• Не работает розетка
• Перегорела лампочка
• Не включается проектор

<b>Сантехника:</b>
• Засорилась раковина
• Капает кран
• Не работает туалет

<b>Ремонт:</b>
• Сломалась дверь
• Не работает замок
• Сломанная мебель
        """
        await update.message.reply_text(templates_text, parse_mode='HTML')

    async def profile_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать профиль пользователя"""
        user_id = str(update.effective_user.id)
        profile_text = f"""
👤 <b>Ваш профиль:</b>

<b>Telegram ID:</b> {user_id}
<b>Имя:</b> {update.effective_user.full_name}
<b>Username:</b> @{update.effective_user.username or 'Не указан'}
        """
        await update.message.reply_text(profile_text, parse_mode='HTML')

    async def settings_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Настройки уведомлений"""
        settings_text = """
⚙️ <b>Настройки уведомлений:</b>

<b>Текущие настройки:</b>
• Telegram: ✅ Включено
• Email: ❌ Отключено
• Рабочие часы: 09:00-18:00

<b>Для изменения настроек обратитесь к администратору.</b>
        """
        await update.message.reply_text(settings_text, parse_mode='HTML')

    async def rate_task_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Оценка заявки"""
        message_text = update.message.text
        task_id = message_text.split('_')[1]
        
        keyboard = [
            [InlineKeyboardButton("⭐ 1", callback_data=f"rate_{task_id}_1")],
            [InlineKeyboardButton("⭐⭐ 2", callback_data=f"rate_{task_id}_2")],
            [InlineKeyboardButton("⭐⭐⭐ 3", callback_data=f"rate_{task_id}_3")],
            [InlineKeyboardButton("⭐⭐⭐⭐ 4", callback_data=f"rate_{task_id}_4")],
            [InlineKeyboardButton("⭐⭐⭐⭐⭐ 5", callback_data=f"rate_{task_id}_5")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"📝 <b>Оцените заявку #{task_id}</b>\n\nВыберите оценку от 1 до 5 звезд:",
            reply_markup=reply_markup,
            parse_mode='HTML'
        )

    async def message_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text("Пожалуйста, используйте команды для взаимодействия с ботом. Введите /help для списка команд.")

bot_instance = TelegramBot()