from fastapi import APIRouter, Depends, HTTPException, Query, Body
from typing import List, Optional
from .models import UserCreate, UserUpdate, UserOut, UserRole, UserStatus
from .crud import user_crud
from .dependencies import verify_internal_token
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/", response_model=UserOut)
async def create_user(user: UserCreate, current_user: dict = Depends(verify_internal_token)):
    logger.info(f"[USER-SERVICE] POST /users body={{'username': '{user.username}'}}")
    existing_user = await user_crud.get_user_by_username(user.username)
    if existing_user:
        raise HTTPException(status_code=400, detail="User with this username already exists")
    
    created = await user_crud.create_user(user)
    logger.info(f"[USER-SERVICE] create result ok={bool(created)}")
    if not created:
        raise HTTPException(status_code=500, detail="Failed to create user")
    return created

@router.post("/register", response_model=UserOut)
async def public_register(
    payload: dict = Body(...),
    current_user: dict = Depends(verify_internal_token)
):
    """Внутренний эндпоинт регистрации пользователя с паролем; вызывается из API-шлюза."""
    logger.info(f"[USER-SERVICE] POST /users/register keys={list(payload.keys())}")
    # verify_internal_token ensures only gateway can call this
    try:
        required = ["username", "password", "email", "full_name"]
        for field in required:
            if not payload.get(field):
                raise HTTPException(status_code=400, detail=f"Missing field: {field}")

        # Create user in Keycloak with provided password
        user_input = UserCreate(
            username=payload["username"],
            email=payload["email"],
            full_name=payload["full_name"],
            phone=payload.get("phone"),
            department=payload.get("department"),
            telegram_chat_id=payload.get("telegram_chat_id"),
        )
        created = await user_crud.create_user(user_input, password=payload["password"])
        logger.info(f"[USER-SERVICE] register result ok={bool(created)}")
        if not created:
            raise HTTPException(status_code=500, detail="Failed to register user")
        return created
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("[USER-SERVICE] Unexpected error on /users/register")
        raise HTTPException(status_code=500, detail="Unexpected error")

@router.get("/{user_id}", response_model=UserOut)
async def get_user(user_id: str, current_user: dict = Depends(verify_internal_token)):
    """Получить пользователя по ID"""
    logger.info(f"[USER-SERVICE] GET /users/{user_id}")
    user = await user_crud.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@router.get("/", response_model=List[UserOut])
async def get_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    role: Optional[UserRole] = Query(None),
    status: Optional[UserStatus] = Query(None),
    department: Optional[str] = Query(None),
    current_user: dict = Depends(verify_internal_token)
):
    logger.info(f"[USER-SERVICE] GET /users list skip={skip} limit={limit} role={role} status={status} dept={department}")
    return await user_crud.get_users(skip, limit, role, status, department)

@router.put("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: str, 
    user_update: UserUpdate, 
    current_user: dict = Depends(verify_internal_token)
):
    logger.info(f"[USER-SERVICE] PUT /users/{user_id} fields={list(user_update.model_dump(exclude_unset=True).keys())}")
    user = await user_crud.update_user(user_id, user_update)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@router.delete("/{user_id}")
async def delete_user(user_id: str, current_user: dict = Depends(verify_internal_token)):
    logger.info(f"[USER-SERVICE] DELETE /users/{user_id}")
    success = await user_crud.delete_user(user_id)
    if not success:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "User deleted successfully"}

@router.get("/telegram/{telegram_chat_id}", response_model=UserOut)
async def get_user_by_telegram_id(
    telegram_chat_id: str, 
    current_user: dict = Depends(verify_internal_token)
):
    logger.info(f"[USER-SERVICE] GET /users/telegram/{telegram_chat_id}")
    user = await user_crud.get_user_by_telegram_id(telegram_chat_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@router.put("/telegram/{telegram_chat_id}")
async def bind_telegram_by_username(
    telegram_chat_id: str,
    payload: dict = Body(...),
    current_user: dict = Depends(verify_internal_token)
):
    """Привязать telegram_chat_id к пользователю по username (из Telegram)."""
    username = payload.get('username')
    if not username:
        raise HTTPException(status_code=400, detail="username is required")
    # Найдём пользователя по username в Keycloak
    user = await user_crud.get_user_by_username(username)
    if not user:
        raise HTTPException(status_code=404, detail="User not found by username")
    # Обновим атрибут в Keycloak
    ok = await user_crud.keycloak.update_user_telegram_chat_id(user.id, telegram_chat_id)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to update telegram_chat_id")
    updated = await user_crud.get_user_by_id(user.id)
    return updated

@router.post("/{user_id}/login")
async def update_last_login(user_id: str, current_user: dict = Depends(verify_internal_token)):
    logger.info(f"[USER-SERVICE] POST /users/{user_id}/login")
    success = await user_crud.update_last_login(user_id)
    if not success:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "Last login updated"}
