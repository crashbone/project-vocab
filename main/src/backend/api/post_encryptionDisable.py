import psycopg2, os, json
from fastapi import APIRouter, Cookie, HTTPException, Depends
from pydantic import BaseModel
from psycopg2.extras import RealDictCursor
from backend.jwt_handler import verify_app_jwt
from backend.crypto_util import encrypt_server

POSTGRES_HOST = os.getenv("POSTGRES_HOST")
POSTGRES_PORT = os.getenv("POSTGRES_PORT")
POSTGRES_DB = os.getenv("POSTGRES_DB")
POSTGRES_USER = os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")

router = APIRouter()

class PlainPage(BaseModel):
    id: int
    name: str
    description: str
    words: str
    created_at: str
    updated_at: str | None

class PlainSession(BaseModel):
    id: int
    started_at: str
    last_active_at: str
    duration_seconds: int

class DisableRequestData(BaseModel):
    pages: list[PlainPage]
    sessions: list[PlainSession]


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

@router.post("/encryption/disable")
def disable_encryption_handler(disableRequestData: DisableRequestData, user=Depends(auth_required)):
    try:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            # Locks out page and session writes (they take FOR SHARE) until the commit.
            cursor.execute("SELECT e2e_public_key FROM users WHERE user_id = %s FOR UPDATE;", (user['userid'],))
            if cursor.fetchone()["e2e_public_key"] is None:
                raise HTTPException(400, "Invalid request")

            # Every row must be sent: a row left behind could never be opened again.
            for table, sent in (("pages", disableRequestData.pages),
                                ("practice_sessions", disableRequestData.sessions)):
                cursor.execute(f"SELECT id FROM {table} WHERE user_id = %s;", (user['userid'],))
                if sorted(row["id"] for row in cursor.fetchall()) != sorted(item.id for item in sent):
                    raise HTTPException(400, "Invalid request")

            for page in disableRequestData.pages:
                cursor.execute(
                    """
                    UPDATE pages SET name = %s, description = %s, words = %s, created_at = %s, updated_at = %s
                    WHERE id = %s AND user_id = %s;
                    """,
                    (
                        encrypt_server(page.name),
                        encrypt_server(page.description),
                        encrypt_server(page.words),
                        encrypt_server(page.created_at),
                        None if page.updated_at is None else encrypt_server(page.updated_at),
                        page.id,
                        user['userid'],
                    )
                )

            for session in disableRequestData.sessions:
                data = session.model_dump(exclude={"id"})
                cursor.execute(
                    "UPDATE practice_sessions SET data = %s WHERE id = %s AND user_id = %s;",
                    (encrypt_server(json.dumps(data)), session.id, user['userid'])
                )

            cursor.execute(
                """
                UPDATE users SET e2e_public_key = NULL, e2e_private_key = NULL, e2e_salt = NULL
                WHERE user_id = %s;
                """,
                (user['userid'],)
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
