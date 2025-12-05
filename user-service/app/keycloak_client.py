import httpx
import os
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from .models import UserOut, UserRole, UserStatus
from datetime import datetime

assert datetime is not None, "datetime import failed"

logger = logging.getLogger(__name__)

class KeycloakClient:
    def __init__(self):
        self.keycloak_url = os.getenv("KEYCLOAK_URL", "http://keycloak:8080")
        self.realm = os.getenv("KEYCLOAK_REALM", "master")
        self.admin_username = os.getenv("KEYCLOAK_ADMIN_USERNAME", "admin")
        self.admin_password = os.getenv("KEYCLOAK_ADMIN_PASSWORD", "admin")
        self.client_id = os.getenv("KEYCLOAK_CLIENT_ID", "admin-cli")
        self.access_token = None
    
    async def get_admin_token(self) -> str:
        """Получение токена администратора Keycloak"""
        if self.access_token:
            return self.access_token
            
        async with httpx.AsyncClient() as client:
            data = {
                "username": self.admin_username,
                "password": self.admin_password,
                "grant_type": "password",
                "client_id": self.client_id
            }
            response = await client.post(
                f"{self.keycloak_url}/realms/{self.realm}/protocol/openid-connect/token",
                data=data
            )
            if response.status_code == 200:
                token_data = response.json()
                self.access_token = token_data["access_token"]
                return self.access_token
            else:
                raise Exception(f"Failed to get admin token: {response.status_code}")

    async def create_user_with_password(
        self,
        username: str,
        email: str,
        first_name: str,
        last_name: str,
        password: str,
        attributes: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Create a user in Keycloak and set a non-temporary password. Returns user ID."""
        token = await self.get_admin_token()
        payload = {
            "username": username,
            "email": email,
            "firstName": first_name or "",
            "lastName": last_name or "",
            "enabled": True,
            "attributes": attributes or {},
            "credentials": [
                {
                    "type": "password",
                    "value": password,
                    "temporary": False,
                }
            ],
        }
        async with httpx.AsyncClient() as client:
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            resp = await client.post(
                f"{self.keycloak_url}/admin/realms/{self.realm}/users",
                headers=headers,
                json=payload,
            )
        if resp.status_code in (201, 204):
            # Location header like: .../users/{id}
            location = resp.headers.get("Location", "")
            if location and "/users/" in location:
                return location.rsplit("/", 1)[-1]
            # Some Keycloak versions return 201 without Location; attempt to lookup by username
            user = await self.get_user_by_username(username)
            return user.id if user else None
        else:
            logger.error(f"Failed to create user: {resp.status_code} {resp.text}")
            return None
    
    async def get_users(self, skip: int = 0, limit: int = 25, role: Optional[str] = None) -> List[UserOut]:
        """Получение списка пользователей из Keycloak"""
        token = await self.get_admin_token()
        
        async with httpx.AsyncClient() as client:
            headers = {"Authorization": f"Bearer {token}"}
            params = {"first": skip, "max": limit}
            
            response = await client.get(
                f"{self.keycloak_url}/admin/realms/{self.realm}/users",
                headers=headers,
                params=params
            )
            
            if response.status_code == 200:
                users_data = response.json()
                users = []
                for user_data in users_data:
                    roles_response = await client.get(
                        f"{self.keycloak_url}/admin/realms/{self.realm}/users/{user_data['id']}/role-mappings/realm",
                        headers=headers
                    )
                    roles = []
                    if roles_response.status_code == 200:
                        roles = [role["name"] for role in roles_response.json()]

                    user_role = UserRole.EMPLOYEE
                    if "admin" in roles:
                        user_role = UserRole.ADMIN
                    elif "dispatcher" in roles:
                        user_role = UserRole.DISPATCHER
                    elif "executor" in roles:
                        user_role = UserRole.EXECUTOR
                    if role and user_role.value != role:
                        continue
                    
                    user = UserOut(
                        id=user_data["id"],
                        username=user_data.get("username", ""),
                        email=user_data.get("email", ""),
                        full_name=user_data.get("firstName", "") + " " + user_data.get("lastName", ""),
                        phone=user_data.get("attributes", {}).get("phone", [None])[0] if user_data.get("attributes", {}).get("phone") else None,
                        role=user_role,
                        department=user_data.get("attributes", {}).get("department", [None])[0] if user_data.get("attributes", {}).get("department") else None,
                        telegram_chat_id=user_data.get("attributes", {}).get("telegram_chat_id", [None])[0] if user_data.get("attributes", {}).get("telegram_chat_id") else None,
                        status=UserStatus.ACTIVE if user_data.get("enabled", True) else UserStatus.INACTIVE,
                        created_at=datetime.fromtimestamp(user_data.get("createdTimestamp", 0) / 1000) if user_data.get("createdTimestamp") else datetime.now(),
                        updated_at=datetime.now(),
                        last_login=datetime.fromtimestamp(user_data.get("lastLoginTimestamp", 0) / 1000) if user_data.get("lastLoginTimestamp") else None
                    )
                    users.append(user)
                
                return users
            else:
                logger.error(f"Failed to get users: {response.status_code}")
                return []
    
    async def get_user_by_id(self, user_id: str) -> Optional[UserOut]:
        """Получение пользователя по ID из Keycloak"""
        token = await self.get_admin_token()
        
        async with httpx.AsyncClient() as client:
            headers = {"Authorization": f"Bearer {token}"}
            
            response = await client.get(
                f"{self.keycloak_url}/admin/realms/{self.realm}/users/{user_id}",
                headers=headers
            )
            
            if response.status_code == 200:
                user_data = response.json()
                return self._convert_keycloak_user(user_data)
            else:
                return None
    
    async def get_user_by_username(self, username: str) -> Optional[UserOut]:
        """Получение пользователя по username из Keycloak"""
        token = await self.get_admin_token()
        
        async with httpx.AsyncClient() as client:
            headers = {"Authorization": f"Bearer {token}"}
            params = {"username": username}
            
            response = await client.get(
                f"{self.keycloak_url}/admin/realms/{self.realm}/users",
                headers=headers,
                params=params
            )
            
            if response.status_code == 200:
                users_data = response.json()
                if users_data:
                    return self._convert_keycloak_user(users_data[0])
            return None

    async def update_user_telegram_chat_id(self, user_id: str, telegram_chat_id: str) -> bool:
        """Обновить/установить attributes.telegram_chat_id у пользователя в Keycloak."""
        token = await self.get_admin_token()
        async with httpx.AsyncClient() as client:
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            # Получаем текущего пользователя
            resp = await client.get(
                f"{self.keycloak_url}/admin/realms/{self.realm}/users/{user_id}",
                headers=headers
            )
            if resp.status_code != 200:
                logger.error(f"Failed to fetch user before update: {resp.status_code}")
                return False
            user_body = resp.json()
            attributes = user_body.get("attributes", {}) or {}
            # В Keycloak атрибуты — массивы
            attributes["telegram_chat_id"] = [str(telegram_chat_id)]
            user_body["attributes"] = attributes
            # PUT полного тела
            put_resp = await client.put(
                f"{self.keycloak_url}/admin/realms/{self.realm}/users/{user_id}",
                headers=headers,
                json=user_body
            )
            if put_resp.status_code in (204, 200):
                return True
            logger.error(f"Failed to update user attributes: {put_resp.status_code} {put_resp.text}")
            return False
    
    def _convert_keycloak_user(self, user_data: Dict[str, Any]) -> UserOut:
        """Конвертация пользователя из Keycloak в UserOut"""
        attributes = user_data.get("attributes", {})

        user_role = UserRole.EMPLOYEE
        
        return UserOut(
            id=user_data["id"],
            username=user_data.get("username", ""),
            email=user_data.get("email", ""),
            full_name=f"{user_data.get('firstName', '')} {user_data.get('lastName', '')}".strip(),
            phone=attributes.get("phone", [None])[0] if attributes.get("phone") else None,
            role=user_role,
            department=attributes.get("department", [None])[0] if attributes.get("department") else None,
            telegram_chat_id=attributes.get("telegram_chat_id", [None])[0] if attributes.get("telegram_chat_id") else None,
            status=UserStatus.ACTIVE if user_data.get("enabled", True) else UserStatus.INACTIVE,
            created_at=datetime.fromtimestamp(user_data.get("createdTimestamp", 0) / 1000) if user_data.get("createdTimestamp") else datetime.now(),
            updated_at=datetime.now(),
            last_login=datetime.fromtimestamp(user_data.get("lastLoginTimestamp", 0) / 1000) if user_data.get("lastLoginTimestamp") else None
        )

keycloak_client = KeycloakClient()
