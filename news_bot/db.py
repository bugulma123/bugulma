import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


def utcnow_iso() -> str:
    return datetime.utcnow().isoformat(timespec='seconds')


@dataclass
class User:
    id: int
    role: str
    name: Optional[str]
    created_at: str


@dataclass
class Post:
    id: int
    author_id: int
    raw_input: str
    status: str
    text: str
    preview_message_id: Optional[int]
    group_message_id: Optional[int]
    created_at: str
    published_at: Optional[str]
    last_error: Optional[str]


@dataclass
class Approval:
    id: int
    post_id: int
    admin_id: int
    decision: str
    comment: str
    created_at: str


class Database:
    def __init__(self, path: str):
        self.path = path
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        cur = self._conn.cursor()
        cur.execute('''
        PRAGMA journal_mode=WAL;
        ''')

        cur.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            role TEXT NOT NULL,
            name TEXT,
            created_at TEXT NOT NULL
        );
        ''')

        cur.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            author_id INTEGER NOT NULL,
            raw_input TEXT NOT NULL,
            status TEXT NOT NULL,
            text TEXT NOT NULL,
            preview_message_id INTEGER,
            group_message_id INTEGER,
            created_at TEXT NOT NULL,
            published_at TEXT,
            last_error TEXT
        );
        ''')

        cur.execute('''
        CREATE TABLE IF NOT EXISTS approvals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            admin_id INTEGER NOT NULL,
            decision TEXT NOT NULL,
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(post_id) REFERENCES posts(id)
        );
        ''')

        cur.execute('''
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            author_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL,
            published_at TEXT,
            decision TEXT,
            comment TEXT,
            text TEXT NOT NULL,
            FOREIGN KEY(post_id) REFERENCES posts(id)
        );
        ''')

        # helpful index
        cur.execute('''
        CREATE INDEX IF NOT EXISTS idx_posts_author ON posts(author_id);
        ''')
        cur.execute('''
        CREATE INDEX IF NOT EXISTS idx_posts_status ON posts(status);
        ''')
        self._conn.commit()

    def close(self):
        try:
            self._conn.close()
        except Exception:
            pass

    def upsert_user(self, user_id: int, role: str, name: Optional[str]):
        cur = self._conn.cursor()
        cur.execute('SELECT id FROM users WHERE id=?', (user_id,))
        if cur.fetchone() is None:
            cur.execute(
                'INSERT INTO users(id, role, name, created_at) VALUES(?,?,?,?)',
                (user_id, role, name, utcnow_iso()),
            )
        else:
            cur.execute(
                'UPDATE users SET role=?, name=? WHERE id=?',
                (role, name, user_id),
            )
        self._conn.commit()

    def get_user_role(self, user_id: int) -> Optional[str]:
        cur = self._conn.cursor()
        cur.execute('SELECT role FROM users WHERE id=?', (user_id,))
        row = cur.fetchone()
        return row['role'] if row else None

    def create_post(self, author_id: int, raw_input: str, status: str, text: str) -> int:
        cur = self._conn.cursor()
        cur.execute(
            '''
            INSERT INTO posts(author_id, raw_input, status, text, preview_message_id, group_message_id, created_at, published_at, last_error)
            VALUES(?,?,?,?,NULL,NULL,?,?,NULL)
            ''',
            (author_id, raw_input, status, text, utcnow_iso(), None),
        )
        # NOTE: published_at is inserted as NULL; SQLite handles None.
        self._conn.commit()
        return int(cur.lastrowid)

    def set_preview_message_id(self, post_id: int, message_id: int):
        cur = self._conn.cursor()
        cur.execute('UPDATE posts SET preview_message_id=? WHERE id=?', (message_id, post_id))
        self._conn.commit()

    def update_post_text(self, post_id: int, new_text: str):
        cur = self._conn.cursor()
        cur.execute('UPDATE posts SET text=? WHERE id=?', (new_text, post_id))
        self._conn.commit()

    def update_post_status(self, post_id: int, status: str, last_error: Optional[str] = None):
        cur = self._conn.cursor()
        cur.execute(
            'UPDATE posts SET status=?, last_error=? WHERE id=?',
            (status, last_error, post_id),
        )
        self._conn.commit()

    def get_post(self, post_id: int) -> Optional[Post]:
        cur = self._conn.cursor()
        cur.execute('SELECT * FROM posts WHERE id=?', (post_id,))
        row = cur.fetchone()
        if not row:
            return None
        return Post(
            id=row['id'],
            author_id=row['author_id'],
            raw_input=row['raw_input'],
            status=row['status'],
            text=row['text'],
            preview_message_id=row['preview_message_id'],
            group_message_id=row['group_message_id'],
            created_at=row['created_at'],
            published_at=row['published_at'],
            last_error=row['last_error'],
        )

    def set_group_message_id_and_publish_time(self, post_id: int, group_message_id: int):
        cur = self._conn.cursor()
        cur.execute(
            'UPDATE posts SET group_message_id=?, published_at=? WHERE id=?',
            (group_message_id, utcnow_iso(), post_id),
        )
        self._conn.commit()

    def add_approval(self, post_id: int, admin_id: int, decision: str, comment: str) -> int:
        cur = self._conn.cursor()
        cur.execute(
            '''
            INSERT INTO approvals(post_id, admin_id, decision, comment, created_at)
            VALUES(?,?,?,?,?)
            ''',
            (post_id, admin_id, decision, comment, utcnow_iso()),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def list_posts_by_author(self, author_id: int, limit: int = 20) -> list[Post]:
        cur = self._conn.cursor()
        cur.execute(
            'SELECT * FROM posts WHERE author_id=? ORDER BY created_at DESC LIMIT ?',
            (author_id, limit),
        )
        rows = cur.fetchall()
        return [
            Post(
                id=r['id'],
                author_id=r['author_id'],
                raw_input=r['raw_input'],
                status=r['status'],
                text=r['text'],
                preview_message_id=r['preview_message_id'],
                group_message_id=r['group_message_id'],
                created_at=r['created_at'],
                published_at=r['published_at'],
                last_error=r['last_error'],
            )
            for r in rows
        ]

    def history_latest_by_author(self, author_id: int, limit: int = 10) -> list[Post]:
        # Published + rejected + error etc. for demonstration.
        cur = self._conn.cursor()
        cur.execute(
            '''
            SELECT * FROM posts
            WHERE author_id=?
            ORDER BY created_at DESC
            LIMIT ?
            ''',
            (author_id, limit),
        )
        rows = cur.fetchall()
        return [
            Post(
                id=r['id'],
                author_id=r['author_id'],
                raw_input=r['raw_input'],
                status=r['status'],
                text=r['text'],
                preview_message_id=r['preview_message_id'],
                group_message_id=r['group_message_id'],
                created_at=r['created_at'],
                published_at=r['published_at'],
                last_error=r['last_error'],
            )
            for r in rows
        ]

    def list_published_texts(self, limit: int = 200) -> list[str]:
        cur = self._conn.cursor()
        cur.execute('SELECT text FROM posts WHERE status="published" ORDER BY created_at DESC LIMIT ?', (limit,))
        return [r['text'] for r in cur.fetchall()]

    def mark_rejected(self, post_id: int, admin_id: int, comment: str):
        self.add_approval(post_id, admin_id, 'rejected', comment)
        self.update_post_status(post_id, 'rejected', last_error=comment)

    def mark_needs_fix(self, post_id: int, admin_id: int, comment: str):
        self.add_approval(post_id, admin_id, 'needs_fix', comment)
        self.update_post_status(post_id, 'needs_fix', last_error=comment)

    def mark_approved(self, post_id: int, admin_id: int, comment: str):
        self.add_approval(post_id, admin_id, 'approved', comment)
        self.update_post_status(post_id, 'approved', last_error=None)

