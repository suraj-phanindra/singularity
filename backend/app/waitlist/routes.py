"""
Waitlist API routes
"""
from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel, EmailStr
from typing import Optional
import base64
import os

from .database import (
    add_to_waitlist,
    get_waitlist_entries,
    get_waitlist_stats,
    approve_entry,
    delete_entry,
    verify_admin
)
from .email_service import send_approval_email, get_email_template_for_copy

router = APIRouter(prefix="/waitlist", tags=["waitlist"])


class WaitlistSignup(BaseModel):
    email: EmailStr
    first_name: str


class ApproveRequest(BaseModel):
    entry_id: int
    send_email: bool = True


def verify_auth(authorization: Optional[str] = Header(None)):
    """Simple Basic Auth for admin endpoints"""
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization required")

    try:
        scheme, credentials = authorization.split()
        if scheme.lower() != "basic":
            raise HTTPException(status_code=401, detail="Invalid auth scheme")

        decoded = base64.b64decode(credentials).decode("utf-8")
        username, password = decoded.split(":", 1)

        if not verify_admin(username, password):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        return username
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid authorization header")


@router.post("/signup")
async def signup(data: WaitlistSignup):
    """Add a new user to the waitlist"""
    result = add_to_waitlist(data.email, data.first_name)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return result


@router.get("/entries")
async def get_entries(
    status: Optional[str] = None,
    admin: str = Depends(verify_auth)
):
    """Get all waitlist entries (admin only)"""
    return get_waitlist_entries(status)


@router.get("/stats")
async def get_stats(admin: str = Depends(verify_auth)):
    """Get waitlist statistics (admin only)"""
    return get_waitlist_stats()


@router.post("/approve")
async def approve(data: ApproveRequest, admin: str = Depends(verify_auth)):
    """Approve a waitlist entry (admin only)"""
    result = approve_entry(data.entry_id)
    if not result["success"]:
        raise HTTPException(status_code=404, detail=result["message"])

    # Try to send email if requested
    email_result = None
    if data.send_email and result.get("entry"):
        entry = result["entry"]
        email_result = await send_approval_email(
            to_email=entry["email"],
            first_name=entry["first_name"],
            access_token=entry["access_token"]
        )
        result["email_sent"] = email_result["success"]
        result["email_message"] = email_result["message"]

        # Include template for manual sending if email failed
        if not email_result["success"] and "template" in email_result:
            result["email_template"] = email_result["template"]

    return result


@router.get("/email-template/{entry_id}")
async def get_email_template(entry_id: int, admin: str = Depends(verify_auth)):
    """Get email template for manual sending (admin only)"""
    entries = get_waitlist_entries()
    entry = next((e for e in entries if e["id"] == entry_id), None)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")
    if entry["status"] != "approved":
        raise HTTPException(status_code=400, detail="Entry not approved yet")

    return get_email_template_for_copy(entry["first_name"], entry["access_token"])


@router.delete("/entry/{entry_id}")
async def delete(entry_id: int, admin: str = Depends(verify_auth)):
    """Delete a waitlist entry (admin only)"""
    result = delete_entry(entry_id)
    if not result["success"]:
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@router.post("/verify-admin")
async def verify_admin_endpoint(admin: str = Depends(verify_auth)):
    """Verify admin credentials"""
    return {"success": True, "username": admin}
