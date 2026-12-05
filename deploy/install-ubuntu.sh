#!/usr/bin/env bash
#
# AI_test 一键部署（Ubuntu 20.04/22.04/24.04、Debian 11/12）
#
# 为什么用 Ubuntu：Playwright 1.65 官方只支持 Ubuntu 22.04/24.04、Debian 12/13。
# RHEL 8 系（Rocky 8 / Alinux3 / CentOS 7）glibc 太旧，浏览器起不来。
#
# 用法（代码已放到 /opt/ai-test）：
#   sudo bash /opt/ai-test/deploy/install-ubuntu.sh
#
# 可选环境变量：
#   APP_DIR=/opt/ai-test
#   APP_USER=aitest
#   ADMIN_USER=admin
#   ADMIN_PASS=...            不传则随机生成
#   SWAP_MB=2048
#   PIP_INDEX_URL             默认走阿里云镜像
#   PLAYWRIGHT_DOWNLOAD_HOST  默认走 npmmirror
#
set -euo pipefail

APP_DIR=${APP_DIR:-/opt/ai-test}
APP_USER=${APP_USER:-aitest}
ADMIN_USER=${ADMIN_USER:-admin}
ADMIN_PASS=${ADMIN_PASS:-}
SWAP_MB=${SWAP_MB:-2048}

# 国内网络默认走镜像；想用官方源就执行时覆盖这两个变量
export PIP_INDEX_URL=${PIP_INDEX_URL:-https://mirrors.aliyun.com/pypi/simple/}
export PLAYWRIGHT_DOWNLOAD_HOST=${PLAYWRIGHT_DOWNLOAD_HOST:-https://cdn.npmmirror.com/binaries/playwright}
export DEBIAN_FRONTEND=noninteractive

log()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[警告] %s\033[0m\n' "$*" >&2; }
die()  { printf '\033[1;31m[错误] %s\033[0m\n' "$*" >&2; exit 1; }

[[ ${EUID} -eq 0 ]] || die "请用 root 运行：sudo bash $0"
[[ -f ${APP_DIR}/requirements.txt ]] || die "没找到 ${APP_DIR}/requirements.txt，请先把代码放到 ${APP_DIR}"

. /etc/os-release
case " ${ID:-} ${ID_LIKE:-} " in
  *ubuntu*|*debian*) ;;
  *) die "这是 Ubuntu/Debian 专用脚本。当前系统：${PRETTY_NAME:-unknown}" ;;
esac

# ---------------------------------------------------------------- 1. 基础软件
log "1/9 安装基础软件"
apt-get update -y -o Acquire::Retries=3 || warn "apt update 有报错，继续尝试安装"
apt-get install -y python3 python3-venv python3-pip nginx apache2-utils \
  fontconfig curl tar xz-utils ca-certificates \
  || die "基础软件安装失败"

# --------------------------------------------------- 2. 用户 + 虚拟环境 + 依赖
log "2/9 创建运行用户和虚拟环境"
if ! id -u "${APP_USER}" >/dev/null 2>&1; then
  useradd --system --home-dir "${APP_DIR}" --shell /usr/sbin/nologin "${APP_USER}"
fi

if [[ ! -x ${APP_DIR}/.venv/bin/python ]]; then
  python3 -m venv "${APP_DIR}/.venv" || die "创建虚拟环境失败（先 apt install python3-venv）"
fi
if ! "${APP_DIR}/.venv/bin/python" -m pip --version >/dev/null 2>&1; then
  "${APP_DIR}/.venv/bin/python" -m ensurepip --upgrade >/dev/null 2>&1 \
    || die "虚拟环境里没有 pip"
fi
"${APP_DIR}/.venv/bin/python" -m pip install --quiet --upgrade pip
"${APP_DIR}/.venv/bin/python" -m pip install --quiet -r "${APP_DIR}/requirements.txt" \
  || die "Python 依赖安装失败（国内慢可加 PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/ 重跑）"

# ------------------------------------------------------------- 3. 中文字体
log "3/9 安装中文字体"
apt-get install -y fonts-noto-cjk fonts-wqy-zenhei >/dev/null 2>&1 \
  || warn "中文字体没装上，截图会是豆腐块"
fc-cache -f >/dev/null 2>&1 || true
if ! fc-list :lang=zh 2>/dev/null | grep -q .; then
  warn "系统里仍然没有中文字体，跑用例前必须补"
fi

# ------------------------------------------------------- 4. Chromium 系统依赖
log "4/9 安装 Chromium 系统依赖"
# Ubuntu/Debian 上官方 install-deps 可用，不用像 RHEL 那样手写包名
"${APP_DIR}/.venv/bin/python" -m playwright install-deps chromium \
  || warn "install-deps 有报错，浏览器可能起不来（见 deploy/README.md）"

# ------------------------------------------------------------ 5. 目录和权限
log "5/9 准备目录和权限"
mkdir -p "${APP_DIR}/.runtime-tmp" "${APP_DIR}/.browsers" "${APP_DIR}/runs" "${APP_DIR}/data"
chown -R "${APP_USER}:${APP_USER}" "${APP_DIR}"
# 数据库里有明文模型 Key 和会话，登录态密钥也在这里，只给运行用户读
chmod 700 "${APP_DIR}/data" "${APP_DIR}/runs" "${APP_DIR}/.runtime-tmp"

# --------------------------------------------------------------- 6. Chromium
log "6/9 下载 Chromium（约 200 MB，走 npmmirror 镜像）"
runuser -u "${APP_USER}" -- env \
  HOME="${APP_DIR}" \
  TMPDIR="${APP_DIR}/.runtime-tmp" \
  PLAYWRIGHT_BROWSERS_PATH="${APP_DIR}/.browsers" \
  PLAYWRIGHT_DOWNLOAD_HOST="${PLAYWRIGHT_DOWNLOAD_HOST}" \
  "${APP_DIR}/.venv/bin/python" -m playwright install chromium \
  || die "Chromium 下载失败（可换 PLAYWRIGHT_DOWNLOAD_HOST 重跑）"

# ------------------------------------------------------------------- 7. swap
log "7/9 检查 swap"
if swapon --show --noheadings 2>/dev/null | grep -q .; then
  log "已有 swap，跳过"
else
  if [[ ! -f /swapfile ]]; then
    dd if=/dev/zero of=/swapfile bs=1M count="${SWAP_MB}" status=none
    chmod 600 /swapfile
    mkswap /swapfile >/dev/null
  fi
  swapon /swapfile || warn "swap 启用失败"
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile swap swap defaults 0 0' >> /etc/fstab
fi

# --------------------------------------------------------------- 8. systemd
log "8/9 安装 systemd 服务和环境变量"
install -m 644 "${APP_DIR}/deploy/ai-test.service" /etc/systemd/system/ai-test.service
systemctl daemon-reload
systemctl enable ai-test >/dev/null

if [[ ! -f /etc/ai-test.env ]]; then
  cat > /etc/ai-test.env <<'ENVEOF'
# 模型网关（必填：把 LLM_API_KEY 填上）
LLM_BASE_URL=https://api.deepseek.com/chat/completions
LLM_API_KEY=
LLM_MODEL=deepseek-flash
LLM_SUPPORTS_VISION=true

# 服务器没有桌面，必须无头
HEADLESS=true
ENVEOF
  chmod 600 /etc/ai-test.env
fi

# ------------------------------------------------------- 9. Nginx + Basic Auth
log "9/9 配置 Nginx 反向代理和 Basic Auth"
install -m 644 "${APP_DIR}/deploy/nginx-ai-test.conf" /etc/nginx/conf.d/ai-test.conf

AUTH_LINE=""
if [[ ! -f /etc/nginx/.htpasswd ]]; then
  [[ -n ${ADMIN_PASS} ]] || ADMIN_PASS=$(openssl rand -hex 8)
  htpasswd -bc /etc/nginx/.htpasswd "${ADMIN_USER}" "${ADMIN_PASS}" >/dev/null
  chown root:www-data /etc/nginx/.htpasswd
  chmod 640 /etc/nginx/.htpasswd
  AUTH_LINE="  访问账号：${ADMIN_USER}    密码：${ADMIN_PASS}"
else
  AUTH_LINE="  Basic Auth 已存在（未改动）：/etc/nginx/.htpasswd"
fi

nginx -t >/dev/null 2>&1 || die "nginx 配置检查失败，执行 nginx -t 看详情"
systemctl enable --now nginx >/dev/null
systemctl reload nginx >/dev/null 2>&1 || true

if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
  ufw allow 8080/tcp >/dev/null 2>&1 || warn "ufw 放行 8080 失败"
fi

START_LINE=""
if grep -Eq '^LLM_API_KEY=..*' /etc/ai-test.env; then
  systemctl restart ai-test
  sleep 2
  if systemctl is-active --quiet ai-test; then
    START_LINE="  服务已启动：$(curl -fsS -o /dev/null -w 'HTTP %{http_code}' http://127.0.0.1:8000/ 2>/dev/null || echo '自检失败，看 journalctl -u ai-test')"
  else
    START_LINE="  服务没起来，执行：journalctl -u ai-test -n 50 --no-pager"
  fi
else
  START_LINE="  LLM_API_KEY 还是空的，填好后执行：sudo systemctl restart ai-test"
fi

cat <<EOF

================ 部署完成 ================
代码目录：${APP_DIR}
监听地址：127.0.0.1:8000（只对本机开放，外部走 Nginx）
访问入口：http://<虚拟机IP>:8080/
${AUTH_LINE}
${START_LINE}

自检：sudo bash ${APP_DIR}/deploy/smoke.sh
日志：journalctl -u ai-test -f
==========================================
EOF
