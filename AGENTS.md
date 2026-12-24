# workbuddy-claude-setup 产品说明书（AGENTS.md）

> 给 agent 的安装、配置与使用手册（Claude Code / Codex / 其它）：读这一份就能独立帮用户从零装好、配好、跑通，并教会用户日常使用。用户是中文用户时用中文沟通；命令都可直接复制执行。

## 产品是什么

把 **workbuddy 的模型额度** 接到 **Claude 桌面端** 的本机方案（macOS，原生无 Docker / 无虚拟机）。装好后 Claude 桌面端照常聊天，请求经本机网关转发到 workbuddy 账号池；`/wb-model` 一键切换实际调用的模型（不用改 cc-switch / Claude 设置）；`wb` CLI 负责排查与配置；可选状态栏显示模型、今日 / 本轮费用、缓存命中率和积分余额。

### 架构与数据流

```
Claude 桌面端 ─▶ cc-switch 本地代理 :15721 ─▶ workbuddy-manager 网关 :7864 ─▶ workbuddy2api 上游 :7863 ─▶ workbuddy 账号池（国内版 / 国际版）
   （不装 cc-switch 时直连 :7864）           │ 模型映射（/wb-model 改写这里）       │
                                           ├─ manager.db：请求日志 / 真实扣费 / 积分快照
                                           └─ data/workbuddy2api/auths：账号凭证
                     wb CLI / 状态栏：只读 manager.db + 面板 API
```

### 组件

| 组件 | 作用 | 必需 |
|---|---|---|
| `workbuddy-native/` | 后端：面板 `:7864` + 上游 `:7863`；`bootstrap.sh`、`workbuddy` 控制脚本 | 必需 |
| `workbuddy-api/` | `wb` CLI、`/wb-model`（+ 终端 `wb-model` 交互菜单）、`workbuddy-api` skill | 必需（agent 的主力工具） |
| `cc-cost-statusline/` | Claude 桌面端输入框上方状态栏 | 可选 |
| Claude 桌面端（外部） | 用户聊天的客户端 | 必需 |
| cc-switch（外部） | 多供应商管理 + 本地代理；不装可直连 `:7864` | 可选 |
| Go（外部） | 仅 Intel Mac 重建上游二进制时需要 | 按需 |

### 环境要求与下载地址

| 依赖 | 要求 | 缺了怎么办（先征得用户同意再装） |
|---|---|---|
| macOS | 必需 | 其它系统只能远程用 `wb --url` |
| Python | ≥ 3.11 | `brew install python@3.12` · https://www.python.org/downloads/ |
| Claude 桌面端 | 必需 | `brew install --cask claude` · https://claude.com/download |
| Claude Code CLI | 可选（桌面端已内置） | `npm install -g @anthropic-ai/claude-code` · https://docs.anthropic.com/en/docs/claude-code/setup |
| cc-switch | 可选 | `brew install --cask cc-switch` · https://github.com/farion1231/cc-switch/releases/latest |
| Homebrew | 装上面东西时用 | https://brew.sh |
| Go | Intel Mac 重建二进制时 | `brew install go` |

`wb env` 会逐项只读检查并给出 `fix` / `download`（见第 1 节）。

### 阅读顺序（首次安装请按序执行）

0 红线 → 1 环境自检 → 2 部署后端 + 安装 `wb` → 3 登录账号 + 建 API Key → 4 接 Claude（cc-switch 或直连）→ 5 教用户日常闭环 → 6 可选状态栏 → 7 验收清单 → 8 FAQ → 9 仓库结构

本分支：`add-workbuddy-api`（在 `main` 基础上增加了 `workbuddy-api/`、`workbuddy-native/`、`cc-cost-statusline/`）。克隆到非桌面目录：

```bash
git clone https://github.com/oldtommmy/workbuddy-claude-setup.git ~/workbuddy-claude-setup -b add-workbuddy-api
```

---

## 0. 红线（先读，任何步骤都不要违反）

1. **只读优先**：先跑检查命令（`wb env` / `wb status`），再动手。
2. **安装软件 / 改系统设置 / 需要 `sudo` 的操作，必须先征得用户同意**，并给出官方下载地址或安装命令。
   不要静默 `brew install`、不要卡在 `sudo` 密码提示上（先 `sudo -n true` 探测；无免密 sudo 时把命令交给用户自己执行）。
3. **永远不要把敏感信息写进聊天回复、日志或提交**：`wbk_...` API Key、管理员密码、cookie、账号凭证。
   - `wb keys create` 的明文只显示一次：要么直接写到目标配置文件（0600），要么让用户在面板 / cc-switch GUI 里自己创建并粘贴。
   - 不要 `cat initial-admin-password.txt` 把密码贴到聊天里；用 `wb login --password "$(cat ...)"` 在一条命令里完成。
4. **不要手改** `~/.cc-switch/cc-switch.db`、`~/.cc-switch/*`、`manager.db`、账号 JSON 文件。
   改 cc-switch 走它的 GUI（或告诉用户点什么）；改 workbuddy 走 `wb` / `wb api`。
5. 有副作用的写操作（重启、删除账号、删 key、强制冷却、`tasks run full` 等）**先解释影响、征得同意**再加 `--yes`。
6. **克隆 / 存放目录不要放在 `~/Desktop`、`~/Documents`、`~/Downloads`**：macOS TCC 会让 Claude 桌面端的状态栏子进程读不到那里的 SQLite 数据库。
   推荐 `~/workbuddy-claude-setup`（克隆命令见开头）。
7. 本仓库**不包含任何账号凭证、密钥、密码或数据库**；首次运行后由用户扫码登录并生成。

---

## 1. 第一步：环境自检（永远先做）

如果 `wb` 已安装（`~/.local/bin/wb` 存在或 `command -v wb` 有输出）：

```bash
wb env            # 给人看的清单；核心项有缺失时退出码 1
wb env --json     # 给 agent 解析
```

还没安装 `workbuddy-api` 时，直接用仓库里的脚本（纯 Python 标准库，无需安装）：

```bash
python3 <仓库>/workbuddy-api/cli/wb env --json
```

### 1.1 `wb env --json` 返回结构

```jsonc
{
  "ok": true,                       // 核心项是否全部就绪
  "native_dir": "/Users/xxx/workbuddy-claude-setup/workbuddy-native",
  "platform": {"os": "darwin", "arch": "arm64"},
  "claude_app": "/Applications/Claude.app" | null,
  "cc_switch_app": "/Applications/CC Switch.app" | null,
  "cc_switch_installed": true,
  "download_urls": {
    "claude_desktop": "https://claude.com/download",
    "claude_code": "https://docs.anthropic.com/en/docs/claude-code/setup",
    "cc_switch": "https://github.com/farion1231/cc-switch/releases/latest"
  },
  "checks": [
    // key / label / ok / level / detail / fix / download
    {"key": "claude_app", "level": "client", "ok": false, "detail": "未在 /Applications 找到 Claude.app",
     "fix": "brew install --cask claude", "download": "https://claude.com/download"}
  ],
  "notes": ["本命令只读、绝不自动安装；安装软件前必须先征得用户同意。", "..."]
}
```

**只读**：`wb env` 不会安装任何东西、不会改配置。`level` 含义：

| level | 含义 |
|---|---|
| `core` / `core_go` / `core_auth`（默认） | 决定 `ok` 与退出码；缺了后端跑不起来，按 `fix` 修 |
| `client` | 用户侧 Claude 桌面端（缺了就引导安装） |
| `optional` | cc-switch、Claude Code CLI、任务脚本链接等可选项；缺了也能跑，缺的话问用户要不要装 |

### 1.2 逐项怎么处理

| check.key | 缺失时对用户说什么 / 做什么 |
|---|---|
| `macos` | 本套后端脚本只支持 macOS。其它系统：让用户自己部署面板 + 上游，然后 `wb --url http://...` 远程用 |
| `python3.11` | 需要 Python ≥ 3.11（后端面板依赖）。问用户是否同意 `brew install python@3.12`，或从 https://www.python.org/downloads/ 下载 |
| `claude_app` | **Claude 桌面端**（本方案的主角）。缺了：告诉用户「还没装 Claude 桌面端」，给出下载地址 https://claude.com/download 或安装命令 `brew install --cask claude`（需用户同意），装好后继续 |
| `claude_code_cli` | 可选；Claude 桌面端已内置。想用终端版 `claude` 才需要：`npm install -g @anthropic-ai/claude-code`（https://docs.anthropic.com/en/docs/claude-code/setup） |
| `cc_switch` | **cc-switch**（开源的多供应商切换器，Claude 供应商管理 + 本地代理）。缺了：告诉用户这是可选组件——① 想装：下载 https://github.com/farion1231/cc-switch/releases/latest （macOS 选 `CC-Switch-v*-macOS.dmg`）或 `brew install --cask cc-switch`（需同意）；② 不想装也可以，用第 4 节「路 B：直连 `~/.claude/settings.json`」照样跑通。建议装上，用户切其它供应商/多号时更省事 |
| `brew` | Homebrew（https://brew.sh）。仅在需要用它安装上面的东西时提示 |
| `native_dir` | 没找到 `workbuddy-native/workbuddy`。克隆完整仓库（含 `workbuddy-native/`）到非桌面目录，或在 `~/.config/workbuddy/config.json` 里设 `workbuddy_dir`（或 `workbuddy-api/install.sh --native <dir>`），或 `export WB_NATIVE_DIR=...` |
| `bin_upstream` | 上游二进制缺失或架构与当前 Mac 不匹配（仓库内置的是 Apple Silicon arm64）。重新跑 `workbuddy-native/bootstrap.sh` 会自动用 Go 重建（需要 `go`：`brew install go`）；或按 `fix` 里的 `go build` 命令手动建 |
| `bootstrap` | 后端依赖 `.venv` / `config.json` 还没生成：`cd <native_dir> && ./bootstrap.sh`（幂等，可重复跑） |
| `task_scripts` | `data/workbuddy2api/scripts` → `app/upstream/scripts` 的符号链接（`wb tasks run` 用）；重跑 `bootstrap.sh` 即可 |
| `panel` | 面板 `:7864` 没起：`wb service start` 或 `(cd <native_dir> && ./workbuddy start)` |
| `auth` | `wb` 还没登录管理员：`wb login --password "$(cat <native_dir>/data/manager/initial-admin-password.txt)"`（首次 `./workbuddy start` 后才会生成该文件） |

**给用户的缺失提示模板**（按实际缺失项裁剪）：

> 我检查了你的电脑：已装 ✅ Claude 桌面端；缺少 ❌ cc-switch（可选的多供应商切换工具）。要不要我帮你装？可以用 Homebrew 一条命令 `brew install --cask cc-switch`，或去 GitHub 下载 DMG：https://github.com/farion1231/cc-switch/releases/latest 。如果不想装，也可以跳过它直接连 workbuddy。

用户同意后再执行安装；不同意就跳过（cc-switch 是 `optional`，不影响核心闭环）。

---

## 2. 部署 workbuddy 后端 + 安装 `wb`（workbuddy-api）

假设仓库在 `<repo>`（推荐 `~/workbuddy-claude-setup`），`<native>` = `<repo>/workbuddy-native`。

```bash
# ① 安装 wb CLI、wb-model、/wb-model 斜杠命令、workbuddy-api skill（都是 ~ 下的符号链接，幂等）
bash <repo>/workbuddy-api/install.sh
#    会自动把 <native> 的路径写进 ~/.config/workbuddy/config.json 的 workbuddy_dir
#    如果后端目录不在默认位置：bash <repo>/workbuddy-api/install.sh --native /path/to/workbuddy-native

# ② 后端依赖：创建 .venv、装面板依赖、生成 data/workbuddy2api/config.json（随机 api_key, 0600）、
#    链接做任务脚本、按需用 Go 编译 workbuddy2api 二进制（幂等）
cd <native> && ./bootstrap.sh

# ③ 启动：上游 :7863 + 面板 :7864（之后也可用 wb service start）
./workbuddy start          # 或 wb service start
./workbuddy status         # 或 wb service status
#    可选：登录自启 ./workbuddy install-agent（先征得用户同意）

# ④ 首次登录管理员（初始密码文件由首次启动自动生成；不要回显密码）
wb login --password "$(cat <native>/data/manager/initial-admin-password.txt)"

# ⑤ 自检
wb env                     # 核心项应全部 [OK ]
wb doctor                  # 逐项健康检查
```

说明：
- 面板地址 `http://127.0.0.1:7864`，管理员 `admin`；密码文件 `<native>/data/manager/initial-admin-password.txt`（告诉用户位置，不要贴内容）。登录后凭据保存在 `~/.config/workbuddy/config.json`（0600）。
- `wb` 退出码：`0` 成功 · `1` 失败 · `2` 用法 · `3` 面板连不上（→ `wb service start`）。
- `wb service start|stop|restart|status` 和 `./workbuddy start|stop|restart|status|logs` 等价，`wb` 会按 `workbuddy_dir` 自动找到后端目录。
- 面板网页 `http://127.0.0.1:7864` 是给用户看图表 / 扫码登录 / playground 的；日常配置和排查用 `wb` 即可，不必开网页。

---

## 3. 添加 workbuddy 账号 + 创建 API Key

### 3.1 登录账号（浏览器扫码）

```bash
wb accounts login                    # 国内版账号（默认）：打印登录链接并自动用默认浏览器打开
wb accounts login --realm global --region HK   # 国际版新账号（地区必填！）
```

- 执行前告诉用户：「会打开一个 workbuddy 登录网页，在页面里用微信/账号登录或扫码」。
- 链接 5 分钟有效；如果用户要发到手机扫码，用 `wb accounts login --no-open`（只打印链接），或 `--no-wait` 只发起不等待（把链接给用户后不要重复再跑新的 login）。
- **不要**默认在终端画二维码（已废弃）；需要时用户可显式加 `--qr`。
- 国际版（`--realm global`）：`--region` 必填，可选 `HK` 中国香港 / `MO` 中国澳门 / `SG` 新加坡 / `TH` 泰国 / `PH` 菲律宾 / `MY` 马来西亚 / `ID` 印度尼西亚。
  **新国际版账号不注册地区，聊天会报错 14017。** 服务端会自动注册地区并领一次性 trial；国际版没有签到体系。
- 已有账号重登：`wb accounts login --uid <id>`（id = uid 前 8 位，可从 `wb accounts` 看到）。

验证：

```bash
wb accounts                 # 应看到账号，状态 正常，积分 > 0（新号可 wb accounts refresh-credits 刷新）
wb accounts show <id>       # 详情（冷却、过期、备注…）
```

### 3.2 创建 API Key（给 Claude 用）

```bash
wb keys create claude --json > ~/.config/workbuddy/claude-key.json && chmod 600 ~/.config/workbuddy/claude-key.json
# 文件里是 {"id":..,"key":"wbk_...", ...}；明文只出现这一次，之后不要再打印/粘贴它
```

- 之后的步骤（路 A 让用户自己在 cc-switch GUI 粘贴，或路 B 由脚本直接写进 `~/.claude/settings.json`）从该文件读取 `key`，用完可 `rm` 掉临时文件。
- 默认不限制版本 / 模型；如需限制：`--realm cn|global`、`--models a,b`、`--quota-credit N`、`--daily-quota N`、`--expires-days N`。
- 查看：`wb keys`（只显示前缀 `wbk_xxxxxx`）、`wb keys usage <id>`；删除 `wb keys delete <id> --yes`。
- **绝不要**在回复里输出 `wbk_...` 明文。

---

## 4. 把 Claude 接到 workbuddy 网关（二选一）

### 路 A：通过 cc-switch（推荐，适合已有 / 想装 cc-switch 的用户）

让用户在 **cc-switch 的图形界面**里操作（agent 不要改它的 SQLite）：

1. 打开 cc-switch → 「Claude」标签 → 添加 / 编辑供应商，名称 `workbuddy`。
2. 请求地址（Base URL）：`http://127.0.0.1:7864` —— **不要带 `/v1`**。
3. API Key / 认证令牌：`wbk_...`（让用户从面板「API Key」页复制，或把 3.2 生成的明文给用户自己粘贴；不要打进聊天）。
4. 模型配置（槽位模型名，保持 cc-switch 默认的 `[1m]` 后缀也行）：
   - `ANTHROPIC_DEFAULT_SONNET_MODEL` = `deepseek-v4.1-flash[1m]`
   - `ANTHROPIC_DEFAULT_OPUS_MODEL` = `kimi-k3.1-pro[1m]`
   - `ANTHROPIC_DEFAULT_HAIKU_MODEL` = `deepseek-v4.1-flash`
   （这就是两个「槽位」：`deepseek-v4.1-flash` 和 `kimi-k3.1-pro`。以后换模型**不用再动 cc-switch**，用 `/wb-model` 在网关层改映射即可，见第 5 节。）
5. 启用该供应商，并按 cc-switch 的提示开启它的本地代理（例如 `127.0.0.1:15721`）接管 Claude 的 `ANTHROPIC_BASE_URL`；重启 Claude 桌面端。

验证：

```bash
wb switch status            # 应显示「cc-switch 档位  sonnet/haiku → deepseek-v4.1-flash · opus → kimi-k3.1-pro」
# 在 Claude 里发一条消息后：
wb logs requests -n 3       # 最近请求 status=200，mapped_model 是实际发往上游的模型
wb status                   # 今日用量 > 0
```

> 网关按**实际发往上游的模型名**选账号池：裸名 / `cn:` 前缀 → 国内版账号；`global:` 前缀 → 国际版账号。
> `wb switch` 通过面板模型映射改写槽位 → 目标模型，所以 Claude / cc-switch 都不用改。

### 路 B：不装 cc-switch，直连网关（`~/.claude/settings.json`）

**先征得用户同意再改他的 Claude 配置**，并先备份。用脚本合并 `env`，保留其他键（hooks、permissions 等）：

```bash
python3 - <<'PY'
import json, os, shutil, time
key = json.load(open(os.path.expanduser("~/.config/workbuddy/claude-key.json")))["key"]
p = os.path.expanduser("~/.claude/settings.json")
os.makedirs(os.path.dirname(p), exist_ok=True)
d = {}
if os.path.exists(p):
    shutil.copy2(p, p + ".bak-" + time.strftime("%Y%m%d-%H%M%S"))
    d = json.load(open(p, encoding="utf-8")) or {}
env = d.setdefault("env", {})
env.update({
    "ANTHROPIC_BASE_URL": "http://127.0.0.1:7864",
    "ANTHROPIC_AUTH_TOKEN": key,
    "ANTHROPIC_MODEL": "deepseek-v4.1-flash",
    "ANTHROPIC_DEFAULT_SONNET_MODEL": "deepseek-v4.1-flash",
    "ANTHROPIC_DEFAULT_OPUS_MODEL": "kimi-k3.1-pro",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "deepseek-v4.1-flash",
    "CLAUDE_CODE_SUBAGENT_MODEL": "deepseek-v4.1-flash",
})
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
os.chmod(p, 0o600)
print("已更新", p)
PY
rm -f ~/.config/workbuddy/claude-key.json
```

- 注意：如果用户已装 cc-switch 且它正在接管 `~/.claude/settings.json`（`ANTHROPIC_BASE_URL=http://127.0.0.1:15721` 之类），**不要混用路 B**——用路 A。
- 直连时 `wb switch` 探测不到 cc-switch 槽位，会自动用内置槽位 `deepseek-v4.1-flash`（Sonnet/Haiku）、`kimi-k3.1-pro`（Opus），与上面的 env 一致。
- 改完**重启 Claude 桌面端**再发消息验证（`wb logs requests -n 3` / `wb status`）。

---

## 5. 教用户完整使用闭环（请把这一节转述/整理给用户）

### 5.1 日常怎么开、怎么停

```bash
wb service status            # 看面板 / 上游是否在跑（≈ ./workbuddy status）
wb service start             # 启动（≈ ./workbuddy start）
wb service stop              # 停止
wb service restart           # 重启
```
- 可选开机自启：`cd <repo>/workbuddy-native && ./workbuddy install-agent`（卸载 `./workbuddy uninstall-agent`）。
- Claude 桌面端照常使用；它发请求 → 网关 `:7864` → 上游 `:7863` → workbuddy 账号池。

### 5.2 换模型（核心体验，像 `/model` 一样）

**在 Claude 里**：输入 `/wb-model`（不带参数）→ 会弹出点选菜单：
- 第一级选档位：`全部槽位` / `只切 Sonnet` / `只切 Opus` / `恢复国内版默认`（也可以选 Other 自己写，比如 `cn`、`global`）；
- 第二级选模型：从带倍率 / 价格的推荐里点一个（也可以 Other 填任意模型名，如 `global:gpt-6-luna`、`cn:glm-5.4`）。

**在终端里**：直接运行 `wb-model` 进入方向键交互菜单（↑↓ 选择、直接打字筛选如 `gpt`/`kimi`、Enter 确认、Esc 返回上一级、q 或 Ctrl-C 退出）。

**一行命令 / 参数**（终端 `wb-model ...` 与 Claude 里的 `/wb-model ...` 参数一致）：

```bash
wb-model                            # 看当前映射（终端里等价于进交互菜单；非 TTY 只打印状态+文本菜单）
wb-model status                     # 只看状态
wb-model gpt-6-luna                 # 全部槽位 → 该模型（裸名自动判断国内/国际；两边都有会报错让你加 cn:/global:）
wb-model sonnet global:gpt-6-luna   # 只切 Sonnet 档位
wb-model opus global:minimax-m4     # 只切 Opus 档位
wb-model cn                         # 恢复国内版默认（deepseek-v4.1-flash / kimi-k3.1-pro）
wb-model global                     # 切到国际版账号池（模型名不变）
```

- 候选怎么找：`wb models --search gpt`（`--realm global|cn` 过滤；列出倍率、上下文；`x0.00` 是免费）。
- **不用动 cc-switch，也不用动 Claude 的模型设置**：`/wb-model` 改的是面板「模型映射」（槽位别名 → 目标模型），网关收到 Claude 发来的槽位名就改写成目标模型。
- 切换是**网关级**的（所有发裸模型名的客户端都会跟着变）；单次请求仍可在模型名上显式加前缀：`global:xxx` 走国际版账号池，`cn:xxx` 走国内版。
- 看当前实际调用：`wb switch status`，或 `wb logs requests -n 3` 的 `mapped_model` 列。

### 5.3 账号管理

```bash
wb accounts                          # 列表：ID / 昵称 / 状态 / 积分 / 签到 / 备注
wb accounts show <id>                # 详情
wb accounts login                    # 添加国内版账号（打开浏览器链接）
wb accounts login --realm global --region HK   # 添加国际版账号（地区必填，否则聊天报 14017）
wb accounts login --uid <id>         # 重登 / 续期指定账号
wb accounts refresh-credits          # 刷新积分
wb accounts note <id> 备用号          # 备注
wb accounts weight <id> 2            # 同版本多号时调权重（0 恢复默认；会触发上游重载）
```
- 国际版积分和国内版积分**不互通**；状态栏会分开显示 `积分 国内 X · 国际 Y`（中间是间隔号 `·`；没登录国际版账号时不显示国际那段）。
- 国际版没有签到；国内版可以签到（见下）。

### 5.4 签到 / 做任务（国内版账号）

```bash
wb tasks                           # 总览：每日计划、调度、上次执行
wb tasks run preview --wait        # 只读预览：哪些任务可做/已领（建议先跑这个）
wb tasks run claim --wait          # 领奖
wb tasks run full --confirm --wait # 点亮 + 领奖（会伪造活跃上报，有风控风险——必须用户明确同意）
```
- 其余：`wb tasks logs`、`wb tasks plan`、`wb tasks claim-schedule`、`wb tasks refresh-plan` 等见 `wb tasks --help` 或 `workbuddy-api/skills/workbuddy-api/references/commands.md`。

### 5.5 出问题怎么查

```bash
wb env                 # 环境/依赖/登录是否齐
wb doctor              # 健康自检（[OK ]/[WARN]/[FAIL]，有 FAIL 退出码 1）
wb status              # 一屏总览
wb logs requests -n 20 # 最近请求（状态码、错误、mapped_model、realm）
wb logs upstream -n 50 # 上游日志
wb logs manager -n 50  # 面板日志
wb upstream            # 上游连接 / 账号健康 / 冷却
```

| 现象 | 原因 / 处理 |
|---|---|
| 面板连不上（wb 退出码 3） | `wb service start`；再看 `./workbuddy logs manager` |
| 401 / 403 | key 停用 / 过期 / 填错：`wb keys`、`wb keys usage <id>`；检查 cc-switch 或 settings.json 里的 token |
| 429 / 无可用账号 / 很慢 | `wb accounts` 看谁冷却或 0 积分；`wb accounts clear-cooling <id>`；`wb accounts refresh-credits`；`wb logs requests` 看错误列 |
| 账号需重登 / 凭证过期 | `wb accounts show <id>`；`wb accounts login --uid <id>` |
| 聊天报 14017 | 国际版账号没注册地区：重新 `wb accounts login --realm global --region HK` 添加 |
| 换了模型没生效 | 确认 `wb switch status`；`wb logs requests -n 3` 看 `mapped_model`；确认请求带的是槽位名（或显式 `cn:`/`global:` 前缀） |
| 状态栏不显示 | `~/.claude/cc-cost-statusline.last` 看是否被调用；见第 6 节 |
| 不确定的接口 | `wb api GET /api/...` 透传（自动鉴权），如 `wb api GET /api/stats/by-model` |

---

## 6. 可选：安装 Claude 桌面端费用状态栏（cc-cost-statusline）

给 Claude 桌面端输入框上方加一行：`Deepseek-V4.1-Flash │ 今日 ¥5.74 │ 本轮 ¥0.22 │ 缓存命中 98% │ 积分 国内 1552 · 国际 350`
（依次是：实际调用的模型（按 `-` 分段首字母大写）、本会话今日真实费用、本轮（最近一次提问之后）真实费用、本会话缓存命中率、积分余额——`国内` 始终显示，登录了国际版账号才显示 `· 国际`（间隔号分隔）；新会话还没请求时不显示）。

- 依赖：macOS + Claude 桌面端（`~/Library/Application Support/Claude-3p/configLibrary/`）；仓库放在非 Desktop/Documents/Downloads 目录。
- 程序文件及其父目录必须是 **root 所有、组和其他用户不可写**，所以要 `sudo install`：

```bash
cd <repo>/cc-cost-statusline
bash install.sh              # sudo install -m 755 -o root -g wheel cc-cost-statusline.py /usr/local/bin/cc-cost-statusline
python3 configure.py         # 往生效的 configLibrary JSON 顶层写 "sessionStatusLine": {"command": "/usr/local/bin/cc-cost-statusline"}（自动备份）
```

- `install.sh` 需要管理员密码：先 `sudo -n true` 探测；没有免密 sudo 就把上面两行交给用户自己在终端执行（不要卡住等密码）。
- 然后**重启 Claude 桌面端**。验证：`~/.claude/cc-cost-statusline.last` 的 mtime 会更新，内容是最后一行输出。
- 数据：`manager.db` 的 `request_logs`（真实积分/费用、`mapped_model`、`realm`、`credits_snapshot`）；若装了 cc-switch，还会只读它的 `proxy_request_logs` 做本会话归属，配对出本会话「今日」和「本轮」（最近一次用户提问之后，时间来自 `~/.claude/projects/*/<cli>.jsonl`）的费用以及缓存命中率。不装 cc-switch（路 B 直连）也能用：今日为网关今日合计、本轮按面板 `request_logs` 求和、缓存命中率用面板今日 `cache_hit / (hit + miss + write)`。
- 默认会自动找 `<仓库>/workbuddy-native/data/manager/manager.db`（`~/workbuddy-claude-setup` 或 `WB_NATIVE_DIR`）；不在这些位置时写 `~/.claude/cc-cost-statusline.json`：
  ```json
  {"wb_db": "/abs/path/to/workbuddy-native/data/manager/manager.db", "usd_cny": 7.1, "manager_url": "http://127.0.0.1:7864"}
  ```
- 如果用户机器上已配置过 `sessionStatusLine.command` 指向别的路径（如 `/usr/local/libexec/cc-cost-statusline`），沿用原路径安装/更新，不要改配置。
- 卸载：`python3 configure.py --remove && bash uninstall.sh`，然后重启 Claude 桌面端。

---

## 7. 验收清单（全部打勾才算闭环完成）

- [ ] `wb env` 核心项全 `[OK ]`（`ok: true`）
- [ ] `wb status` 面板 / 上游运行中，账号 ≥ 1 且积分 > 0，API Key ≥ 1
- [ ] Claude 已接到网关（路 A：`wb switch status` 显示 cc-switch 档位；路 B：`~/.claude/settings.json` env 已配置）
- [ ] 在 Claude 里发一条消息成功，`wb logs requests -n 3` 看到 `status=200` 和 `mapped_model`
- [ ] `/wb-model` 或终端 `wb-model` 能切换模型并生效（`wb switch status` 的映射列变化），且能切回 `cn`
- [ ] 用户已被告知：日常启停、换模型、看余额、查故障、签到（`wb tasks`）、密钥安全
- [ ] （可选）状态栏已安装并在重启 Claude 后显示

---

## 8. 常见 FAQ

- **面板必须一直开吗？** 是。它是网关（`:7864`）和上游（`:7863`）的入口；`wb service start` 启动，可选 `./workbuddy install-agent` 开机自启。
- **cc-switch 是必须的吗？** 不是。它只是多供应商 / 本地代理管理工具；不装就用路 B 直连 `http://127.0.0.1:7864`。装了之后换 workbuddy 的模型也**不需要**动 cc-switch（用 `/wb-model`）。
- **换模型会影响正在进行的会话吗？** 映射立即生效，对之后的新请求生效；已经在生成的回复不受影响。
- **积分/费用是真实的吗？** `request_logs` 里是上游返回的真实扣费（credit / CNY）；状态栏「今日」来自面板日志。
- **国际版账号怎么注册？** 没有单独注册页面：`wb accounts login --realm global --region HK` 打开 `https://www.workbuddy.ai/login?...`，在页面里完成登录/注册（trial 自动领取）。
- **`wb` 可以远程用吗？** 可以，`wb --url http://host:7864 ...` 或 `WB_MANAGER_URL`。

---

## 9. 仓库结构（本分支）

| 路径 | 说明 |
|---|---|
| `AGENTS.md` | 本文件：交给 agent 的闭环部署与教学 SOP |
| `README.md` | 仓库总览与快速开始 |
| `workbuddy-native/` | 后端（原生，无 Docker）：`workbuddy` 控制脚本（start/stop/restart/status/logs/install-agent）、`bootstrap.sh`、`app/`（面板源码 + `app/upstream` Go 源码与 `scripts/task_runner.py`）、`bin/workbuddy2api`（arm64 二进制）、`data/` 模板与 `.env` |
| `workbuddy-api/` | `wb` CLI + `/wb-model` + `workbuddy-api` skill：`cli/wb`、`cli/wb-model`、`commands/wb-model.md`、`skills/workbuddy-api/`（`SKILL.md` + `references/commands.md`）、`install.sh` |
| `cc-cost-statusline/` | 状态栏独立包：`cc-cost-statusline.py`、`install.sh`、`configure.py`、`uninstall.sh`、`README.md`、`skill/` |
| `workbuddy-claude-setup/` | 早期状态栏安装脚本与完整图文教程 `PROMPT.md`（等价内容，保留兼容） |

关键路径（运行时生成，不在 git 里）：`<native>/.venv/`、`<native>/data/workbuddy2api/config.json`（随机 api_key，0600）、`<native>/data/manager/manager.db` 与 `initial-admin-password.txt`、`<native>/data/workbuddy2api/auths/`（账号凭证）、`~/.config/workbuddy/config.json`（wb 的 url/username/password/workbuddy_dir，0600）、`~/.config/workbuddy/cookie`。
