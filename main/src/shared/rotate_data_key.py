"""Replaces DATA_KEY: every "srv1:" value is re-encrypted with a new key in one transaction.

    python main/src/shared/rotate_data_key.py

The new key is shown first and must be saved elsewhere (losing it loses the data). hidden/.env gets
the new key right before the commit; if the commit fails the old line is put back.
End-to-end ("e2e1:") values are not touched: the server cannot read them.
"""

import base64
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # main/src

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from backend.crypto_util import NONCE_BYTES, SERVER_PREFIX, decrypt_server
from shared.common import ENV_PATH
from shared.migrate import connect

TABLES = ("pages", "practice_sessions", "users")


def main():
    new_key_hex = secrets.token_hex(32)
    new_key = bytes.fromhex(new_key_hex)
    print(f"\nNEW DATA_KEY:\n{new_key_hex}\n")
    if input('Save it in your password manager, then type "saved": ').strip() != "saved":
        print("Stopped, nothing changed.")
        return

    def reencrypt(value: str) -> str:
        nonce = os.urandom(NONCE_BYTES)
        sealed = AESGCM(new_key).encrypt(nonce, decrypt_server(value).encode("utf-8"), None)
        return SERVER_PREFIX + base64.b64encode(nonce + sealed).decode("ascii")

    conn = connect()
    old_env = ENV_PATH.read_text(encoding="utf-8")
    try:
        cursor = conn.cursor()
        count = 0
        for table in TABLES:
            cursor.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = %s AND data_type = 'text';", (table,))
            for column in [row["column_name"] for row in cursor.fetchall()]:
                cursor.execute(f'SELECT ctid, "{column}" AS v FROM {table} WHERE "{column}" LIKE %s;',
                               (SERVER_PREFIX + "%",))
                for row in cursor.fetchall():
                    cursor.execute(f'UPDATE {table} SET "{column}" = %s WHERE ctid = %s;',
                                   (reencrypt(row["v"]), row["ctid"]))
                    count += 1
        lines = [f"DATA_KEY={new_key_hex}" if line.startswith("DATA_KEY=") else line
                 for line in old_env.splitlines()]
        ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
        try:
            conn.commit()
        except Exception:
            ENV_PATH.write_text(old_env, encoding="utf-8")
            raise
        print(f"Done: {count} values re-encrypted. Restart the backend.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
