import asyncio, json, os, time
from datetime import datetime, timezone
import psycopg2
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from psycopg2.extras import RealDictCursor
from backend.jwt_handler import verify_app_jwt
from backend.crypto_util import encrypt_e2e, encrypt_server, session_item

POSTGRES_HOST = os.getenv("POSTGRES_HOST")
POSTGRES_PORT = os.getenv("POSTGRES_PORT")
POSTGRES_DB = os.getenv("POSTGRES_DB")
POSTGRES_USER = os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")

# Visits with less visible time than this are not recorded at all.
MIN_PRACTICE_SECONDS = 60
# After that the running session is written at most this often (and once more on disconnect).
SAVE_INTERVAL_SECONDS = 60
# The client's only messages: tab visibility changes.
MESSAGE_HIDDEN = "0"
MESSAGE_VISIBLE = "1"
# Policy violation: the client must not reconnect.
CLOSE_UNAUTHORIZED = 1008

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


def auth_required(access_token: str | None):
    # A websocket has no HTTP error response: None means "close the socket".
    if not access_token:
        return None
    try:
        return verify_app_jwt(access_token)
    except Exception:
        return None


def owns_page(page_id: int, user_id) -> bool:
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM pages WHERE id = %s AND user_id = %s;", (page_id, user_id))
        return cursor.fetchone() is not None
    finally:
        conn.close()


class PracticeSession:
    """Visible time of one connection, measured with the server clock."""

    def __init__(self, page_id: int, user_id):
        self.page_id = page_id
        self.user_id = user_id
        self.started_at = datetime.now(timezone.utc)
        self.session_id = None
        self.saved_seconds = 0
        self.visible_seconds = 0.0
        self.visible_since: float | None = time.monotonic()
        # Monotonic time before which no periodic save happens (set after every attempt).
        self.next_save_at = 0.0

    def total_seconds(self) -> float:
        running = time.monotonic() - self.visible_since if self.visible_since is not None else 0
        return self.visible_seconds + running

    def set_visible(self, visible: bool):
        if visible and self.visible_since is None:
            self.visible_since = time.monotonic()
        elif not visible and self.visible_since is not None:
            self.visible_seconds += time.monotonic() - self.visible_since
            self.visible_since = None

    def seconds_until_next_save(self) -> float | None:
        # Hidden: nothing accumulates, wait for the next message.
        if self.visible_since is None:
            return None
        return max(MIN_PRACTICE_SECONDS - self.total_seconds(), self.next_save_at - time.monotonic(), 1)

    def is_save_due(self) -> bool:
        return self.total_seconds() >= MIN_PRACTICE_SECONDS and time.monotonic() >= self.next_save_at

    def save(self) -> dict | None:
        """Writes the session row, encrypted for the user's current mode. Returns the new state."""
        total = int(self.total_seconds())
        if total < MIN_PRACTICE_SECONDS or total <= self.saved_seconds:
            return None
        self.next_save_at = time.monotonic() + SAVE_INTERVAL_SECONDS

        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            # Ownership is enforced inside the WHERE clause; a page deleted meanwhile matches nothing.
            # FOR SHARE: the encryption mode cannot change before the commit.
            cursor.execute(
                """
                SELECT users.e2e_public_key
                FROM pages JOIN users ON users.user_id = pages.user_id
                WHERE pages.id = %s AND pages.user_id = %s
                FOR SHARE OF users;
                """,
                (self.page_id, self.user_id),
            )
            owner = cursor.fetchone()
            if not owner:
                return None

            plain = json.dumps({
                "started_at": self.started_at.isoformat(),
                "last_active_at": datetime.now(timezone.utc).isoformat(),
                "duration_seconds": total,
            })
            public_key = owner["e2e_public_key"]
            data = encrypt_server(plain) if public_key is None else encrypt_e2e(plain, public_key)

            if self.session_id is None:
                cursor.execute(
                    """
                    INSERT INTO practice_sessions (user_id, page_id, data)
                    VALUES (%s, %s, %s)
                    RETURNING id, page_id, data;
                    """,
                    (self.user_id, self.page_id, data),
                )
            else:
                cursor.execute(
                    """
                    UPDATE practice_sessions
                    SET data = %s
                    WHERE id = %s AND user_id = %s
                    RETURNING id, page_id, data;
                    """,
                    (data, self.session_id, self.user_id),
                )
            row = cursor.fetchone()
            conn.commit()
        finally:
            conn.close()

        self.session_id = row["id"]
        self.saved_seconds = total
        return {"session": session_item(row)}


@router.websocket("/ws/practice/{page_id}")
async def practice_session_handler(websocket: WebSocket, page_id: int):
    await websocket.accept()
    user = auth_required(websocket.cookies.get("access_token"))
    if not user or not await asyncio.to_thread(owns_page, page_id, user["userid"]):
        await websocket.close(CLOSE_UNAUTHORIZED)
        return

    session = PracticeSession(page_id, user["userid"])
    receive = None
    try:
        while True:
            if receive is None:
                receive = asyncio.ensure_future(websocket.receive_text())
            # asyncio.wait does not cancel the pending receive on timeout.
            done, _ = await asyncio.wait({receive}, timeout=session.seconds_until_next_save())
            became_hidden = False
            if done:
                message = receive.result()
                receive = None
                if message in (MESSAGE_HIDDEN, MESSAGE_VISIBLE):
                    session.set_visible(message == MESSAGE_VISIBLE)
                    became_hidden = message == MESSAGE_HIDDEN
            # Hidden is saved at once: a phone may drop the connection without a close.
            if became_hidden or session.is_save_due():
                saved = await asyncio.to_thread(session.save)
                if saved:
                    await websocket.send_json(saved)
    except WebSocketDisconnect:
        pass
    finally:
        if receive is not None:
            receive.cancel()
        # Synchronous on purpose: it must also run when the task is cancelled (server shutdown).
        session.set_visible(False)
        session.save()
