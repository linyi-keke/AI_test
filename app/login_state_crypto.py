"""登录态的加解密。

storage_state 里是 Cookie 和 localStorage，等同于账号凭证，不能明文落库。
优先使用 LOGIN_STATE_KEY 环境变量；没有配置时在本机 data/ 下生成一个
仅当前系统用户可读的密钥文件，适合本机使用。
"""

import json
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from app import config


class LoginStateCryptoError(Exception):
    """密钥缺失、密文损坏或不是本应用写入的数据。"""


_CIPHER = None


def _read_key_file(path):
    path = Path(path)
    if path.exists():
        data = path.read_bytes().strip()
        if data:
            return data
    path.parent.mkdir(parents=True, exist_ok=True)
    key = Fernet.generate_key()
    path.write_bytes(key + b"\n")
    try:
        os.chmod(path, 0o600)
    except OSError:
        # Windows 上 chmod 不完整，至少保证文件在当前用户目录下
        pass
    return key


def _get_cipher():
    global _CIPHER
    if _CIPHER is not None:
        return _CIPHER

    if config.LOGIN_STATE_KEY:
        key = config.LOGIN_STATE_KEY.encode("ascii", errors="ignore").strip()
    else:
        key = _read_key_file(config.LOGIN_STATE_KEY_FILE)

    try:
        _CIPHER = Fernet(key)
    except (ValueError, TypeError) as exc:
        raise LoginStateCryptoError(
            "登录态密钥不合法，请检查 LOGIN_STATE_KEY 或删除 data/login_state.key 后重新配置"
        ) from exc
    return _CIPHER


def encrypt_state(state):
    """把 storage_state 字典加密成可落库的字符串。"""
    if not isinstance(state, dict):
        raise LoginStateCryptoError("登录态数据不合法")
    raw = json.dumps(state, ensure_ascii=False).encode("utf-8")
    token = _get_cipher().encrypt(raw).decode("ascii")
    return "v1:" + token


def decrypt_state(encrypted):
    """解密登录态；失败抛 LoginStateCryptoError，不返回半截数据。"""
    if not isinstance(encrypted, str) or not encrypted.startswith("v1:"):
        raise LoginStateCryptoError("登录态数据格式不正确")
    token = encrypted[3:].encode("ascii", errors="ignore")
    try:
        raw = _get_cipher().decrypt(token)
    except (InvalidToken, ValueError, TypeError) as exc:
        raise LoginStateCryptoError(
            "登录态无法解密，可能是密钥变了或数据损坏，请重新登录保存"
        ) from exc

    try:
        state = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise LoginStateCryptoError("登录态内容损坏，请重新登录保存") from exc
    if not isinstance(state, dict):
        raise LoginStateCryptoError("登录态内容不合法，请重新登录保存")
    return state
