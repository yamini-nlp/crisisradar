import hashlib
import hmac
import math
import time
from collections import deque
from datetime import UTC, datetime, timedelta

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from app.api.v1.schemas import LoginRequestSchema, TokenResponseSchema
from app.core.config import settings
from app.core.logging import get_logger

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = get_logger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name=settings.API_KEY_HEADER, auto_error=False)

MAX_TRACKED_CLIENTS = 10000


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def _build_users() -> dict[str, dict[str, str]]:
    users: dict[str, dict[str, str]] = {}
    for username, password, role in (
        (settings.ADMIN_USERNAME, settings.ADMIN_PASSWORD, "admin"),
        (settings.ANALYST_USERNAME, settings.ANALYST_PASSWORD, "analyst"),
    ):
        if username and password:
            users[username] = {
                "username": username,
                "hashed_password": hash_password(password),
                "role": role,
            }
    return users


USERS = _build_users()
API_KEY_DIGESTS = [hashlib.sha256(key.encode("utf-8")).digest() for key in settings.api_keys_list]
DUMMY_HASH = hash_password("crisisradar-timing-equalizer")

if not USERS and not API_KEY_DIGESTS:
    logger.warning("auth_no_credentials_configured")


class LoginThrottle:
    def __init__(self, max_failures: int, window_seconds: int):
        self._max_failures = max_failures
        self._window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = {}

    def _prune(self, key: str, now: float) -> deque[float] | None:
        entries = self._failures.get(key)
        if entries is None:
            return None
        while entries and now - entries[0] > self._window_seconds:
            entries.popleft()
        if not entries:
            del self._failures[key]
            return None
        return entries

    def retry_after(self, key: str) -> int:
        now = time.monotonic()
        entries = self._prune(key, now)
        if entries is None or len(entries) < self._max_failures:
            return 0
        return max(1, math.ceil(self._window_seconds - (now - entries[0])))

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        if key not in self._failures and len(self._failures) >= MAX_TRACKED_CLIENTS:
            self._failures.pop(next(iter(self._failures)))
        self._failures.setdefault(key, deque()).append(now)
        self._prune(key, now)

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)


login_throttle = LoginThrottle(
    settings.LOGIN_RATE_LIMIT_ATTEMPTS, settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS
)


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    now = datetime.now(UTC)
    to_encode = data.copy()
    to_encode.update(
        {
            "iat": now,
            "exp": now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)),
        }
    )
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _api_key_is_valid(api_key: str) -> bool:
    digest = hashlib.sha256(api_key.encode("utf-8")).digest()
    matched = False
    for known in API_KEY_DIGESTS:
        if hmac.compare_digest(known, digest):
            matched = True
    return matched


def resolve_user(token: str | None, api_key: str | None) -> dict[str, str] | None:
    if api_key and _api_key_is_valid(api_key):
        return {"username": "api_client", "role": "analyst"}

    if token:
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        except JWTError:
            return None
        username = payload.get("sub")
        user = USERS.get(username) if isinstance(username, str) else None
        if user:
            return {"username": user["username"], "role": user["role"]}
    return None


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    api_key: str | None = Security(api_key_header),
) -> dict[str, str]:
    if credentials and not api_key:
        decode_token(credentials.credentials)

    user = resolve_user(credentials.credentials if credentials else None, api_key)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


@router.post("/login", response_model=TokenResponseSchema, summary="Obtain JWT token")
async def login(payload: LoginRequestSchema, request: Request):
    client_key = request.client.host if request.client else "unknown"
    retry_after = login_throttle.retry_after(client_key)
    if retry_after:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts",
            headers={"Retry-After": str(retry_after)},
        )

    user = USERS.get(payload.username)
    password_ok = verify_password(payload.password, user["hashed_password"] if user else DUMMY_HASH)
    if not user or not password_ok:
        login_throttle.record_failure(client_key)
        logger.warning("login_failed", username=payload.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    login_throttle.reset(client_key)
    token = create_access_token({"sub": user["username"], "role": user["role"]})
    logger.info("login_success", username=user["username"])
    return TokenResponseSchema(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        username=user["username"],
        role=user["role"],
    )


@router.get("/me", summary="Current user info")
async def get_me(current_user: dict = Depends(get_current_user)):
    return {"username": current_user["username"], "role": current_user["role"]}
