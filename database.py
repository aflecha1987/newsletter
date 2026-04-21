import sqlite3
from datetime import datetime, date
from config import DB_PATH


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS articles (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            title        TEXT NOT NULL,
            title_es     TEXT,
            url          TEXT UNIQUE NOT NULL,
            source       TEXT,
            published_at TEXT,
            summary      TEXT,
            summary_es   TEXT,
            category     TEXT DEFAULT 'general',
            score        INTEGER DEFAULT 5,
            status       TEXT DEFAULT 'pending',
            fetched_at   TEXT DEFAULT (datetime('now')),
            week_number  INTEGER,
            year         INTEGER
        );

        CREATE TABLE IF NOT EXISTS newsletters (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            week_number  INTEGER NOT NULL,
            year         INTEGER NOT NULL,
            subject      TEXT,
            intro_es     TEXT,
            html_content TEXT,
            status       TEXT DEFAULT 'draft',
            created_at   TEXT DEFAULT (datetime('now')),
            sent_at      TEXT
        );

        CREATE TABLE IF NOT EXISTS newsletter_articles (
            newsletter_id INTEGER NOT NULL,
            article_id    INTEGER NOT NULL,
            position      INTEGER NOT NULL,
            PRIMARY KEY (newsletter_id, article_id),
            FOREIGN KEY (newsletter_id) REFERENCES newsletters(id),
            FOREIGN KEY (article_id)    REFERENCES articles(id)
        );
        """)


def save_article(article: dict) -> bool:
    """Inserta artículo; devuelve True si fue nuevo, False si ya existía."""
    try:
        with get_conn() as conn:
            today = date.today().isocalendar()
            conn.execute(
                """INSERT INTO articles
                   (title, title_es, url, source, published_at, summary, summary_es,
                    category, score, status, week_number, year)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    article["title"], article.get("title_es"), article["url"],
                    article.get("source"), article.get("published_at"),
                    article.get("summary"), article.get("summary_es"),
                    article.get("category", "general"), article.get("score", 5),
                    "pending", today[1], today[0],
                ),
            )
            return True
    except sqlite3.IntegrityError:
        return False


def get_pending(limit=50):
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM articles WHERE status='pending' ORDER BY score DESC, fetched_at DESC LIMIT ?",
            (limit,),
        ).fetchall()


def get_approved(week: int = None, year: int = None):
    with get_conn() as conn:
        if week and year:
            return conn.execute(
                "SELECT * FROM articles WHERE status='approved' AND week_number=? AND year=? ORDER BY score DESC",
                (week, year),
            ).fetchall()
        return conn.execute(
            "SELECT * FROM articles WHERE status='approved' ORDER BY score DESC, fetched_at DESC"
        ).fetchall()


def set_article_status(article_id: int, status: str):
    with get_conn() as conn:
        conn.execute("UPDATE articles SET status=? WHERE id=?", (status, article_id))


def update_article(article_id: int, fields: dict):
    allowed = {"title_es", "summary_es", "category", "score", "status"}
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return
    set_clause = ", ".join(f"{k}=?" for k in updates)
    with get_conn() as conn:
        conn.execute(
            f"UPDATE articles SET {set_clause} WHERE id=?",
            (*updates.values(), article_id),
        )


def get_article(article_id: int):
    with get_conn() as conn:
        return conn.execute("SELECT * FROM articles WHERE id=?", (article_id,)).fetchone()


def save_newsletter(week: int, year: int, subject: str, intro_es: str, article_ids: list[int]) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO newsletters (week_number, year, subject, intro_es) VALUES (?,?,?,?)",
            (week, year, subject, intro_es),
        )
        nl_id = cur.lastrowid
        for pos, art_id in enumerate(article_ids, 1):
            conn.execute(
                "INSERT OR REPLACE INTO newsletter_articles (newsletter_id, article_id, position) VALUES (?,?,?)",
                (nl_id, art_id, pos),
            )
        return nl_id


def get_newsletter(nl_id: int):
    with get_conn() as conn:
        nl = conn.execute("SELECT * FROM newsletters WHERE id=?", (nl_id,)).fetchone()
        if not nl:
            return None, []
        articles = conn.execute(
            """SELECT a.* FROM articles a
               JOIN newsletter_articles na ON a.id = na.article_id
               WHERE na.newsletter_id = ?
               ORDER BY na.position""",
            (nl_id,),
        ).fetchall()
        return nl, articles


def get_newsletters():
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM newsletters ORDER BY created_at DESC"
        ).fetchall()


def update_newsletter_html(nl_id: int, html: str):
    with get_conn() as conn:
        conn.execute("UPDATE newsletters SET html_content=? WHERE id=?", (html, nl_id))


def mark_newsletter_sent(nl_id: int):
    with get_conn() as conn:
        conn.execute(
            "UPDATE newsletters SET status='sent', sent_at=datetime('now') WHERE id=?",
            (nl_id,),
        )


def swap_newsletter_article(nl_id: int, old_id: int, new_id: int):
    with get_conn() as conn:
        pos = conn.execute(
            "SELECT position FROM newsletter_articles WHERE newsletter_id=? AND article_id=?",
            (nl_id, old_id),
        ).fetchone()
        if pos:
            conn.execute(
                "DELETE FROM newsletter_articles WHERE newsletter_id=? AND article_id=?",
                (nl_id, old_id),
            )
            conn.execute(
                "INSERT INTO newsletter_articles (newsletter_id, article_id, position) VALUES (?,?,?)",
                (nl_id, new_id, pos["position"]),
            )
