import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "voting.db"
HOUSES = ("yellow", "red", "blue", "green")
HOUSE_POSTS = ("House Captain", "House Vice Captain")


def get_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db(db_path: Path | str = DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('superadmin', 'house_admin')),
                house TEXT CHECK (house IN ('yellow', 'red', 'blue', 'green') OR house IS NULL)
            );

            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                is_house_post INTEGER NOT NULL DEFAULT 0 CHECK (is_house_post IN (0, 1))
            );

            CREATE TABLE IF NOT EXISTS candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER NOT NULL,
                house TEXT CHECK (house IN ('yellow', 'red', 'blue', 'green') OR house IS NULL),
                name TEXT NOT NULL,
                UNIQUE(post_id, house, name),
                FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS otvc_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                house TEXT NOT NULL CHECK (house IN ('yellow', 'red', 'blue', 'green')),
                code_hash TEXT NOT NULL UNIQUE,
                used INTEGER NOT NULL DEFAULT 0 CHECK (used IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                used_at TEXT
            );

            CREATE TABLE IF NOT EXISTS ballots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER NOT NULL,
                house TEXT CHECK (house IN ('yellow', 'red', 'blue', 'green') OR house IS NULL),
                candidate_id INTEGER NOT NULL,
                cast_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                prev_hash TEXT NOT NULL DEFAULT '',
                record_hash TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
                FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS kiosks (
                kiosk_id TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
                state TEXT NOT NULL DEFAULT 'idle' CHECK (state IN ('idle', 'active', 'locked')),
                exit_password_hash TEXT,
                session_token_hash TEXT,
                last_seen TEXT
            );

            CREATE TABLE IF NOT EXISTS election_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )

        ballot_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(ballots)").fetchall()
        }
        if "prev_hash" not in ballot_cols:
            conn.execute("ALTER TABLE ballots ADD COLUMN prev_hash TEXT NOT NULL DEFAULT ''")
        if "record_hash" not in ballot_cols:
            conn.execute("ALTER TABLE ballots ADD COLUMN record_hash TEXT NOT NULL DEFAULT ''")

        for post_name in HOUSE_POSTS:
            conn.execute(
                "INSERT OR IGNORE INTO posts (name, is_house_post) VALUES (?, 1)",
                (post_name,),
            )

        conn.execute(
            "INSERT OR IGNORE INTO election_state (key, value) VALUES ('status', 'open')"
        )
        conn.commit()
