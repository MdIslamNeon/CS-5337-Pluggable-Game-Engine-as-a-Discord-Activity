# 部署指南 · CentOS 云服务器

本文介绍如何把本项目直接部署到一台 CentOS 云服务器上，不使用 Docker。**所有操作都在服务器上完成**：拉代码、打包前端、安装后端，都不需要本地电脑参与。

## 部署架构

```
Discord 客户端 ──HTTPS/WSS──▶ Nginx (443, 证书由 certbot 管理)
                                │  反向代理（含 WebSocket）
                                ▼
                     uvicorn 127.0.0.1:3001  （systemd 常驻）
                     ├── /api/*、/api/ws   后端接口
                     └── /                 前端页面（client/dist）
```

前端打包后，由后端同一个进程提供页面，所以只需要运行**一个**服务。

## 准备工作

| 项目 | 说明 |
| --- | --- |
| 云服务器 | CentOS 7 / 8 / 9 / Stream（Rocky、AlmaLinux 同样适用），建议使用**海外节点**（见「常见问题」）。本文已在 CentOS 7.6.1810 的场景下整理 |
| 域名 | 例如 `game.example.com`。Discord 只接受 HTTPS，所以必须有域名 |
| Discord 应用 | 在 [Developer Portal](https://discord.com/developers/applications) 拿到 Client ID 和 Client Secret |
| root 权限 | 下文命令默认以 root 执行 |

先确认系统版本，第 0、1 步会按版本区分：

```bash
cat /etc/redhat-release
```

下文中的 `game.example.com`、`<仓库地址>`、`你的ClientID` 等，请替换成实际值。

---

## 第 0 步（仅 CentOS 7）：修复 yum 源

CentOS 7 已于 2024 年 6 月停止维护，官方的 `mirrorlist.centos.org` 已经关闭，EPEL 7 也被移到了归档站。所以在 CentOS 7 上直接 `yum install` 通常会报 `Could not resolve host: mirrorlist.centos.org` 或 `Cannot find a valid baseurl`。

先测试一下：

```bash
yum clean all && yum makecache
```

**如果没有报错**（部分云厂商的系统镜像自带了可用的内部源），直接跳到下面的「配置 EPEL」。**如果报错**，把 CentOS 源换成归档站 vault：

```bash
mkdir -p /etc/yum.repos.d/backup
mv /etc/yum.repos.d/*.repo /etc/yum.repos.d/backup/

cat > /etc/yum.repos.d/CentOS-Vault.repo <<'EOF'
[base]
name=CentOS-7 - Base (vault)
baseurl=https://vault.centos.org/7.9.2009/os/$basearch/
gpgcheck=1
gpgkey=https://vault.centos.org/RPM-GPG-KEY-CentOS-7

[updates]
name=CentOS-7 - Updates (vault)
baseurl=https://vault.centos.org/7.9.2009/updates/$basearch/
gpgcheck=1
gpgkey=https://vault.centos.org/RPM-GPG-KEY-CentOS-7

[extras]
name=CentOS-7 - Extras (vault)
baseurl=https://vault.centos.org/7.9.2009/extras/$basearch/
gpgcheck=1
gpgkey=https://vault.centos.org/RPM-GPG-KEY-CentOS-7
EOF
```

`7.9.2009` 是 CentOS 7 的最后一个版本，7.6 系统也用这个地址，安装软件时会顺带装上兼容的新版依赖。

**配置 EPEL**（nginx 和 certbot 来自这里）。EPEL 7 已归档，`epel-release` 包里的默认地址失效了，所以直接写 repo 文件：

```bash
rm -f /etc/yum.repos.d/epel*.repo
cat > /etc/yum.repos.d/epel-archive.repo <<'EOF'
[epel]
name=EPEL 7 (archive)
baseurl=https://archives.fedoraproject.org/pub/archive/epel/7/$basearch/
gpgcheck=1
gpgkey=https://dl.fedoraproject.org/pub/epel/RPM-GPG-KEY-EPEL-7
EOF

yum clean all && yum makecache      # 不报错就说明源已修好
```

服务器在国内、上面的地址很慢时，可以换成阿里云镜像：把 `https://vault.centos.org/` 换成 `https://mirrors.aliyun.com/centos-vault/`，把 `https://archives.fedoraproject.org/pub/archive/epel/` 换成 `https://mirrors.aliyun.com/epel-archive/`（GPG key 地址保持不变）。

> 不要执行 `yum update` 整体升级系统。这一步只是为了能安装软件。

## 第 1 步：安装基础软件

**CentOS 7**（已完成第 0 步）：

```bash
yum install -y git nginx xz
```

**CentOS 8 / 9 / Stream：**

```bash
yum install -y git epel-release
yum install -y nginx xz
```

### 安装 Node.js（打包前端用）

**CentOS 8 / 9 / Stream：**

```bash
curl -fsSL https://rpm.nodesource.com/setup_20.x | bash -
yum install -y nodejs
```

**CentOS 7：** 官方的 Node 18 及以上版本依赖较新的 glibc，在 CentOS 7 上无法运行。这里改用 Node 官方提供的、专门为 glibc 2.17 编译的非官方构建版本：

```bash
cd /tmp
curl -LO https://unofficial-builds.nodejs.org/download/release/v20.18.1/node-v20.18.1-linux-x64-glibc-217.tar.xz
tar -xJf node-v20.18.1-linux-x64-glibc-217.tar.xz -C /usr/local --strip-components=1
```

装好后检查：

```bash
node -v && npm -v      # 能看到 v20.x 就说明安装成功
```

### 安装 uv（管理 Python）

后端至少需要 Python 3.9，而 CentOS 7 自带的是 3.6。uv 会下载一个独立的 Python 3.11，不需要自己编译，也不影响系统自带的 Python。各版本 CentOS 都用这个方法：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.bashrc       # 或重新登录，让 uv 命令生效
uv --version
```

## 第 2 步：拉代码，写配置

```bash
git clone <仓库地址> /opt/killhitler
cd /opt/killhitler

cat > .env <<'EOF'
VITE_DISCORD_CLIENT_ID=你的ClientID
DISCORD_CLIENT_SECRET=你的ClientSecret
ALLOW_DEV_LOGIN=false
EOF
chmod 600 .env
```

| 变量 | 生产环境取值 |
| --- | --- |
| `VITE_DISCORD_CLIENT_ID` | Discord 应用的 Client ID |
| `DISCORD_CLIENT_SECRET` | Discord 应用的 Client Secret，不要提交到 git |
| `ALLOW_DEV_LOGIN` | **必须为 `false`**，否则任何人都能只输入昵称登录 |
| `BOT_DELAY_SECONDS` | 可选，机器人每步操作的间隔秒数，默认 `1.2` |

> ⚠️ 一定要**先写好 `.env` 再打包前端**。Client ID 是在打包时写进前端代码的，以后修改 Client ID 也需要重新打包。

## 第 3 步：打包前端，安装后端依赖

```bash
# 前端：生成 client/dist
cd /opt/killhitler/client
npm ci
npm run build

# 后端：创建 Python 3.11 虚拟环境并安装依赖
cd /opt/killhitler/server
uv venv --python 3.11 .venv
uv pip install --python .venv -r requirements.txt
```

服务器在国内、下载很慢时，可以使用镜像：

```bash
npm config set registry https://registry.npmmirror.com
export UV_PYTHON_INSTALL_MIRROR=https://ghfast.top/https://github.com/astral-sh/python-build-standalone/releases/download
```

## 第 4 步：手动试运行

```bash
cd /opt/killhitler/server
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 3001
```

另开一个终端执行：

```bash
curl http://127.0.0.1:3001/api/health      # 返回 {"ok":true} 说明正常
```

确认后按 Ctrl+C 停掉，下一步交给 systemd 管理。

## 第 5 步：用 systemd 让服务常驻

```bash
cat > /etc/systemd/system/killhitler.service <<'EOF'
[Unit]
Description=Secret Hitler Discord Activity
After=network.target

[Service]
WorkingDirectory=/opt/killhitler/server
ExecStart=/opt/killhitler/server/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 3001
Restart=always

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now killhitler
systemctl status killhitler        # 看到 active (running) 就说明启动成功
```

> ⚠️ **不要加 `--workers`**。房间、对局和登录状态都存在内存里，多个进程之间不共享，开多个进程会导致玩家互相看不到。

## 第 6 步：配置 Nginx 反向代理

```bash
cat > /etc/nginx/conf.d/killhitler.conf <<'EOF'
server {
    listen 80;
    server_name game.example.com;

    location / {
        proxy_pass http://127.0.0.1:3001;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;     # WebSocket 必需
        proxy_set_header Connection "upgrade";      # WebSocket 必需
        proxy_set_header Host $host;
        proxy_read_timeout 3600s;                   # 防止游戏连接空闲时被断开
    }
}
EOF

# SELinux 默认不允许 Nginx 连接本机端口，不执行这一句会报 502
setsebool -P httpd_can_network_connect 1

# 防火墙放行 80/443
firewall-cmd --permanent --add-service=http --add-service=https
firewall-cmd --reload

nginx -t && systemctl enable --now nginx
```

服务器之外还要做两件事：

- 在云厂商控制台的**安全组**里放行 80 和 443 端口。
- 在域名 DNS 里加一条 **A 记录**，把 `game.example.com` 指向服务器公网 IP。

## 第 7 步：申请 HTTPS 证书

```bash
# CentOS 7
yum install -y certbot python2-certbot-nginx
# CentOS 8 / 9 / Stream
yum install -y certbot python3-certbot-nginx

certbot --nginx -d game.example.com
```

certbot 会自动修改 Nginx 配置、启用 HTTPS。

CentOS 7 上的 certbot 版本较旧（1.11），不会自动创建续期任务，需要手动加一个定时任务：

```bash
echo '0 3 * * * root certbot renew --quiet --deploy-hook "systemctl reload nginx"' > /etc/cron.d/certbot-renew
certbot renew --dry-run      # 测试续期流程是否正常
```

CentOS 8/9 的 certbot 会自带续期定时器，不需要这一步。

完成后用浏览器打开 `https://game.example.com/api/health`，能看到 `{"ok":true}` 就说明配置正常。

## 第 8 步：配置 Discord 开发者后台

1. **Activities → URL Mappings**：把 `/` 映射到 `game.example.com`，注意**不要带 `https://`**。
2. **OAuth2 → Redirects**：确认里面有 `https://127.0.0.1`。
3. 进入一个 Discord 语音频道，启动 Activity，选择本应用进行测试。

---

## 更新代码

以后有新代码时，在服务器上执行：

```bash
cd /opt/killhitler && git pull
cd client && npm ci && npm run build
cd ../server && uv pip install --python .venv -r requirements.txt
systemctl restart killhitler
```

> 重启服务会清空所有房间和登录状态，正在进行的对局会丢失，玩家需要重新打开 Activity。建议在没人玩的时候更新。

## 日常运维

| 操作 | 命令 |
| --- | --- |
| 查看服务状态 | `systemctl status killhitler` |
| 实时查看日志 | `journalctl -u killhitler -f` |
| 重启 / 停止服务 | `systemctl restart killhitler` / `systemctl stop killhitler` |
| 检查 Nginx 配置 | `nginx -t` |
| 查看 Nginx 错误日志 | `tail -f /var/log/nginx/error.log` |
| 手动测试证书续期 | `certbot renew --dry-run` |

## 部署检查清单

- [ ] （CentOS 7）`yum makecache` 不报错，EPEL 可用
- [ ] （CentOS 7）已添加证书续期定时任务
- [ ] `.env` 中 `ALLOW_DEV_LOGIN=false`
- [ ] `.env` 权限为 600，且没有提交到 git
- [ ] 先写 `.env`，再执行 `npm run build`
- [ ] 只运行一个后端进程（没有加 `--workers`）
- [ ] Nginx 配置中有 `Upgrade` / `Connection` 两行
- [ ] 已执行 `setsebool -P httpd_can_network_connect 1`
- [ ] firewalld 和云安全组都已放行 80 / 443
- [ ] `https://域名/api/health` 能正常访问
- [ ] Discord URL Mapping 已指向该域名

## 常见问题

| 现象 | 原因 / 解决 |
| --- | --- |
| CentOS 7 上 `yum` 报 `Could not resolve host: mirrorlist.centos.org` 或 `Cannot find a valid baseurl` | 官方源已关闭，按第 0 步换成 vault 归档源 |
| CentOS 7 上 `yum install nginx` 提示 `No package nginx available` | EPEL 没配好，按第 0 步的「配置 EPEL」重新配置 |
| CentOS 7 上 certbot 运行报错（版本过旧） | 改用 acme.sh 申请证书：`curl https://get.acme.sh \| sh`，再执行 `~/.acme.sh/acme.sh --issue --nginx -d game.example.com` 并按提示安装证书 |
| CentOS 7 上执行 `node -v` 报 `GLIBC_2.xx not found` | 装成了官方版本的 Node。删除后按第 1 步的 CentOS 7 方法改装 glibc-217 版本 |
| `uv venv` 下载 Python 很慢或失败 | 服务器访问 GitHub 慢，设置 `UV_PYTHON_INSTALL_MIRROR` 镜像（见第 3 步） |
| 网页打开是 502 Bad Gateway | 先用 `systemctl status killhitler` 确认服务在运行，再确认执行过 `setsebool -P httpd_can_network_connect 1` |
| 外网打不开 | 检查 firewalld 和云厂商安全组是否都放行了 80 / 443，以及 DNS 是否已生效 |
| certbot 申请证书失败 | 域名还没解析到这台服务器，或 80 端口没有放行 |
| 能进大厅，但一直断线重连 | Nginx 配置里少了 `Upgrade` / `Connection` 那两行 |
| Discord 里白屏 | 检查 URL Mapping 的域名是否正确，以及用浏览器能否直接打开 `https://域名/` |
| 登录时提示 "credentials are not configured" | `.env` 里没填 Client Secret，填好后执行 `systemctl restart killhitler` |
| Discord 登录失败 / 超时 | 后端登录时需要访问 `discord.com/api`。在服务器上执行 `curl -I https://discord.com/api` 测试，不通的话说明服务器访问不了 Discord（国内服务器常见），需要换海外服务器 |
| 玩家之间看不到彼此的房间 | 检查是否启动了多个后端进程（例如加了 `--workers`） |
