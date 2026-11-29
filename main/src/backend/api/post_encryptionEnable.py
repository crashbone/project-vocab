import psycopg2, os
from fastapi import APIRouter, Cookie, HTTPException, Depends
from pydantic import BaseModel
from psycopg2.extras import RealDictCursor
from backend.jwt_handler import verify_app_jwt
from backend.crypto_util import decrypt_server, encrypt_e2e

POSTGRES_HOST = os.getenv("POSTGRES_HOST")
POSTGRES_PORT = os.getenv("POSTGRES_PORT")
POSTGRES_DB = os.getenv("POSTGRES_DB")
POSTGRES_USER = os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")

router = APIRouter()

class EnableRequestData(BaseModel):
    public_key: str
    private_key: str
    salt: str


def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        dbname=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        cursor_factory=RealDictCursor,
    )

def auth_required(access_token: str = Cookie(None)):
    if not access_token:
        raise HTTPException(401, "Missing access token cookie")
    try:
        return verify_app_jwt(access_token)
    except Exception:
        raise HTTPException(401, "Invalid or expired token")

@router.post("/encryption/enable")
def enable_encryption_handler(enableRequestData: EnableRequestData, user=Depends(auth_required)):
    public_key = enableRequestData.public_key

    def reencrypt(value: str) -> str:
        return encrypt_e2e(decrypt_server(value), public_key)

    try:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            # Locks out page and session writes (they take FOR SHARE) until the commit.
            cursor.execute("SELECT e2e_public_key FROM users WHERE user_id = %s FOR UPDATE;", (user['userid'],))
            if cursor.fetchone()["e2e_public_key"] is not None:
                raise HTTPException(400, "Invalid request")

            cursor.execute(
                "SELECT id, name, description, words, created_at, updated_at FROM pages WHERE user_id = %s;",
                (user['userid'],)
            )
            for page in cursor.fetchall():
                cursor.execute(
                    """
                    UPDATE pages SET name = %s, description = %s, words = %s, created_at = %s, updated_at = %s
                    WHERE id = %s AND user_id = %s;
                    """,
                    (
                        reencrypt(page["name"]),
                        reencrypt(page["description"]),
                        reencrypt(page["words"]),
                        reencrypt(page["created_at"]),
                        None if page["updated_at"] is None else reencrypt(page["updated_at"]),
                        page["id"],
                        user['userid'],
                    )
                )

            cursor.execute("SELECT id, data FROM practice_sessions WHERE user_id = %s;", (user['userid'],))
            for session in cursor.fetchall():
                cursor.execute(
                    "UPDATE practice_sessions SET data = %s WHERE id = %s AND user_id = %s;",
                    (reencrypt(session["data"]), session["id"], user['userid'])
                )

            cursor.execute(
                "UPDATE users SET e2e_public_key = %s, e2e_private_key = %s, e2e_salt = %s WHERE user_id = %s;",
                (public_key, enableRequestData.private_key, enableRequestData.salt, user['userid'])
            )
            conn.commit()
        finally:
            conn.close()

        return {"status": "success"}

    except HTTPException as he:
        raise he
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail="Server error")
