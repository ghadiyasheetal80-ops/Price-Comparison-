import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def load_env_file():
    """Load simple KEY=VALUE pairs from .env if present."""
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


load_env_file()

CONFIGURED_BACKEND = os.getenv("DB_BACKEND", "auto").strip().lower()
SQLITE_PATH = Path(os.getenv("SQLITE_PATH", str(BASE_DIR / "pricepal.db")))
_ACTIVE_BACKEND = None


def resolve_backend():
    """Resolve active backend ('mysql' or 'sqlite') once at startup."""
    global _ACTIVE_BACKEND
    if _ACTIVE_BACKEND is not None:
        return _ACTIVE_BACKEND

    if CONFIGURED_BACKEND == "sqlite":
        _ACTIVE_BACKEND = "sqlite"
        return _ACTIVE_BACKEND

    if CONFIGURED_BACKEND in ("mysql", "auto"):
        try:
            import mysql.connector

            test_conn = mysql.connector.connect(
                host=os.getenv("DB_HOST", "localhost"),
                user=os.getenv("DB_USER", "root"),
                password=os.getenv("DB_PASSWORD", ""),
                port=int(os.getenv("DB_PORT", "3306")),
                connection_timeout=3,
            )
            test_conn.close()
            _ACTIVE_BACKEND = "mysql"
            print("[DB] Connected to MySQL server successfully.")
            return _ACTIVE_BACKEND
        except Exception as exc:
            if CONFIGURED_BACKEND == "mysql":
                raise
            print(f"[DB] MySQL unavailable ({exc}). Using SQLite ({SQLITE_PATH.name}).")
            _ACTIVE_BACKEND = "sqlite"
            return _ACTIVE_BACKEND

    _ACTIVE_BACKEND = "sqlite"
    return _ACTIVE_BACKEND


class DictCursorWrapper:
    """Normalizes sqlite3 and mysql-connector cursors to use %s placeholders and dict rows."""

    def __init__(self, cursor, backend):
        self._cursor = cursor
        self._backend = backend

    def execute(self, query, params=()):
        if self._backend == "sqlite":
            query = query.replace("%s", "?")
        self._cursor.execute(query, params)
        return self

    def fetchone(self):
        row = self._cursor.fetchone()
        if row is None:
            return None
        return dict(row) if self._backend == "sqlite" else row

    def fetchall(self):
        rows = self._cursor.fetchall()
        if self._backend == "sqlite":
            return [dict(r) for r in rows]
        return rows

    def close(self):
        self._cursor.close()


class DBConnectionWrapper:
    """Provides a unified interface over sqlite3 and mysql-connector connections."""

    def __init__(self, conn, backend):
        self._conn = conn
        self.backend = backend

    def cursor(self, dictionary=True):
        if self.backend == "sqlite":
            return DictCursorWrapper(self._conn.cursor(), "sqlite")
        return DictCursorWrapper(self._conn.cursor(dictionary=dictionary), "mysql")

    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()


def connect_to_db(create_mysql_db=False):
    """Connect to resolved database backend (mysql or sqlite)."""
    backend = resolve_backend()
    if backend == "mysql":
        import mysql.connector

        host = os.getenv("DB_HOST", "localhost")
        user = os.getenv("DB_USER", "root")
        password = os.getenv("DB_PASSWORD", "")
        database = os.getenv("DB_NAME", "pricepal")
        port = int(os.getenv("DB_PORT", "3306"))

        if create_mysql_db:
            init_conn = mysql.connector.connect(
                host=host, user=user, password=password, port=port
            )
            cur = init_conn.cursor()
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{database}`")
            cur.close()
            init_conn.close()

        conn = mysql.connector.connect(
            host=host,
            user=user,
            password=password,
            database=database,
            port=port,
        )
        return DBConnectionWrapper(conn, "mysql")

    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return DBConnectionWrapper(conn, "sqlite")


def init_schema(conn):
    """Create users and products tables if they do not exist."""
    cur = conn.cursor()
    if conn.backend == "sqlite":
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                product_title TEXT NOT NULL,
                amazon_price REAL,
                flipkart_price REAL,
                myntra_price REAL,
                best_price REAL,
                amazon_url TEXT,
                flipkart_url TEXT,
                myntra_url TEXT,
                image_url TEXT,
                website TEXT
            )
            """
        )
    else:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) NOT NULL,
                email VARCHAR(255) NOT NULL UNIQUE,
                password VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INT AUTO_INCREMENT PRIMARY KEY,
                category VARCHAR(50) NOT NULL,
                product_title VARCHAR(500) NOT NULL,
                amazon_price DECIMAL(10, 2),
                flipkart_price DECIMAL(10, 2),
                myntra_price DECIMAL(10, 2),
                best_price DECIMAL(10, 2),
                amazon_url TEXT,
                flipkart_url TEXT,
                myntra_url TEXT,
                image_url TEXT,
                website VARCHAR(50)
            )
            """
        )
    conn.commit()
    cur.close()
