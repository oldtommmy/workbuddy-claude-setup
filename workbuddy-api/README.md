# workbuddy-api — wb CLI + workbuddy-api skill

把本机 **workbuddy-manager**（`http://127.0.0.1:7864`）的管理 API 封装成命令行 `wb` 和 agent skill（`workbuddy-api`），
用于**排查问题**和**免 GUI 配置**。只依赖 Python 3 标准库，单文件脚本。

## 目录

```
workbuddy-api/
├── cli/wb                              # CLI（Python 3 stdlib，+x）
├── cli/wb-model                        # /wb-model 斜杠命令的薄封装（wb switch 的参数糖，+x）
├── commands/wb-model.md                # Claude Code 用户级 slash command（/wb-model）
├── skills/workbuddy-api/
│   ├── SKILL.md                        # agent skill：排查 playbook、写操作纪律
│   └── references/commands.md          # 完整命令参考
├── install.sh                          # 符号链接安装 ~/.local/bin/wb、~/.claude/commands/wb-model.md 和 skill
└── README.md
```

## 安装

```bash
bash install.sh
wb doctor
```

安装做的事（均为符号链接，可重复执行）：
- `~/.local/bin/wb` → `cli/wb`
- `~/.local/bin/wb-model` → `cli/wb-model`（`/wb-model` 的参数解析脚本）
- `~/.claude/commands/wb-model.md` → `commands/wb-model.md`（Claude Code 里的 `/wb-model` 斜杠命令）
- `~/.claude/skills/workbuddy-api` → `skills/workbuddy-api`
- 自动识别后端目录并写进 `~/.config/workbuddy/config.json` 的 `workbuddy_dir`（保留已有密码等字段；也可 `./install.sh --native /path/to/workbuddy-native` 指定）

从零部署后端或交给其它 agent 帮用户装机时，按仓库根目录的 [`AGENTS.md`](../AGENTS.md) 走完整闭环（`wb env` 会给出每项缺失组件的安装命令与下载地址）。

卸载：`rm -f ~/.local/bin/wb ~/.local/bin/wb-model ~/.claude/commands/wb-model.md ~/.claude/skills/workbuddy-api`

## `/wb-model` 斜杠命令（像 `/model` 一样）

在 Claude Code 里直接输入（不点 cc-switch、不开面板）：

```text
/wb-model                          弹出点选二级菜单（AskUserQuestion）：先选槽位档位，再选推荐模型
/wb-model gpt-6-luna               全部槽位切到该模型（裸名自动识别版本）
/wb-model sonnet global:gpt-6-luna 只切 Sonnet 档位
/wb-model opus global:minimax-m4   只切 Opus 档位
/wb-model cn                       恢复国内版默认（deepseek-v4.1-flash / kimi-k3.1-pro）
/wb-model global                   切到国际版账号池（模型名不变）
/wb-model status                   只看状态
```

本质是把槽位模型名（cc-switch 发来的 `deepseek-v4.1-flash` / `kimi-k3.1-pro`）通过面板模型映射改写，所以 Claude Code 的 `/model` 选择不用动。

在**终端**直接运行 `wb-model`（不带参数）会进入类 `/model` 的交互式二级菜单（↑↓ 选择，直接打字筛选如 `gpt`/`kimi`，Enter 进入/确认，Esc 返回上一级，q 退出）；`wb-model menu-data` 输出 JSON（当前映射 + 推荐候选）供脚本/agent 使用；`wb-model <参数>` 与斜杠命令参数一致。

## 快速上手

```bash
wb env                           # 环境自检：macOS/Python/Claude/cc-switch/后端/登录（只读，--json 给 agent，附安装与下载地址）
wb status                        # 一屏总览
wb doctor                        # 健康自检（有 FAIL 时 exit 1）
wb accounts                      # 账号列表
wb accounts show 2ec9ff86        # 账号详情（ID = uid 前 8 位）
wb accounts login                # 添加账号：打印登录链接并自动用浏览器打开；--uid <id> 重登
wb accounts refresh-credits      # 刷新积分（--cached 只用缓存）
wb keys                          # API Key 列表
wb keys create my-agent --quota-credit 500
wb keys usage 1                  # 单把密钥的额度与用量
wb model-map set sonnet=deepseek-v4.1-flash
wb switch status                 # 当前走国内版还是国际版账号 / 实际调用哪个模型
wb switch global                 # 切到国际版账号池 / wb switch cn 切回国内版默认（不改 cc-switch）
wb switch use global:gpt-6.3-astra   # 换模型：Claude Code 实际改用 gpt（槽位映射，不用点 cc-switch）
wb models --search gpt           # 搜可用模型（--realm global|cn 过滤；带倍率 / 上下文）
wb settings list                 # 可读写的设置项；get/set 见下
wb logs requests -n 20           # 最近请求日志
wb tasks                         # 签到 / 做任务总览（每日计划、调度、上次执行）
wb tasks run preview --wait      # 一键执行（只读预览）；claim 领奖 / full --confirm 点亮+领奖
wb api GET /api/stats/by-model   # 任意接口透传
wb service start                 # 面板没起时启动本地服务
```

完整命令与参数：[skills/workbuddy-api/references/commands.md](skills/workbuddy-api/references/commands.md)

## 功能一览

- **排查**：`status` / `doctor` / `accounts`（积分显示面板登记的实时快照 `credits-snapshot`，非上游滞后的 `/status` 值） / `accounts show|credits|test` / `upstream` / `models` / `stats` / `logs`（manager|upstream|chat|requests|tasks）
- **免 GUI 配置**：
  - 账号：`accounts login`（添加 / 重登，默认打印链接并自动打开浏览器登录页，`--no-open` 只给链接；`--qr` 可额外画终端二维码，纯 Python 无依赖）、`note`、`checkin`、`checkin-all`、`refresh-credits`、`clear-cooling`、`force-cooling`、`disable`、`enable`、`refresh`、`delete`、`export`
  - API Key：`keys`、`keys create|delete|enable|disable|usage|reveal`
  - 模型映射：`model-map get|set|unset`
  - 签到 / 做任务（`tasks`）：总览 `tasks`、任务记录 `tasks logs [collect|clear]`、签到记录 `tasks checkin-logs [clear]`、一键执行 `tasks run preview|claim|full [--wait]`、`tasks status` / `tasks stop`、每日计划 `tasks plan [show|set|run]`、定时领奖 `tasks claim-schedule`、令牌刷新 `tasks refresh-plan` / `tasks refresh-now`、调度归属 `tasks scheduler [keep upstream|panel]`、不参与定时任务 `tasks skip <id>`、`tasks claim-compensation`
  - 其它设置：`settings list|get|set`（upstream / pricing / gateway-cors / auto-update / github-mirror / proxy / proxy-pool / tap / watchdog / security / pg-sync）
  - 兜底：`wb api <METHOD> <PATH> [--body JSON|@文件]`
- **账号 / 模型切换**（`switch`）：网关按模型名版本前缀分池（裸名/`cn:` → 国内版，`global:` → 国际版）。cc-switch 发来的裸模型名是槽位（`deepseek-v4.1-flash` = Sonnet/Haiku、`kimi-k3.1-pro` = Opus），`wb switch` 往面板模型映射写槽位映射，**不改 cc-switch**：`wb switch global|cn` 换账号池，`wb switch use <模型> [--slot sonnet|opus|...]` 换实际模型（裸名自动识别版本，两边都有要求 `cn:`/`global:` 前缀，查不到给相近候选），`wb switch cn` 恢复默认；`wb switch models set|add|remove|reset` 管理槽位（默认只读探测 `~/.cc-switch/cc-switch.db`）；`wb models --realm --search` 搜两个版本的模型目录；`wb accounts weight <id> <n>` 调同版本多账号的权重乘数
- **服务控制**：`service start|stop|restart|status`（调 `workbuddy-native/workbuddy` 脚本）
- **认证**：`login` / `logout`，cookie 过期自动重登

## 认证与配置

- 面板地址：`--url`（写在子命令前）或 `WB_MANAGER_URL` 或 `~/.config/workbuddy/config.json` 的 `url`，默认 `http://127.0.0.1:7864`
- 密码来源顺序：
  1. 环境变量 `WB_ADMIN_PASSWORD`
  2. `~/.config/workbuddy/config.json` 的 `password`
  3. `~/.claude/cc-cost-statusline.json` 的 `manager_password`，或 `wb_db` 同目录的 `initial-admin-password.txt`
  4. `~/workbuddy-claude-setup/workbuddy-native/data/manager/initial-admin-password.txt`
- cookie 缓存在 `~/.config/workbuddy/cookie`（0600），过期（401/403）自动重登；没有自己的 cookie 时复用 `~/.claude/cc-cost-statusline.cookie`
- `wb login --password <管理员密码>` 写入 config.json 并验证；`wb logout` 清 cookie

```json
// ~/.config/workbuddy/config.json（可选）
{
  "url": "http://127.0.0.1:7864",
  "username": "admin",
  "password": "...",
  "workbuddy_dir": "~/workbuddy-claude-setup/workbuddy-native"
}
```

## 退出码

| 码 | 含义 |
|---:|---|
| 0 | 成功 |
| 1 | 失败（API 报错 / 认证失败 / 参数错误 / 未加 --yes） |
| 2 | 用法错误 |
| 3 | 面板连不上（提示 `wb service start`） |

## 安全约定

- 破坏性/有副作用的写操作需要 `--yes`：`restart`、`accounts force-cooling`、`accounts disable`、`accounts refresh`、`accounts delete`、`keys delete`、`keys reveal`
- `accounts clear-cooling` 无需 `--yes`，但会短暂重启上游；`model-map set/unset`、`settings set`、`switch global|cn`、`switch use`、`switch models set|add|remove|reset`、`accounts weight` 会改配置（`accounts weight` 还会触发上游重载）
- `keys create` 的明文 `wbk_...` 只输出一次，不回显到日志
- 所有写操作走 HTTP API（不直接改 `manager.db` / 账号 JSON），副作用由服务端负责

## 设计备忘

- 面板没有 `/openapi.json`（404），命令按 `workbuddy-native/app/server/routers/*.py` 手写薄封装；其余路由统一走 `wb api`
- `wb accounts login`：`POST /api/auth/start` → 默认打印 `authUrl` 并调 `open`（macOS）/ `xdg-open`（其它系统）用默认浏览器打开，`--no-open` 只给链接，`--json` 不自动打开；加 `--qr` 才在 TTY 里画终端二维码（纯 Python 的 QR 编码器，byte 模式、自动选版本 / 纠错等级 / 掩码，已用 Apple Vision 解码验证）。随后每 2s `GET /api/auth/poll?state=...` 到终态（success / expired / invalid / account_mismatch / realm_mismatch）
- 输出有 CJK 宽度对齐；`--json` 可放在命令前或后
- `wb switch`：面板侧没有「当前账号」开关，账号按 realm 分池、由实际发往上游的模型名决定（网关代码 `db.realm_of_model` 按映射后名字判 realm）。所以切换 = 往 `model-map` 写槽位映射：`<槽位> → global:<槽位>`（换账号池）、`<槽位> → <目标模型>`（换模型，国际版带 `global:` 前缀）；`wb switch cn` 删掉槽位映射恢复默认。槽位默认从 cc-switch 的 SQLite 只读探测（指向本面板的 Claude 供应商 env，去掉 `[1m]` 后缀），可用 `wb switch models set` 固化到 config.json；`switch use` 用 `GET /api/model-catalog?realm=...` 校验目标模型并处理重名/相近候选
