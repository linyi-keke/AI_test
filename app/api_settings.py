"""系统设置接口：模型的接口地址、Key、模型名和图片能力。

Key 只写不读：GET 只返回"是否已配置 + 末四位"。
"""

import re
import time

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app import config, llm_config, settings_store
from app.auth import get_current_user

router = APIRouter(prefix="/api/settings", tags=["settings"])

URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)


class SettingsIn(BaseModel):
    llm_base_url: str = ""
    llm_model: str = ""
    llm_supports_vision: bool = True
    api_key: str = ""
    clear_api_key: bool = False


class SettingsTestIn(BaseModel):
    llm_base_url: str = ""
    llm_model: str = ""
    llm_supports_vision: bool = True
    api_key: str = ""


def _validate_base_url(base_url):
    base_url = (base_url or "").strip()
    if not base_url:
        raise HTTPException(status_code=400, detail="填一下模型接口地址")
    if not URL_RE.match(base_url):
        raise HTTPException(status_code=400, detail="接口地址要以 http:// 或 https:// 开头")
    return base_url


def _validate_model(model):
    model = (model or "").strip()
    if not model:
        raise HTTPException(status_code=400, detail="填一下模型名称")
    if len(model) > 100:
        raise HTTPException(status_code=400, detail="模型名称太长了")
    return model


@router.get("")
async def get_settings(user=Depends(get_current_user)):
    data = settings_store.public_view(user["id"])
    data.update(
        {
            "max_action_rounds": config.MAX_ACTION_ROUNDS,
            "max_step_seconds": config.MAX_STEP_SECONDS,
            "headless": config.HEADLESS,
        }
    )
    return data


@router.put("")
async def save_settings(payload: SettingsIn, user=Depends(get_current_user)):
    base_url = _validate_base_url(payload.llm_base_url)
    model = _validate_model(payload.llm_model)
    api_key = (payload.api_key or "").strip()
    if len(api_key) > 500:
        raise HTTPException(status_code=400, detail="API Key 太长了")

    try:
        return settings_store.save(
            user["id"],
            base_url,
            model,
            payload.llm_supports_vision,
            api_key=api_key or None,
            clear_api_key=payload.clear_api_key,
        )
    except settings_store.KeyEndpointMismatch as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/test")
async def test_settings(payload: SettingsTestIn, user=Depends(get_current_user)):
    base_url = _validate_base_url(payload.llm_base_url)
    model = _validate_model(payload.llm_model)

    # 只允许：刚输入的 Key / 该用户在同一地址下保存的 Key / 地址恰为部署默认地址时的环境变量 Key。
    # 用户把地址改到自己的服务器时，绝不能把部署级 Key 发过去。
    api_key = settings_store.key_for_test(user["id"], base_url, payload.api_key)
    # 本地网关（Ollama 之类）可能不需要 Key，这里不强制拦截；
    # 真的需要鉴权时，网关会返回 401，错误信息会原样带出来

    settings = llm_config.LLMSettings(
        base_url=base_url,
        api_key=api_key,
        model=model,
        supports_vision=payload.llm_supports_vision,
        temperature=0,
        timeout=20,
    )
    latency = await _ping_model(settings)
    return {"ok": True, "latency_ms": latency}


async def _ping_model(settings):
    """发一次最小请求。只要能正常返回 200，就说明地址、Key、模型名都对。"""
    headers = {"Content-Type": "application/json"}
    if settings.api_key:
        headers["Authorization"] = f"Bearer {settings.api_key}"

    payload = {
        "model": settings.model,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 1,
        "temperature": 0,
    }

    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(settings.base_url, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=400, detail=f"连接失败：{type(exc).__name__} {exc}")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"连接失败：{exc}")

    if response.status_code != 200:
        raise HTTPException(
            status_code=400,
            detail=f"连接失败：模型接口返回 {response.status_code}：{response.text[:300]}",
        )

    return int((time.perf_counter() - started) * 1000)
