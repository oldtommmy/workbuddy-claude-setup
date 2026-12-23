# 任务：在新 Mac 上从零配好 wb-api 轻量原生网关 + CC Switch + Claude Desktop + 费用状态栏

你是一名在这台 macOS 上工作的 agent。本压缩包不包含 Claude Desktop、CC Switch 等可下载的 App，也不包含任何账号凭据；请按下述步骤**检查并下载安装缺失的软件、配置、验证**。需要真人操作的只有：输入 sudo 密码、在面板扫码授权 workbuddy 账号、登录 Claude 账号、在 CC Switch 里确认授权/登录（如有）。

## 包结构

```
workbuddy-claude-setup/        教程、状态栏安装/配置脚本、桌面启动器安装脚本、skill
cc-cost-statusline/            状态栏独立包（脚本 + README + skill + 安装脚本）
workbuddy-native/              wb-api 原生后端（无 Docker / 无 VM，不含账号数据）
  ├── workbuddy                控制脚本：start / stop / restart / status / logs / open
  ├── bootstrap.sh             创建 .venv、装依赖、生成随机 api_key 的 data/workbuddy2api/config.json
  ├── .env                     原生模式环境变量（$ROOT 相对解析）
  ├── app/                     官方 release v2.12.8 面板源码 + 已构建 web/out + upstream 源码
  ├── bin/workbuddy2api        Apple Silicon 原生二进制（Go 编译）
  └── data/                    运行后生成数据（仓库只带 config.example.json 与 start/stop 脚本）
wb-api.app                     桌面一键启动器（可选）
launcher/                      启动器 Swift 源码与 build.sh
```

## 0. 检查环境，缺失的软件按需安装

先检查（不要跳过检查重复安装）：

```bash
sw_vers
uname -m                                  # 期望 arm64（Apple Silicon）
command -v brew || echo "NO_BREW"
ls -d "/Applications/Claude.app" 2>/dev/null || echo "NO_CLAUDE"
ls -d "/Applications/CC Switch.app" 2>/dev/null || echo "NO_CC_SWITCH"
ls -d "/Applications/Claude Code.app" 2>/dev/null || command -v claude || echo "NO_CLAUDE_CODE_CLI"
command -v python3.12 || command -v python3
```

按下面对应处理：

### 0.1 Homebrew（没有就装）

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
# Apple Silicon 需要让当前 shell 找到 brew：
eval "$(/opt/homebrew/bin/brew shellenv)"
# Intel 用：eval "$(/usr/local/bin/brew shellenv)"
```

### 0.2 Python 3.11+

```bash
brew install python@3.12
```

### 0.3 Claude Desktop（没有就下载安装）

优先 Homebrew（官方 cask）：

```bash
brew install --cask claude
```

或手动下载官方安装包：https://claude.com/download （下载 macOS Universal DMG，拖入 Applications）。

**教用户登录 Claude Desktop：**

1. 打开 `/Applications/Claude.app`。
2. 在登录页选择 Log in / Sign in，使用用户的 Claude 账号（邮箱、Google 或组织 SSO）登录；按页面提示完成邮箱/验证码验证。
3. 登录后进入主界面；如使用 Claude Desktop 的 Code 功能，切到 Code 标签页（本状态栏就是显示在 Code 输入框上方）。
4. 若用户走的是官方 Claude 订阅并需要在 CC Switch 里用官方供应商：在 CC Switch 切到 `Claude Official`，完全退出并重开 Claude，再按 Claude 的 OAuth/登录页面完成授权；如果使用我们配置的 workbuddy 自定义供应商，Claude Desktop 仍需先完成上面的账号登录以打开应用，模型请求则经 CC Switch 转发到 workbuddy。

### 0.4 CC Switch（没有就下载安装）

优先 Homebrew：

```bash
brew install --cask cc-switch
```

或手动下载（Universal，已签名/公证）：
https://github.com/farion1231/cc-switch/releases （选 `CC-Switch-v*-macOS.dmg`，拖入 Applications）。

**CC Switch 首次启动与登录说明：**

- 打开 `/Applications/CC Switch.app`。CC Switch 本身**不需要注册账号**；它会自动导入已有的 Claude Code / Claude Desktop 配置，并内置 `Claude Official` 等供应商。
- 需要为每个工具（Claude Code / Claude Desktop）单独添加供应商并启用；自定义供应商直接把 API Key 填进去即可，无需 OAuth 登录。
- 如果用户要使用官方订阅账号：在侧栏 `Accounts` 管理 Claude/ChatGPT 等登录，或切到 `Claude Official` 后在 Claude 里完成 OAuth 登录。
- 使用自定义供应商 + Routing 时保持 CC Switch 运行（尤其是 Claude Desktop，退出 CC Switch 会断开本地路由）。

### 0.5 Claude Code CLI（可选，只在终端用 Claude Code 时需要）

```bash
brew install --cask claude-code
```

## 1. 放置位置（重要）

**不要解压到 `~/Desktop` 下**：Claude 桌面端启动的状态栏子进程受 macOS 权限限制，读不到桌面目录下的 SQLite（会报 `authorization denied`，状态栏会缺积分/余额）。

```bash
mkdir -p ~/workbuddy-claude-setup
# 把整个压缩包解压到 ~/workbuddy-claude-setup/（或 git clone 到该目录）
# 下文假设：
#   ~/workbuddy-claude-setup/workbuddy-native
#   ~/workbuddy-claude-setup/workbuddy-claude-setup
#   ~/workbuddy-claude-setup/cc-cost-statusline
```

## 2. 启动 wb-api 原生后端并登录面板

```bash
cd ~/workbuddy-claude-setup/workbuddy-native
./bootstrap.sh          # 创建 .venv、安装依赖、生成 data/workbuddy2api/config.json（随机 api_key）
./workbuddy start       # 启动上游 :7863 + 面板 :7864
./workbuddy status      # 面板/上游运行中、健康 200；首次账号数为 0
```

健康检查：

```bash
curl -s -o /dev/null -w 'manager:%{http_code}\n' http://127.0.0.1:7864/healthz   # 期望 200
curl -s -o /dev/null -w 'upstream:%{http_code}\n' http://127.0.0.1:7863/healthz  # 401 也正常（无鉴权）
```

**面板登录 + 添加账号 + 创建 API Key：**

1. 浏览器打开 `http://127.0.0.1:7864`。
2. 用户名 `admin`，初始密码在 `~/workbuddy-claude-setup/workbuddy-native/data/manager/initial-admin-password.txt`（首次启动自动生成）。登录后建议在「设置 → 管理用户」改密码。
3. 打开面板「账号」页 → 添加账号 → 用微信/QQ 扫码授权；完成后 `./workbuddy status` 的账号数应 ≥ 1。
4. 打开「API Key」页新建 key（名称随意，如 `cc`），复制得到的 `wbk_...`。
   也可以用命令创建（先登录拿 cookie）：

```bash
PW=$(cat ~/workbuddy-claude-setup/workbuddy-native/data/manager/initial-admin-password.txt)
curl -s -c /tmp/wbm.cookie -H 'Content-Type: application/json' \
  -d "{\"username\":\"admin\",\"password\":\"$PW\"}" http://127.0.0.1:7864/api/login
curl -s -b /tmp/wbm.cookie http://127.0.0.1:7864/api/upstream/status   # 期望 "connected":true
curl -s -b /tmp/wbm.cookie http://127.0.0.1:7864/api/accounts         # 扫码后 total >= 1
curl -s -b /tmp/wbm.cookie -H 'Content-Type: application/json' \
  -d '{"name":"cc"}' http://127.0.0.1:7864/api/keys                    # 返回 {"key":"wbk_..."}
```

5. 验证网关（把 `wbk_...` 换成面板创建的 key）：

```bash
curl -s http://127.0.0.1:7864/v1/messages \
  -H "Authorization: Bearer wbk_..." \
  -H "anthropic-version: 2023-06-01" \
  -H "Content-Type: application/json" \
  -d '{"model":"deepseek-v4.1-flash","max_tokens":4,"messages":[{"role":"user","content":"hi"}]}'
# 期望 HTTP 200 和 JSON 响应
```

常用命令：`./workbuddy stop | restart | status | logs manager|upstream|chat | open`；可选 `./workbuddy install-agent` 登录自启。

## 3. 配置 CC Switch，让 Claude 走 wb-api

打开 `/Applications/CC Switch.app`（如果尚未安装见第 0.4 步）。

### 3.1 添加 workbuddy 供应商

1. 在 CC Switch 侧栏选中要用的工具：`Claude Code` 和/或 `Claude Desktop`（两个都需要就各配一次）。
2. 点右上角 `+`（Add Provider）→ 选择自定义配置（Create Custom / Custom）。
3. 填写：
   - 名称：`workbuddy`
   - API 地址 / Base URL：`http://127.0.0.1:7864`（**不要带 `/v1`**；cc-switch 会自己拼 `/v1/messages`，带 `/v1` 会变成 `/v1/v1/messages` 返回 405）
   - API Key：第 2 步创建的 `wbk_...`
   - 上游格式（Upstream Format / Advanced Options）：保持 **Anthropic Messages（原生）**，不要选 Chat Completions / Responses / Gemini
   - 模型映射（Model Mapping，尤其 Claude Desktop 需要）：
     - Sonnet → `deepseek-v4.1-flash`
     - Opus → `kimi-k3.1-pro`
     - Haiku → `deepseek-v4.1-flash`
   - 如果实际模型名报 503 `model service info not found`：模型名必须**全小写连字符**，不要用大写或自行加后缀；以面板/上游当前可用模型为准。
4. 保存后选中 `workbuddy`，点击 `Enable`（启用）。

### 3.2 开启本地代理（Routing）

- 在该工具的 `Direct` / `Routing` 标签里切到 **Routing**，点击 **Start routing**；本地代理地址默认 `http://127.0.0.1:15721`。
- CC Switch 会把 Claude 的配置改为本地代理地址 + 占位 Key（`PROXY_MANAGED`）；真实 API Key 和模型映射保存在 CC Switch 自身。
- **Claude Desktop 使用 Routing 时必须保持 CC Switch 常驻**；切换后要**完全退出并重新打开 Claude Desktop**（⌘Q 后重开）。
- Claude Code 切换供应商后不需要重启，后续请求立即生效。
- 如界面文字与本教程略有版本差异，以 CC Switch 当前界面为准；核心是：自定义供应商 + Anthropic 原生格式 + 开启 Routing/启用。

### 3.3 验证 Claude 走通

1. 确保 `./workbuddy status` 上下游运行。
2. 在 Claude Desktop（或 Claude Code）切到 Sonnet 发一条消息。
3. 检查 CC Switch 请求日志或 `~/.cc-switch/cc-switch.db`：

```bash
python3 - <<'PY'
import sqlite3, os
p = os.path.expanduser("~/.cc-switch/cc-switch.db")
con = sqlite3.connect(p)
print(con.execute("SELECT created_at, request_model, model, status_code FROM proxy_request_logs ORDER BY created_at DESC LIMIT 3").fetchall())
PY
```

   `status_code` 应为 200，`model` 应为 `deepseek-v4.1-flash` 或 `kimi-k3.1-pro`。
4. 在面板日志确认能看到对应请求（`./workbuddy logs manager` 或面板请求记录）。

## 4. 安装状态栏（Claude Desktop 输入框上方）

状态栏显示：`实际模型 │ 会话 ¥费用 · 积分 │ 今日 ¥费用 · 积分 │ 余 积分`（带 ANSI 颜色，一行）。有新 workbuddy 请求时会自动调用本机 manager 拉取腾讯实时积分；新对话在产生第一条请求前输出空行（不显示）。

1. 安装程序（需要用户在终端输入一次 sudo 密码；Claude 不能自己跑 sudo）：

```bash
cd ~/workbuddy-claude-setup/workbuddy-claude-setup
bash install.sh        # sudo install -m 755 -o root -g wheel cc-cost-statusline.py /usr/local/bin/cc-cost-statusline
```

2. 写入 Claude Desktop 配置（顶层键 `sessionStatusLine`，**绝不能放在 `appearance` 下**）：

```bash
python3 configure.py  # 自动备份并写入 configLibrary 的当前 appliedId 配置
```

3. 写数据源配置 `~/.claude/cc-cost-statusline.json`（把路径改成实际 workbuddy-native 路径；如果面板管理员改过密码，再加 `"manager_password": "..."`）：

```bash
python3 - <<'PY'
import json, os
cfg = {
    "wb_db": os.path.expanduser("~/workbuddy-claude-setup/workbuddy-native/data/manager/manager.db"),
    "usd_cny": 7.1,
    "manager_url": "http://127.0.0.1:7864"
}
p = os.path.expanduser("~/.claude/cc-cost-statusline.json")
os.makedirs(os.path.dirname(p), exist_ok=True)
json.dump(cfg, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("已写入", p, cfg)
PY
```

   - `wb_db` 必须在非 `~/Desktop` 路径下。
   - `manager_url` 默认 `http://127.0.0.1:7864`；`usd_cny` 默认 7.1；`manager_password` 不写时读取 `initial-admin-password.txt`。

4. 完全退出并重启 Claude Desktop。之后在「会话打开 / 一轮结束 / 聚焦 / 切换模型」时状态栏会自动刷新。

5. 验证：

```bash
tail -5 ~/.claude/cc-cost-statusline.last
# 手动测试（把 local_xxx 换成实际会话 id；或直接看 Claude 里显示）
echo '{"session_id":"local_xxx","model":{"id":"claude-sonnet-5","display_name":"Sonnet 5"}}' \
  | /usr/local/bin/cc-cost-statusline | cat -v
```

正常应看到类似：

```
deepseek-v4.1-flash │ 会话 ¥4.28 · 222 积分 │ 今日 ¥4.28 · 222 积分 │ 余 1587 积分
```

## 5. 可选：桌面一键启动器 wb-api.app

包内带了一个可选的桌面启动器（双击会执行 `workbuddy start` 并打开面板，失败会弹窗）。安装：

```bash
cd ~/workbuddy-claude-setup/workbuddy-claude-setup
bash install-launcher.sh
```

它会把 `wb-api.app` 复制到桌面，并把 workbuddy-native 路径写入 `~/.config/wb-api/root`。Intel Mac 或需要重编时：`bash ~/workbuddy-claude-setup/launcher/build.sh`。

## 6. 验收清单

- [ ] `./workbuddy status`：面板 200、上游 200；扫码后账号数 ≥ 1
- [ ] 面板 API：`/api/upstream/status` 含 `"connected": true`；`/api/keys` 能生成 `wbk_...`
- [ ] CC Switch 中 `workbuddy` 供应商已启用并开启 Routing；`127.0.0.1:15721` 在监听（`lsof -nP -iTCP:15721 -sTCP:LISTEN`）
- [ ] Claude Desktop 已登录，Code 输入框发消息后 `proxy_request_logs` 最新行 `status_code=200`
- [ ] Claude 输入框上方出现状态栏，显示实际模型（如 `deepseek-v4.1-flash`）、会话/今日 ¥ 与积分、余额
- [ ] 产生新的 workbuddy 请求后，状态栏余额积分自动更新；新对话未发消息时不显示
- [ ] 重启 Claude 后状态栏仍在；`~/.claude/cc-cost-statusline.last` 无 `ERR`

## 7. 常见问题

| 现象 | 处理 |
|---|---|
| 状态栏缺积分/余额，`.last` 里 `ERR wb:...authorization denied` | `wb_db` 指向了 `~/Desktop`；把项目挪到 `~/` 下或改 `wb_db` 路径 |
| 状态栏只显示 ¥ 没有积分 | manager 没启动（`./workbuddy status`）或 `wb_db` 路径错 |
| Claude 请求 405 | CC Switch 里 Base URL 带了 `/v1`，去掉 |
| 上游 503 `model service info not found` | 模型名必须全小写、当前可用；用面板/上游返回的模型名，不要自行加后缀 |
| `:7863/healthz` 401 | 正常：上游健康检查无 API Key 会 401；以面板 `/api/upstream/status` 的 `connected:true` 为准 |
| Claude Desktop 用不了/连不上 | 确认 CC Switch 还开着（Routing 模式不能退出）；完全退出并重开 Claude Desktop |
| 状态栏余额一直不更新 | 确认 manager 运行；若改过管理员密码，在 `~/.claude/cc-cost-statusline.json` 加 `manager_password`，并删除 `~/.claude/cc-cost-statusline.cookie` 后重试 |
| 新对话不显示状态栏 | 预期行为：第一条请求产生后才会显示 |
| `bootstrap.sh` 装依赖失败 | 确认 Python 3.11+ 和网络/PyPI；必要时 `export https_proxy=...` 后重试 |
| 端口占用 | `lsof -nP -iTCP:7864 -sTCP:LISTEN`，先 `./workbuddy stop` |

## 8. 安全与清理

- 运行后生成的 `workbuddy-native/data/manager/`（含 `manager.db`、`users.json`、`initial-admin-password.txt`）、`workbuddy-native/data/workbuddy2api/auths/`、`workbuddy-native/data/workbuddy2api/config.json`（含随机 API Key）都是本地私密数据，**不要提交到 git 或发给别人**；包内 `.gitignore` 已忽略这些路径。
- 状态栏生成的 `~/.claude/cc-cost-statusline.cookie`、`~/.claude/cc-cost-statusline.balance.json` 也不要分享。
- 本项目不内置 Claude Desktop / CC Switch，请只从官方渠道下载（brew cask 或上面的官方链接）。

最后向用户汇报：已安装的软件版本、面板地址、CC Switch 供应商与 Routing 状态、Claude 登录情况、状态栏实测输出（打码 key/password）以及验收项是否全部通过。
