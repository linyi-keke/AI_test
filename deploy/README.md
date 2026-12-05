# 本地虚拟机部署排练（对应阿里云 ECS 上线）

目标：用一台和 ECS 同规格的本地虚拟机，把「装系统 → 装依赖 → 起服务 → 跑通一条用例 → 看报告」
完整走一遍。上 ECS 时只差公网、安全组和备案。

## 0. 为什么必须用 Ubuntu（不要 Rocky 8 / CentOS 7 / Alinux3）

Playwright 1.65 官方支持的 Linux 只有 **Ubuntu 22.04 / 24.04、Debian 12 / 13**。
RHEL 8 系不在列表，实测会提示：

```
BEWARE: your OS is not officially supported by Playwright;
downloading fallback build for ubuntu24.04-x64
```

这个 fallback 构建需要新版 glibc，而：

| 系统 | glibc | 结果 |
| --- | --- | --- |
| CentOS 7 | 2.17 | 起不来（而且已 EOL，yum 源都停了） |
| Rocky 8 | 2.28 | 起不来 |
| Alinux3 | 2.32 | 起不来 |
| **Ubuntu 22.04** | 2.35 | ✅ 官方支持 |
| Ubuntu 24.04 | 2.39 | ✅ 官方支持 |

所以本地虚拟机用 **Ubuntu 22.04**，ECS 也选 Ubuntu 22.04 镜像。
`deploy/install.sh`（RHEL 版）保留但不再推荐，用 `install-ubuntu.sh`。

## 1. 虚拟机规格

| 项 | 值 |
| --- | --- |
| 系统 | Ubuntu 22.04.5 Server（x86_64） |
| CPU | 2 vCPU（想快可以 4） |
| 内存 | 2048 MB（对齐 ECS 2C2G；想顺一点给 4 GB，最后记得用 2 GB 复测） |
| 磁盘 | 40 GB |
| 网络 | NAT |
| 时区 | Asia/Shanghai |

ISO（约 2.1 GB，国内镜像）：

- 清华：`https://mirrors.tuna.tsinghua.edu.cn/ubuntu-releases/22.04/ubuntu-22.04.5-live-server-amd64.iso`
- 中科大：`https://mirrors.ustc.edu.cn/ubuntu-releases/22.04/ubuntu-22.04.5-live-server-amd64.iso`

## 2. 装系统

VMware 新建虚拟机：稍后安装操作系统 → Linux / Ubuntu 64 位 → 2 vCPU → 2048 MB →
NAT → 40 GB 单个文件 → 挂 ISO 启动。

Ubuntu Server 安装器里：

1. 语言选 **English**（中文 TTY 容易乱码）。
2. 网络保持 DHCP。
3. 存储选 **Use an entire disk**，不用 LVM 也行。
4. 建一个普通用户（记好用户名和密码——**Ubuntu 默认不允许 root 密码登录**）。
5. 勾选 **Install OpenSSH server**（必选，后面 scp/ssh 靠它）。
6. 时区选 Asia/Shanghai。

装完重启，登录后：

```bash
ip a
sudo apt update
```

## 3. 把代码传进去

Windows PowerShell，在项目根目录：

```powershell
# 只打包要发布的目录；不要用 `tar ... .`，否则 data/、runs/、.venv、pip-* 都可能被带进去
tar -czf ..\ai_test.tar.gz --exclude=__pycache__ --exclude="*.pyc" .gitignore README.md requirements.txt run.py app deploy docs prototype static testcases tests
scp ..\ai_test.tar.gz 你的用户名@192.168.x.x:/tmp/
```

> `data/` 里有 `app.db`（明文模型 Key、会话）和 `login_state.key`，绝不能放进发布包。
> 确实要迁移历史数据时，单独加密拷贝 `data/app.db` 与 `data/login_state.key`，并只给运行用户读权限。

虚拟机里（Ubuntu 需要 sudo）：

```bash
sudo mkdir -p /opt/ai-test
sudo tar -xzf /tmp/ai_test.tar.gz -C /opt/ai-test
ls /opt/ai-test
```

## 4. 一键部署

```bash
sudo bash /opt/ai-test/deploy/install-ubuntu.sh
```

脚本做的事：apt 装 nginx / python3-venv → venv + pip（阿里云源）→ 中文字体 →
`playwright install-deps` → 下载 Chromium（npmmirror）→ 2 GB swap →
systemd 服务 → Nginx 反代 8080 + Basic Auth → ufw 放行。

结束会打印访问账号和随机密码。

## 5. 填模型 key 并启动

```bash
sudo nano /etc/ai-test.env      # 填 LLM_API_KEY=sk-...
sudo systemctl restart ai-test
sudo systemctl status ai-test --no-pager
```

## 6. 验收

```bash
sudo bash /opt/ai-test/deploy/smoke.sh
```

应该全绿：依赖、中文字体、Chromium 启动、登录页 200、未登录接口 401、swap。

浏览器打开 `http://<虚拟机IP>:8080`，登录后提交第一条用例：

- 地址：`http://www.uitestingplayground.com/textinput`
- 步骤 1：`在「Set New Button Name」输入框中输入「MyButton」` / 预期：`输入框内显示「MyButton」`
- 步骤 2：`点击下方按钮` / 预期：`该按钮的文字变为「MyButton」`

报告：`http://<入口>/runs/<任务号>/report.html`。

## 7. 排错

| 现象 | 处理 |
| --- | --- |
| pip 很慢 | 脚本默认用阿里云源；手动跑时加 `PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/` |
| Chromium 下载慢 | 脚本默认用 npmmirror；可覆盖 `PLAYWRIGHT_DOWNLOAD_HOST` |
| 截图中文是方块 | `sudo apt install fonts-noto-cjk fonts-wqy-zenhei && fc-cache -f` |
| 浏览器起不来 / 缺 .so | `sudo /opt/ai-test/.venv/bin/python -m playwright install-deps chromium` |
| Nginx 502 | `sudo nginx -t`、`journalctl -u nginx -n 50`；确认 ai-test 服务在跑 |
| 8080 访问不了 | `sudo ufw status`；`sudo ufw allow 8080/tcp`；确认 IP |
| 跑一半服务没了 | 2 GB 内存 OOM：`dmesg | grep -i oom`，确认 swap 生效，一次只跑一条 |
| 服务起不来 | `journalctl -u ai-test -n 50 --no-pager` |

## 8. 上 ECS 时还要补的

1. **镜像选 Ubuntu 22.04**，不要 Alinux3（浏览器跑不起来）。
2. **安全组**：只开 22（限你的 IP）和 8080（或 80/443）；不要放行 8000。
3. **备案**：大陆地域绑域名走 80/443 需要 ICP 备案；没备案先用 `IP:8080`。
4. **HTTPS**：绑域名后用 certbot 或阿里云证书，Nginx 补 443（Basic Auth 明文，公网必须 TLS）。
5. **SSRF 白名单**：现在是公网可提交任意 URL，必须拦 `100.100.100.200`（ECS 元数据）、
   `127.0.0.1`、`10.x`、`192.168.x`、`172.16–31.x`；报告 ID 建议换成随机串。
6. **清理**：`runs/` 会一直涨，加 cron 删 30 天前的目录。
