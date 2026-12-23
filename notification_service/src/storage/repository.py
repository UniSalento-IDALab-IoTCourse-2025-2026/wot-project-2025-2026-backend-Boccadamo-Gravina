import logging
import psycopg2
import psycopg2.extras
import config
from domain.notification import Notification

logger = logging.getLogger(__name__)


def _get_connection():
    return psycopg2.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        dbname=config.DB_NAME,
    )


class NotificationRepository:

    def initialize(self) -> None:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS notifications (
                        id          SERIAL PRIMARY KEY,
                        type        TEXT        NOT NULL,
                        severity    TEXT        NOT NULL,
                        title       TEXT        NOT NULL,
                        body        TEXT        NOT NULL,
                        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        read        BOOLEAN     NOT NULL DEFAULT FALSE
                    )
                """)
            conn.commit()
        logger.info("Tabella notifications inizializzata.")

    def save(self, type: str, severity: str, title: str, body: str) -> Notification:
        with _get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    INSERT INTO notifications (type, severity, title, body)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, type, severity, title, body, created_at, read
                    """,
                    (type, severity, title, body),
                )
                row = cur.fetchone()
            conn.commit()
        return _row_to_notification(row)

    def get_all(self, limit: int = 100, unread_only: bool = False) -> list[Notification]:
        with _get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                if unread_only:
                    cur.execute(
                        "SELECT id, type, severity, title, body, created_at, read FROM notifications WHERE read = FALSE ORDER BY created_at DESC LIMIT %s",
                        (limit,),
                    )
                else:
                    cur.execute(
                        "SELECT id, type, severity, title, body, created_at, read FROM notifications ORDER BY created_at DESC LIMIT %s",
                        (limit,),
                    )
                return [_row_to_notification(r) for r in cur.fetchall()]

    def mark_as_read(self, notification_id: int) -> Notification | None:
        with _get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    UPDATE notifications SET read = TRUE
                    WHERE id = %s
                    RETURNING id, type, severity, title, body, created_at, read
                    """,
                    (notification_id,),
                )
                row = cur.fetchone()
            conn.commit()
        if row is None:
            return None
        return _row_to_notification(row)

    def mark_all_as_read(self) -> int:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE notifications SET read = TRUE WHERE read = FALSE")
                count = cur.rowcount
            conn.commit()
        return count

    def count_unread(self) -> int:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM notifications WHERE read = FALSE")
                return cur.fetchone()[0]


def _row_to_notification(row: dict) -> Notification:
    return Notification(
        id=row["id"],
        type=row["type"],
        severity=row["severity"],
        title=row["title"],
        body=row["body"],
        created_at=row["created_at"],
        read=row["read"],
    )
