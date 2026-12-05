"""数据访问层。

所有 SQL 都集中在这里，页面和接口不直接拼 SQL。
每个业务查询都带 owner_id，别人数据一律查不到。
"""

import json
from contextlib import closing

from app import config, db
from app.login_state import match_login_state


def _json_list(raw):
    try:
        value = json.loads(raw or "[]")
    except ValueError:
        return []
    return value if isinstance(value, list) else []


class DuplicateUsername(Exception):
    """用户名被占用。接口层转成 400。"""


class DuplicateLoginState(Exception):
    """登录态名称重复。"""


class LoginStateLimit(Exception):
    """登录态数量达到上限。"""


class LoginStateInUse(Exception):
    """还有用例在引用这套登录态。"""

    def __init__(self, count):
        super().__init__(str(count))
        self.count = count


# ============================ 用户 ============================


def create_user(username, password_hash, display_name):
    now = db.utcnow()
    try:
        with db.transaction() as conn:
            cursor = conn.execute(
                """INSERT INTO users (username, password_hash, display_name, created_at)
                   VALUES (?, ?, ?, ?)""",
                (username, password_hash, display_name, now),
            )
            user_id = cursor.lastrowid
    except Exception as exc:
        # sqlite3.IntegrityError 表示 username 唯一约束冲突
        if exc.__class__.__name__ == "IntegrityError":
            raise DuplicateUsername() from exc
        raise
    return get_user(user_id)


def get_user(user_id):
    with closing(db.connect()) as conn:
        row = conn.execute(
            "SELECT id, username, display_name, created_at, last_login_at "
            "FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_username(username):
    with closing(db.connect()) as conn:
        row = conn.execute(
            "SELECT id, username, display_name, password_hash, created_at "
            "FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    return dict(row) if row else None


def touch_login(user_id):
    with db.transaction() as conn:
        conn.execute(
            "UPDATE users SET last_login_at = ? WHERE id = ?",
            (db.utcnow(), user_id),
        )


# ============================ 会话 ============================


def create_session(user_id, token, expires_at, user_agent=""):
    with db.transaction() as conn:
        conn.execute(
            """INSERT INTO sessions (token, user_id, created_at, expires_at, user_agent)
               VALUES (?, ?, ?, ?, ?)""",
            (token, user_id, db.utcnow(), expires_at, user_agent or ""),
        )


def get_user_by_session(token):
    if not token:
        return None
    with closing(db.connect()) as conn:
        row = conn.execute(
            """SELECT u.id, u.username, u.display_name
               FROM sessions s JOIN users u ON u.id = s.user_id
               WHERE s.token = ? AND s.expires_at > ?""",
            (token, db.utcnow()),
        ).fetchone()
    return dict(row) if row else None


def delete_session(token):
    with db.transaction() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


def delete_expired_sessions():
    with db.transaction() as conn:
        cursor = conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (db.utcnow(),))
        return cursor.rowcount


# ============================ 用户设置 ============================


def get_settings(user_id):
    with closing(db.connect()) as conn:
        rows = conn.execute(
            "SELECT name, value FROM user_settings WHERE user_id = ?", (user_id,)
        ).fetchall()
    return {row["name"]: row["value"] for row in rows}


def save_settings(user_id, values):
    now = db.utcnow()
    with db.transaction() as conn:
        for name, value in values.items():
            conn.execute(
                """INSERT INTO user_settings (user_id, name, value, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(user_id, name)
                   DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
                (user_id, name, value, now),
            )


def delete_settings(user_id, names):
    if not names:
        return
    placeholders = ",".join("?" for _ in names)
    with db.transaction() as conn:
        conn.execute(
            f"DELETE FROM user_settings WHERE user_id = ? AND name IN ({placeholders})",
            (user_id, *names),
        )


# ============================ 用例集 ============================


def _last_run(conn, owner_id, *, set_id=None, case_id=None):
    """取某集/某用例最近一次运行，用于列表上的状态徽章。"""
    if set_id is not None:
        row = conn.execute(
            """SELECT id, status, result, created_at, finished_at
               FROM runs WHERE owner_id = ? AND set_id = ?
               ORDER BY created_at DESC LIMIT 1""",
            (owner_id, set_id),
        ).fetchone()
    else:
        row = conn.execute(
            """SELECT id, status, result, created_at, finished_at
               FROM runs WHERE owner_id = ? AND case_id = ?
               ORDER BY created_at DESC LIMIT 1""",
            (owner_id, case_id),
        ).fetchone()
    if not row:
        return None
    status = row["result"] if row["status"] == "done" and row["result"] else row["status"]
    return {
        "id": row["id"],
        "status": status,
        "created_at": row["created_at"],
        "finished_at": row["finished_at"],
    }


def list_sets(owner_id):
    with closing(db.connect()) as conn:
        rows = conn.execute(
            """SELECT s.id, s.name, s.description, s.base_url, s.created_at, s.updated_at,
                      (SELECT COUNT(*) FROM cases c
                        WHERE c.set_id = s.id AND c.deleted_at IS NULL) AS case_count
               FROM case_sets s
               WHERE s.owner_id = ? AND s.deleted_at IS NULL
               ORDER BY s.updated_at DESC, s.id DESC""",
            (owner_id,),
        ).fetchall()

        result = []
        for row in rows:
            item = dict(row)
            item["last_run"] = _last_run(conn, owner_id, set_id=item["id"])
            result.append(item)
    return result


def create_set(owner_id, name, description="", base_url=""):
    now = db.utcnow()
    with db.transaction() as conn:
        cursor = conn.execute(
            """INSERT INTO case_sets (owner_id, name, description, base_url, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (owner_id, name, description, base_url, now, now),
        )
        set_id = cursor.lastrowid
    return get_set(owner_id, set_id)


def get_set(owner_id, set_id):
    with closing(db.connect()) as conn:
        row = conn.execute(
            """SELECT s.id, s.name, s.description, s.base_url, s.created_at, s.updated_at,
                      (SELECT COUNT(*) FROM cases c
                        WHERE c.set_id = s.id AND c.deleted_at IS NULL) AS case_count
               FROM case_sets s
               WHERE s.id = ? AND s.owner_id = ? AND s.deleted_at IS NULL""",
            (set_id, owner_id),
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["last_run"] = _last_run(conn, owner_id, set_id=set_id)
    return item


def update_set(owner_id, set_id, fields):
    allowed = {"name", "description", "base_url"}
    updates = {key: value for key, value in fields.items() if key in allowed}
    if not updates:
        return get_set(owner_id, set_id)

    assignments = ", ".join(f"{key} = ?" for key in updates)
    values = [*updates.values(), db.utcnow(), set_id, owner_id]
    with db.transaction() as conn:
        conn.execute(
            f"""UPDATE case_sets SET {assignments}, updated_at = ?
                WHERE id = ? AND owner_id = ? AND deleted_at IS NULL""",
            values,
        )
    return get_set(owner_id, set_id)


def delete_set(owner_id, set_id):
    now = db.utcnow()
    with db.transaction() as conn:
        cursor = conn.execute(
            """UPDATE case_sets SET deleted_at = ?
               WHERE id = ? AND owner_id = ? AND deleted_at IS NULL""",
            (now, set_id, owner_id),
        )
        if cursor.rowcount == 0:
            return False
        # 集下的用例一起标记删除；运行记录保留，历史报告还能看
        conn.execute(
            """UPDATE cases SET deleted_at = ?
               WHERE set_id = ? AND owner_id = ? AND deleted_at IS NULL""",
            (now, set_id, owner_id),
        )
    return True


# ============================ 登录态 ============================


def _row_to_login_state(row, include_secret=False):
    if not row:
        return None
    item = dict(row)
    for field in ("domains", "origins"):
        raw = item.pop(f"{field}_json", "[]")
        try:
            value = json.loads(raw or "[]")
        except ValueError:
            value = []
        item[field] = value if isinstance(value, list) else []
    item["is_default"] = bool(item.get("is_default"))
    item["status"] = "ready" if item.get("state_encrypted") else "pending"
    if not include_secret:
        item.pop("state_encrypted", None)
    return item


def list_login_states(owner_id):
    with closing(db.connect()) as conn:
        rows = conn.execute(
            """SELECT id, owner_id, name, login_url, state_encrypted,
                      domains_json, origins_json, cookie_count, origin_count,
                      is_default, created_at, updated_at, last_used_at
               FROM login_states
               WHERE owner_id = ?
               ORDER BY is_default DESC, updated_at DESC, id DESC""",
            (owner_id,),
        ).fetchall()
    return [_row_to_login_state(row) for row in rows]


def get_login_state(owner_id, state_id):
    with closing(db.connect()) as conn:
        row = conn.execute(
            """SELECT id, owner_id, name, login_url, state_encrypted,
                      domains_json, origins_json, cookie_count, origin_count,
                      is_default, created_at, updated_at, last_used_at
               FROM login_states WHERE id = ? AND owner_id = ?""",
            (state_id, owner_id),
        ).fetchone()
    return _row_to_login_state(row)


def get_login_state_secret(owner_id, state_id):
    with closing(db.connect()) as conn:
        row = conn.execute(
            """SELECT * FROM login_states WHERE id = ? AND owner_id = ?""",
            (state_id, owner_id),
        ).fetchone()
    return _row_to_login_state(row, include_secret=True)


def count_login_states(owner_id):
    with closing(db.connect()) as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM login_states WHERE owner_id = ?", (owner_id,)
        ).fetchone()[0]


def create_login_state(
    owner_id,
    name,
    login_url,
    state_encrypted,
    domains,
    origins,
    cookie_count,
    origin_count,
    is_default=False,
):
    now = db.utcnow()
    with db.transaction() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM login_states WHERE owner_id = ?", (owner_id,)
        ).fetchone()[0]
        if count >= config.LOGIN_STATE_MAX:
            raise LoginStateLimit()
        exists = conn.execute(
            "SELECT 1 FROM login_states WHERE owner_id = ? AND name = ?",
            (owner_id, name),
        ).fetchone()
        if exists:
            raise DuplicateLoginState()
        if count == 0:
            is_default = True
        if is_default:
            conn.execute(
                "UPDATE login_states SET is_default = 0 WHERE owner_id = ?",
                (owner_id,),
            )
        cursor = conn.execute(
            """INSERT INTO login_states
               (owner_id, name, login_url, state_encrypted, domains_json,
                origins_json, cookie_count, origin_count, is_default,
                created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                owner_id,
                name,
                login_url,
                state_encrypted,
                json.dumps(domains, ensure_ascii=False),
                json.dumps(origins, ensure_ascii=False),
                cookie_count,
                origin_count,
                1 if is_default else 0,
                now,
                now,
            ),
        )
        state_id = cursor.lastrowid
    return get_login_state(owner_id, state_id)


def update_login_state(owner_id, state_id, fields):
    """更新名称/默认标记/重新捕获后的登录态。"""
    state = get_login_state(owner_id, state_id)
    if not state:
        return None

    allowed = {
        "name",
        "login_url",
        "state_encrypted",
        "domains_json",
        "origins_json",
        "cookie_count",
        "origin_count",
        "is_default",
        "last_used_at",
    }
    sets = []
    values = []
    now = db.utcnow()
    with db.transaction() as conn:
        if "name" in fields and fields["name"] != state["name"]:
            exists = conn.execute(
                """SELECT 1 FROM login_states
                   WHERE owner_id = ? AND name = ? AND id != ?""",
                (owner_id, fields["name"], state_id),
            ).fetchone()
            if exists:
                raise DuplicateLoginState()

        for key, value in fields.items():
            if key not in allowed:
                continue
            sets.append(f"{key} = ?")
            values.append(value)

        if fields.get("is_default"):
            conn.execute(
                "UPDATE login_states SET is_default = 0 WHERE owner_id = ?",
                (owner_id,),
            )

        if sets:
            sets.append("updated_at = ?")
            values.append(now)
            values.extend([state_id, owner_id])
            conn.execute(
                f"UPDATE login_states SET {', '.join(sets)} WHERE id = ? AND owner_id = ?",
                values,
            )
    return get_login_state(owner_id, state_id)


def set_default_login_state(owner_id, state_id):
    if not get_login_state(owner_id, state_id):
        return None
    return update_login_state(owner_id, state_id, {"is_default": 1})


def count_cases_using_login_state(owner_id, state_id):
    with closing(db.connect()) as conn:
        return conn.execute(
            """SELECT COUNT(*) FROM cases
               WHERE owner_id = ? AND login_state_id = ? AND deleted_at IS NULL""",
            (owner_id, state_id),
        ).fetchone()[0]


def delete_login_state(owner_id, state_id):
    state = get_login_state(owner_id, state_id)
    if not state:
        return False
    count = count_cases_using_login_state(owner_id, state_id)
    if count:
        raise LoginStateInUse(count)

    with db.transaction() as conn:
        conn.execute(
            "DELETE FROM login_states WHERE id = ? AND owner_id = ?",
            (state_id, owner_id),
        )
        if state["is_default"]:
            row = conn.execute(
                """SELECT id FROM login_states WHERE owner_id = ?
                   ORDER BY updated_at DESC, id DESC LIMIT 1""",
                (owner_id,),
            ).fetchone()
            if row:
                conn.execute(
                    "UPDATE login_states SET is_default = 1 WHERE id = ?",
                    (row["id"],),
                )
    return True


def touch_login_state_used(owner_id, state_id):
    with db.transaction() as conn:
        conn.execute(
            "UPDATE login_states SET last_used_at = ? WHERE id = ? AND owner_id = ?",
            (db.utcnow(), state_id, owner_id),
        )


# ============================ 用例 ============================


def _case_steps(conn, case_id):
    rows = conn.execute(
        """SELECT position, desc_text, expect_text FROM case_steps
           WHERE case_id = ? ORDER BY position ASC, id ASC""",
        (case_id,),
    ).fetchall()
    return [
        {"desc": row["desc_text"], "expect": row["expect_text"]} for row in rows
    ]


def list_cases(owner_id, set_id):
    set_item = get_set(owner_id, set_id)
    if not set_item:
        return None

    with closing(db.connect()) as conn:
        rows = conn.execute(
            """SELECT c.id, c.name, c.url_override, c.created_at, c.updated_at,
                      c.precondition, c.depends_on_case_id, c.login_state_id,
                      d.name AS depends_on_case_name,
                      ls.name AS login_state_name,
                      ls.domains_json AS login_state_domains,
                      ls.origins_json AS login_state_origins,
                      (SELECT COUNT(*) FROM case_steps s WHERE s.case_id = c.id) AS step_count
               FROM cases c
               LEFT JOIN cases d
                 ON d.id = c.depends_on_case_id
                AND d.owner_id = c.owner_id
                AND d.deleted_at IS NULL
               LEFT JOIN login_states ls
                 ON ls.id = c.login_state_id
                AND ls.owner_id = c.owner_id
               WHERE c.set_id = ? AND c.owner_id = ? AND c.deleted_at IS NULL
               ORDER BY c.updated_at DESC, c.id DESC""",
            (set_id, owner_id),
        ).fetchall()

        cases = []
        for row in rows:
            item = dict(row)
            item["dependency_missing"] = bool(
                item["depends_on_case_id"] and not item["depends_on_case_name"]
            )
            item["login_state_missing"] = bool(
                item["login_state_id"] and not item["login_state_name"]
            )
            item["last_run"] = _last_run(conn, owner_id, case_id=item["id"])

            domains = _json_list(item.pop("login_state_domains", "[]"))
            origins = _json_list(item.pop("login_state_origins", "[]"))
            target = (item.get("url_override") or "").strip() or (
                set_item.get("base_url") or ""
            ).strip()
            match = match_login_state(domains, origins, target)
            item["login_state_compatible"] = match["compatible"]
            item["login_state_warning"] = match["warning"]
            item["login_state_reason"] = match["reason"]
            cases.append(item)
    return {"set": set_item, "cases": cases}


def create_case(owner_id, set_id, name):
    if not get_set(owner_id, set_id):
        return None
    now = db.utcnow()
    with db.transaction() as conn:
        cursor = conn.execute(
            """INSERT INTO cases (set_id, owner_id, name, url_override, created_at, updated_at)
               VALUES (?, ?, ?, '', ?, ?)""",
            (set_id, owner_id, name, now, now),
        )
        case_id = cursor.lastrowid
        conn.execute(
            "UPDATE case_sets SET updated_at = ? WHERE id = ?", (now, set_id)
        )
    return get_case(owner_id, case_id)


def _dependency_info(conn, owner_id, case_row):
    """当前用例的依赖信息 + 链式祖先。不跟随到别的用例集之外。"""
    dep_id = case_row["depends_on_case_id"]
    if not dep_id:
        return None, [], False

    dependency = None
    chain = []
    missing = False
    seen = set()
    current = dep_id

    while current and len(chain) < 20:
        if current in seen:
            break
        seen.add(current)

        dep = conn.execute(
            """SELECT id, name, set_id, depends_on_case_id FROM cases
               WHERE id = ? AND owner_id = ? AND deleted_at IS NULL""",
            (current, owner_id),
        ).fetchone()

        if not dep:
            missing = True
            if dependency is None:
                dependency = {
                    "case_id": current,
                    "name": "",
                    "step_count": 0,
                    "exists": False,
                    "last_run": None,
                }
            break

        step_count = conn.execute(
            "SELECT COUNT(*) FROM case_steps WHERE case_id = ?", (dep["id"],)
        ).fetchone()[0]

        if dependency is None:
            dependency = {
                "case_id": dep["id"],
                "name": dep["name"],
                "step_count": step_count,
                "exists": True,
                "last_run": _last_run(conn, owner_id, case_id=dep["id"]),
            }

        chain.append({"case_id": dep["id"], "name": dep["name"]})
        current = dep["depends_on_case_id"]

    return dependency, chain, missing


def _login_state_for_case(conn, owner_id, state_id, target_url):
    if not state_id:
        return None
    row = conn.execute(
        """SELECT id, name, login_url, state_encrypted, domains_json,
                  origins_json, cookie_count, origin_count, is_default,
                  updated_at, last_used_at
           FROM login_states WHERE id = ? AND owner_id = ?""",
        (state_id, owner_id),
    ).fetchone()
    if not row:
        return {
            "id": state_id,
            "name": "",
            "exists": False,
            "compatible": False,
            "warning": "",
            "reason": "登录态已被删除",
        }

    item = dict(row)
    domains = _json_list(item.pop("domains_json", "[]"))
    origins = _json_list(item.pop("origins_json", "[]"))
    match = match_login_state(domains, origins, target_url)
    item.update(match)
    item["exists"] = True
    item["status"] = "ready" if item.pop("state_encrypted", "") else "pending"
    item["domains"] = domains
    item["origins"] = origins
    item["is_default"] = bool(item.get("is_default"))
    return item


def get_case(owner_id, case_id):
    with closing(db.connect()) as conn:
        row = conn.execute(
            """SELECT c.id, c.set_id, c.name, c.url_override, c.created_at, c.updated_at,
                      c.precondition, c.depends_on_case_id, c.login_state_id,
                      s.name AS set_name, s.base_url AS set_url
               FROM cases c JOIN case_sets s ON s.id = c.set_id
               WHERE c.id = ? AND c.owner_id = ? AND c.deleted_at IS NULL
                 AND s.deleted_at IS NULL""",
            (case_id, owner_id),
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["set"] = {
            "id": item.pop("set_id"),
            "name": item.pop("set_name"),
            "url": item.pop("set_url"),
        }
        item["set_id"] = item["set"]["id"]
        item["url"] = item.pop("url_override")
        item["steps"] = _case_steps(conn, case_id)
        item["last_run"] = _last_run(conn, owner_id, case_id=case_id)
        target_url = (item.get("url") or "").strip() or (
            item["set"].get("url") or ""
        ).strip()
        item["login_state"] = _login_state_for_case(
            conn, owner_id, item.get("login_state_id"), target_url
        )
        dependency, chain, missing = _dependency_info(conn, owner_id, row)
        item["dependency"] = dependency
        item["dependency_chain"] = chain
        item["dependency_missing"] = missing
    return item


def save_case(
    owner_id,
    case_id,
    name,
    url_override,
    steps,
    precondition="",
    depends_on_case_id=None,
    login_state_id=None,
):
    case = get_case(owner_id, case_id)
    if not case:
        return None

    now = db.utcnow()
    with db.transaction() as conn:
        conn.execute(
            """UPDATE cases
               SET name = ?, url_override = ?, precondition = ?,
                   depends_on_case_id = ?, login_state_id = ?, updated_at = ?
               WHERE id = ? AND owner_id = ? AND deleted_at IS NULL""",
            (
                name,
                url_override,
                precondition,
                depends_on_case_id,
                login_state_id,
                now,
                case_id,
                owner_id,
            ),
        )
        conn.execute("DELETE FROM case_steps WHERE case_id = ?", (case_id,))
        for position, step in enumerate(steps, start=1):
            conn.execute(
                """INSERT INTO case_steps (case_id, position, desc_text, expect_text)
                   VALUES (?, ?, ?, ?)""",
                (case_id, position, step["desc"], step.get("expect", "")),
            )
        conn.execute(
            "UPDATE case_sets SET updated_at = ? WHERE id = ?",
            (now, case["set_id"]),
        )
    return get_case(owner_id, case_id)


def delete_case(owner_id, case_id):
    case = get_case(owner_id, case_id)
    if not case:
        return False
    now = db.utcnow()
    with db.transaction() as conn:
        conn.execute(
            "UPDATE cases SET deleted_at = ? WHERE id = ? AND owner_id = ?",
            (now, case_id, owner_id),
        )
        conn.execute(
            "UPDATE case_sets SET updated_at = ? WHERE id = ?", (now, case["set_id"])
        )
    return True


# ============================ 运行记录 ============================


def create_run(
    run_id,
    owner_id,
    set_id,
    case_id,
    set_name,
    case_name,
    url,
    steps,
    batch_id=None,
    batch_position=0,
    precondition="",
    depends_on_case_id=None,
    depends_on_run_id=None,
    login_state_id=None,
    login_state_name="",
):
    """创建运行并快照步骤。之后用例再改，也不影响这次跑的内容。"""
    now = db.utcnow()
    with db.transaction() as conn:
        conn.execute(
            """INSERT INTO runs
               (id, owner_id, set_id, case_id, batch_id, batch_position,
                set_name, case_name, url, precondition, depends_on_case_id,
                depends_on_run_id, login_state_id, login_state_name,
                status, total, current_desc, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'queued', ?, '', ?)""",
            (
                run_id,
                owner_id,
                set_id,
                case_id,
                batch_id,
                batch_position,
                set_name,
                case_name,
                url,
                precondition,
                depends_on_case_id,
                depends_on_run_id,
                login_state_id,
                login_state_name,
                len(steps),
                now,
            ),
        )
        for position, step in enumerate(steps, start=1):
            conn.execute(
                """INSERT INTO run_steps
                   (run_id, position, desc_text, expect_text, status)
                   VALUES (?, ?, ?, ?, 'pending')""",
                (run_id, position, step["desc"], step.get("expect", "")),
            )
    return run_id


def create_batch(batch_id, owner_id, set_id, set_name, url, mode, parallelism, items):
    """创建批次 + 多条运行快照，全部在一个事务里。

    items 每项：run_id / case_id / case_name / url / steps / position
    """
    now = db.utcnow()
    with db.transaction() as conn:
        conn.execute(
            """INSERT INTO batches
               (id, owner_id, set_id, set_name, url, mode, parallelism, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (batch_id, owner_id, set_id, set_name, url, mode, parallelism, now),
        )
        for item in items:
            position = item.get("position", 0)
            conn.execute(
                """INSERT INTO runs
                   (id, owner_id, set_id, case_id, batch_id, batch_position,
                    set_name, case_name, url, precondition, depends_on_case_id,
                    login_state_id, login_state_name, status, total,
                    current_desc, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'queued', ?, '', ?)""",
                (
                    item["run_id"],
                    owner_id,
                    set_id,
                    item["case_id"],
                    batch_id,
                    position,
                    set_name,
                    item["case_name"],
                    item["url"],
                    item.get("precondition", ""),
                    item.get("depends_on_case_id"),
                    item.get("login_state_id"),
                    item.get("login_state_name", ""),
                    len(item["steps"]),
                    now,
                ),
            )
            for step_position, step in enumerate(item["steps"], start=1):
                conn.execute(
                    """INSERT INTO run_steps
                       (run_id, position, desc_text, expect_text, status)
                       VALUES (?, ?, ?, ?, 'pending')""",
                    (
                        item["run_id"],
                        step_position,
                        step["desc"],
                        step.get("expect", ""),
                    ),
                )

        # 依赖用例都在同一个批次里：把 case_id 映射成实际的 run_id
        run_by_case = {item["case_id"]: item["run_id"] for item in items}
        for item in items:
            dep_case_id = item.get("depends_on_case_id")
            dep_run_id = run_by_case.get(dep_case_id) if dep_case_id else None
            if dep_run_id:
                conn.execute(
                    "UPDATE runs SET depends_on_run_id = ? WHERE id = ?",
                    (dep_run_id, item["run_id"]),
                )
    return batch_id


def _row_to_run(row):
    item = dict(row)
    raw = item.pop("summary_json", None)
    item["summary"] = json.loads(raw) if raw else None
    return item


def get_run(run_id, owner_id=None):
    """runner 内部不传 owner_id；接口层必须传，防越权。"""
    sql = "SELECT * FROM runs WHERE id = ?"
    params = [run_id]
    if owner_id is not None:
        sql += " AND owner_id = ?"
        params.append(owner_id)
    with closing(db.connect()) as conn:
        row = conn.execute(sql, params).fetchone()
    return _row_to_run(row) if row else None


def get_run_steps(run_id):
    with closing(db.connect()) as conn:
        rows = conn.execute(
            """SELECT * FROM run_steps WHERE run_id = ?
               ORDER BY position ASC, id ASC""",
            (run_id,),
        ).fetchall()
    return [_row_to_step(row) for row in rows]


def _row_to_step(row):
    item = dict(row)
    raw_assert = item.pop("assert_json", None)
    raw_result = item.pop("result_json", None)
    item["assert"] = json.loads(raw_assert) if raw_assert else None
    item["result"] = json.loads(raw_result) if raw_result else None
    return item


def _batch_progress(runs):
    """批次状态全部从 runs 实时聚合，不单独存，避免状态漂移。"""
    total = len(runs)
    done = sum(1 for run in runs if run["status"] in ("done", "failed"))
    running = sum(1 for run in runs if run["status"] == "running")
    queued = sum(1 for run in runs if run["status"] == "queued")
    passed = sum(1 for run in runs if run["result"] == "pass")
    failed = sum(1 for run in runs if run["result"] == "fail")
    blocked = sum(1 for run in runs if run["result"] == "blocked")

    if total and done == total:
        status = "failed" if any(run["status"] == "failed" for run in runs) else "done"
        result = "fail" if failed else ("blocked" if blocked else "pass")
    elif running or done:
        # 逐条执行时两条之间会短暂只有 done + queued，整体仍算运行中
        status = "running"
        result = ""
    else:
        status = "queued"
        result = ""

    return {
        "total": total,
        "done": done,
        "running": running,
        "queued": queued,
        "pass": passed,
        "fail": failed,
        "blocked": blocked,
    }, status, result


def get_batch(batch_id, owner_id=None):
    """批次 + 其下的运行。接口层必须传 owner_id 防越权。"""
    sql = "SELECT * FROM batches WHERE id = ?"
    params = [batch_id]
    if owner_id is not None:
        sql += " AND owner_id = ?"
        params.append(owner_id)

    with closing(db.connect()) as conn:
        row = conn.execute(sql, params).fetchone()
        if not row:
            return None
        runs = conn.execute(
            """SELECT * FROM runs WHERE batch_id = ?
               ORDER BY batch_position ASC, created_at ASC""",
            (batch_id,),
        ).fetchall()

    batch = dict(row)
    batch["runs"] = [_row_to_run(run) for run in runs]
    progress, status, result = _batch_progress(batch["runs"])
    batch["progress"] = progress
    batch["status"] = status
    batch["result"] = result
    batch["can_rerun_failures"] = (
        progress["done"] == progress["total"] and progress["fail"] > 0
    )
    return batch


def next_queued_run(batch_id):
    """逐条批次用：上一跑完后，取下一个排队的 run。"""
    with closing(db.connect()) as conn:
        row = conn.execute(
            """SELECT id FROM runs
               WHERE batch_id = ? AND status = 'queued'
               ORDER BY batch_position ASC LIMIT 1""",
            (batch_id,),
        ).fetchone()
    return row["id"] if row else None


def failed_case_ids(batch_id):
    """重跑失败项：只取 result=fail 的用例 id，按原顺序去重。"""
    with closing(db.connect()) as conn:
        rows = conn.execute(
            """SELECT case_id FROM runs
               WHERE batch_id = ? AND result = 'fail'
               ORDER BY batch_position ASC""",
            (batch_id,),
        ).fetchall()
    return [row["case_id"] for row in rows if row["case_id"] is not None]


def start_run(run_id):
    with db.transaction() as conn:
        conn.execute(
            """UPDATE runs SET status = 'running', started_at = ?
               WHERE id = ? AND status IN ('queued', 'running')""",
            (db.utcnow(), run_id),
        )


def update_run(run_id, **fields):
    allowed = {
        "status",
        "result",
        "current",
        "current_desc",
        "error",
        "finished_at",
        "report_path",
        "precondition_json",
    }
    updates = {key: value for key, value in fields.items() if key in allowed}
    if not updates:
        return
    assignments = ", ".join(f"{key} = ?" for key in updates)
    with db.transaction() as conn:
        conn.execute(
            f"UPDATE runs SET {assignments} WHERE id = ?",
            (*updates.values(), run_id),
        )


def finish_run(run_id, status, result, summary, report_path="", error=""):
    with db.transaction() as conn:
        conn.execute(
            """UPDATE runs SET status = ?, result = ?, summary_json = ?,
                   report_path = ?, error = ?, finished_at = ?
               WHERE id = ?""",
            (
                status,
                result,
                json.dumps(summary, ensure_ascii=False) if summary else None,
                report_path,
                error,
                db.utcnow(),
                run_id,
            ),
        )


def update_run_step(run_id, position, **fields):
    allowed = {
        "status",
        "duration",
        "blocked_reason",
        "assert_json",
        "result_json",
        "before_rel",
        "after_rel",
    }
    updates = {key: value for key, value in fields.items() if key in allowed}
    if not updates:
        return
    assignments = ", ".join(f"{key} = ?" for key in updates)
    with db.transaction() as conn:
        conn.execute(
            f"""UPDATE run_steps SET {assignments}
                WHERE run_id = ? AND position = ?""",
            (*updates.values(), run_id, position),
        )


def abort_run_steps(run_id, reason):
    """整个运行异常中止时，把卡住的步骤收尾，别让页面停在"运行中"。"""
    with db.transaction() as conn:
        conn.execute(
            """UPDATE run_steps
               SET status = 'blocked', blocked_reason = ?
               WHERE run_id = ? AND status = 'running'""",
            (reason, run_id),
        )
        conn.execute(
            """UPDATE run_steps SET status = 'skipped'
               WHERE run_id = ? AND status = 'pending'""",
            (run_id,),
        )


def skip_run_steps(run_id, reason):
    """前置条件不满足：所有步骤标记跳过，一条都不执行。"""
    with db.transaction() as conn:
        conn.execute(
            """UPDATE run_steps
               SET status = 'skipped', blocked_reason = ?
               WHERE run_id = ? AND status IN ('pending', 'running')""",
            (reason, run_id),
        )


def mark_stale_runs():
    """服务重启后，上次没跑完的运行不可能再继续了，统一标失败。"""
    now = db.utcnow()
    with db.transaction() as conn:
        cursor = conn.execute(
            """UPDATE runs
               SET status = 'failed', result = 'fail',
                   error = '服务重启，任务中断', finished_at = ?
               WHERE status IN ('queued', 'running')""",
            (now,),
        )
        return cursor.rowcount


def latest_run_for_case(owner_id, case_id):
    with closing(db.connect()) as conn:
        row = conn.execute(
            """SELECT id, status, result, summary_json, created_at, finished_at, report_path
               FROM runs WHERE owner_id = ? AND case_id = ?
               ORDER BY created_at DESC LIMIT 1""",
            (owner_id, case_id),
        ).fetchone()
    return _run_brief(row) if row else None


def list_runs_for_case(owner_id, case_id, limit=5):
    with closing(db.connect()) as conn:
        rows = conn.execute(
            """SELECT id, status, result, summary_json, created_at, finished_at, report_path
               FROM runs WHERE owner_id = ? AND case_id = ?
               ORDER BY created_at DESC LIMIT ?""",
            (owner_id, case_id, limit),
        ).fetchall()
    return [_run_brief(row) for row in rows]


def _run_brief(row):
    item = dict(row)
    raw = item.pop("summary_json", None)
    item["summary"] = json.loads(raw) if raw else None
    item["report_url"] = (
        f"/runs/{item['id']}/{item['report_path']}" if item.get("report_path") else ""
    )
    return item
