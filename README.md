# workbuddy 轻量原生网关 + cc-switch + Claude 桌面端状态栏

一套在 macOS 上部署 **wb-api（workbuddy-manager 面板 + workbuddy2api 上游网关，原生运行，无 Docker / 无虚拟机）**、通过 **CC Switch** 接入 Claude Code / Claude Desktop，并安装 Claude 桌面端实时费用状态栏的完整方案。

仓库/压缩包**不包含**任何账号登录态、API Key、管理员密码、历史请求数据库，也不包含 Claude Desktop / CC Switch 应用本体（它们按本文档指引下载安装即可）。

## 需要哪些软件

| 软件 | 用途 | 安装方式（任选） |
|---|---|---|
| Homebrew | 安装下面这些工具 | 官方命令（见 `workbuddy-claude-setup/PROMPT.md` 第 0 步） |
| Python 3.11+ | 运行 wb-api 面板 | `brew install python@3.12` |
| Claude Desktop | 使用 Claude 桌面端 + 状态栏 | `brew install --cask claude` 或 https://claude.com/download |
| CC Switch | 本地代理/供应商切换（127.0.0.1:15721） | `brew install --cask cc-switch` 或 https://github.com/farion1231/cc-switch/releases |
| Claude Code CLI（可选） | 终端里的 Claude Code | `brew install --cask claude-code` 或官方文档 |

## 快速开始

> 不要放在 `~/Desktop` 下（Claude 状态栏子进程没有桌面目录读取权限）。推荐放在 `~/`。

```bash
cd ~
git clone https://github.com/oldtommmy/workbuddy-claude-setup.git
# 或者解压 workbuddy-claude-setup.zip 到 ~/

cd ~/workbuddy-claude-setup/workbuddy-native
./bootstrap.sh        # 创建 .venv、安装依赖、生成随机 api_key 的 config.json
./workbuddy start     # 启动上游 :7863 + 面板 :7864
./workbuddy status
```

1. 打开面板 `http://127.0.0.1:7864`，用户名 `admin`，初始密码在 `workbuddy-native/data/manager/initial-admin-password.txt`。
2. 面板「账号」页扫描微信/QQ 二维码添加 workbuddy 账号。
3. 面板「API Key」页创建 key（`wbk_...`）。
4. 打开 CC Switch，在 Claude 页面添加自定义供应商 `workbuddy`：
   - 请求地址：`http://127.0.0.1:7864`（**不要带 `/v1`**）
   - API Key：`wbk_...`
   - 上游格式：Anthropic Messages（原生）
   - 模型映射：Sonnet → `deepseek-v4.1-flash`，Opus → `kimi-k3.1-pro`，Haiku → `deepseek-v4.1-flash`
   - 启用供应商，并在 Routing / 代理页点击 **Start routing**（本地代理 `127.0.0.1:15721`）
   - 完全退出并重新打开 Claude Desktop（使用 Claude Desktop 时保持 CC Switch 常驻）
5. 安装状态栏（在 `workbuddy-claude-setup/` 目录）：

   ```bash
   bash install.sh       # sudo install 到 /usr/local/bin/cc-cost-statusline
   python3 configure.py  # 写入 Claude 桌面端顶层 sessionStatusLine 配置
   ```

   创建 `~/.claude/cc-cost-statusline.json`（`wb_db` 填 workbuddy-native 的绝对路径，且不要在 Desktop 下）：

   ```json
   {
     "wb_db": "/Users/<你>/workbuddy-claude-setup/workbuddy-native/data/manager/manager.db",
     "usd_cny": 7.1,
     "manager_url": "http://127.0.0.1:7864"
   }
   ```

6. 重启 Claude Desktop。状态栏显示：`实际模型 │ 会话 ¥费用 · 积分 │ 今日 ¥费用 · 积分 │ 余 积分`；有新请求时自动刷新实时积分；新对话没有请求记录前不显示。

可选：安装桌面一键启动图标（`wb-api.app`）：

```bash
bash workbuddy-claude-setup/install-launcher.sh
```

## 给另一台电脑上的 agent 的完整教程

把 [`workbuddy-claude-setup/PROMPT.md`](workbuddy-claude-setup/PROMPT.md) 整段交给新机器上的 Claude Code / 其他 agent 即可。里面覆盖：

- 检查并安装 Homebrew、Python 3.12、Claude Desktop、CC Switch（含没安装时的下载命令与手动下载链接）
- Claude Desktop 首次登录、CC Switch 首次启动与供应商配置、Routing 代理模式
- wb-api native 启动、面板管理员登录、扫码添加 workbuddy 账号、创建 API Key
- 状态栏安装、实时积分刷新、新对话隐藏、故障排查
- 完整验收清单与安全提醒

## 目录结构

| 路径 | 说明 |
|---|---|
| `PROMPT.md` | 给 agent 的完整部署教程（与 `workbuddy-claude-setup/PROMPT.md` 相同） |
| `workbuddy-native/` | 轻量原生后端：`workbuddy`、`bootstrap.sh`、`app/`、`bin/workbuddy2api`、`data/` 模板 |
| `workbuddy-claude-setup/` | 状态栏 `install.sh`、`configure.py`、`install-launcher.sh`、`PROMPT.md`、`skill/` |
| `cc-cost-statusline/` | 状态栏独立包：脚本、README、skill、安装/卸载脚本 |
| `wb-api.app` | 桌面一键启动器（可选，`install-launcher.sh` 会复制到桌面并记录路径） |
| `launcher/` | 启动器源码与 `build.sh`（Intel Mac 可自行重编） |

## 常用命令

```bash
cd workbuddy-native
./workbuddy start | stop | restart | status
./workbuddy logs manager|upstream|chat
./workbuddy install-agent   # 可选：登录时自动启动
```

更多细节见 `workbuddy-native/README.md`、`workbuddy-claude-setup/README.md`、`cc-cost-statusline/README.md`。
