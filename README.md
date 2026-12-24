# workbuddy 轻量原生网关 + Claude 桌面端费用状态栏 + `wb` CLI

一套在 macOS 上把 **workbuddy 网关（原生，无 Docker / 无虚拟机）** 接到 **Claude 桌面端** 的完整方案：
`workbuddy-native/`（面板 + 上游网关）、`workbuddy-api/`（`wb` CLI + `/wb-model` 换模型 + agent skill）、`cc-cost-statusline/`（Claude 桌面端输入框上方的费用状态栏）。

> **把本仓库交给别的 agent 帮你从零装好、配好、教会你怎么用？**
> 让 agent 先读 [`AGENTS.md`](AGENTS.md)（产品说明书：架构、环境要求与下载地址、安装、配置、使用闭环、排障）—— 完整闭环：检查 Claude / cc-switch / Python 装没装（缺了给下载地址并征求同意帮你装）→ 部署后端 → 登录账号建 API Key → 把 Claude 接到网关（cc-switch 或直连二选一）→ 教你日常怎么换模型、看余额、排查故障。

> 仓库中不包含任何账号登录态、API Key、管理员密码或请求数据库；首次运行后通过浏览器登录添加账号并生成 API Key。

## 快速开始

要求：macOS（Apple Silicon 直接用仓库内置二进制；Intel 用 Go 源码构建）、Python 3.11+（推荐 `brew install python@3.12`）、Claude 桌面端；cc-switch 可选。

**克隆到非桌面目录**（如 `~/workbuddy-claude-setup`；放 `~/Desktop` 会导致状态栏读不到数据库）：

```bash
git clone https://github.com/oldtommmy/workbuddy-claude-setup.git ~/workbuddy-claude-setup -b add-workbuddy-api
cd ~/workbuddy-claude-setup

bash workbuddy-api/install.sh      # 安装 wb、wb-model、/wb-model 斜杠命令、workbuddy-api skill，并记录后端目录
cd workbuddy-native
./bootstrap.sh                     # 创建 .venv、安装依赖、生成 data/workbuddy2api/config.json（随机 API Key）、链接任务脚本、按需编译二进制
./workbuddy start                  # 启动上游 :7863 + 面板 :7864（之后可用 wb service start）
wb login --password "$(cat data/manager/initial-admin-password.txt)"
wb env                             # 环境自检：Claude / cc-switch / Python / 后端 / 登录
```

1. 添加账号：`wb accounts login`（打印登录链接并自动打开浏览器；国际版：`wb accounts login --realm global --region HK`，地区必填）。
2. 建 API Key：`wb keys create claude`（`wbk_...` 明文只显示一次）。
3. 把 Claude 接到网关（二选一，详见 [`AGENTS.md`](AGENTS.md) 第 4 节）：
   - **cc-switch**：添加 Claude 供应商 `workbuddy`，请求地址 `http://127.0.0.1:7864`（**不要带 `/v1`**），API Key 填 `wbk_...`；模型 Sonnet → `deepseek-v4.1-flash[1m]`、Opus → `kimi-k3.1-pro[1m]`、Haiku → `deepseek-v4.1-flash`；启用并开启本地代理。
   - **直连**：在 `~/.claude/settings.json` 的 `env` 里写 `ANTHROPIC_BASE_URL=http://127.0.0.1:7864`、`ANTHROPIC_AUTH_TOKEN=<wbk_...>` 和各档位模型名。
4. 在 Claude 里输入 `/wb-model` 弹出点选菜单换模型（或终端运行 `wb-model` 进方向键交互菜单）——**不用再动 cc-switch**，网关层改写模型映射。
5. （可选）装状态栏：

   ```bash
   cd ~/workbuddy-claude-setup/cc-cost-statusline
   bash install.sh       # sudo install 到 /usr/local/bin/cc-cost-statusline（需要管理员密码）
   python3 configure.py  # 写入 Claude 桌面端顶层 sessionStatusLine 配置
   ```

   重启 Claude Desktop 后生效。状态栏显示：`Deepseek-V4.1-Flash │ 今日 ¥费用 │ 本轮 ¥费用 │ 缓存命中 98% │ 积分 国内 X · 国际 Y`（`今日` 是本会话今日、`本轮` 是最近一次提问之后；没登录国际版账号时自动隐藏 `· 国际 Y`；不带 `~`，不显示「会话」段）。数据库默认自动找 `~/workbuddy-claude-setup/workbuddy-native/data/manager/manager.db`，其它位置在 `~/.claude/cc-cost-statusline.json` 里配 `wb_db`（不要指向 `~/Desktop`）。

完整图文教程见 [`workbuddy-claude-setup/PROMPT.md`](workbuddy-claude-setup/PROMPT.md)，状态栏细节见 [`cc-cost-statusline/README.md`](cc-cost-statusline/README.md)。

## workbuddy-api（`wb` CLI + agent skill + `/wb-model`）

`workbuddy-api/` 把本机 workbuddy-manager 的管理 API 封装成命令行 `wb` 和 Claude skill `workbuddy-api`，用于排查问题、免 GUI 配置和做签到 / 任务。只依赖 Python 3 标准库。

```bash
cd workbuddy-api
bash install.sh    # 符号链接 ~/.local/bin/wb、wb-model、~/.claude/commands/wb-model.md、~/.claude/skills/workbuddy-api
wb env             # 环境自检（macOS / Python / Claude / cc-switch / 后端 / 面板 / 登录；--json 给 agent）
wb doctor          # 健康自检
wb status          # 一屏总览
wb accounts login  # 添加账号（给链接并打开浏览器；--realm global --region HK 国际版）
wb switch status   # 当前走国内版还是国际版账号、各槽位实际调用哪个模型
wb-model           # 交互式二级菜单换模型（Claude 里用 /wb-model 点选，参数一致）
wb tasks           # 签到 / 做任务总览
```

完整命令见 [`workbuddy-api/README.md`](workbuddy-api/README.md) 和 [`workbuddy-api/skills/workbuddy-api/references/commands.md`](workbuddy-api/skills/workbuddy-api/references/commands.md)。

## 目录结构

| 路径 | 说明 |
|---|---|
| `AGENTS.md` | 交给 agent 的闭环 SOP：环境检查 → 帮装缺失软件 → 部署后端与 `wb` → 接 Claude（cc-switch / 直连）→ 教用户日常使用与排查 |
| `workbuddy-native/` | 原生后端：`workbuddy` 控制脚本、`bootstrap.sh`、`app/` 面板源码与 `app/upstream` Go 源码、`bin/workbuddy2api`（arm64 二进制）、`data/` 模板 |
| `workbuddy-api/` | `wb` CLI + `wb-model` + `/wb-model` 斜杠命令 + `workbuddy-api` agent skill |
| `cc-cost-statusline/` | 状态栏独立包：`cc-cost-statusline.py`、`install.sh`、`configure.py`、`uninstall.sh`、`README.md`、`skill/` |
| `workbuddy-claude-setup/` | 早期状态栏安装脚本与完整图文教程 `PROMPT.md`（保留兼容） |

## 常用命令

```bash
cd workbuddy-native
./workbuddy start | stop | restart | status
./workbuddy logs manager|upstream|chat
./workbuddy install-agent   # 可选：登录时自动启动

wb service status           # 同上（通过 wb 调 workbuddy 脚本）
wb switch status            # 当前模式与实际调用的模型
wb-model                    # 交互菜单换模型；或 Claude 里 /wb-model
wb accounts / wb keys / wb tasks / wb doctor / wb logs requests
```

更多说明见各子目录 README 与 [`AGENTS.md`](AGENTS.md)。Intel Mac 上 `bootstrap.sh` 会自动用 Go 重建 `bin/workbuddy2api`（需 `brew install go`）。
