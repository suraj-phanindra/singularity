"""
Simple SQLite database for waitlist management.
Scrappy but effective!
"""
import sqlite3
import os
from datetime import datetime
from typing import Optional
import secrets
import hashlib

# Database file path
DB_PATH = os.path.join(os.path.dirname(__file__), "waitlist.db")

def get_db():
    """Get database connection"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize the database tables"""
    conn = get_db()
    cursor = conn.cursor()

    # Waitlist entries table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS waitlist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            first_name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            approved_at TEXT,
            access_token TEXT,
            notes TEXT
        )
    """)

    # Admin users table (simple auth)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)

    # Create default admin if not exists
    cursor.execute("SELECT COUNT(*) FROM admins")
    if cursor.fetchone()[0] == 0:
        # Default admin: admin/singularity2024
        password_hash = hashlib.sha256("singularity2024".encode()).hexdigest()
        cursor.execute(
            "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
            ("admin", password_hash)
        )

    conn.commit()
    conn.close()

def add_to_waitlist(email: str, first_name: str) -> dict:
    """Add a new entry to the waitlist"""
    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "INSERT INTO waitlist (email, first_name, created_at) VALUES (?, ?, ?)",
            (email.lower().strip(), first_name.strip(), datetime.now().isoformat())
        )
        conn.commit()
        return {"success": True, "message": "Added to waitlist!"}
    except sqlite3.IntegrityError:
        return {"success": False, "message": "Email already on waitlist!"}
    finally:
        conn.close()

def get_waitlist_entries(status: Optional[str] = None) -> list:
    """Get all waitlist entries, optionally filtered by status"""
    conn = get_db()
    cursor = conn.cursor()

    if status:
        cursor.execute(
            "SELECT * FROM waitlist WHERE status = ? ORDER BY created_at DESC",
            (status,)
        )
    else:
        cursor.execute("SELECT * FROM waitlist ORDER BY created_at DESC")

    entries = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return entries

def get_waitlist_stats() -> dict:
    """Get waitlist statistics"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM waitlist")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM waitlist WHERE status = 'pending'")
    pending = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM waitlist WHERE status = 'approved'")
    approved = cursor.fetchone()[0]

    conn.close()
    return {"total": total, "pending": pending, "approved": approved}

def approve_entry(entry_id: int) -> dict:
    """Approve a waitlist entry and generate access token"""
    conn = get_db()
    cursor = conn.cursor()

    # Generate unique access token
    access_token = secrets.token_urlsafe(32)

    cursor.execute(
        "UPDATE waitlist SET status = 'approved', approved_at = ?, access_token = ? WHERE id = ?",
        (datetime.now().isoformat(), access_token, entry_id)
    )

    if cursor.rowcount == 0:
        conn.close()
        return {"success": False, "message": "Entry not found"}

    # Get the entry details
    cursor.execute("SELECT * FROM waitlist WHERE id = ?", (entry_id,))
    entry = dict(cursor.fetchone())

    conn.commit()
    conn.close()

    return {"success": True, "entry": entry}

def delete_entry(entry_id: int) -> dict:
    """Delete a waitlist entry"""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM waitlist WHERE id = ?", (entry_id,))

    if cursor.rowcount == 0:
        conn.close()
        return {"success": False, "message": "Entry not found"}

    conn.commit()
    conn.close()
    return {"success": True, "message": "Entry deleted"}

def verify_admin(username: str, password: str) -> bool:
    """Verify admin credentials"""
    conn = get_db()
    cursor = conn.cursor()

    password_hash = hashlib.sha256(password.encode()).hexdigest()
    cursor.execute(
        "SELECT * FROM admins WHERE username = ? AND password_hash = ?",
        (username, password_hash)
    )

    result = cursor.fetchone() is not None
    conn.close()
    return result

# Initialize database on module load
init_db()
