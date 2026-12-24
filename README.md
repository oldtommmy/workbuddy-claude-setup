# workbuddy 轻量原生网关 + Claude 桌面端费用状态栏

一套在 macOS 上部署 **workbuddy-manager 面板 + workbuddy2api 上游网关（原生，无 Docker / 无虚拟机）** 并给 Claude Desktop 加上实时费用状态栏的配置。

> 仓库中不包含任何账号登录态、API Key、管理员密码或请求数据库；首次运行后通过面板扫码添加账号并生成 API Key。

## 快速开始

要求：macOS Apple Silicon、Python 3.11+（推荐 `brew install python@3.12`）、Claude Desktop、cc-switch。

```bash
git clone https://github.com/oldtommmy/workbuddy-claude-setup.git
cd workbuddy-claude-setup/workbuddy-native
./bootstrap.sh      # 创建 .venv、安装依赖、生成 data/workbuddy2api/config.json（随机 API Key）
./workbuddy start   # 启动上游 :7863 + 面板 :7864
./workbuddy status
```

1. 打开面板 `http://127.0.0.1:7864`，账号 `admin`，初始密码在 `data/manager/initial-admin-password.txt`（首次启动自动生成）。
2. 在面板「账号」页扫码添加 workbuddy 账号。
3. 在「API Key」页创建一个 key（`wbk_...`）。
4. 在 cc-switch 添加 Claude 供应商 `workbuddy`：请求地址 `http://127.0.0.1:7864`（**不要带 `/v1`**），模型映射 Sonnet → `deepseek-v4.1-flash`、Opus → `kimi-k3.1-pro`。
5. 安装状态栏（在 `workbuddy-claude-setup/` 目录）：

   ```bash
   bash install.sh       # sudo install 到 /usr/local/bin/cc-cost-statusline
   python3 configure.py  # 写入 Claude 桌面端顶层 sessionStatusLine 配置
   ```

   并创建 `~/.claude/cc-cost-statusline.json`：

   ```json
   {
     "wb_db": "~/workbuddy-claude-setup/workbuddy-native/data/manager/manager.db",
     "usd_cny": 7.1,
     "manager_url": "http://127.0.0.1:7864"
   }
   ```

   注意 `wb_db` 路径不要放在 `~/Desktop` 下（Claude 状态栏子进程读不到桌面目录）。
6. 重启 Claude Desktop。状态栏会显示：`实际模型 │ 会话 ¥费用 · 积分 │ 今日 ¥费用 · 积分 │ 余 积分`；有新消耗时自动拉取实时积分；新对话在没有请求记录前不显示。

完整教程（包含每一步命令、验收清单和排查）见 [`workbuddy-claude-setup/PROMPT.md`](workbuddy-claude-setup/PROMPT.md)。

## workbuddy-api（`wb` CLI + agent skill）

`workbuddy-api/` 把本机 workbuddy-manager 的管理 API 封装成命令行 `wb` 和 Claude skill `workbuddy-api`，用于排查问题、免 GUI 配置和做签到 / 任务。只依赖 Python 3 标准库。

```bash
cd workbuddy-api
bash install.sh    # 符号链接 ~/.local/bin/wb 和 ~/.claude/skills/workbuddy-api
wb doctor          # 健康自检
wb tasks           # 签到 / 做任务总览
```

完整命令见 [`workbuddy-api/README.md`](workbuddy-api/README.md) 和 [`workbuddy-api/skills/workbuddy-api/references/commands.md`](workbuddy-api/skills/workbuddy-api/references/commands.md)。

## 目录结构

| 路径 | 说明 |
|---|---|
| `workbuddy-native/` | 原生后端：`workbuddy` 控制脚本、`bootstrap.sh`、`app/` 面板源码与构建产物、`bin/workbuddy2api`（arm64 二进制）、`data/` 模板 |
| `workbuddy-claude-setup/` | 状态栏安装脚本 `install.sh`、`configure.py`、`PROMPT.md`、`skill/SKILL.md` |
| `cc-cost-statusline/` | 状态栏独立包：`cc-cost-statusline.py`、README、skill、安装/卸载脚本 |
| `workbuddy-api/` | `wb` CLI + `workbuddy-api` agent skill：`cli/wb`、`skills/workbuddy-api/`、`install.sh`、README |

## 常用命令

```bash
cd workbuddy-native
./workbuddy start | stop | restart | status
./workbuddy logs manager|upstream|chat
./workbuddy install-agent   # 可选：登录时自动启动
```

更多说明见各子目录 README。Intel Mac 需要用 Go 源码重建 `bin/workbuddy2api`（见 `workbuddy-native/README.md`）。
