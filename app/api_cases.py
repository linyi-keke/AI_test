"""用例集与用例接口。

这一层只做参数校验和权限过滤，SQL 全部在 repo 里。
"""

import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app import repo
from app.auth import get_current_user
from app.login_state import effective_url, match_login_state, normalize_url

router = APIRouter(prefix="/api", tags=["cases"])

URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)


class SetIn(BaseModel):
    name: str
    description: str = ""
    url: str = ""


class SetPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    url: str | None = None


class CaseIn(BaseModel):
    name: str


class StepPayload(BaseModel):
    desc: str = ""
    expect: str = ""


class CaseSaveIn(BaseModel):
    name: str
    url: str = ""
    precondition: str = ""
    depends_on_case_id: int | None = None
    login_state_id: int | None = None
    steps: list[StepPayload] = []


# ============================ 校验 ============================


def _clean_set_name(name):
    name = (name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="给这个用例集起个名字吧")
    if len(name) > 40:
        raise HTTPException(status_code=400, detail="用例集名称最多 40 个字")
    return name


def _clean_case_name(name):
    name = (name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="给这条用例起个名字吧")
    if len(name) > 60:
        raise HTTPException(status_code=400, detail="用例名称最多 60 个字")
    return name


def _clean_description(text):
    text = (text or "").strip()
    if len(text) > 200:
        raise HTTPException(status_code=400, detail="描述最多 200 个字")
    return text


def _clean_url(url, *, label="被测地址"):
    url = (url or "").strip()
    if url and not URL_RE.match(url):
        raise HTTPException(status_code=400, detail=f"{label}要以 http:// 或 https:// 开头")
    return url


def _clean_precondition(text):
    text = (text or "").strip()
    if len(text) > 300:
        raise HTTPException(status_code=400, detail="前置条件最多 300 个字")
    return text


def _clean_steps(steps):
    if len(steps) > 50:
        raise HTTPException(status_code=400, detail="一条用例最多 50 步")
    cleaned = []
    for index, step in enumerate(steps, start=1):
        desc = (step.desc or "").strip()
        expect = (step.expect or "").strip()
        if not desc:
            raise HTTPException(status_code=400, detail=f"第 {index} 步还没写步骤")
        if len(desc) > 500 or len(expect) > 500:
            raise HTTPException(status_code=400, detail=f"第 {index} 步文字太长了")
        cleaned.append({"desc": desc, "expect": expect})
    return cleaned


# ============================ 输出结构 ============================


def set_public(item):
    return {
        "id": item["id"],
        "name": item["name"],
        "description": item.get("description", ""),
        "url": item.get("base_url", ""),
        "case_count": item.get("case_count", 0),
        "updated_at": item["updated_at"],
        "last_run": item.get("last_run"),
    }


def case_public(item):
    return {
        "id": item["id"],
        "set_id": item.get("set_id") or item.get("set", {}).get("id"),
        "name": item["name"],
        "url": item.get("url", ""),
        "precondition": item.get("precondition", ""),
        "depends_on_case_id": item.get("depends_on_case_id"),
        "dependency": item.get("dependency"),
        "dependency_chain": item.get("dependency_chain", []),
        "dependency_missing": bool(item.get("dependency_missing")),
        "login_state_id": item.get("login_state_id"),
        "login_state": item.get("login_state"),
        "set": item.get("set"),
        "steps": item.get("steps", []),
        "last_run": item.get("last_run"),
    }


# ============================ 用例集 ============================


@router.get("/sets")
async def list_sets(user=Depends(get_current_user)):
    return [set_public(item) for item in repo.list_sets(user["id"])]


@router.post("/sets")
async def create_set(payload: SetIn, user=Depends(get_current_user)):
    item = repo.create_set(
        user["id"],
        _clean_set_name(payload.name),
        _clean_description(payload.description),
        _clean_url(payload.url),
    )
    return set_public(item)


@router.patch("/sets/{set_id}")
async def update_set(set_id: int, payload: SetPatch, user=Depends(get_current_user)):
    current = repo.get_set(user["id"], set_id)
    if not current:
        raise HTTPException(status_code=404, detail="没有找到这个用例集")

    fields = payload.model_dump(exclude_unset=True)
    if "name" in fields:
        fields["name"] = _clean_set_name(fields["name"])
    if "description" in fields:
        fields["description"] = _clean_description(fields["description"])
    if "url" in fields:
        fields["base_url"] = _clean_url(fields["url"])
        fields.pop("url", None)

    item = repo.update_set(user["id"], set_id, fields)
    return set_public(item)


@router.delete("/sets/{set_id}")
async def delete_set(set_id: int, user=Depends(get_current_user)):
    if not repo.delete_set(user["id"], set_id):
        raise HTTPException(status_code=404, detail="没有找到这个用例集")
    return {"ok": True}


# ============================ 用例 ============================


@router.get("/sets/{set_id}/cases")
async def list_cases(set_id: int, user=Depends(get_current_user)):
    result = repo.list_cases(user["id"], set_id)
    if not result:
        raise HTTPException(status_code=404, detail="没有找到这个用例集")

    return {
        "set": set_public(result["set"]),
        "cases": [
            {
                "id": item["id"],
                "name": item["name"],
                "url": item.get("url_override", ""),
                "precondition": item.get("precondition", ""),
                "depends_on_case_id": item.get("depends_on_case_id"),
                "depends_on_case_name": item.get("depends_on_case_name") or "",
                "dependency_missing": bool(item.get("dependency_missing")),
                "login_state_id": item.get("login_state_id"),
                "login_state_name": item.get("login_state_name") or "",
                "login_state_missing": bool(item.get("login_state_missing")),
                "login_state_compatible": item.get("login_state_compatible"),
                "login_state_warning": item.get("login_state_warning") or "",
                "login_state_reason": item.get("login_state_reason") or "",
                "step_count": item.get("step_count", 0),
                "updated_at": item["updated_at"],
                "last_run": item.get("last_run"),
            }
            for item in result["cases"]
        ],
    }


@router.post("/sets/{set_id}/cases")
async def create_case(set_id: int, payload: CaseIn, user=Depends(get_current_user)):
    item = repo.create_case(user["id"], set_id, _clean_case_name(payload.name))
    if not item:
        raise HTTPException(status_code=404, detail="没有找到这个用例集")
    return {
        "id": item["id"],
        "set_id": item["set_id"],
        "name": item["name"],
        "url": item["url"],
        "precondition": item.get("precondition", ""),
        "depends_on_case_id": item.get("depends_on_case_id"),
        "steps": item["steps"],
    }


@router.get("/cases/{case_id}")
async def get_case(case_id: int, user=Depends(get_current_user)):
    item = repo.get_case(user["id"], case_id)
    if not item:
        raise HTTPException(status_code=404, detail="没有找到这条用例")
    return case_public(item)


def _validate_dependency(user, case, dep_id):
    if dep_id is None:
        return None
    if dep_id <= 0:
        raise HTTPException(status_code=400, detail="依赖用例不合法")
    if dep_id == case["id"]:
        raise HTTPException(status_code=400, detail="不能依赖自己")

    dep = repo.get_case(user["id"], dep_id)
    if not dep:
        raise HTTPException(status_code=400, detail="依赖用例不存在或已被删除")
    if dep["set"]["id"] != case["set"]["id"]:
        raise HTTPException(status_code=400, detail="只能依赖同一个用例集里的用例")
    if dep.get("dependency_missing"):
        raise HTTPException(
            status_code=400, detail="依赖用例自己的前置依赖已失效，请先修好它"
        )
    if any(
        item["case_id"] == case["id"]
        for item in dep.get("dependency_chain", [])
    ):
        raise HTTPException(
            status_code=400, detail="会形成循环依赖，请调整依赖关系"
        )
    return dep_id


def _validate_login_state(user, current, login_state_id, case_url):
    if login_state_id is None:
        return None
    if login_state_id <= 0:
        raise HTTPException(status_code=400, detail="登录态选择不合法")

    state = repo.get_login_state(user["id"], login_state_id)
    if not state:
        raise HTTPException(status_code=400, detail="登录态不存在或已被删除")
    if state.get("status") != "ready":
        raise HTTPException(
            status_code=400,
            detail=f"登录态「{state['name']}」还没有保存，请先完成登录",
        )

    target = effective_url(case_url, current["set"].get("url"))
    if not target:
        raise HTTPException(
            status_code=400,
            detail="开启登录态前，请先填写用例地址或用例集地址",
        )
    try:
        target = normalize_url(target)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    match = match_login_state(state["domains"], state["origins"], target)
    if not match["compatible"]:
        raise HTTPException(
            status_code=400,
            detail=f"登录态「{state['name']}」和用例地址不匹配：{match['reason']}",
        )
    return login_state_id


@router.put("/cases/{case_id}")
async def save_case(case_id: int, payload: CaseSaveIn, user=Depends(get_current_user)):
    current = repo.get_case(user["id"], case_id)
    if not current:
        raise HTTPException(status_code=404, detail="没有找到这条用例")

    dep_id = _validate_dependency(user, current, payload.depends_on_case_id)
    clean_url = _clean_url(payload.url, label="用例地址")
    login_state_id = _validate_login_state(
        user, current, payload.login_state_id, clean_url
    )
    item = repo.save_case(
        user["id"],
        case_id,
        _clean_case_name(payload.name),
        clean_url,
        _clean_steps(payload.steps),
        precondition=_clean_precondition(payload.precondition),
        depends_on_case_id=dep_id,
        login_state_id=login_state_id,
    )
    if not item:
        raise HTTPException(status_code=404, detail="没有找到这条用例")
    return case_public(item)


@router.delete("/cases/{case_id}")
async def delete_case(case_id: int, user=Depends(get_current_user)):
    if not repo.delete_case(user["id"], case_id):
        raise HTTPException(status_code=404, detail="没有找到这条用例")
    return {"ok": True}
