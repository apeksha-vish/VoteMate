from dataclasses import dataclass
import hashlib
import hmac
from pathlib import Path
import secrets

from database import DB_PATH, HOUSES, get_connection, init_db

PBKDF2_ITERATIONS = 100_000


@dataclass(frozen=True)
class Session:
    user_id: int
    username: str
    role: str
    house: str | None = None


def hash_password(password: str, salt: str | None = None) -> str:
    if not password:
        raise ValueError("Password cannot be empty.")
    used_salt = salt if salt is not None else secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        used_salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${used_salt}${derived}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations_str, salt, expected = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_str)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return hmac.compare_digest(actual, expected)


def create_user(
    username: str,
    password: str,
    role: str,
    house: str | None = None,
    db_path: Path | str = DB_PATH,
) -> int:
    cleaned_user = username.strip()
    if not cleaned_user:
        raise ValueError("Username is required.")
    if role not in ("superadmin", "house_admin"):
        raise ValueError("Invalid role.")
    cleaned_house = None
    if role == "house_admin":
        if not house or house.strip().lower() not in HOUSES:
            raise ValueError("House admin requires a valid house.")
        cleaned_house = house.strip().lower()
    init_db(db_path)
    pw_hash = hash_password(password)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, house) VALUES (?, ?, ?, ?)",
            (cleaned_user, pw_hash, role, cleaned_house),
        )
        conn.commit()
        return int(cur.lastrowid)


def authenticate(
    username: str,
    password: str,
    db_path: Path | str = DB_PATH,
) -> Session | None:
    cleaned_user = username.strip()
    if not cleaned_user or not password:
        return None
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, role, house FROM users WHERE username = ?",
            (cleaned_user,),
        ).fetchone()
    if row is None or not verify_password(password, row["password_hash"]):
        return None
    return Session(
        user_id=int(row["id"]),
        username=row["username"],
        role=row["role"],
        house=row["house"],
    )


def change_password(
    session: Session,
    old_password: str,
    new_password: str,
    db_path: Path | str = DB_PATH,
) -> bool:
    if not new_password or not new_password.strip():
        raise ValueError("New password cannot be empty.")
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE id = ?",
            (session.user_id,),
        ).fetchone()
        if row is None or not verify_password(old_password, row["password_hash"]):
            return False
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(new_password), session.user_id),
        )
        conn.commit()
    return True


def has_users(db_path: Path | str = DB_PATH) -> bool:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT COUNT(*) AS count FROM users").fetchone()
    return int(row["count"]) > 0


def can_manage_house(session: Session, house: str) -> bool:
    if session.role == "superadmin":
        return True
    return session.role == "house_admin" and session.house == house.strip().lower()
