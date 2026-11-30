from datetime import timedelta, datetime, timezone
from os import getenv
from pathlib import Path
import hashlib
from typing import Annotated

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import HTTPException, Request
from fastapi.params import Depends
from fastapi.security import OAuth2PasswordBearer, SecurityScopes
from jose import JWTError, jwt
from slowapi.util import get_remote_address
from sqlalchemy import or_
from starlette import status

from database.db_models.users import Users
from routers.auth.auth_types import CreateUserRequest

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
SECRET_KEY = getenv("BASE64_SECRET_KEY")
ALGORITHM = "HS256"

oauth2bearer = OAuth2PasswordBearer(
    tokenUrl="/auth/login",
    scopes={
        "todos:read": "Read todos",
        "todos:write": "Create and modify todos",
        "profile:read": "Read user profile",
    }
)

ROLE_SCOPES = {
    "user": [
        "todos:read",
        "todos:write",
        "profile:read",
    ],
    "admin": [
        "todos:read",
        "todos:write",
        "profile:read",
        "admin",
    ],
}

def _password_digest(password: str) -> bytes:
    return hashlib.sha256(password.encode("utf-8")).digest()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_password_digest(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(_password_digest(password), hashed_password.encode("utf-8"))

def authenticate_user(username: str, password: str, db):
    user = db.query(Users).filter(Users.username == username).first()

    if user is None:
        return False
    if not verify_password(password, user.hashed_password):
        return False

    return user


def create_access_token(username: str, user_id: str, user_role: str, expires_delta: timedelta, scopes: list[str]):
    encode = {
        "sub":  username,
        "id": user_id,
        "role": user_role,
        "token_type": "access",
        "scopes": scopes,
    }
    update_time= datetime.now(timezone.utc) + expires_delta

    encode.update({"exp": update_time})
    token = jwt.encode(encode, SECRET_KEY, algorithm = ALGORITHM)

    return token


def get_current_user(request: Request, token: Annotated[str, Depends(oauth2bearer)], security_scopes: SecurityScopes):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        user_name = payload.get("sub")
        user_id = payload.get("id")
        user_role = payload.get("role")
        token_type = payload.get("token_type")
        token_scopes = payload.get("scopes", [])

        # Store authenticated user ID & rate limit key in the request
        request.state.user_id = user_id
        request.state.rate_limit_key = get_rate_limit_key(request)

        if user_name is None or user_id is None or token_type != "access":
            raise HTTPException(status_code= status.HTTP_401_UNAUTHORIZED, detail ="Could not authenticate the user")

        for required_scope in security_scopes.scopes:
            print(required_scope, token_scopes, "security & token scopes ######")

            if required_scope not in token_scopes:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Missing scope: {required_scope}"
                )

        return {
            "id": user_id,
            "user_name": user_name,
            "user_role": user_role,
            "token_type": token_type,
            "token_scopes": token_scopes
        }

    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not found the user")
    

def create_refresh_token(user_id: str, expires_delta: timedelta):
    encode = { "sub":  user_id, "token_type": "refresh" }
    update_time= datetime.now(timezone.utc) + expires_delta

    encode.update({"exp": update_time})
    token = jwt.encode(encode, SECRET_KEY, algorithm = ALGORITHM)

    return token

def validate_refresh_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        user_id = payload.get("sub")
        token_type = payload.get("token_type")

        if user_id is None or token_type != "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

        return {
            "user_id": user_id,
            "token_type": token_type
        }

    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    

def validate_existing_user(db, request: CreateUserRequest):
    return db.query(Users).filter(
        or_(
            Users.username == request.username,
            Users.email == request.email
        )
    ).first()


def get_allowed_scopes(user) -> list:
    return ROLE_SCOPES.get(user.role, [])


def validate_requested_scopes(
    requested_scopes: list[str],
    user
) -> list:
    allowed_scopes = get_allowed_scopes(user)

    invalid_scopes = [
        scope
        for scope in requested_scopes
        if scope not in allowed_scopes
    ]

    if invalid_scopes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Not allowed scopes: {invalid_scopes}"
        )

    return requested_scopes


def get_user_identifier(request: Request):
    user_id = getattr(request.state, "user_id", None)

    if user_id:
        key = f"user:{user_id}"
    else:
        key = f"ip:{get_remote_address(request)}"

    print(f"Rate limit key: {key}")

    return key


def get_rate_limit_key(request: Request):
    key = get_user_identifier(request)
    identifier = key.split(":")[0]

    return identifier