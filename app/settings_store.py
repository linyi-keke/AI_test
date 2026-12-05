"""用户级模型配置：数据库优先，环境变量兜底。

每个用户配置自己的 key，天然适配以后的多用户隔离。
API Key 不回传完整值，只给"是否已配置 + 末四位"。
"""

from app import config, llm_config, repo

KEY_BASE_URL = "llm_base_url"
KEY_API_KEY = "llm_api_key"
KEY_MODEL = "llm_model"
KEY_VISION = "llm_supports_vision"

DEFAULTS = {
    KEY_BASE_URL: config.LLM_BASE_URL,
    KEY_MODEL: config.LLM_MODEL,
    KEY_VISION: "true" if config.LLM_SUPPORTS_VISION else "false",
}


class KeyEndpointMismatch(ValueError):
    """改了接口地址却没重新填 Key，拒绝把旧 Key 发到新地址。"""


def _mask(key):
    if not key:
        return ""
    if len(key) <= 4:
        return "••••"
    return "••••••" + key[-4:]


def _stored_base(stored):
    return (stored.get(KEY_BASE_URL) or "").strip()


def _same_endpoint(left, right):
    """比较两个模型接口地址是否指向同一处（忽略首尾空白和末尾斜杠）。"""
    left = (left or "").strip().rstrip("/").lower()
    right = (right or "").strip().rstrip("/").lower()
    return bool(left) and left == right


def resolve(user_id):
    """返回 (LLMSettings, source)。source 用来在设置页显示配置来源。

    Key 的归属规则：
    - 用户自己保存过接口地址：只使用该用户自己保存的 Key。
      没保存 Key 就留空（本地免鉴权网关），绝不回落到部署级环境变量 Key，
      否则用户可以把地址改成自己的服务器，把运营方的 Key 带走。
    - 地址来自环境变量/默认值：才允许使用部署级 LLM_API_KEY。
    """
    stored = repo.get_settings(user_id) if user_id else {}
    # 只存了"是否支持图片"不算配置过，必须有地址/模型/Key 之一
    has_db = any(
        name in stored for name in (KEY_BASE_URL, KEY_MODEL, KEY_API_KEY)
    )

    stored_base = _stored_base(stored)
    # 只有“确实改到了别的地址”才算自定义地址。
    # 用户在设置页原样保存了环境变量里的地址时，仍然允许使用环境变量 Key，
    # 否则“只改模型名”的一次保存就会把部署 Key 弄丢。
    custom_base = bool(stored_base) and not _same_endpoint(
        stored_base, config.LLM_BASE_URL
    )
    base_url = stored_base or config.LLM_BASE_URL
    model = stored.get(KEY_MODEL) or config.LLM_MODEL
    api_key = stored.get(KEY_API_KEY)
    if api_key is None:
        api_key = "" if custom_base else config.LLM_API_KEY

    vision_text = stored.get(KEY_VISION)
    if vision_text is None:
        vision = config.LLM_SUPPORTS_VISION
    else:
        vision = vision_text == "true"

    source = "database" if has_db else ("env" if config.LLM_API_KEY else "default")
    settings = llm_config.LLMSettings(
        base_url=base_url,
        api_key=api_key or "",
        model=model,
        supports_vision=vision,
        temperature=config.LLM_TEMPERATURE,
        timeout=config.LLM_TIMEOUT,
    )
    return settings, source


def public_view(user_id):
    stored = repo.get_settings(user_id) if user_id else {}
    settings, source = resolve(user_id)
    stored_key = stored.get(KEY_API_KEY) or ""
    has_stored_key = bool(stored_key)

    if has_stored_key:
        key_source = "user"
        hint = _mask(stored_key)
    elif settings.api_key:
        # 部署级环境变量 Key：只告诉前端“已配置”，不回显末四位，也不允许在页面上清除
        key_source = "env"
        hint = ""
    else:
        key_source = "none"
        hint = ""

    return {
        "llm_base_url": settings.base_url,
        "llm_model": settings.model,
        "llm_supports_vision": settings.supports_vision,
        "api_key_set": bool(settings.api_key),
        "api_key_hint": hint,
        "api_key_source": key_source,
        "source": source,
        "has_stored_key": has_stored_key,
    }


def key_for_test(user_id, base_url, provided_key=""):
    """“测试连接”用哪个 Key。

    只允许三种来源：调用方刚输入的、该用户保存在同一地址下的、
    或地址恰好等于部署默认地址时的环境变量 Key。
    用户把地址改到别处时，绝不把环境变量 Key 发过去。
    """
    provided = (provided_key or "").strip()
    if provided:
        return provided

    stored = repo.get_settings(user_id) if user_id else {}
    stored_base = _stored_base(stored)
    stored_key = (stored.get(KEY_API_KEY) or "").strip()
    target = (base_url or "").strip()

    if stored_key and _same_endpoint(target, stored_base or config.LLM_BASE_URL):
        return stored_key
    if _same_endpoint(target, config.LLM_BASE_URL):
        return config.LLM_API_KEY
    return ""


def save(user_id, base_url, model, supports_vision, api_key=None, clear_api_key=False):
    """保存配置。api_key 为空表示保持原值；clear_api_key 才会清空。

    如果接口地址变了、又没有重新填 Key，拒绝保存：
    否则旧 Key 会被自动带到新地址，域名写错就会把凭据发出去。
    """
    stored = repo.get_settings(user_id) if user_id else {}
    old_base = _stored_base(stored) or config.LLM_BASE_URL
    old_key = (stored.get(KEY_API_KEY) or "").strip()
    new_base = (base_url or "").strip()
    if (
        not clear_api_key
        and not api_key
        and old_key
        and not _same_endpoint(old_base, new_base)
    ):
        raise KeyEndpointMismatch(
            "接口地址改了，请重新填写 API Key；如果不需要 Key，请先点「清除已保存的 Key」"
        )

    repo.save_settings(
        user_id,
        {
            KEY_BASE_URL: base_url,
            KEY_MODEL: model,
            KEY_VISION: "true" if supports_vision else "false",
        },
    )

    if clear_api_key:
        repo.delete_settings(user_id, [KEY_API_KEY])
    elif api_key:
        repo.save_settings(user_id, {KEY_API_KEY: api_key})

    return public_view(user_id)


def is_configured(user_id):
    """判断这个用户是否真的能跑。

    默认地址和模型名只是兜底，不算"配好了"：
    - 用户自己保存过（source=database）：地址和模型齐了就行，本地网关可能不要 Key；
      但只保存了模型名（地址仍继承环境变量）时，必须有 Key
    - 环境变量/默认值：必须有 Key，否则一跑就会 401
    """
    settings, source = resolve(user_id)
    if not settings.ready():
        return False
    if source == "database":
        stored = repo.get_settings(user_id) if user_id else {}
        stored_base = _stored_base(stored)
        custom_base = bool(stored_base) and not _same_endpoint(
            stored_base, config.LLM_BASE_URL
        )
        return bool(settings.api_key) or custom_base
    return bool(settings.api_key)
