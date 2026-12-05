"""SQLite 连接与建表。

设计原则：
- 一个文件一个库，零安装；正式换 MySQL/Postgres 时只改这一层。
- 每个请求开一个短连接，WAL 模式下读写不打架。
- 所有业务表都带 owner_id，查询必须显式带上，隔离不靠前端。
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app import config

# 允许用环境变量指到别的库文件，测试时用临时目录
DB_PATH = Path(os.getenv("AI_TEST_DB", str(config.BASE_DIR / "data" / "app.db")))

SCHEMA_VERSION = 4

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    display_name  TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
    token      TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    user_agent TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);

CREATE TABLE IF NOT EXISTS user_settings (
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name       TEXT NOT NULL,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, name)
);

CREATE TABLE IF NOT EXISTS case_sets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    base_url    TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    deleted_at  TEXT
);
CREATE INDEX IF NOT EXISTS idx_case_sets_owner ON case_sets(owner_id, deleted_at);

CREATE TABLE IF NOT EXISTS cases (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    set_id       INTEGER NOT NULL REFERENCES case_sets(id) ON DELETE CASCADE,
    owner_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name         TEXT NOT NULL,
    url_override TEXT NOT NULL DEFAULT '',
    precondition TEXT NOT NULL DEFAULT '',
    depends_on_case_id INTEGER,
    login_state_id INTEGER,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    deleted_at   TEXT
);
CREATE INDEX IF NOT EXISTS idx_cases_set ON cases(set_id, deleted_at);
CREATE INDEX IF NOT EXISTS idx_cases_owner ON cases(owner_id, deleted_at);
-- idx_cases_depends / idx_cases_login_state 在 _migrate 里建：旧库要先补列

CREATE TABLE IF NOT EXISTS login_states (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name         TEXT NOT NULL,
    login_url    TEXT NOT NULL,
    state_encrypted TEXT NOT NULL,
    domains_json TEXT NOT NULL DEFAULT '[]',
    origins_json TEXT NOT NULL DEFAULT '[]',
    cookie_count INTEGER NOT NULL DEFAULT 0,
    origin_count INTEGER NOT NULL DEFAULT 0,
    is_default   INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    last_used_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_login_states_name ON login_states(owner_id, name);
CREATE INDEX IF NOT EXISTS idx_login_states_owner ON login_states(owner_id);

CREATE TABLE IF NOT EXISTS case_steps (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id    INTEGER NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    position   INTEGER NOT NULL,
    desc_text  TEXT NOT NULL,
    expect_text TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_case_steps_case ON case_steps(case_id, position);

CREATE TABLE IF NOT EXISTS runs (
    id           TEXT PRIMARY KEY,
    owner_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    set_id       INTEGER,
    case_id      INTEGER,
    batch_id     TEXT,
    batch_position INTEGER NOT NULL DEFAULT 0,
    set_name     TEXT NOT NULL DEFAULT '',
    case_name    TEXT NOT NULL DEFAULT '',
    url          TEXT NOT NULL DEFAULT '',
    precondition TEXT NOT NULL DEFAULT '',
    depends_on_case_id INTEGER,
    depends_on_run_id TEXT,
    login_state_id INTEGER,
    login_state_name TEXT NOT NULL DEFAULT '',
    precondition_json TEXT,
    status       TEXT NOT NULL DEFAULT 'queued',
    result       TEXT NOT NULL DEFAULT '',
    current      INTEGER NOT NULL DEFAULT 0,
    total        INTEGER NOT NULL DEFAULT 0,
    current_desc TEXT NOT NULL DEFAULT '',
    error        TEXT NOT NULL DEFAULT '',
    summary_json TEXT,
    created_at   TEXT NOT NULL,
    started_at   TEXT,
    finished_at  TEXT,
    report_path  TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_runs_owner ON runs(owner_id, created_at);
CREATE INDEX IF NOT EXISTS idx_runs_set ON runs(set_id, created_at);
CREATE INDEX IF NOT EXISTS idx_runs_case ON runs(case_id, created_at);
CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status);
-- idx_runs_batch 在 _migrate 里建：旧库要先补列，再建索引

CREATE TABLE IF NOT EXISTS batches (
    id          TEXT PRIMARY KEY,
    owner_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    set_id      INTEGER,
    set_name    TEXT NOT NULL DEFAULT '',
    url         TEXT NOT NULL DEFAULT '',
    mode        TEXT NOT NULL DEFAULT 'parallel',
    parallelism INTEGER NOT NULL DEFAULT 2,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_batches_owner ON batches(owner_id, created_at);
CREATE INDEX IF NOT EXISTS idx_batches_set ON batches(set_id, created_at);

CREATE TABLE IF NOT EXISTS run_steps (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id         TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    position       INTEGER NOT NULL,
    desc_text      TEXT NOT NULL,
    expect_text    TEXT NOT NULL DEFAULT '',
    status         TEXT NOT NULL DEFAULT 'pending',
    duration       REAL,
    blocked_reason TEXT NOT NULL DEFAULT '',
    assert_json    TEXT,
    result_json    TEXT,
    before_rel     TEXT NOT NULL DEFAULT '',
    after_rel      TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_run_steps_run ON run_steps(run_id, position);
"""


def utcnow():
    """统一用带时区的 UTC 字符串，排序和前端解析都不会有歧义。"""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect():
    """开一个短连接。调用方用 with 关掉，不要长期持有。"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def transaction():
    """写操作统一走事务：成功提交，异常回滚，连接一定关。"""
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _backup(conn, version):
    """升级前先备份，避免 ALTER 出问题把用户数据带走。

    用 SQLite 自己的 backup API，比直接复制文件安全（WAL 里可能还有数据）。
    """
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    target = DB_PATH.with_name(f"{DB_PATH.name}.bak-v{version}-{stamp}")
    dest = sqlite3.connect(target)
    try:
        conn.backup(dest)
    finally:
        dest.close()
    print(f"[db] 升级前备份：{target}")


def _columns(conn, table):
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def _ensure_column(conn, table, name, ddl):
    if name not in _columns(conn, table):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")


def _migrate(conn, current):
    """从旧版本补列/补表。全部是幂等操作。"""
    if current >= SCHEMA_VERSION:
        return

    if current < 2:
        _ensure_column(conn, "runs", "batch_id", "TEXT")
        _ensure_column(
            conn, "runs", "batch_position", "INTEGER NOT NULL DEFAULT 0"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_runs_batch ON runs(batch_id, batch_position)"
        )

    if current < 3:
        _ensure_column(
            conn, "cases", "precondition", "TEXT NOT NULL DEFAULT ''"
        )
        _ensure_column(conn, "cases", "depends_on_case_id", "INTEGER")
        _ensure_column(
            conn, "runs", "precondition", "TEXT NOT NULL DEFAULT ''"
        )
        _ensure_column(conn, "runs", "depends_on_case_id", "INTEGER")
        _ensure_column(conn, "runs", "depends_on_run_id", "TEXT")
        _ensure_column(conn, "runs", "precondition_json", "TEXT")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_cases_depends ON cases(depends_on_case_id)"
        )

    if current < 4:
        _ensure_column(conn, "cases", "login_state_id", "INTEGER")
        _ensure_column(conn, "runs", "login_state_id", "INTEGER")
        _ensure_column(
            conn, "runs", "login_state_name", "TEXT NOT NULL DEFAULT ''"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_cases_login_state ON cases(login_state_id)"
        )

    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def init_db(path=None):
    """建库建表，并按版本做迁移。重复调用是安全的。"""
    global DB_PATH
    if path is not None:
        DB_PATH = Path(path)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        current = conn.execute("PRAGMA user_version").fetchone()[0]
        if 0 < current < SCHEMA_VERSION:
            _backup(conn, current)

        conn.executescript(SCHEMA)
        _migrate(conn, current)
        conn.commit()
    finally:
        conn.close()
