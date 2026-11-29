import psycopg2, os
from datetime import datetime, timezone
from fastapi import APIRouter, Cookie, HTTPException, Depends
from pydantic import BaseModel
from psycopg2.extras import RealDictCursor
from backend.jwt_handler import verify_app_jwt
from backend.multiple_choice_validation import raise_if_invalid_multiple_choice
from backend.crypto_util import E2E_PREFIX, encrypt_server

POSTGRES_HOST = os.getenv("POSTGRES_HOST")
POSTGRES_PORT = os.getenv("POSTGRES_PORT")
POSTGRES_DB = os.getenv("POSTGRES_DB")
POSTGRES_USER = os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")

router = APIRouter()

class PostRequestData(BaseModel):
    name: str
    description: str
    words: str
    type: str = "page"
    # Only used with end-to-end encryption; otherwise the server sets it.
    created_at: str | None = None

PAGE_TYPES = ["page", "multiple_choice"]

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

@router.post("/addPage")
def add_page_handler(postRequestData: PostRequestData, user=Depends(auth_required)):
    if postRequestData.type not in PAGE_TYPES:
        raise HTTPException(400, "Invalid page type")

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # FOR SHARE: the encryption mode cannot change before the commit.
        cursor.execute("SELECT e2e_public_key FROM users WHERE user_id = %s FOR SHARE;", (user['userid'],))
        if cursor.fetchone()["e2e_public_key"] is not None:
            # End-to-end encrypted by the browser: the content cannot be validated here.
            values = (postRequestData.name, postRequestData.description,
                      postRequestData.words, postRequestData.created_at)
            if not all(value and value.startswith(E2E_PREFIX) for value in values):
                conn.close()
                raise HTTPException(400, "Invalid input")
        else:
            invalid_words = ["", " | "]
            if (postRequestData.words in invalid_words):
                conn.close()
                raise HTTPException(400, "Invalid input")
            if postRequestData.type == "multiple_choice":
                try:
                    raise_if_invalid_multiple_choice(postRequestData.words)
                except HTTPException:
                    conn.close()
                    raise
            values = tuple(encrypt_server(value) for value in (
                postRequestData.name, postRequestData.description,
                postRequestData.words, datetime.now(timezone.utc).isoformat()))

        insert_query = """
            INSERT INTO pages (user_id, name, description, words, created_at, type)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id;
        """

        cursor.execute(insert_query, (user['userid'], *values, postRequestData.type))
        id = cursor.fetchone()["id"]

        conn.commit()
        cursor.close()
        conn.close()

        return {
            "status": "success",
            "id": id,
            "name": postRequestData.name,
            "description": postRequestData.description,
            "words": postRequestData.words,
            "type": postRequestData.type,
        }

    except HTTPException as he:
        raise he
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=str(e))