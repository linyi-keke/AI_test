"""登录态的 URL 作用域判断。

Cookie 按域名生效，localStorage 按 origin 生效；
不能用字符串 startsWith 比较，否则 test.com 会误匹配 test.com.evil.com。
"""

from urllib.parse import urlparse, urlunparse


class LoginStateUrlError(ValueError):
    pass


def normalize_url(value):
    """校验并规范化登录/用例地址，只允许 http/https。"""
    raw = str(value or "").strip()
    if not raw:
        raise LoginStateUrlError("请填写地址")
    if "://" not in raw:
        raw = "https://" + raw

    parsed = urlparse(raw)
    if parsed.scheme.lower() not in ("http", "https"):
        raise LoginStateUrlError("只支持 http:// 或 https:// 地址")
    if not parsed.hostname:
        raise LoginStateUrlError("地址里没有有效域名")
    if parsed.username or parsed.password:
        raise LoginStateUrlError("地址里不要带用户名密码")

    return urlunparse(
        (
            parsed.scheme.lower(),
            parsed.netloc,
            parsed.path or "/",
            parsed.params,
            parsed.query,
            parsed.fragment,
        )
    )


def host_of(url):
    parsed = urlparse(url)
    return (parsed.hostname or "").lower()


def origin_of(url):
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if not host:
        return ""
    try:
        port = parsed.port
    except ValueError:
        return ""
    if port and not (
        (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    ):
        return f"{scheme}://{host}:{port}"
    return f"{scheme}://{host}"


def summarize_storage_state(state):
    """从 Playwright storage_state 里提取可展示、可匹配的摘要。"""
    if not isinstance(state, dict):
        raise LoginStateUrlError("登录态数据不合法")

    cookies = state.get("cookies") or []
    origins = state.get("origins") or []
    if not isinstance(cookies, list) or not isinstance(origins, list):
        raise LoginStateUrlError("登录态数据不合法")

    domains = set()
    origin_values = set()
    cookie_count = 0
    origin_count = 0

    for cookie in cookies:
        if not isinstance(cookie, dict):
            continue
        domain = str(cookie.get("domain") or "").strip().lower().lstrip(".")
        if domain:
            domains.add(domain)
            cookie_count += 1

    for item in origins:
        if isinstance(item, str):
            origin_value = item
        elif isinstance(item, dict):
            origin_value = str(item.get("origin") or "")
        else:
            continue
        if not origin_value:
            continue
        normalized = origin_of(origin_value)
        if normalized:
            origin_values.add(normalized)
            origin_count += 1

    if not domains and not origin_values:
        raise LoginStateUrlError(
            "这次没有抓到任何 Cookie 或 localStorage，请确认已经登录成功再保存"
        )

    return {
        "domains": sorted(domains),
        "origins": sorted(origin_values),
        "cookie_count": cookie_count,
        "origin_count": origin_count,
    }


def match_login_state(domains, origins, url):
    """判断一份登录态能不能作用到目标 URL。

    返回 compatible / cookie_match / origin_match / warning / reason。
    """
    domains = [str(item).lower().lstrip(".") for item in (domains or []) if item]
    origins = [str(item).lower().rstrip("/") for item in (origins or []) if item]

    parsed = urlparse(str(url or ""))
    host = (parsed.hostname or "").lower()
    if not host:
        return {
            "compatible": True,
            "cookie_match": False,
            "origin_match": False,
            "warning": "",
            "reason": "",
            "unknown": True,
        }

    cookie_match = any(
        host == domain or host.endswith("." + domain) for domain in domains
    )
    target_origin = origin_of(url).lower().rstrip("/")
    origin_match = bool(target_origin) and target_origin in origins
    compatible = cookie_match or origin_match

    warning = ""
    reason = ""
    if compatible and cookie_match and not origin_match:
        warning = "Cookie 覆盖当前地址，但 localStorage 不覆盖，可能仍能登录"
    elif compatible and origin_match and not cookie_match:
        warning = "localStorage 覆盖当前地址，但 Cookie 不覆盖，可能依赖前端 token"

    if not compatible:
        saved = []
        if domains:
            saved.append("域名 " + "、".join(domains[:3]))
        if origins:
            saved.append("origin " + "、".join(origins[:3]))
        reason = (
            "登录态保存的是 "
            + (" / ".join(saved) if saved else "空数据")
            + f"，当前地址是 {host}，作用域不匹配"
        )

    return {
        "compatible": compatible,
        "cookie_match": cookie_match,
        "origin_match": origin_match,
        "warning": warning,
        "reason": reason,
        "unknown": False,
    }


def effective_url(case_url, set_url):
    return (case_url or "").strip() or (set_url or "").strip()
