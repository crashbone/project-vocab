import psycopg2, os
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

class UpdateRequestData(BaseModel):
    id: int
    name: str
    description: str
    words: str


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

@router.put("/updatePage")
def update_page_handler(updateRequestData: UpdateRequestData, user=Depends(auth_required)):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # The request carries no type: read it (ownership-checked) to validate multiple choice text.
        # FOR SHARE: the encryption mode cannot change before the commit.
        cursor.execute("""
            SELECT pages.type, users.e2e_public_key
            FROM pages JOIN users ON users.user_id = pages.user_id
            WHERE pages.id = %s AND pages.user_id = %s
            FOR SHARE OF users;
        """, (updateRequestData.id, user['userid']))
        existing = cursor.fetchone()
        if not existing:
            conn.close()
            raise HTTPException(404, "Page not found or access denied")
        values = (updateRequestData.name, updateRequestData.description, updateRequestData.words)
        if existing["e2e_public_key"] is not None:
            # End-to-end encrypted by the browser: the content cannot be validated here.
            if not all(value.startswith(E2E_PREFIX) for value in values):
                conn.close()
                raise HTTPException(400, "Invalid input")
        else:
            invalid_words = ["", " | "]
            if (updateRequestData.words in invalid_words):
                conn.close()
                raise HTTPException(400, "Invalid input")
            if existing["type"] == "multiple_choice":
                try:
                    raise_if_invalid_multiple_choice(updateRequestData.words)
                except HTTPException:
                    conn.close()
                    raise
            values = tuple(encrypt_server(value) for value in values)

        # Ownership is enforced inside the WHERE clause -- a page belonging to
        # another user simply matches nothing and yields a 404.
        # created_at is deliberately untouched.
        update_query = """
            UPDATE pages
            SET name = %s, description = %s, words = %s
            WHERE id = %s AND user_id = %s
            RETURNING id;
        """

        cursor.execute(update_query, (*values, updateRequestData.id, user['userid']))
        page = cursor.fetchone()
        if not page:
            raise HTTPException(404, "Page not found or access denied")

        conn.commit()
        cursor.close()
        conn.close()

        return {
            "status": "success",
            "id": page["id"],
            "name": updateRequestData.name,
            "description": updateRequestData.description,
            "words": updateRequestData.words,
        }

    except HTTPException as he:
        raise he
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=str(e))
