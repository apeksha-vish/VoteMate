import hashlib
import secrets
import sqlite3
import string
from pathlib import Path

from auth import hash_password, verify_password
from database import DB_PATH, HOUSES, HOUSE_POSTS, get_connection, init_db

OTVC_ALPHABET = string.ascii_uppercase + string.digits
OTVC_LENGTH = 8
MAX_OTVC_BATCH = 500
GENESIS_HASH = "0" * 64


def _compute_ballot_hash(
    prev_hash: str,
    post_id: int,
    house: str | None,
    candidate_id: int,
) -> str:
    payload = f"{prev_hash}|{post_id}|{house or ''}|{candidate_id}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _validate_house(house: str) -> str:
    value = house.strip().lower()
    if value not in HOUSES:
        raise ValueError(f"Invalid house: {house}")
    return value


def hash_otvc(code: str) -> str:
    normalized = code.strip().upper()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def get_election_status(db_path: Path | str = DB_PATH) -> str:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT value FROM election_state WHERE key = 'status'"
        ).fetchone()
    return row["value"] if row else "open"


def set_election_status(status: str, db_path: Path | str = DB_PATH) -> None:
    cleaned = status.strip().lower()
    if cleaned not in ("open", "closed"):
        raise ValueError("Election status must be 'open' or 'closed'.")
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO election_state (key, value) VALUES ('status', ?)",
            (cleaned,),
        )
        conn.commit()


def create_post(name: str, is_house_post: bool = False, db_path: Path | str = DB_PATH) -> int:
    cleaned = name.strip()
    if not cleaned:
        raise ValueError("Post name is required")
    init_db(db_path)
    try:
        with get_connection(db_path) as conn:
            cur = conn.execute(
                "INSERT INTO posts (name, is_house_post) VALUES (?, ?)",
                (cleaned, 1 if is_house_post else 0),
            )
            conn.commit()
            return int(cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise ValueError(f"Post '{cleaned}' already exists.") from exc


def list_posts(include_house_posts: bool = False, db_path: Path | str = DB_PATH) -> list[dict]:
    init_db(db_path)
    query = "SELECT id, name, is_house_post FROM posts"
    if not include_house_posts:
        query += " WHERE is_house_post = 0"
    query += " ORDER BY id"
    with get_connection(db_path) as conn:
        rows = conn.execute(query).fetchall()
    return [dict(row) for row in rows]


def delete_post(post_id: int, db_path: Path | str = DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            "DELETE FROM posts WHERE id = ? AND is_house_post = 0",
            (post_id,),
        )
        conn.commit()


def get_post_id(name: str, db_path: Path | str = DB_PATH) -> int | None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT id FROM posts WHERE name = ?", (name.strip(),)).fetchone()
    return int(row["id"]) if row else None


def add_candidate(
    post_id: int,
    name: str,
    house: str | None = None,
    db_path: Path | str = DB_PATH,
) -> int:
    cleaned_name = name.strip()
    if not cleaned_name:
        raise ValueError("Candidate name is required")
    cleaned_house = _validate_house(house) if house is not None else None
    init_db(db_path)
    try:
        with get_connection(db_path) as conn:
            cur = conn.execute(
                "INSERT INTO candidates (post_id, house, name) VALUES (?, ?, ?)",
                (post_id, cleaned_house, cleaned_name),
            )
            conn.commit()
            return int(cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise ValueError(f"Candidate '{cleaned_name}' already exists for this post.") from exc


def list_candidates(
    post_id: int,
    house: str | None = None,
    db_path: Path | str = DB_PATH,
) -> list[dict]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        if house is None:
            rows = conn.execute(
                "SELECT id, post_id, house, name FROM candidates WHERE post_id = ? AND house IS NULL ORDER BY name",
                (post_id,),
            ).fetchall()
        else:
            cleaned_house = _validate_house(house)
            rows = conn.execute(
                "SELECT id, post_id, house, name FROM candidates WHERE post_id = ? AND house = ? ORDER BY name",
                (post_id, cleaned_house),
            ).fetchall()
    return [dict(row) for row in rows]


def delete_candidate(candidate_id: int, db_path: Path | str = DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM candidates WHERE id = ?", (candidate_id,))
        conn.commit()


def generate_otvc_batch(
    house: str,
    count: int,
    replace_existing: bool = False,
    length: int = OTVC_LENGTH,
    db_path: Path | str = DB_PATH,
) -> list[str]:
    cleaned_house = _validate_house(house)
    if count < 1 or count > MAX_OTVC_BATCH:
        raise ValueError(f"Count must be between 1 and {MAX_OTVC_BATCH}")
    if length < 6 or length > 16:
        raise ValueError("OTVC length must be between 6 and 16")
    init_db(db_path)
    generated: list[str] = []
    seen_hashes: set[str] = set()
    with get_connection(db_path) as conn:
        if replace_existing:
            conn.execute("DELETE FROM otvc_codes WHERE house = ?", (cleaned_house,))
        while len(generated) < count:
            code = "".join(secrets.choice(OTVC_ALPHABET) for _ in range(length))
            digest = hash_otvc(code)
            if digest in seen_hashes:
                continue
            cur = conn.execute(
                "INSERT OR IGNORE INTO otvc_codes (house, code_hash, used) VALUES (?, ?, 0)",
                (cleaned_house, digest),
            )
            if cur.rowcount == 1:
                seen_hashes.add(digest)
                generated.append(code)
        conn.commit()
    return generated


def get_otvc_summary(house: str, db_path: Path | str = DB_PATH) -> dict[str, int]:
    cleaned_house = _validate_house(house)
    init_db(db_path)
    with get_connection(db_path) as conn:
        issued_row = conn.execute(
            "SELECT COUNT(*) AS count FROM otvc_codes WHERE house = ?",
            (cleaned_house,),
        ).fetchone()
        used_row = conn.execute(
            "SELECT COUNT(*) AS count FROM otvc_codes WHERE house = ? AND used = 1",
            (cleaned_house,),
        ).fetchone()
    issued = int(issued_row["count"])
    used = int(used_row["count"])
    return {"issued": issued, "used": used, "remaining": issued - used}


def verify_otvc(house: str, code: str, db_path: Path | str = DB_PATH) -> tuple[bool, str]:
    cleaned_house = _validate_house(house)
    cleaned_code = code.strip().upper()
    if not cleaned_code:
        return False, "Please enter your voting code."
    init_db(db_path)
    if get_election_status(db_path) != "open":
        return False, "Election is currently closed."
    digest = hash_otvc(cleaned_code)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT used FROM otvc_codes WHERE house = ? AND code_hash = ?",
            (cleaned_house, digest),
        ).fetchone()
    if row is None:
        return False, "Invalid voting code for the selected house."
    if int(row["used"]) == 1:
        return False, "This voting code has already been used."
    return True, "Valid voting code."


def get_ballot_structure(house: str, db_path: Path | str = DB_PATH) -> list[dict]:
    cleaned_house = _validate_house(house)
    init_db(db_path)
    ballot_posts: list[dict] = []
    for post_name in HOUSE_POSTS:
        post_id = get_post_id(post_name, db_path)
        if post_id is None:
            continue
        candidates = list_candidates(post_id, cleaned_house, db_path)
        if candidates:
            ballot_posts.append(
                {
                    "post_id": post_id,
                    "name": post_name,
                    "is_house_post": True,
                    "candidates": candidates,
                }
            )
    for post in list_posts(include_house_posts=False, db_path=db_path):
        candidates = list_candidates(post["id"], None, db_path)
        if candidates:
            ballot_posts.append(
                {
                    "post_id": post["id"],
                    "name": post["name"],
                    "is_house_post": False,
                    "candidates": candidates,
                }
            )
    return ballot_posts


def cast_ballot(
    house: str,
    code: str,
    selections: dict[int, int],
    db_path: Path | str = DB_PATH,
) -> None:
    cleaned_house = _validate_house(house)
    cleaned_code = code.strip().upper()
    if not cleaned_code:
        raise ValueError("Voting code is required.")
    if not selections:
        raise ValueError("No ballot selections provided.")
    init_db(db_path)
    digest = hash_otvc(cleaned_code)
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        state = conn.execute(
            "SELECT value FROM election_state WHERE key = 'status'"
        ).fetchone()
        if state and state["value"] != "open":
            raise ValueError("Election is currently closed.")

        cur = conn.execute(
            """
            UPDATE otvc_codes
            SET used = 1, used_at = CURRENT_TIMESTAMP
            WHERE house = ? AND code_hash = ? AND used = 0
            """,
            (cleaned_house, digest),
        )
        if cur.rowcount != 1:
            existing = conn.execute(
                "SELECT used FROM otvc_codes WHERE house = ? AND code_hash = ?",
                (cleaned_house, digest),
            ).fetchone()
            if existing is None:
                raise ValueError("Invalid voting code for the selected house.")
            raise ValueError("This voting code has already been used.")

        last_row = conn.execute(
            "SELECT record_hash FROM ballots ORDER BY id DESC LIMIT 1"
        ).fetchone()
        prev_hash = last_row["record_hash"] if last_row and last_row["record_hash"] else GENESIS_HASH

        for post_id, candidate_id in selections.items():
            cand = conn.execute(
                """
                SELECT c.id, c.house, p.is_house_post
                FROM candidates c
                JOIN posts p ON p.id = c.post_id
                WHERE c.id = ? AND c.post_id = ?
                """,
                (candidate_id, post_id),
            ).fetchone()
            if cand is None:
                raise ValueError("Selected candidate does not match the post.")
            ballot_house = cleaned_house if int(cand["is_house_post"]) == 1 else None
            if int(cand["is_house_post"]) == 1 and cand["house"] != cleaned_house:
                raise ValueError("Selected candidate does not belong to your house.")
            record_hash = _compute_ballot_hash(prev_hash, post_id, ballot_house, candidate_id)
            conn.execute(
                """
                INSERT INTO ballots (post_id, house, candidate_id, prev_hash, record_hash)
                VALUES (?, ?, ?, ?, ?)
                """,
                (post_id, ballot_house, candidate_id, prev_hash, record_hash),
            )
            prev_hash = record_hash
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_house_results(house: str, db_path: Path | str = DB_PATH) -> dict:
    cleaned_house = _validate_house(house)
    init_db(db_path)
    results: dict[str, list[dict]] = {}
    with get_connection(db_path) as conn:
        for post_name in HOUSE_POSTS:
            rows = conn.execute(
                """
                SELECT c.id, c.name, COUNT(b.id) AS votes
                FROM candidates c
                JOIN posts p ON p.id = c.post_id
                LEFT JOIN ballots b ON b.candidate_id = c.id
                WHERE p.name = ? AND c.house = ?
                GROUP BY c.id, c.name
                ORDER BY votes DESC, c.name ASC
                """,
                (post_name, cleaned_house),
            ).fetchall()
            results[post_name] = [dict(row) for row in rows]
        total_row = conn.execute(
            "SELECT COUNT(*) AS used_count FROM otvc_codes WHERE house = ? AND used = 1",
            (cleaned_house,),
        ).fetchone()
        issued_row = conn.execute(
            "SELECT COUNT(*) AS issued_count FROM otvc_codes WHERE house = ?",
            (cleaned_house,),
        ).fetchone()
    return {
        "house": cleaned_house,
        "posts": results,
        "turnout": int(total_row["used_count"]),
        "issued_codes": int(issued_row["issued_count"]),
    }


def get_post_results(post_id: int, db_path: Path | str = DB_PATH) -> dict:
    init_db(db_path)
    with get_connection(db_path) as conn:
        post = conn.execute(
            "SELECT id, name FROM posts WHERE id = ?", (post_id,)
        ).fetchone()
        if post is None:
            raise ValueError("Post not found.")
        rows = conn.execute(
            """
            SELECT c.id, c.name, COUNT(b.id) AS votes
            FROM candidates c
            LEFT JOIN ballots b ON b.candidate_id = c.id
            WHERE c.post_id = ? AND c.house IS NULL
            GROUP BY c.id, c.name
            ORDER BY votes DESC, c.name ASC
            """,
            (post_id,),
        ).fetchall()
    candidates = [dict(row) for row in rows]
    return {
        "post_id": int(post["id"]),
        "name": post["name"],
        "candidates": candidates,
        "total_votes": sum(c["votes"] for c in candidates),
    }


def reset_election_data(db_path: Path | str = DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM ballots")
        conn.execute("UPDATE otvc_codes SET used = 0, used_at = NULL")
        conn.execute(
            "INSERT OR REPLACE INTO election_state (key, value) VALUES ('status', 'open')"
        )
        conn.commit()


def verify_ballot_integrity(db_path: Path | str = DB_PATH) -> tuple[bool, str]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT id, post_id, house, candidate_id, prev_hash, record_hash FROM ballots ORDER BY id ASC"
        ).fetchall()
    if not rows:
        return True, "No ballots recorded yet."
    expected_prev = GENESIS_HASH
    for row in rows:
        if not row["record_hash"]:
            return False, f"Missing hash at ballot ID {row['id']}."
        if row["prev_hash"] != expected_prev:
            return False, f"Hash chain broken at ballot ID {row['id']}."
        recomputed = _compute_ballot_hash(
            row["prev_hash"],
            int(row["post_id"]),
            row["house"],
            int(row["candidate_id"]),
        )
        if row["record_hash"] != recomputed:
            return False, f"Tampering detected at ballot ID {row['id']}."
        expected_prev = row["record_hash"]
    return True, f"Integrity verified across {len(rows)} ballot records."


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _verify_superadmin_override(password: str, db_path: Path | str = DB_PATH) -> bool:
    if not password:
        return False
    with get_connection(db_path) as conn:
        admins = conn.execute(
            "SELECT password_hash FROM users WHERE role = 'superadmin'"
        ).fetchall()
    return any(verify_password(password, row["password_hash"]) for row in admins)


def register_kiosk(kiosk_id: str, password: str, db_path: Path | str = DB_PATH) -> None:
    cleaned_id = kiosk_id.strip()
    if not cleaned_id:
        raise ValueError("Kiosk ID is required.")
    if not password or len(password) < 4:
        raise ValueError("Kiosk password must be at least 4 characters.")
    init_db(db_path)
    try:
        with get_connection(db_path) as conn:
            conn.execute(
                "INSERT INTO kiosks (kiosk_id, password_hash, enabled, state) VALUES (?, ?, 1, 'idle')",
                (cleaned_id, hash_password(password)),
            )
            conn.commit()
    except sqlite3.IntegrityError as exc:
        raise ValueError(f"Kiosk '{cleaned_id}' already exists.") from exc


def list_kiosks(db_path: Path | str = DB_PATH) -> list[dict]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT kiosk_id, enabled, state, last_seen FROM kiosks ORDER BY kiosk_id"
        ).fetchall()
    return [dict(row) for row in rows]


def set_kiosk_enabled(kiosk_id: str, enabled: bool, db_path: Path | str = DB_PATH) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        if enabled:
            conn.execute(
                "UPDATE kiosks SET enabled = 1 WHERE kiosk_id = ?",
                (kiosk_id.strip(),),
            )
        else:
            conn.execute(
                "UPDATE kiosks SET enabled = 0, session_token_hash = NULL WHERE kiosk_id = ?",
                (kiosk_id.strip(),),
            )
        conn.commit()


def authenticate_kiosk(
    kiosk_id: str,
    password: str,
    db_path: Path | str = DB_PATH,
) -> tuple[str, str] | None:
    cleaned_id = kiosk_id.strip()
    if not cleaned_id or not password:
        return None
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT kiosk_id, password_hash, enabled, state FROM kiosks WHERE kiosk_id = ?",
            (cleaned_id,),
        ).fetchone()
        if row is None or int(row["enabled"]) != 1:
            return None
        if not verify_password(password, row["password_hash"]):
            return None
        token = secrets.token_urlsafe(32)
        conn.execute(
            """
            UPDATE kiosks
            SET session_token_hash = ?, last_seen = CURRENT_TIMESTAMP
            WHERE kiosk_id = ?
            """,
            (_hash_token(token), cleaned_id),
        )
        conn.commit()
    return token, row["state"]


def verify_kiosk_token(token: str, db_path: Path | str = DB_PATH) -> str | None:
    if not token:
        return None
    init_db(db_path)
    digest = _hash_token(token)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT kiosk_id, enabled FROM kiosks WHERE session_token_hash = ?",
            (digest,),
        ).fetchone()
        if row is None or int(row["enabled"]) != 1:
            return None
        conn.execute(
            "UPDATE kiosks SET last_seen = CURRENT_TIMESTAMP WHERE kiosk_id = ?",
            (row["kiosk_id"],),
        )
        conn.commit()
    return row["kiosk_id"]


def activate_kiosk(kiosk_id: str, exit_password: str, db_path: Path | str = DB_PATH) -> None:
    if not exit_password or len(exit_password) < 4:
        raise ValueError("Exit password must be at least 4 characters.")
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE kiosks
            SET state = 'active', exit_password_hash = ?, last_seen = CURRENT_TIMESTAMP
            WHERE kiosk_id = ?
            """,
            (hash_password(exit_password), kiosk_id.strip()),
        )
        conn.commit()


def _check_kiosk_or_admin_password(kiosk_id: str, password: str, db_path: Path | str) -> bool:
    if not password:
        return False
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT exit_password_hash FROM kiosks WHERE kiosk_id = ?",
            (kiosk_id.strip(),),
        ).fetchone()
    if row and row["exit_password_hash"] and verify_password(password, row["exit_password_hash"]):
        return True
    return _verify_superadmin_override(password, db_path)


def unlock_kiosk(kiosk_id: str, password: str, db_path: Path | str = DB_PATH) -> bool:
    init_db(db_path)
    if not _check_kiosk_or_admin_password(kiosk_id, password, db_path):
        return False
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE kiosks
            SET state = 'idle', exit_password_hash = NULL, last_seen = CURRENT_TIMESTAMP
            WHERE kiosk_id = ?
            """,
            (kiosk_id.strip(),),
        )
        conn.commit()
    return True


def close_kiosk_clean(kiosk_id: str, password: str, db_path: Path | str = DB_PATH) -> bool:
    init_db(db_path)
    if not _check_kiosk_or_admin_password(kiosk_id, password, db_path):
        return False
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE kiosks
            SET state = 'idle', exit_password_hash = NULL, session_token_hash = NULL, last_seen = CURRENT_TIMESTAMP
            WHERE kiosk_id = ?
            """,
            (kiosk_id.strip(),),
        )
        conn.commit()
    return True
