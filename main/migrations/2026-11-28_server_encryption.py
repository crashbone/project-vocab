"""Encrypts the stored user data and removes the stored name, e-mail and avatar.

Applied by main/src/shared/deploy.py, which commits run() together with its record. Added 2026-11-28.
"""

import json
from datetime import datetime, timezone

from dotenv import dotenv_values

from backend.crypto_util import ENV_PATH, encrypt_server

# Admins are configured by user id from now on; this is the last place that knows the e-mail.
ADMIN_EMAIL = "offcrashbone@gmail.com"


def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat()


def save_admin_ids(cursor):
    if dotenv_values(ENV_PATH).get("ADMIN_USER_IDS"):
        return
    cursor.execute("SELECT user_id FROM users WHERE email = %s;", (ADMIN_EMAIL,))
    ids = ",".join(str(row["user_id"]) for row in cursor.fetchall())
    if not ids:
        print(f"No admin account found: set ADMIN_USER_IDS in {ENV_PATH} by hand.")
        return
    with open(ENV_PATH, "a", encoding="utf-8", newline="\n") as env_file:
        env_file.write(f"\n# Comma separated user ids with admin rights.\nADMIN_USER_IDS={ids}\n")


def encrypt_pages(cursor):
    # created_at: some databases already have an unused timestamp column of that name.
    cursor.execute("ALTER TABLE pages DROP COLUMN IF EXISTS created_at;")
    # words is a jsonb string scalar: #>> '{}' yields the decoded text.
    cursor.execute(
        """
        ALTER TABLE pages
            ALTER COLUMN name TYPE TEXT,
            ALTER COLUMN description TYPE TEXT,
            ALTER COLUMN words TYPE TEXT USING words #>> '{}',
            ADD COLUMN created_at TEXT;
        """
    )
    cursor.execute("SELECT id, name, description, words, last_entry_at FROM pages;")
    for page in cursor.fetchall():
        cursor.execute(
            "UPDATE pages SET name = %s, description = %s, words = %s, created_at = %s WHERE id = %s;",
            (
                encrypt_server(page["name"] or ""),
                encrypt_server(page["description"] or ""),
                encrypt_server(page["words"] or ""),
                encrypt_server(iso(page["last_entry_at"])),
                page["id"],
            ),
        )
    cursor.execute("ALTER TABLE pages DROP COLUMN last_entry_at, DROP COLUMN time_spent_seconds;")


def encrypt_practice_sessions(cursor):
    cursor.execute("ALTER TABLE practice_sessions ADD COLUMN data TEXT;")
    cursor.execute("SELECT id, started_at, last_active_at, duration_seconds FROM practice_sessions;")
    for session in cursor.fetchall():
        data = {
            "started_at": iso(session["started_at"]),
            "last_active_at": iso(session["last_active_at"]),
            "duration_seconds": session["duration_seconds"],
        }
        cursor.execute(
            "UPDATE practice_sessions SET data = %s WHERE id = %s;",
            (encrypt_server(json.dumps(data)), session["id"]),
        )
    cursor.execute(
        """
        ALTER TABLE practice_sessions
            ALTER COLUMN data SET NOT NULL,
            DROP COLUMN started_at,
            DROP COLUMN last_active_at,
            DROP COLUMN duration_seconds;
        """
    )


def run(cursor):
    save_admin_ids(cursor)
    encrypt_pages(cursor)
    encrypt_practice_sessions(cursor)
    cursor.execute(
        """
        ALTER TABLE users
            DROP COLUMN name,
            DROP COLUMN email,
            DROP COLUMN avatar_url,
            ADD COLUMN e2e_public_key TEXT,
            ADD COLUMN e2e_private_key TEXT,
            ADD COLUMN e2e_salt TEXT;
        """
    )
