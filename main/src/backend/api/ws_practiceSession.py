import asyncio, os, time
from datetime import datetime, timezone
import psycopg2
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from psycopg2.extras import RealDictCursor
from backend.jwt_handler import verify_app_jwt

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
        """Writes the session row and the page totals in one transaction. Returns both new states."""
        total = int(self.total_seconds())
        delta = total - self.saved_seconds
        if total < MIN_PRACTICE_SECONDS or delta <= 0:
            return None
        self.next_save_at = time.monotonic() + SAVE_INTERVAL_SECONDS

        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            # Ownership is enforced inside the WHERE clause; a page deleted meanwhile matches nothing.
            cursor.execute(
                """
                UPDATE pages
                SET time_spent_seconds = COALESCE(time_spent_seconds, 0) + %s, last_entry_at = NOW()
                WHERE id = %s AND user_id = %s
                RETURNING time_spent_seconds, last_entry_at;
                """,
                (delta, self.page_id, self.user_id),
            )
            page = cursor.fetchone()
            if not page:
                return None

            session_id = self.session_id
            if session_id is None:
                cursor.execute(
                    """
                    INSERT INTO practice_sessions (user_id, page_id, started_at, last_active_at, duration_seconds)
                    VALUES (%s, %s, %s, NOW(), %s)
                    RETURNING id, page_id, started_at, last_active_at, duration_seconds;
                    """,
                    (self.user_id, self.page_id, self.started_at, total),
                )
            else:
                cursor.execute(
                    """
                    UPDATE practice_sessions
                    SET last_active_at = NOW(), duration_seconds = %s
                    WHERE id = %s AND user_id = %s
                    RETURNING id, page_id, started_at, last_active_at, duration_seconds;
                    """,
                    (total, session_id, self.user_id),
                )
            row = cursor.fetchone()
            conn.commit()
        finally:
            conn.close()

        self.session_id = row["id"]
        self.saved_seconds = total
        return {
            "time_spent_seconds": page["time_spent_seconds"],
            "last_entry_at": page["last_entry_at"].isoformat(),
            "session": {
                **row,
                "started_at": row["started_at"].isoformat(),
                "last_active_at": row["last_active_at"].isoformat(),
            },
        }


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
                totals = await asyncio.to_thread(session.save)
                if totals:
                    await websocket.send_json(totals)
    except WebSocketDisconnect:
        pass
    finally:
        if receive is not None:
            receive.cancel()
        # Synchronous on purpose: it must also run when the task is cancelled (server shutdown).
        session.set_visible(False)
        session.save()
