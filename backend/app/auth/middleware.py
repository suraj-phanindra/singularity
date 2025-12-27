"""
Authentication middleware for validating Supabase JWT tokens.
Scrappy but secure - validates tokens and tracks users.
"""
import os
import time
from typing import Optional
from functools import wraps
from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt

from .supabase_client import get_supabase_client


security = HTTPBearer(auto_error=False)


# Simple in-memory rate limiting (scrappy but works for MVP)
# Format: {user_id: [(timestamp, count)]}
rate_limit_cache = {}
RATE_LIMIT_REQUESTS = 100  # requests per window
RATE_LIMIT_WINDOW = 3600  # 1 hour in seconds


class AuthenticatedUser:
    """Represents an authenticated user."""
    def __init__(self, user_id: str, email: str):
        self.user_id = user_id
        self.email = email


def verify_supabase_token(token: str) -> Optional[dict]:
    """
    Verify a Supabase JWT token.
    Returns the decoded payload if valid, None otherwise.
    """
    jwt_secret = os.getenv("SUPABASE_JWT_SECRET")

    if not jwt_secret:
        raise ValueError("SUPABASE_JWT_SECRET must be set")

    try:
        # Supabase uses HS256 by default
        payload = jwt.decode(
            token,
            jwt_secret,
            algorithms=["HS256"],
            audience="authenticated"
        )
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def check_rate_limit(user_id: str) -> bool:
    """
    Check if user is within rate limits.
    Returns True if allowed, False if rate limited.
    """
    now = time.time()

    if user_id not in rate_limit_cache:
        rate_limit_cache[user_id] = []

    # Clean old entries
    rate_limit_cache[user_id] = [
        ts for ts in rate_limit_cache[user_id]
        if now - ts < RATE_LIMIT_WINDOW
    ]

    # Check limit
    if len(rate_limit_cache[user_id]) >= RATE_LIMIT_REQUESTS:
        return False

    # Add new request
    rate_limit_cache[user_id].append(now)
    return True


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> AuthenticatedUser:
    """
    Dependency to get the current authenticated user.
    Validates Supabase JWT and checks rate limits.
    """
    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated. Please log in."
        )

    token = credentials.credentials
    payload = verify_supabase_token(token)

    if not payload:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token. Please log in again."
        )

    user_id = payload.get("sub")
    email = payload.get("email", "")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid token payload"
        )

    # Check rate limit
    if not check_rate_limit(user_id):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Please try again later."
        )

    return AuthenticatedUser(user_id=user_id, email=email)


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> Optional[AuthenticatedUser]:
    """
    Dependency to optionally get the current user.
    Returns None if not authenticated (doesn't raise error).
    """
    if not credentials:
        return None

    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None
