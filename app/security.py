"""密码哈希与会话令牌。

只用标准库：PBKDF2-HMAC-SHA256 + 每用户随机盐。
不引入 passlib/bcrypt，部署少一个依赖。
"""

import hashlib
import hmac
import secrets

# 迭代次数。机器越慢越安全，但登录会变慢；26 万次在本机约 0.1 秒
PBKDF2_ITERATIONS = 260_000
SALT_BYTES = 16


def hash_password(password):
    """把明文密码变成可入库的字符串：算法$迭代数$盐$哈希。"""
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return (
        f"pbkdf2_sha256${PBKDF2_ITERATIONS}"
        f"${salt.hex()}${digest.hex()}"
    )


def verify_password(password, stored):
    """校验密码。任何格式错误都当验证失败，不把内部细节抛给接口层。"""
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (AttributeError, TypeError, ValueError):
        return False


def new_session_token():
    """会话令牌：32 字节随机数，URL 安全，不可枚举。"""
    return secrets.token_urlsafe(32)
