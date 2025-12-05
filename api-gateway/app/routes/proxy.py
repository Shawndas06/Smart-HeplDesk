from fastapi import APIRouter, Depends, HTTPException, Header, Request
from fastapi.responses import Response, JSONResponse
from fastapi.responses import JSONResponse as FastJSONResponse
from fastapi import Response as FastResponse
import httpx
import os
from jose import JWTError, jwt
import logging
from fastapi import Body

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

router = APIRouter()

SERVICE_MAP = {
    "users": "http://user-service:8000",
    "locations": "http://inventory-service:8000",
    "tasks": "http://task-service:8000",
    "notifications": "http://notification-service:8000",
    "files": "http://file-service:8000",
    "auth": "http://keycloak:8080",
}

KEYCLOAK_BASE_URL = os.getenv("KEYCLOAK_URL", "http://keycloak:8080")
KEYCLOAK_REALM = os.getenv("KEYCLOAK_REALM", "master")
KEYCLOAK_CLIENT_ID = os.getenv("KEYCLOAK_CLIENT_ID", "web-dashboard")
KEYCLOAK_CLIENT_SECRET = os.getenv("KEYCLOAK_CLIENT_SECRET", None)

@router.api_route("/api/v1/{service_name}/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy_request(
    service_name: str,
    path: str,
    request: Request,
    authorization: str = Header(None),
    x_user_id: str = Header(None),
):
    # Обработка auth-эндпоинтов локально (без проверки авторизации прокси)
    if service_name == "auth":
        p = path.strip("/")
        if p == "token":
            try:
                body = await request.json()
            except Exception:
                body = {}
            return await direct_grant_login(payload=body)
        if p == "login":
            try:
                body = await request.json()
            except Exception:
                body = {}
            return await auth_login(payload=body)
        if p == "register":
            try:
                body = await request.json()
            except Exception:
                body = {}
            return await auth_register(payload=body)
        if p == "refresh":
            return await auth_refresh(request)
        if p == "logout":
            return await auth_logout()
        if p == "me":
            # Forward the same Authorization header
            return await auth_me(authorization=authorization)

    if service_name == "dashboard" and path.strip("/") == "stats":
        logger.info("[GATEWAY] Пропуск прокси для dashboard stats")
        return await get_dashboard_stats(authorization=authorization, x_user_id=x_user_id)

    if service_name not in SERVICE_MAP:
        raise HTTPException(status_code=404, detail="Service not found")
    
    user_id = None
    is_internal = False
    
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:] 
        internal_token = os.getenv("INTERNAL_TOKEN")
        
        if token == internal_token:
            user_id = x_user_id
            is_internal = True
        else:
            try:
                user_info = await verify_keycloak_token(token)
                if user_info:
                    user_id = user_info.get("sub")
                else:
                    jwt_secret = os.getenv("JWT_SECRET")
                    if jwt_secret:
                        payload = jwt.decode(token, jwt_secret, algorithms=["HS256"])
                        user_id = payload.get("sub")
                    else:
                        raise HTTPException(status_code=401, detail="Invalid token")
            except JWTError as e:
                raise HTTPException(status_code=401, detail="Invalid token")
    
    if not user_id and not is_internal:
        raise HTTPException(status_code=401, detail="Not authenticated")

    service_url = SERVICE_MAP[service_name]

# нормализуем path
    if path:
        if not path.startswith("/") and not path.startswith("?"):
            path = "/" + path.lstrip("/")
    else:
        path = ""

    if service_name == "tasks":
        target_url = f"{service_url.rstrip('/')}/tasks{path or '/'}"
    elif service_name == "users":
        target_url = f"{service_url.rstrip('/')}/users{path or '/'}"
    elif service_name == "locations":
        target_url = f"{service_url.rstrip('/')}/locations{path or '/'}"
    elif service_name == "files":
    # у файлов по ТЗ без конечного слэша
        target_url = f"{service_url.rstrip('/')}/files{path}"
    elif service_name == "notifications":
        target_url = f"{service_url.rstrip('/')}/notifications{path or '/'}"
    else:
        target_url = f"{service_url.rstrip('/')}{path}"

    
    headers = {}
    for key, value in request.headers.items():
        if key.lower() not in ['host', 'content-length']:
            headers[key] = value

    if user_id:
        headers['X-User-ID'] = user_id
    elif is_internal:
        headers['X-User-ID'] = 'internal'
    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            redacted_headers = {}
            if 'Authorization' in headers:
                redacted_headers['Authorization'] = '***redacted***'
            logger.info(f"[GATEWAY] → {request.method} {target_url} headers={redacted_headers}")
            response = await client.request(
                method=request.method,
                url=target_url,
                headers=headers,
                content=await request.body(),
                params=request.query_params,
                timeout=30.0
            )
            logger.info(f"[GATEWAY] ← {response.status_code} from {target_url} body_preview={response.text[:300]}")
            return Response(
                content=response.content,
                status_code=response.status_code,
                headers=dict(response.headers)
            )
            
        except httpx.RequestError as e:
            raise HTTPException(status_code=502, detail=f"Service unavailable: {str(e)}")

@router.post("/api/v1/auth/login")
async def auth_login(payload: dict = Body(...)):
    """Логин по паролю: выдаёт access_token, ставит refresh_token в cookie, возвращает профиль."""
    try:
        username = payload.get("username")
        password = payload.get("password")
        if not username or not password:
            raise HTTPException(status_code=400, detail="Missing credentials")

        token_url = f"{KEYCLOAK_BASE_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/token"
        form_data = {
            "grant_type": "password",
            "client_id": KEYCLOAK_CLIENT_ID,
            "username": username,
            "password": password,
            "scope": "openid profile email",
        }
        if KEYCLOAK_CLIENT_SECRET:
            form_data["client_secret"] = KEYCLOAK_CLIENT_SECRET

        logger.info(f"[AUTH] → POST {token_url} form_data={{grant_type, client_id, username, password, scope}}")
        async with httpx.AsyncClient() as client:
            token_resp = await client.post(token_url, data=form_data, headers={"Content-Type": "application/x-www-form-urlencoded"})
        logger.info(f"[AUTH] ← {token_resp.status_code} token_resp body={token_resp.text}")
        if token_resp.status_code != 200:
            logger.error(f"Keycloak login error {token_resp.status_code}: {token_resp.text}")
            try:
                detail = token_resp.json()
            except Exception:
                detail = token_resp.text
            raise HTTPException(status_code=401, detail={"message": "Authentication failed", "keycloak": detail})

        token_data = token_resp.json()

        # Fetch userinfo
        async with httpx.AsyncClient() as client:
            userinfo_resp = await client.get(
                f"{KEYCLOAK_BASE_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/userinfo",
                headers={"Authorization": f"Bearer {token_data.get('access_token')}"}
            )
        logger.info(f"[AUTH] userinfo status={userinfo_resp.status_code} body={userinfo_resp.text}")
        userinfo = userinfo_resp.json() if userinfo_resp.status_code == 200 else {}

        response = FastJSONResponse({
            "access_token": token_data.get("access_token"),
            "expires_in": token_data.get("expires_in"),
            "token_type": token_data.get("token_type"),
            "user": userinfo,
        })
        refresh_token = token_data.get("refresh_token")
        if refresh_token:
            response.set_cookie(
                key="refresh_token",
                value=refresh_token,
                httponly=True,
                secure=False,
                samesite="lax",
                path="/",
                max_age=token_data.get("refresh_expires_in", 1800)
            )
        return response
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="Auth login error")

@router.post("/api/v1/auth/register")
async def auth_register(payload: dict = Body(...)):
    """Регистрация пользователя через user-service и автоматический вход."""
    try:
        required = ["username", "password", "email", "full_name"]
        for field in required:
            if not payload.get(field):
                raise HTTPException(status_code=400, detail=f"Missing field: {field}")

        internal_token = os.getenv("INTERNAL_TOKEN")
        user_service_url = f"{SERVICE_MAP['users'].rstrip('/')}/users/register"
        logger.info(f"[AUTH] → POST {user_service_url} body={{username, email, full_name, ...}}")
        async with httpx.AsyncClient() as client:
            create_resp = await client.post(
                user_service_url,
                json={
                    "username": payload["username"],
                    "email": payload["email"],
                    "full_name": payload["full_name"],
                    "phone": payload.get("phone"),
                    "department": payload.get("department"),
                    "telegram_chat_id": payload.get("telegram_chat_id"),
                    "password": payload["password"],
                },
                headers={
                    "Authorization": f"Bearer {internal_token}",
                    "X-User-ID": "internal",
                }
            )
        logger.info(f"[AUTH] ← {create_resp.status_code} register body={create_resp.text}")
        if create_resp.status_code not in (200, 201):
            raise HTTPException(status_code=create_resp.status_code, detail="Registration failed")

        # Auto-login
        return await auth_login({
            "username": payload["username"],
            "password": payload["password"],
        })
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Auth register error")

@router.post("/api/v1/auth/refresh")
async def auth_refresh(request: Request):
    """Обновление access_token по httpOnly refresh cookie."""
    try:
        refresh_token = request.cookies.get("refresh_token")
        if not refresh_token:
            raise HTTPException(status_code=401, detail="Missing refresh token")

        token_url = f"{KEYCLOAK_BASE_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/token"
        form_data = {
            "grant_type": "refresh_token",
            "client_id": KEYCLOAK_CLIENT_ID,
            "refresh_token": refresh_token,
        }
        if KEYCLOAK_CLIENT_SECRET:
            form_data["client_secret"] = KEYCLOAK_CLIENT_SECRET

        logger.info(f"[AUTH] → POST {token_url} form_data={{grant_type, client_id, refresh_token}}")
        async with httpx.AsyncClient() as client:
            token_resp = await client.post(token_url, data=form_data, headers={"Content-Type": "application/x-www-form-urlencoded"})
        logger.info(f"[AUTH] ← {token_resp.status_code} refresh body={token_resp.text}")
        if token_resp.status_code != 200:
            logger.error(f"Keycloak refresh error {token_resp.status_code}: {token_resp.text}")
            try:
                detail = token_resp.json()
            except Exception:
                detail = token_resp.text
            raise HTTPException(status_code=401, detail={"message": "Refresh failed", "keycloak": detail})

        token_data = token_resp.json()
        response = FastJSONResponse({
            "access_token": token_data.get("access_token"),
            "expires_in": token_data.get("expires_in"),
            "token_type": token_data.get("token_type"),
        })
        new_refresh = token_data.get("refresh_token")
        if new_refresh:
            response.set_cookie(
                key="refresh_token",
                value=new_refresh,
                httponly=True,
                secure=False,
                samesite="lax",
                path="/",
                max_age=token_data.get("refresh_expires_in", 1800)
            )
        return response
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Auth refresh error")

@router.post("/api/v1/auth/logout")
async def auth_logout():
    """Очистка refresh cookie."""
    response = FastJSONResponse({"message": "Logged out"})
    response.delete_cookie("refresh_token", path="/")
    return response

@router.get("/api/v1/auth/me")
async def auth_me(authorization: str = Header(None)):
    """Вернуть профиль текущего пользователя по access_token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    access_token = authorization[7:]
    logger.info(f"[AUTH] /me token_prefix={access_token[:12]}...")
    try:
        async with httpx.AsyncClient() as client:
            userinfo_resp = await client.get(
                f"{KEYCLOAK_BASE_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/userinfo",
                headers={"Authorization": f"Bearer {access_token}"}
            )
        logger.info(f"[AUTH] /me userinfo status={userinfo_resp.status_code} body={userinfo_resp.text}")
        if userinfo_resp.status_code != 200:
            try:
                detail = userinfo_resp.json()
            except Exception:
                detail = userinfo_resp.text
            raise HTTPException(status_code=401, detail={"message": "Invalid token", "keycloak": detail})

        userinfo = userinfo_resp.json()

        # Optionally enrich from user-service
        internal_token = os.getenv("INTERNAL_TOKEN")
        user_id = userinfo.get("sub")
        enriched = None
        if user_id:
            try:
                async with httpx.AsyncClient() as client:
                    u_resp = await client.get(
                        f"{SERVICE_MAP['users'].rstrip('/')}/users/{user_id}",
                        headers={
                            "Authorization": f"Bearer {internal_token}",
                            "X-User-ID": "internal",
                        }
                    )
                if u_resp.status_code == 200:
                    enriched = u_resp.json()
            except Exception:
                enriched = None

        return {"user": enriched or userinfo}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Auth me error")

@router.post("/api/v1/auth/token")
async def direct_grant_login(payload: dict = Body(...)):
    try:
        username = payload.get("username")
        password = payload.get("password")
        if not username or not password:
            raise HTTPException(status_code=400, detail="Missing credentials")

        token_url = f"{KEYCLOAK_BASE_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/token"
        form_data = {
            "grant_type": "password",
            "client_id": KEYCLOAK_CLIENT_ID,
            "username": username,
            "password": password,
        }
        if KEYCLOAK_CLIENT_SECRET:
            form_data["client_secret"] = KEYCLOAK_CLIENT_SECRET

        async with httpx.AsyncClient() as client:
            response = await client.post(token_url, data=form_data, headers={"Content-Type": "application/x-www-form-urlencoded"})
        if response.status_code != 200:
            raise HTTPException(status_code=response.status_code, detail="Authentication failed")

        data = response.json()
        return {
            "access_token": data.get("access_token"),
            "refresh_token": data.get("refresh_token"),
            "expires_in": data.get("expires_in"),
            "refresh_expires_in": data.get("refresh_expires_in"),
            "token_type": data.get("token_type"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="Auth proxy error")

@router.get("/api/v1/dashboard/stats")
async def get_dashboard_stats(
    authorization: str = Header(None),
    x_user_id: str = Header(None),
):
    """Get dashboard statistics by aggregating data from multiple services"""
    try:
        user_id = None
        if authorization and authorization.startswith("Bearer "):
            token = authorization[7:]
            internal_token = os.getenv("INTERNAL_TOKEN")
            
            if token == internal_token:
                user_id = x_user_id
            else:
                jwt_secret = os.getenv("JWT_SECRET")
                try:
                    payload = jwt.decode(token, jwt_secret, algorithms=["HS256"])
                    user_id = payload.get("sub")
                except JWTError:
                    raise HTTPException(status_code=401, detail="Invalid token")
        
        if not user_id:
            raise HTTPException(status_code=401, detail="Not authenticated")
        
        async with httpx.AsyncClient() as client:
            tasks_response = await client.get(
                f"{SERVICE_MAP['tasks']}/tasks/",
                headers={
                    "Authorization": f"Bearer {os.getenv('INTERNAL_TOKEN')}",
                    "X-User-ID": user_id or "internal",
                }
            )
            tasks = tasks_response.json() if tasks_response.status_code == 200 else []   
            total_tasks = len(tasks)
            def _status_upper(t):
                val = t.get('status')
                return val.upper() if isinstance(val, str) else val
            open_tasks = len([t for t in tasks if _status_upper(t) == 'OPEN'])
            in_progress_tasks = len([t for t in tasks if _status_upper(t) == 'IN_PROGRESS'])
            resolved_tasks = len([t for t in tasks if _status_upper(t) == 'RESOLVED'])
            closed_tasks = len([t for t in tasks if _status_upper(t) == 'CLOSED'])
            
            tasks_by_priority = {}
            for task in tasks:
                priority_val = task.get('priority', 'MEDIUM')
                priority = priority_val.upper() if isinstance(priority_val, str) else priority_val
                tasks_by_priority[priority] = tasks_by_priority.get(priority, 0) + 1
            
            tasks_by_category = {}
            for task in tasks:
                category = task.get('category', 'Other')
                tasks_by_category[category] = tasks_by_category.get(category, 0) + 1
            
            stats_result = {
                "total_tasks": total_tasks,
                "open_tasks": open_tasks,
                "in_progress_tasks": in_progress_tasks,
                "resolved_tasks": resolved_tasks,
                "closed_tasks": closed_tasks,
                "avg_resolution_time": 24,
                "tasks_by_priority": tasks_by_priority,
                "tasks_by_category": tasks_by_category
            }
            return stats_result
            
    except Exception as e:
        logger.error(f"Error getting dashboard stats: {e}")
        return {
            "total_tasks": 0,
            "open_tasks": 0,
            "in_progress_tasks": 0,
            "resolved_tasks": 0,
            "closed_tasks": 0,
            "avg_resolution_time": 0,
            "tasks_by_priority": {},
            "tasks_by_category": {}
        }

async def verify_keycloak_token(token: str) -> dict:
    """Проверка JWT токена через Keycloak"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{KEYCLOAK_BASE_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/userinfo",
                headers={"Authorization": f"Bearer {token}"}
            )
            if response.status_code == 200:
                return response.json()
            else:
                return None
    except Exception as e:
        return None

async def get_keycloak_public_key():
    """Получение публичного ключа Keycloak для проверки JWT"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{KEYCLOAK_BASE_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/certs"
            )
            if response.status_code == 200:
                return response.json()
            return None
    except Exception as e:
        return None