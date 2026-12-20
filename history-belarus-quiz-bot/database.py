import sqlite3
from datetime import datetime

DB_NAME = "quiz.db"


def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                class_label TEXT NOT NULL,
                topic_title TEXT NOT NULL,
                score INTEGER NOT NULL,
                total INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_result(
    user_id: int,
    username: str,
    class_label: str,
    topic_title: str,
    score: int,
    total: int,
):
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute(
            """
            INSERT INTO results (
                user_id, username, class_label, topic_title, score, total, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, username, class_label, topic_title, score, total, now_str),
        )
        conn.commit()


def get_user_results(user_id: int, limit: int = 5):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.execute(
            """
            SELECT class_label, topic_title, score, total, created_at
            FROM results
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        return cursor.fetchall()
