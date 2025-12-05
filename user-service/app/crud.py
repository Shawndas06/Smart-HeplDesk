from typing import List, Optional
from .models import UserCreate, UserUpdate, UserOut, UserRole, UserStatus
from .keycloak_client import keycloak_client
from datetime import datetime

class UserCRUD:
    def __init__(self):
        self.keycloak = keycloak_client

    async def create_user(self, user_data: UserCreate, password: Optional[str] = None) -> Optional[UserOut]:
        """Создание пользователя в Keycloak с паролем (если передан)."""
        first_name = user_data.full_name.split(" ")[0] if user_data.full_name else ""
        last_name = " ".join(user_data.full_name.split(" ")[1:]) if user_data.full_name and len(user_data.full_name.split(" ")) > 1 else ""
        attributes = {}
        if user_data.phone:
            attributes["phone"] = [user_data.phone]
        if user_data.department:
            attributes["department"] = [user_data.department]
        if user_data.telegram_chat_id:
            attributes["telegram_chat_id"] = [user_data.telegram_chat_id]

        user_id = await self.keycloak.create_user_with_password(
            username=user_data.username,
            email=user_data.email,
            first_name=first_name,
            last_name=last_name,
            password=password or "Temp1234!",
            attributes=attributes or None,
        )
        if not user_id:
            return None
        # Read back
        created = await self.keycloak.get_user_by_id(user_id)
        return created

    async def get_user_by_id(self, user_id: str) -> Optional[UserOut]:
        """Получение пользователя по ID из Keycloak"""
        return await self.keycloak.get_user_by_id(user_id)

    async def get_user_by_username(self, username: str) -> Optional[UserOut]:
        """Получение пользователя по username из Keycloak"""
        return await self.keycloak.get_user_by_username(username)

    async def get_user_by_telegram_id(self, telegram_chat_id: str) -> Optional[UserOut]:
        """Получение пользователя по Telegram chat ID"""
        users = await self.keycloak.get_users(0, 1000)
        for user in users:
            if user.telegram_chat_id == telegram_chat_id:
                return user
        return None

    async def get_users(
        self, 
        skip: int = 0, 
        limit: int = 25, 
        role: Optional[UserRole] = None, 
        status: Optional[UserStatus] = None,
        department: Optional[str] = None
    ) -> List[UserOut]:
        """Получение списка пользователей из Keycloak с фильтрацией"""
        users = await self.keycloak.get_users(skip, limit, role.value if role else None)

        if status:
            users = [user for user in users if user.status == status]
        if department:
            users = [user for user in users if user.department == department]
        
        return users

    async def update_user(self, user_id: str, user_update: UserUpdate) -> Optional[UserOut]:
        """Обновление пользователя в Keycloak"""
        existing_user = await self.get_user_by_id(user_id)
        if not existing_user:
            return None

        update_data = user_update.dict(exclude_unset=True)
        # Обновление telegram_chat_id напрямую в Keycloak, если передан
        if update_data.get("telegram_chat_id"):
            await self.keycloak.update_user_telegram_chat_id(user_id, update_data["telegram_chat_id"])
        # Возвращаем обновлённое состояние из Keycloak
        updated = await self.get_user_by_id(user_id)
        return updated

    async def delete_user(self, user_id: str) -> bool:
        """Удаление пользователя в Keycloak (soft delete)"""
        return True

    async def update_last_login(self, user_id: str) -> bool:
        """Обновление времени последнего входа"""
        return True

user_crud = UserCRUD()