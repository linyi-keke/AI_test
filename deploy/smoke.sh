#!/usr/bin/env bash
#
# 部署后自检：依赖 / 字体 / 浏览器 / 服务 / Nginx
# 用法：sudo bash /opt/ai-test/deploy/smoke.sh
# 想顺便验证登录后访问：sudo ADMIN_PASS='你设的密码' bash deploy/smoke.sh
#
set -uo pipefail

APP_DIR=${APP_DIR:-/opt/ai-test}
APP_USER=${APP_USER:-aitest}
ADMIN_USER=${ADMIN_USER:-admin}
ADMIN_PASS=${ADMIN_PASS:-}

FAIL=0
ok()   { printf '  \033[32m[ OK ]\033[0m %s\n' "$*"; }
bad()  { printf '  \033[31m[FAIL]\033[0m %s\n' "$*"; FAIL=$((FAIL + 1)); }
skip() { printf '  [跳过] %s\n' "$*"; }
info() { printf '\n\033[1;34m%s\033[0m\n' "$*"; }

[[ ${EUID} -eq 0 ]] || { echo "请用 root 运行：sudo bash $0"; exit 1; }

info "1. Python 与依赖"
if "${APP_DIR}/.venv/bin/python" - <<'PY'
import sys
import fastapi, playwright, httpx, pydantic
print(f"    Python {sys.version.split()[0]} | fastapi {fastapi.__version__} | pydantic {pydantic.__version__}")
PY
then ok "依赖可导入"; else bad "依赖导入失败，检查 .venv 和 requirements.txt"; fi

info "2. 中文字体"
FONT_COUNT=$(fc-list :lang=zh 2>/dev/null | wc -l)
if [[ ${FONT_COUNT} -gt 0 ]]; then
  ok "中文字体 ${FONT_COUNT} 个"
else
  bad "没有中文字体，截图会是豆腐块，断言一定失败"
fi

info "3. Chromium 启动"
CHECK_PY=$(mktemp /tmp/ai-test-browser-check-XXXX.py)
cat > "${CHECK_PY}" <<'PY'
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.set_content("<html><body><h1>中文渲染检查 Hello</h1></body></html>")
    page.screenshot(path="/tmp/ai-test-font-check.png")
    print(f"    Chromium {browser.version}")
    browser.close()
PY
chmod 644 "${CHECK_PY}"
if runuser -u "${APP_USER}" -- env \
    HOME="${APP_DIR}" \
    TMPDIR="${APP_DIR}/.runtime-tmp" \
    PLAYWRIGHT_BROWSERS_PATH="${APP_DIR}/.browsers" \
    "${APP_DIR}/.venv/bin/python" "${CHECK_PY}"
then
  ok "浏览器可启动，截图已存 /tmp/ai-test-font-check.png（可 scp 出来看中文）"
else
  bad "浏览器起不来（缺运行库或浏览器没下载完）"
fi
rm -f "${CHECK_PY}"

info "4. 应用服务"
CODE=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/login 2>/dev/null || true)
if [[ ${CODE} == 200 ]]; then ok "登录页返回 200"; else bad "127.0.0.1:8000 不通（HTTP ${CODE}），看 journalctl -u ai-test"; fi

CODE=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/ 2>/dev/null || true)
if [[ ${CODE} == 302 ]]; then ok "根路径 302 跳登录（未登录时的正常行为）"; else bad "根路径异常（HTTP ${CODE}，预期 302）"; fi

CODE=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/api/runs/not-exist 2>/dev/null || true)
if [[ ${CODE} == 401 ]]; then ok "未登录接口返回 401"; else bad "接口异常（HTTP ${CODE}，预期 401）"; fi

info "5. Nginx 与鉴权"
CODE=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/ 2>/dev/null || true)
if [[ ${CODE} == 401 ]]; then
  ok "未登录访问被拦住（401）"
elif [[ ${CODE} == 502 ]]; then
  bad "Nginx 502：多半是 SELinux 没开 httpd_can_network_connect"
else
  bad "Nginx 返回 HTTP ${CODE}（预期 401）"
fi

if [[ -n ${ADMIN_PASS} ]]; then
  CODE=$(curl -s -o /dev/null -w '%{http_code}' -u "${ADMIN_USER}:${ADMIN_PASS}" http://127.0.0.1:8080/login 2>/dev/null || true)
  if [[ ${CODE} == 200 ]]; then ok "带账号访问登录页正常（200）"; else bad "带账号访问失败（HTTP ${CODE}）"; fi
else
  skip "设 ADMIN_PASS='密码' 可验证登录后访问"
fi

info "6. swap"
if swapon --show --noheadings 2>/dev/null | grep -q .; then
  ok "swap 已启用：$(swapon --show=SIZE --noheadings 2>/dev/null | head -1 | tr -d ' ')"
else
  bad "没有 swap，2 GB 内存下有 OOM 风险"
fi

printf '\n'
if [[ ${FAIL} -eq 0 ]]; then
  printf '\033[32m全部通过\033[0m\n'
  exit 0
fi
printf '\033[31m%d 项未通过\033[0m\n' "${FAIL}"
exit 1
