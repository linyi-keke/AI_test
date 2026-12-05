#!/usr/bin/env bash
#
# AI_test 一键部署（RHEL 8 系：Alibaba Cloud Linux 3 / Rocky Linux 8 / AlmaLinux 8）
#
# 用法（在虚拟机里，代码已放到 /opt/ai-test）：
#   sudo bash /opt/ai-test/deploy/install.sh
#
# 可选环境变量：
#   APP_DIR=/opt/ai-test      代码目录
#   APP_USER=aitest           运行服务的系统用户
#   ADMIN_USER=admin          Nginx Basic Auth 用户名
#   ADMIN_PASS=...            Basic Auth 密码（不传则随机生成）
#   SWAP_MB=2048              没有 swap 时创建的交换文件大小
#   PLAYWRIGHT_DOWNLOAD_HOST  浏览器下载镜像（国内慢时用）
#
# 说明：脚本可重复执行；已经装好的东西会跳过或覆盖成同一状态。
#
set -euo pipefail

APP_DIR=${APP_DIR:-/opt/ai-test}
APP_USER=${APP_USER:-aitest}
ADMIN_USER=${ADMIN_USER:-admin}
ADMIN_PASS=${ADMIN_PASS:-}
SWAP_MB=${SWAP_MB:-2048}

log()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[警告] %s\033[0m\n' "$*" >&2; }
die()  { printf '\033[1;31m[错误] %s\033[0m\n' "$*" >&2; exit 1; }

[[ ${EUID} -eq 0 ]] || die "请用 root 运行：sudo bash $0"
[[ -f ${APP_DIR}/requirements.txt ]] || die "没找到 ${APP_DIR}/requirements.txt，请先把代码放到 ${APP_DIR}"

. /etc/os-release
case " ${ID:-} ${ID_LIKE:-} " in
  *rhel*|*centos*|*rocky*|*almalinux*|*alinux*) ;;
  *) die "只支持 RHEL 8 系（Alinux3 / Rocky / Alma）。当前系统：${PRETTY_NAME:-unknown}" ;;
esac

# ---------------------------------------------------------------- 1. 基础软件
log "1/9 安装基础软件"
dnf install -y python3.11 git nginx httpd-tools fontconfig openssl curl tar \
  || die "基础软件安装失败"
# 个别镜像没有 python3.11-pip，venv 自带 ensurepip 时不影响
dnf install -y python3.11-pip >/dev/null 2>&1 || warn "python3.11-pip 不可用，稍后用 ensurepip 兜底"

# ------------------------------------------------ 2. Chromium 运行库（非 apt）
log "2/9 安装 Chromium 运行库"
# Playwright 的 --with-deps 只覆盖 Debian/Ubuntu 系，RHEL 8 系必须手动装
dnf install -y nss atk at-spi2-core at-spi2-atk cups-libs libdrm libxkbcommon \
  mesa-libgbm pango cairo alsa-lib libXcomposite libXdamage libXrandr libXfixes \
  libXext libX11 libX11-xcb libxcb libxshmfence libatomic \
  || warn "有运行库没装上，浏览器可能起不来（看 deploy/README.md 排错）"

# ------------------------------------------------------------- 3. 中文字体
log "3/9 安装中文字体"
# 不装的话截图里中文全是豆腐块，模型读不到文字，断言一定挂
dnf install -y epel-release >/dev/null 2>&1 || true
dnf install -y wqy-zenhei-fonts wqy-microhei-fonts >/dev/null 2>&1 \
  || dnf install -y google-noto-sans-cjk-ttc-fonts >/dev/null 2>&1 \
  || warn "中文字体没装上，跑用例前必须手动补（见 deploy/README.md）"
fc-cache -f >/dev/null 2>&1 || true
if ! fc-list :lang=zh 2>/dev/null | grep -q .; then
  warn "系统里仍然没有中文字体，截图会是豆腐块"
fi

# ------------------------------------------------------- 4. 用户 + 虚拟环境
log "4/9 创建运行用户和虚拟环境"
if ! id -u "${APP_USER}" >/dev/null 2>&1; then
  useradd --system --home-dir "${APP_DIR}" --shell /sbin/nologin "${APP_USER}"
fi

if [[ ! -x ${APP_DIR}/.venv/bin/python ]]; then
  python3.11 -m venv "${APP_DIR}/.venv" || die "创建虚拟环境失败"
fi
if ! "${APP_DIR}/.venv/bin/python" -m pip --version >/dev/null 2>&1; then
  "${APP_DIR}/.venv/bin/python" -m ensurepip --upgrade >/dev/null 2>&1 \
    || die "虚拟环境里没有 pip，无法安装依赖"
fi
"${APP_DIR}/.venv/bin/python" -m pip install --quiet --upgrade pip
"${APP_DIR}/.venv/bin/python" -m pip install --quiet -r "${APP_DIR}/requirements.txt" \
  || die "Python 依赖安装失败"

# ------------------------------------------------------------ 5. 目录和权限
log "5/9 准备目录和权限"
mkdir -p "${APP_DIR}/.runtime-tmp" "${APP_DIR}/.browsers" "${APP_DIR}/runs"
chown -R "${APP_USER}:${APP_USER}" "${APP_DIR}"

# --------------------------------------------------------------- 6. Chromium
log "6/9 安装 Chromium（约 170 MB，国内慢可设 PLAYWRIGHT_DOWNLOAD_HOST）"
runuser -u "${APP_USER}" -- env \
  HOME="${APP_DIR}" \
  TMPDIR="${APP_DIR}/.runtime-tmp" \
  PLAYWRIGHT_BROWSERS_PATH="${APP_DIR}/.browsers" \
  "${APP_DIR}/.venv/bin/python" -m playwright install chromium \
  || die "Chromium 下载失败（可设 PLAYWRIGHT_DOWNLOAD_HOST 换镜像后重跑）"

# ------------------------------------------------------------------- 7. swap
log "7/9 检查 swap"
# 2 GB 内存跑 Chromium 必须有一点 swap 兜底
if swapon --show --noheadings 2>/dev/null | grep -q .; then
  log "已有 swap，跳过"
else
  if [[ ! -f /swapfile ]]; then
    dd if=/dev/zero of=/swapfile bs=1M count="${SWAP_MB}" status=none
    chmod 600 /swapfile
    mkswap /swapfile >/dev/null
  fi
  swapon /swapfile || warn "swap 启用失败，2 GB 内存下容易 OOM"
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile swap swap defaults 0 0' >> /etc/fstab
fi

# --------------------------------------------------------------- 8. systemd
log "8/9 安装 systemd 服务"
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

# ------------------------------------------------- 9. Nginx + Basic Auth + 防火墙
log "9/9 配置 Nginx 反向代理和 Basic Auth"
install -m 644 "${APP_DIR}/deploy/nginx-ai-test.conf" /etc/nginx/conf.d/ai-test.conf

AUTH_LINE=""
if [[ ! -f /etc/nginx/.htpasswd ]]; then
  if [[ -z ${ADMIN_PASS} ]]; then
    ADMIN_PASS=$(openssl rand -hex 8)
  fi
  htpasswd -bc /etc/nginx/.htpasswd "${ADMIN_USER}" "${ADMIN_PASS}" >/dev/null
  chown root:nginx /etc/nginx/.htpasswd
  chmod 640 /etc/nginx/.htpasswd
  AUTH_LINE="  访问账号：${ADMIN_USER}    密码：${ADMIN_PASS}"
else
  AUTH_LINE="  Basic Auth 已存在（未改动）：/etc/nginx/.htpasswd"
fi

# Nginx 反代到 127.0.0.1:8000 需要这个布尔值，否则一直 502
if command -v getenforce >/dev/null 2>&1 && [[ $(getenforce) != Disabled ]]; then
  setsebool -P httpd_can_network_connect 1 >/dev/null 2>&1 \
    || warn "SELinux 布尔值设置失败，Nginx 可能返回 502（见 deploy/README.md）"
fi

nginx -t >/dev/null 2>&1 || die "nginx 配置检查失败，执行 nginx -t 看详情"
systemctl enable --now nginx >/dev/null
systemctl reload nginx >/dev/null 2>&1 || true

if systemctl is-active --quiet firewalld; then
  firewall-cmd --permanent --add-port=8080/tcp >/dev/null 2>&1 || true
  firewall-cmd --reload >/dev/null 2>&1 || true
fi

# ------------------------------------------------------------------- 收尾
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
