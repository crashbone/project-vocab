import psycopg2, os
from fastapi import APIRouter, Cookie, HTTPException, Depends
from psycopg2.extras import RealDictCursor
from backend.jwt_handler import verify_app_jwt

POSTGRES_HOST = os.getenv("POSTGRES_HOST")
POSTGRES_PORT = os.getenv("POSTGRES_PORT")
POSTGRES_DB = os.getenv("POSTGRES_DB")
POSTGRES_USER = os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")

# Newest sessions only: enough for the dashboard's "Frequent" window and the last practice day.
MAX_SESSIONS = 1000

router = APIRouter()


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


@router.get("/practiceSessions")
def get_practice_sessions(user=Depends(auth_required)):
    try:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, page_id, started_at, last_active_at, duration_seconds
                FROM practice_sessions
                WHERE user_id = %s
                ORDER BY last_active_at DESC
                LIMIT %s;
                """,
                (user["userid"], MAX_SESSIONS),
            )
            return cursor.fetchall()
        finally:
            conn.close()
    except Exception as e:
        print(e)
        raise HTTPException(500, "Database error")
