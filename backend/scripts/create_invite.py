#!/usr/bin/env python3
"""
Simple script to create invite codes via the admin API.
Usage: python create_invite.py [note]
"""
import os
import sys
import requests
from dotenv import load_dotenv

load_dotenv()

def create_invite(note: str = ""):
    backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
    admin_secret = os.getenv("ADMIN_SECRET")

    if not admin_secret:
        print("ERROR: ADMIN_SECRET not set in environment")
        print("Set it in .env or export ADMIN_SECRET=your-secret")
        sys.exit(1)

    try:
        response = requests.post(
            f"{backend_url}/auth/admin/create-invite",
            params={"admin_secret": admin_secret},
            json={"note": note}
        )

        if response.status_code == 200:
            data = response.json()
            print(f"\n✓ Invite code created: {data['code']}")
            print(f"  Note: {note or '(none)'}")
            print(f"\nShare this code with your friend!")
        else:
            print(f"ERROR: {response.status_code} - {response.text}")
            sys.exit(1)

    except requests.exceptions.ConnectionError:
        print(f"ERROR: Could not connect to {backend_url}")
        print("Make sure the backend is running")
        sys.exit(1)

if __name__ == "__main__":
    note = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else ""
    create_invite(note)
