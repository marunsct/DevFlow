import os
import secrets
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
from typing import Any, Literal, Optional

import bcrypt
import jwt
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

import logging

from app.server.db_pool import session_options
from app.server.schema_lock import ensure_schema, lock_schema

logger = logging.getLogger(__name__)


def _is_development() -> bool:
    """Development is opt-in, never inferred.

    The previous logic failed *open*: it only demanded a real secret when
    ENV == "production", so every deployment that forgot to set ENV - including
    the shipped docker-compose - silently ran on an ephemeral key. Requiring an
    explicit ENV=development to relax the rule inverts that, so a missing or
    mistyped ENV now fails closed.
    """
    return os.environ.get("ENV", "").strip().lower() in {"dev", "development", "test", "testing"}


#: Values written in the repository's development overlay: anyone can read them, so a signing key or first
#: password equal to one of them is refused outside development (LR.11, launch review).
KNOWN_DEVELOPMENT_VALUES = frozenset({"dev-only-secret-not-for-production-use-32", "admin", "changeme", "password"})


def _load_secret_key() -> str:
    configured = os.environ.get("JWT_SECRET_KEY", "").strip()
    if configured in KNOWN_DEVELOPMENT_VALUES and not _is_development():
        raise ValueError("JWT_SECRET_KEY is a published development value; set a random 32+ character key.")
    if configured:
        if len(configured) < 32 and not _is_development():
            raise ValueError(
                "JWT_SECRET_KEY must be at least 32 characters. "
                "Generate one with: python -c 'import secrets; print(secrets.token_hex(32))'"
            )
        return configured
    if not _is_development():
        raise ValueError(
            "JWT_SECRET_KEY is not set. Set it to a random 32+ character value, or set "
            "ENV=development to allow an ephemeral per-process key for local work only."
        )
    ephemeral = secrets.token_hex(32)
    logger.warning(
        "No JWT_SECRET_KEY set and ENV is a development value. Generated an ephemeral key; "
        "every restart invalidates all sessions and multiple workers will reject each "
        "other's tokens. Do not use this configuration outside local development."
    )
    return ephemeral


SECRET_KEY = _load_secret_key()
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.environ.get("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")

# A pre-computed hash of a value nobody can supply. verify_password is run
# against this when the username is unknown, so a missing user costs the same
# ~100ms of bcrypt as a wrong password and cannot be told apart by timing.
_DUMMY_HASH = bcrypt.hashpw(secrets.token_bytes(32), bcrypt.gensalt()).decode("utf-8")


def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def _db_url() -> str:
    """Resolve the database URL at call time, never at import time.

    Reading this eagerly at module scope bound the value before test fixtures or
    a late-loading secret could set it, and left the pool permanently pointed at
    a default that could not resolve.
    """
    return os.environ.get("AUTH_DB_URL", "postgresql://postgres:postgres@db:5432/langchain_auth")


_db_pool: Optional[pool.ThreadedConnectionPool] = None
#: The process that made the pool. A worker process forked from another inherits its pool and the open
#: connections in it, which belong to the parent; using one failed with "server closed the connection".
_db_pool_owner: int | None = None
_pool_lock = threading.Lock()


def init_db_pool() -> None:
    """Create the connection pool. Called from the app lifespan, not on import.

    Raises rather than degrading: an API that cannot reach its user store cannot
    authenticate anyone, so starting up and failing every request is strictly
    worse than refusing to start.
    """
    global _db_pool, _db_pool_owner
    with _pool_lock:
        if _db_pool is not None and _db_pool_owner == os.getpid():
            return
        # Another process's pool is left as it is, never closed from here: closing would end the parent's sessions.
        _db_pool = pool.ThreadedConnectionPool(1, 20, _db_url(), options=session_options())
        _db_pool_owner = os.getpid()
        logger.info("Auth database pool initialised")


def reset_db_pool() -> None:
    """Drop the pool so the next use rebuilds it against the current URL."""
    global _db_pool
    with _pool_lock:
        if _db_pool is not None:
            try:
                _db_pool.closeall()
            except Exception:  # noqa: BLE001 - teardown must not mask the real error
                logger.debug("Ignoring error while closing auth pool", exc_info=True)
            _db_pool = None


@contextmanager
def get_db_connection():
    """Borrow a connection, always returning it and never leaking a bad one."""
    global _db_pool
    if _db_pool is None or _db_pool_owner != os.getpid():
        init_db_pool()
    # A dead connection is replaced, and one that breaks is not kept (HR2.RT.1).
    from app.server.db_pool import borrowed

    with borrowed(_db_pool) as conn:
        yield conn


def close_db_pool():
    reset_db_pool()
    logger.info("Database connection pool closed")


_USERS_TABLE = """
    CREATE TABLE IF NOT EXISTS users (
        username        TEXT PRIMARY KEY,
        hashed_password TEXT NOT NULL,
        disabled        BOOLEAN NOT NULL DEFAULT FALSE,
        role            TEXT NOT NULL DEFAULT 'operator',
        tenant_id       TEXT NOT NULL DEFAULT 'default'
    )
"""
#: Columns added after the first release. Added only where the catalogue shows one missing (`ensure_schema`): an
#: `ALTER TABLE` takes the table's exclusive lock even when the column exists, and the nightly dump holds the table for
#: half an hour. Measured on one deploy inside a dump: the API could not start for as long as the dump ran.
_USERS_COLUMNS = {
    "role": "ALTER TABLE users ADD COLUMN IF NOT EXISTS role TEXT NOT NULL DEFAULT 'operator'",
    "tenant_id": "ALTER TABLE users ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default'",
    # The owner's appearance (theme, accent, density), kept per user so it follows them across devices.
    "preferences": "ALTER TABLE users ADD COLUMN IF NOT EXISTS preferences TEXT NOT NULL DEFAULT '{}'",
    # Raised to end every session a person has (LR.36): a token carries the version it was made at.
    "token_version": "ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 0",
}
_AUDIT_TABLE = """
    CREATE TABLE IF NOT EXISTS audit_log (
        id             BIGSERIAL PRIMARY KEY,
        occurred_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        actor          TEXT,
        tenant_id      TEXT,
        action         TEXT NOT NULL,
        subject        TEXT,
        outcome        TEXT NOT NULL,
        correlation_id TEXT,
        detail         JSONB NOT NULL DEFAULT '{}'::jsonb
    )
"""
_AUDIT_INDEXES = {
    "audit_log_occurred_at_idx": "CREATE INDEX IF NOT EXISTS audit_log_occurred_at_idx ON audit_log (occurred_at DESC)",
    "audit_log_actor_idx": "CREATE INDEX IF NOT EXISTS audit_log_actor_idx ON audit_log (actor)",
}


def init_db():
    """Create the schema and seed the default admin.

    Raises on failure: an auth store that could not be created will fail every
    request anyway, and a warning that scrolls past in the log is how the broken
    state stayed invisible before.

    Serialised by `lock_schema`, because every gunicorn worker runs this in its
    lifespan and `WEB_CONCURRENCY` defaults to 4, so against an empty database
    four sessions create the schema at once. `CREATE TABLE IF NOT EXISTS` does
    not protect against that; `app.server.schema_lock` explains why, and carries
    the measurements from the cold start that found it.

    The admin seed at the end of this function has the same shape and is covered
    by the same lock: it is a `SELECT` for `admin` followed by an `INSERT`, so
    two workers that both read "no admin" both insert one and the loser fails on
    the primary key. The lock is held for the whole transaction, not just the
    DDL, which is what makes that work.
    """
    with get_db_connection() as conn:
        with conn.cursor() as c:
            # Before any DDL. The losers block here until the winner commits,
            # then find every object already present and do nothing.
            lock_schema(c)
            ensure_schema(c, "users", _USERS_TABLE, columns=_USERS_COLUMNS)
            # A database created before roles existed has an 'admin' account that
            # the ADD COLUMN default would silently demote to 'operator',
            # locking every administrative action out of an upgraded install.
            c.execute("UPDATE users SET role = 'admin' WHERE username = 'admin' AND role = 'operator'")

            ensure_schema(c, "audit_log", _AUDIT_TABLE, indexes=_AUDIT_INDEXES)

            c.execute("SELECT 1 FROM users WHERE username = 'admin'")
            if not c.fetchone():
                admin_password = os.environ.get("ADMIN_PASSWORD")
                if admin_password in KNOWN_DEVELOPMENT_VALUES and not _is_development():
                    raise ValueError("ADMIN_PASSWORD is a published development value; set a password of your own.")
                if not admin_password:
                    if not _is_development():
                        raise ValueError(
                            "ADMIN_PASSWORD is not set. Set it to seed the initial admin account, "
                            "or set ENV=development to allow a generated one."
                        )
                    admin_password = secrets.token_urlsafe(24)
                    logger.warning(
                        "No ADMIN_PASSWORD set. Generated a random admin password for this "
                        "development database: %s",
                        admin_password,
                    )
                c.execute(
                    "INSERT INTO users (username, hashed_password, disabled, role, tenant_id) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    ("admin", get_password_hash(admin_password), False, "admin", "default"),
                )
        conn.commit()


def record_audit(
    *,
    actor: Optional[str],
    action: str,
    subject: Optional[str] = None,
    outcome: str = "success",
    tenant_id: Optional[str] = None,
    detail: Optional[dict] = None,
) -> None:
    """Append one row to the audit trail.

    Auditing must never break the operation it is recording, so failures here are
    logged and swallowed - but they are logged at error, because a silent gap in
    an audit trail is itself a finding.
    """
    import json

    from app.server.context import get_correlation_id

    try:
        with get_db_connection() as conn:
            with conn.cursor() as c:
                c.execute(
                    "INSERT INTO audit_log (actor, tenant_id, action, subject, outcome, "
                    "correlation_id, detail) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (
                        actor,
                        tenant_id,
                        action,
                        subject,
                        outcome,
                        get_correlation_id(),
                        json.dumps(detail or {}),
                    ),
                )
            conn.commit()
    except Exception:  # noqa: BLE001
        logger.error("Failed to write audit record for action=%s subject=%s", action, subject, exc_info=True)


auth_router = APIRouter()


class Token(BaseModel):
    access_token: str
    token_type: str
    refresh_token: Optional[str] = None
    expires_in: Optional[int] = None


class User(BaseModel):
    username: str
    disabled: Optional[bool] = None
    role: str = "operator"
    tenant_id: str = "default"
    preferences: dict = {}


class RunDefaults(BaseModel):
    """How the owner last started a run, so the start form opens with it (plan UI-S5).

    Every field is optional; an empty object forgets them. Kept with the user,
    so they follow the owner to another browser.
    """

    delivery_mode: Optional[Literal["fast", "thorough"]] = None
    use_frontier_model: Optional[bool] = None
    unattended: Optional[bool] = None
    auto_approve: Optional[bool] = None
    approval_timeout_minutes: Optional[int] = Field(default=None, ge=1, le=10_080)
    allow_subdirectories: Optional[bool] = None
    #: Review point -> whether the run stops there for the owner.
    reviews: Optional[dict[str, bool]] = None


class Preferences(BaseModel):
    """The owner's appearance and run defaults. Every field is optional: a patch changes only what it names."""

    theme: Optional[Literal["graphite", "paper", "contrast", "system"]] = None
    accent: Optional[Literal["blue", "violet", "teal", "amber", "rose", "neutral"]] = None
    density: Optional[Literal["comfortable", "compact"]] = None
    run_defaults: Optional[RunDefaults] = None


class UserInDB(User):
    hashed_password: str
    token_version: int = 0


class RefreshRequest(BaseModel):
    refresh_token: str


def get_user(username: str) -> Optional[UserInDB]:
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as c:
            c.execute(
                "SELECT username, hashed_password, disabled, role, tenant_id, "
                "COALESCE(preferences, '{}') AS preferences, COALESCE(token_version, 0) AS token_version "
                "FROM users WHERE username = %s",
                (username,),
            )
            row = c.fetchone()
            if row:
                return UserInDB(
                    username=row["username"],
                    hashed_password=row["hashed_password"],
                    disabled=bool(row["disabled"]),
                    role=row.get("role") or "operator",
                    tenant_id=row.get("tenant_id") or "default",
                    token_version=int(row.get("token_version") or 0),
                    preferences=_read_preferences(row.get("preferences")),
                )
    return None


def _read_preferences(raw: Any) -> dict:
    """The stored appearance as a dict; {} when it is absent or not JSON."""
    try:
        value = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _create_token(data: dict, expires_delta: timedelta, token_type: str) -> str:
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    to_encode.update(
        {
            "exp": now + expires_delta,
            "iat": now,
            "typ": token_type,
            "jti": secrets.token_urlsafe(16),
        }
    )
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    return _create_token(data, expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES), "access")


def create_refresh_token(data: dict) -> str:
    return _create_token(data, timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS), "refresh")


def token_version_of(token: str) -> int:
    """The session version a token was made at (0 for one made before versions); -1 when it does not verify."""
    try:
        return int(jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM]).get("ver") or 0)
    except (jwt.PyJWTError, TypeError, ValueError):
        return -1


def end_every_session(username: str) -> None:
    """Every token issued to `username` so far stops working (LR.36): their version is raised."""
    with get_db_connection() as conn:
        with conn.cursor() as c:
            c.execute("UPDATE users SET token_version = COALESCE(token_version, 0) + 1 WHERE username = %s", (username,))
        conn.commit()


def _decode(token: str, expected_type: str = "access") -> Optional[str]:
    """Return the subject of a valid token of the expected type, else None.

    The type check matters: without it a long-lived refresh token would be
    accepted anywhere an access token is, silently defeating the short access
    lifetime.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    if payload.get("typ") != expected_type:
        return None
    subject = payload.get("sub")
    return subject if isinstance(subject, str) else None


async def get_current_user(token: str = Depends(oauth2_scheme)) -> UserInDB:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    username = _decode(token, "access")
    if username is None:
        raise credentials_exception
    user = get_user(username)
    # A token from before the person's sessions were ended - a password change, a sign-out everywhere - is refused.
    if user is None or token_version_of(token) != user.token_version:
        raise credentials_exception
    return user


async def get_current_active_user(current_user: UserInDB = Depends(get_current_user)) -> UserInDB:
    if current_user.disabled:
        raise HTTPException(status_code=403, detail="Inactive user")
    return current_user


def require_role(*allowed: str):
    """Dependency factory gating a route on the caller's role.

    Roles are ordered: an admin satisfies any requirement, so routes only need to
    name the least-privileged role that may use them.
    """

    async def _check(current_user: UserInDB = Depends(get_current_active_user)) -> UserInDB:
        if current_user.role == "admin" or current_user.role in allowed:
            return current_user
        raise HTTPException(
            status_code=403,
            detail=f"This action requires one of these roles: {', '.join(sorted(set(allowed)))}.",
        )

    return _check


require_admin = require_role("admin")
require_operator = require_role("operator", "admin")


@auth_router.post("/api/auth/token", response_model=Token, tags=["auth"])
async def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
):
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect username or password",
        headers={"WWW-Authenticate": "Bearer"},
    )

    from app.server.rate_limit import check_login_attempt, clear_login_attempts, register_failed_login

    client_ip = request.client.host if request.client else "unknown"
    if not check_login_attempt(form_data.username, client_ip):
        record_audit(
            actor=form_data.username, action="auth.login", outcome="rate_limited",
            detail={"client_ip": client_ip},
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed sign-in attempts. Wait a few minutes and try again.",
        )

    user = get_user(form_data.username)
    # Always spend the same bcrypt work whether or not the user exists, so a
    # missing account cannot be distinguished from a wrong password by timing.
    stored_hash = user.hashed_password if user else _DUMMY_HASH
    password_ok = verify_password(form_data.password, stored_hash)

    if user is None or not password_ok or user.disabled:
        register_failed_login(form_data.username, client_ip)
        record_audit(
            actor=form_data.username,
            action="auth.login",
            outcome="failure",
            detail={"client_ip": client_ip},
        )
        raise unauthorized

    clear_login_attempts(form_data.username, client_ip)
    claims = {"sub": user.username, "role": user.role, "tenant": user.tenant_id, "ver": user.token_version}
    record_audit(
        actor=user.username, tenant_id=user.tenant_id, action="auth.login",
        outcome="success", detail={"client_ip": client_ip},
    )
    return {
        "access_token": create_access_token(claims),
        "refresh_token": create_refresh_token({"sub": user.username, "ver": user.token_version}),
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@auth_router.post("/api/auth/refresh", response_model=Token, tags=["auth"])
async def refresh_access_token(body: RefreshRequest):
    username = _decode(body.refresh_token, "refresh")
    if username is None:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")
    user = get_user(username)
    if user is None or user.disabled or token_version_of(body.refresh_token) != user.token_version:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")
    claims = {"sub": user.username, "role": user.role, "tenant": user.tenant_id, "ver": user.token_version}
    return {
        "access_token": create_access_token(claims),
        "refresh_token": create_refresh_token({"sub": user.username, "ver": user.token_version}),
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@auth_router.post("/api/auth/logout", tags=["auth"])
async def sign_out_everywhere(current_user: "UserInDB" = Depends(get_current_active_user)) -> dict[str, str]:
    """End every session of the signed-in person, this one included (LR.36)."""
    end_every_session(current_user.username)
    record_audit(actor=current_user.username, tenant_id=current_user.tenant_id, action="auth.logout_everywhere")
    return {"message": "Signed out everywhere."}


@auth_router.get("/api/auth/me", response_model=User, tags=["auth"])
async def read_users_me(current_user: UserInDB = Depends(get_current_active_user)) -> User:
    return User(
        username=current_user.username,
        disabled=current_user.disabled,
        role=current_user.role,
        tenant_id=current_user.tenant_id,
        preferences=current_user.preferences,
    )


@auth_router.patch("/api/auth/me/preferences", response_model=User, tags=["auth"])
async def update_my_preferences(
    patch: Preferences, current_user: UserInDB = Depends(get_current_active_user)
) -> User:
    """Keep the owner's appearance, merged over what was kept; the stored value wins on the next sign-in."""
    merged = {**current_user.preferences, **patch.model_dump(exclude_none=True)}
    with get_db_connection() as conn:
        with conn.cursor() as c:
            c.execute("UPDATE users SET preferences = %s WHERE username = %s", (json.dumps(merged), current_user.username))
        conn.commit()
    return User(
        username=current_user.username, disabled=current_user.disabled, role=current_user.role,
        tenant_id=current_user.tenant_id, preferences=merged,
    )
