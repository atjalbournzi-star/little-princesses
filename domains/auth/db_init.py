import hashlib
import hmac
import sqlite3
import threading
from werkzeug.security import generate_password_hash, check_password_hash
from domains.system.db_connection import get_db
from services.contracts_loader import (
    ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER, ROLE_DATA_ENTRY,
)
from services.security.rbac import normalize_role
import pg_service

_LEGACY_SALT = "little_princesses_erp_salt_2026"


def _legacy_sha256(password: str) -> str:
    return hashlib.sha256((_LEGACY_SALT + str(password)).encode('utf-8')).hexdigest()


def hash_password(password: str) -> str:
    return generate_password_hash(str(password), method='scrypt:32768:8:1', salt_length=16)


def is_legacy_password_hash(stored_hash: str) -> bool:
    if not stored_hash or not isinstance(stored_hash, str):
        return False
    h = stored_hash.strip()
    if h.startswith('pbkdf2:'):
        return True
    return len(h) == 64 and all(c in '0123456789abcdefABCDEF' for c in h)


def verify_password(password: str, stored_hash: str) -> bool:
    if not password or not stored_hash or not isinstance(stored_hash, str):
        return False
    h = stored_hash.strip()
    if h.startswith(('pbkdf2:', 'scrypt:')):
        try:
            return check_password_hash(h, str(password))
        except Exception:
            return False
    if is_legacy_password_hash(h):
        return hmac.compare_digest(_legacy_sha256(str(password)), h.lower())
    return False


ROLE_MAP = {
    ROLE_ADMIN: 'المدير العام',
    ROLE_ACCOUNTANT: 'محاسب',
    ROLE_WORKSHOP_MANAGER: 'مدير ورشة',
    ROLE_DATA_ENTRY: 'مدخل بيانات',
    'المدير العام': ROLE_ADMIN,
    'محاسب': ROLE_ACCOUNTANT,
    'مديرة الورشة': ROLE_WORKSHOP_MANAGER,
    'مدير ورشة': ROLE_WORKSHOP_MANAGER,
    'كاشير ومبيعات': ROLE_DATA_ENTRY,
    'مدخل بيانات': ROLE_DATA_ENTRY,
}


def init_users_db(conn=None):
    close_at_end = False
    if conn is None:
        conn = get_db()
        conn.row_factory = sqlite3.Row
        close_at_end = True
    c = conn.cursor()
    c.execute(f'''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT '{ROLE_DATA_ENTRY}',
            full_name TEXT DEFAULT '',
            is_active INTEGER DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    c.execute("PRAGMA table_info(users)")
    existing_cols = set(r[1] if isinstance(r, (list, tuple)) else r['name'] for r in c.fetchall())
    if 'password' in existing_cols and 'password_hash' not in existing_cols:
        try: c.execute("ALTER TABLE users ADD COLUMN password_hash TEXT DEFAULT ''")
        except Exception: pass
        c.execute("UPDATE users SET password_hash = password WHERE password_hash = '' OR password_hash IS NULL")
    if 'full_name' not in existing_cols:
        try: c.execute("ALTER TABLE users ADD COLUMN full_name TEXT DEFAULT ''")
        except Exception: pass
    if 'is_active' not in existing_cols:
        try: c.execute("ALTER TABLE users ADD COLUMN is_active INTEGER DEFAULT 1")
        except Exception: pass
    if 'created_at' not in existing_cols:
        try: c.execute("ALTER TABLE users ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP")
        except Exception: pass

    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        initial_users = [
            ('admin', hash_password('admin'), ROLE_ADMIN, 'المدير العام 👑', 1),
            ('accountant', hash_password('1234'), ROLE_ACCOUNTANT, 'أحمد المحاسب 💼', 1),
            ('workshop', hash_password('1234'), ROLE_WORKSHOP_MANAGER, 'سارة مديرة الورشة ✂️', 1),
            ('cashier', hash_password('1234'), ROLE_DATA_ENTRY, 'فاطمة مدخلة البيانات 📝', 1),
        ]
        c.executemany("INSERT OR IGNORE INTO users (username, password_hash, role, full_name, is_active) VALUES (?, ?, ?, ?, ?)", initial_users)
    conn.commit()
    if close_at_end:
        conn.close()


def sync_users_to_gas_async():
    """مزامنة المستخدمين مباشرة مع PostgreSQL بدلاً من Google Sheets"""
    def _worker():
        try:
            conn = get_db()
            c = conn.cursor()
            c.execute("SELECT id, username, password_hash, role, full_name, is_active, created_at FROM users ORDER BY id ASC")
            for r in c.fetchall():
                u = dict(r)
                pg_service.sync_user_to_pg(u)
            conn.close()
            print("[PG Users Sync Success]: All users synchronized with PostgreSQL.")
        except Exception as e:
            print(f"[PG Users Sync Error]: {e}")
    t = threading.Thread(target=_worker, daemon=True)
    t.start()
