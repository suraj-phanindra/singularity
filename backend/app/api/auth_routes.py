"""
Authentication routes for signup/login.
Uses Supabase Auth - we just validate invite codes on signup.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr

from app.auth.supabase_client import get_supabase_client, get_supabase_anon_client
from app.auth.invite import validate_invite_code, use_invite_code, create_invite_code


router = APIRouter(prefix="/auth", tags=["auth"])


class SignupRequest(BaseModel):
    email: EmailStr
    password: str
    invite_code: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class InviteCodeRequest(BaseModel):
    note: str = ""


class AuthResponse(BaseModel):
    success: bool
    message: str
    access_token: str = None
    refresh_token: str = None
    user_id: str = None
    email: str = None


@router.post("/signup", response_model=AuthResponse)
async def signup(request: SignupRequest):
    """
    Sign up a new user with an invite code.
    Invite codes are required for waitlist-only access.
    """
    # Validate invite code first
    is_valid = await validate_invite_code(request.invite_code)
    if not is_valid:
        raise HTTPException(
            status_code=400,
            detail="Invalid or already used invite code. Please request access."
        )

    try:
        # Use anon client for signup (public operation)
        supabase = get_supabase_anon_client()

        # Create user with Supabase Auth
        response = supabase.auth.sign_up({
            "email": request.email,
            "password": request.password
        })

        if response.user is None:
            raise HTTPException(
                status_code=400,
                detail="Signup failed. Email may already be registered."
            )

        user_id = response.user.id

        # Mark invite code as used
        await use_invite_code(request.invite_code, user_id)

        # Store user profile in our users table
        admin_supabase = get_supabase_client()
        admin_supabase.table("users").insert({
            "id": user_id,
            "email": request.email,
            "invite_code_used": request.invite_code.upper(),
            "is_active": True
        }).execute()

        return AuthResponse(
            success=True,
            message="Account created successfully! Please check your email to verify.",
            access_token=response.session.access_token if response.session else None,
            refresh_token=response.session.refresh_token if response.session else None,
            user_id=user_id,
            email=request.email
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Signup error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Signup failed. Please try again."
        )


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest):
    """
    Log in an existing user.
    """
    try:
        supabase = get_supabase_anon_client()

        response = supabase.auth.sign_in_with_password({
            "email": request.email,
            "password": request.password
        })

        if response.user is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password."
            )

        return AuthResponse(
            success=True,
            message="Login successful!",
            access_token=response.session.access_token,
            refresh_token=response.session.refresh_token,
            user_id=response.user.id,
            email=response.user.email
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Login error: {e}")
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )


@router.post("/refresh", response_model=AuthResponse)
async def refresh_token(refresh_token: str):
    """
    Refresh an expired access token.
    """
    try:
        supabase = get_supabase_anon_client()

        response = supabase.auth.refresh_session(refresh_token)

        if response.session is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid refresh token. Please log in again."
            )

        return AuthResponse(
            success=True,
            message="Token refreshed!",
            access_token=response.session.access_token,
            refresh_token=response.session.refresh_token,
            user_id=response.user.id,
            email=response.user.email
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=401,
            detail="Token refresh failed. Please log in again."
        )


@router.post("/logout")
async def logout():
    """
    Log out the current user.
    Client should clear stored tokens.
    """
    # Supabase handles this client-side - just acknowledge
    return {"success": True, "message": "Logged out successfully."}


@router.get("/validate-invite/{code}")
async def check_invite_code(code: str):
    """
    Check if an invite code is valid (public endpoint for UX).
    """
    is_valid = await validate_invite_code(code)
    return {"valid": is_valid}


# Admin endpoint to create invite codes (protected by a simple secret)
@router.post("/admin/create-invite")
async def admin_create_invite(request: InviteCodeRequest, admin_secret: str):
    """
    Create a new invite code (admin only).
    Pass admin_secret as query param for quick and dirty protection.
    """
    import os
    expected_secret = os.getenv("ADMIN_SECRET", "")

    if not expected_secret or admin_secret != expected_secret:
        raise HTTPException(status_code=403, detail="Unauthorized")

    code = await create_invite_code(created_by="admin", note=request.note)

    return {
        "success": True,
        "code": code,
        "message": f"Invite code created: {code}"
    }
