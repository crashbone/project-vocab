"""Encrypts pages.updated_at for the owner's current mode; NULL stays NULL.

Applied by main/src/shared/deploy.py, which commits run() together with its record. Added 2026-11-29.
"""

from datetime import timezone

from backend.crypto_util import encrypt_e2e, encrypt_server


def run(cursor):
    # A fresh database does not have the column.
    cursor.execute("ALTER TABLE pages ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ;")
    cursor.execute(
        """
        SELECT pages.id, pages.updated_at, users.e2e_public_key
        FROM pages LEFT JOIN users ON users.user_id = pages.user_id
        WHERE pages.updated_at IS NOT NULL;
        """
    )
    pages = cursor.fetchall()
    cursor.execute("ALTER TABLE pages ALTER COLUMN updated_at TYPE TEXT USING NULL;")
    for page in pages:
        plain = page["updated_at"].astimezone(timezone.utc).isoformat()
        public_key = page["e2e_public_key"]
        value = encrypt_server(plain) if public_key is None else encrypt_e2e(plain, public_key)
        cursor.execute("UPDATE pages SET updated_at = %s WHERE id = %s;", (value, page["id"]))
