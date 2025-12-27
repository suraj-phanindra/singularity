"""
Invite code system for waitlist-only access.
Super scrappy - just a simple code validation system.
"""
import secrets
import string
from datetime import datetime
from typing import Optional
from .supabase_client import get_supabase_client


def generate_invite_code(length: int = 8) -> str:
    """Generate a random invite code."""
    alphabet = string.ascii_uppercase + string.digits
    # Remove confusing characters
    alphabet = alphabet.replace('0', '').replace('O', '').replace('I', '').replace('1', '')
    return ''.join(secrets.choice(alphabet) for _ in range(length))


async def create_invite_code(created_by: str = "admin", note: str = "") -> str:
    """
    Create a new invite code in the database.
    Returns the generated code.
    """
    supabase = get_supabase_client()
    code = generate_invite_code()

    result = supabase.table("invite_codes").insert({
        "code": code,
        "created_by": created_by,
        "note": note,
        "used": False,
        "created_at": datetime.utcnow().isoformat()
    }).execute()

    return code


async def validate_invite_code(code: str) -> bool:
    """
    Check if an invite code is valid (exists and not used).
    """
    supabase = get_supabase_client()

    result = supabase.table("invite_codes").select("*").eq("code", code.upper()).eq("used", False).execute()

    return len(result.data) > 0


async def use_invite_code(code: str, user_id: str) -> bool:
    """
    Mark an invite code as used by a user.
    Returns True if successful, False if code was already used or doesn't exist.
    """
    supabase = get_supabase_client()

    # Check if code exists and is unused
    result = supabase.table("invite_codes").select("*").eq("code", code.upper()).eq("used", False).execute()

    if not result.data:
        return False

    # Mark as used
    supabase.table("invite_codes").update({
        "used": True,
        "used_by": user_id,
        "used_at": datetime.utcnow().isoformat()
    }).eq("code", code.upper()).execute()

    return True


async def get_invite_stats() -> dict:
    """Get statistics about invite codes (for admin)."""
    supabase = get_supabase_client()

    all_codes = supabase.table("invite_codes").select("*").execute()

    total = len(all_codes.data)
    used = sum(1 for c in all_codes.data if c.get("used"))

    return {
        "total_codes": total,
        "used_codes": used,
        "available_codes": total - used
    }
