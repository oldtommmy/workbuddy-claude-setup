# wb 命令参考

全局选项：`--json`（输出 JSON，可放在命令前或后）、`--url URL`（面板地址，写在子命令之前）。
账号 `<id>`：ID（uid 前 8 位）、昵称或完整文件名。
带 `--yes` 的写操作不加 `--yes` 会被拦下（退出码 1）。

## 总览 / 自检

| 命令 | 说明 |
|---|---|
| `wb status` | 面板、上游、账号、今日/累计用量、密钥 一屏总览 |
| `wb doctor` | 逐项自检 `[OK ] / [WARN] / [FAIL]`，有 FAIL 时 exit 1 |
| `wb env [--json]` | 环境自检（只读、绝不自动安装）：macOS / Python 3.11+ / Claude.app / Claude Code CLI / cc-switch / 后端目录 / 二进制架构 / bootstrap / 任务脚本 / 面板运行 / 管理员登录；每项给 `level`（core/optional/client）、`fix` 修复命令、`download` 官方下载地址；核心项全就绪 exit 0 否则 exit 1 |
| `wb service status \| start \| stop \| restart` | 本地进程控制（调 `workbuddy-native/workbuddy` 脚本） |

## 账号

| 命令 | 说明 |
|---|---|
| `wb accounts` / `wb accounts list` | 账号列表（ID / 昵称 / 状态 / 积分 / 今日签到 / 备注）；积分取面板登记的最新实时快照（`credits-snapshot`），`--json` 的 `credits` 为快照值并附 `credits_upstream` / `credits_snapshot_at` |
| `wb accounts show <id>` | 账号详情（积分快照 + 上游旧值、到期、上次成功、失败计数、签到、代理…） |
| `wb accounts login [--realm cn\|global] [--region HK\|MO\|SG\|TH\|PH\|MY\|ID] [--no-open] [--qr] [--no-wait] [--timeout 300]` | 登录添加账号：打印 `authUrl` 并默认自动用浏览器打开（`--no-open` 只给链接不打开，`--json` 也不打开；`--qr` 才额外画终端二维码，`--no-qr` 为兼容保留）；随后每 2s 轮询 /api/auth/poll 到终态（`--realm global` 为国际版，新号必须带 `--region`） |
| `wb accounts login --uid <id> ...` | 扫码重登已有账号（版本以账号为准） |
| `wb accounts note <id> [文字...]` | 设置备注（不带文字 = 清除） |
| `wb accounts credits <id>` | 查询该账号积分 + 到期明细 |
| `wb accounts test <id>` | 探测账号可用性（真实请求一次） |
| `wb accounts refresh-credits [--cached]` | 刷新积分；默认 force=true（真查腾讯并更新 `credits_snapshot`，`wb accounts` 立即显示新值），`--cached` 只用缓存 |
| `wb accounts checkin <id>` | 签到单个账号 |
| `wb accounts checkin-all` | 全部签到 |
| `wb accounts clear-cooling <id>` | 清除冷却 / 熔断 / 限流（会短暂重启上游） |
| `wb accounts force-cooling <id> [--seconds N] [--until ISO] [--reason R] --yes` | 强制冷却（默认 3600 秒） |
| `wb accounts disable <id> [--reason R] --yes` | 临时停用（退出转发） |
| `wb accounts enable <id>` | 重新启用 |
| `wb accounts weight <id> <0.1–100\|0>` | 设置账号手写权重乘数（`PUT /api/accounts/{file}/weight`；1 = 默认，2 ≈ 2× 抽中概率；`0` = 恢复默认并删除 weight 键；会触发上游重载） |
| `wb accounts refresh <id> --yes` | 续期 accessToken 并重载上游 |
| `wb accounts delete <id> --yes` | 删除账号（不可恢复） |
| `wb accounts export [-o 文件]` | 导出全部账号凭证 zip（`-o -` 写 stdout） |

登录的 poll 状态：`waiting`（继续等）→ `success`（✓ 已写入并重载上游，可带 `revive` 解除禁用结果）/
`expired`（5 分钟过期）/ `invalid`（state 失效）/ `realm_mismatch` / `account_mismatch`（扫错号）。
`--json` 时静默运行，结束时输出 poll 响应 JSON。

国际版（`--realm global`）：新号必须带 `--region`（可选 `HK` 中国香港 / `MO` 中国澳门 / `SG` 新加坡 / `TH` 泰国 /
`PH` 菲律宾 / `MY` 马来西亚 / `ID` 印度尼西亚），服务端会在落盘前完成地区注册并领一次性 trial；
成功后打印 `region_note`（如「地区已提交（HK）；trial 已领取」），未完成注册时聊天会报 14017。
国际版无签到体系（签到会自动跳过）；`--uid` 重登时版本以账号为准，`--realm` / `--region` 被忽略。

积分数值：面板 `/api/accounts` 原始 `credits` 来自上游 Go 进程的 `/status`，只在它自己的定时任务里更新，可能滞后数小时（出现过国际版实际 350 却显示 0）。`wb accounts` / `wb accounts show` / `wb status` 积分合计 / `wb switch status` / `wb upstream` 的积分展示统一改用面板登记的实时快照（`GET /api/accounts/credits-snapshot`：最近一次向腾讯现查并登记的值；`wb accounts --json` 的 `credits` 也是快照值，另附 `credits_upstream` 旧值与 `credits_snapshot_at`）。想立刻更新快照：`wb accounts refresh-credits`（全部账号）或 `wb accounts credits <id>`（单个账号，实时查腾讯，60 秒缓存）。状态栏也读同一份快照并在有新请求时自动刷新。

## API Key

| 命令 | 说明 |
|---|---|
| `wb keys` / `wb keys list` | 密钥列表（ID / 名称 / 前缀 / 状态 / 用量 / 到期） |
| `wb keys create <name> [--quota-credit N] [--quota-tokens N] [--daily-quota N] [--expires-days N] [--models a,b] [--realm cn\|global] [--max-ips N]` | 创建密钥，输出一次性明文 `wbk_...` |
| `wb keys usage <id>` | 单把密钥的额度与已用（tokens / 积分 / 每日 / 剩余） |
| `wb keys enable <id>` / `wb keys disable <id>` | 启用 / 停用（PATCH /api/keys/{id}） |
| `wb keys reveal <id> --yes` | 显示明文（会记审计日志） |
| `wb keys delete <id> --yes` | 删除密钥 |

## 模型映射

| 命令 | 说明 |
|---|---|
| `wb model-map` / `wb model-map get` | 查看映射（别名 → 目标模型） |
| `wb model-map set 别名=模型 [更多...]` | 合并写入（先读全表再 POST 整表；`*` 可作兜底键） |
| `wb model-map unset 别名 [更多...]` | 删除映射 |

例：`wb model-map set sonnet=deepseek-v4.1-flash opus=kimi-k3.1-pro`

## 切换账号 / 模型（`wb switch`）

网关按模型名的版本前缀分池：裸名或 `cn:` → 国内版账号，`global:` → 国际版账号。
cc-switch 发来的裸模型名是「槽位」（当前：`deepseek-v4.1-flash` = Sonnet/Haiku，`kimi-k3.1-pro` = Opus）。
`wb switch` 通过面板模型映射（`/api/settings/model-map`）改写槽位，**不用改 cc-switch**。

| 命令 | 说明 |
|---|---|
| `wb switch` / `wb switch status` | 当前模式（cn / global / mixed）、cc-switch 档位 → 槽位、每个槽位的实际调用与版本、各版本账号与积分 |
| `wb switch global [--models a,b] [--dry-run] [--skip-missing]` | 切到国际版账号池（模型不变）：每个槽位 → `global:<槽位原名>`；先校验槽位在国际版目录里 |
| `wb switch cn [--models a,b] [--dry-run] [--skip-missing]` | 切回国内版默认模型：删除各槽位映射（含 `use` 切过去的模型），恢复裸名 |
| `wb switch use <模型> [--slot sonnet\|opus\|haiku\|...] [--dry-run]` | 换模型：槽位 → 指定模型（默认全部槽位；`--slot` 只切某档位或某槽位模型名）。裸名自动查两边目录：只有一边有就用那一边，两边都有报错要求写 `cn:` / `global:` 前缀；查不到给出相近候选 |
| `wb switch models` / `show` | 查看槽位列表与来源（`config` / `cc-switch` / `默认`） |
| `wb switch models set <模型...>` | 写死槽位列表到 `~/.config/workbuddy/config.json` 的 `switch_models` |
| `wb switch models add <模型...>` / `remove <模型...>` | 增 / 删槽位（写入 config.json） |
| `wb switch models reset` | 清除本地 `switch_models`，恢复自动探测（cc-switch → 内置默认） |

- 槽位来源优先级：config.json `switch_models` → 只读 `~/.cc-switch/cc-switch.db` 中 `ANTHROPIC_BASE_URL` 指向本面板的 Claude 供应商 env（`ANTHROPIC_*MODEL` / `CLAUDE_CODE_SUBAGENT_MODEL`，去掉 `[1m]` 后缀）→ 内置默认 `deepseek-v4.1-flash, kimi-k3.1-pro`。
- 目标版本目录（`GET /api/model-catalog?realm=...`）里没有的槽位：默认报错不写入，`--skip-missing` 跳过。
- 切换是网关级（影响所有发裸名的客户端）；单次请求仍可显式用 `cn:` / `global:` 前缀覆盖。
- 例：`wb models --search gpt` → `wb switch use global:gpt-6.3-astra`（Claude Code 下一条请求起实际调 GPT-6.3-Astra）；切回 `wb switch cn`。

### 斜杠命令 `/wb-model`（可选，随 install.sh 安装）

`commands/wb-model.md` 装到 `~/.claude/commands/wb-model.md` 后，在 Claude Code 里输入 `/wb-model`，它执行 `~/.local/bin/wb-model`（`cli/wb-model`）再转成上面的 `wb switch` 命令：

```text
/wb-model                                 # 当前状态 + 免费/便宜候选速览 + 用法
/wb-model <模型> [--slot 档位] [--dry-run]  # 换模型（裸名自动识别版本）
/wb-model <sonnet|opus|haiku|...> <模型>    # 只切某档位（语法糖）
/wb-model cn | global | status            # 恢复国内版默认 / 国际版账号池 / 只看状态
```

## 设置项

| 命令 | 说明 |
|---|---|
| `wb settings list` | 所有可读写的设置项、对应方法与路径 |
| `wb settings get <名称>` | GET 并输出 JSON |
| `wb settings set <名称> <JSON\|@文件>` | 按该设置项的正确方法写入（如 `pricing` 用 PUT，`upstream` 用 POST） |

| 名称 | 读取 | 修改 |
|---|---|---|
| `upstream` | GET /api/settings/upstream | POST /api/settings/upstream |
| `pricing` | GET /api/settings/pricing | PUT /api/settings/pricing（传 `null` 恢复默认） |
| `gateway-cors` | GET /api/settings/gateway-cors | PUT /api/settings/gateway-cors |
| `auto-update` | GET /api/settings/auto-update | PUT /api/settings/auto-update |
| `github-mirror` | GET /api/settings/github-mirror | PUT /api/settings/github-mirror（`{"mirror": "..."}`） |
| `proxy` | GET /api/settings/proxy | PUT /api/settings/proxy |
| `proxy-pool` | GET /api/settings/proxy-pool | PUT /api/settings/proxy-pool |
| `tap` | GET /api/tap/config | PUT /api/tap/config |
| `watchdog` | GET /api/watchdog/config | PUT /api/watchdog/config |
| `security` | GET /api/security/config | POST /api/security/config |
| `pg-sync` | GET /api/settings/pg-sync | POST /api/settings/pg-sync |

## 签到 / 任务（`wb tasks`）

| 命令 | 说明 |
|---|---|
| `wb tasks` / `wb tasks overview` | 总览：每日计划、上游调度、令牌刷新计划、定时领奖、上次任务执行（`--json` 返回 5 个接口原始数据） |
| `wb tasks logs [-n N]` | 任务记录（同 `wb logs tasks`，`GET /api/task-logs`） |
| `wb tasks logs collect` | 立即采集一次任务日志（`POST /api/task-logs/collect`） |
| `wb tasks logs clear --yes` | 清空任务记录（`POST /api/task-logs/clear`） |
| `wb tasks checkin-logs [-n N] [--uid ID] [--days N]` | 签到记录（本端 + 上游自动签到合并视图；`GET /api/checkin-logs`） |
| `wb tasks checkin-logs clear --yes` | 清空签到记录（`POST /api/checkin-logs/clear`） |
| `wb tasks run <preview\|claim\|full> [--target <uid前缀\|ALL>] [--wait] [--timeout 300] [--confirm]` | 一键执行活动任务（`POST /api/task-run`）：`preview` 只读预览；`claim` 领奖（幂等）；`full` 点亮+领奖（会伪造活跃上报，必须 `--confirm`）。`--wait` 等到结束并打印任务摘要（已领取 / 待处理 / 跳过 / 失败） |
| `wb tasks status` | 当前/上次执行状态、任务摘要、输出尾部（`GET /api/task-run`；脚本不可用时打印原因） |
| `wb tasks stop` | 停止正在执行的任务（`POST /api/task-run/stop`） |
| `wb tasks plan` / `wb tasks plan show` | 每日任务计划：checkin / compensation / claim / full 的开关、整点、上次执行（`GET /api/accounts/daily-plan`） |
| `wb tasks plan set <task> on\|off [--hour H]` | 修改某一项每日计划（读全表 → 改一项 → `PUT /api/accounts/daily-plan` 整表） |
| `wb tasks plan run <task>` | 立即执行某个每日任务（`POST /api/accounts/daily-plan/run` `{"task": ...}`） |
| `wb tasks claim-schedule [on\|off] [--hours 10,22]` | 定时领奖配置（`GET/PUT /api/task-claim-schedule`，`{enabled, hours}`） |
| `wb tasks refresh-plan [on\|off] [--interval-days N] [--hour H]` | 令牌刷新计划（`GET/PUT /api/accounts/refresh-plan`，`{enabled, interval_days, hour}`） |
| `wb tasks refresh-now` | 立即执行一次全量令牌刷新（`POST /api/accounts/refresh-plan/run`，真续期） |
| `wb tasks scheduler` / `wb tasks scheduler show` | 上游 / 面板两套调度的重叠状态（`GET /api/accounts/task-scheduler`） |
| `wb tasks scheduler keep upstream\|panel` | 只保留一套调度（`PUT /api/accounts/task-scheduler` `{"keep": ...}`） |
| `wb tasks skip <id> --yes` / `wb tasks skip <id> --off` | 账号「不参与定时任务」开关（`POST /api/accounts/skip-tasks` `{file, enabled}`）；`--off` 恢复 |
| `wb tasks claim-compensation` | 所有账号领一次活动补偿（`POST /api/accounts/claim-compensation`） |

签到本身仍在 `wb accounts checkin <id>` / `wb accounts checkin-all`；积分在 `wb accounts credits <id>` / `wb accounts refresh-credits`。

## 上游 / 模型 / 统计

| 命令 | 说明 |
|---|---|
| `wb upstream` / `wb upstream status` | 上游 connected / healthy / cooling / disabled 及每账号状态 |
| `wb models [--realm cn\|global\|all] [--search 词]` | 可用模型（ID、倍率、上下文；`--realm` 按版本过滤，`--search` 按 ID/名称/说明模糊搜索） |
| `wb stats` | 今日 / 本周 / 累计用量、失败数、未定价条数、用量健康 |
| `wb restart --yes` | 重启上游以重载账号池（POST `/api/restart`） |

## 日志

| 命令 | 说明 |
|---|---|
| `wb logs [manager\|upstream\|chat] [-n N] [-f]` | 本地文件日志：`logs/manager.log`、`server.err.log`、`server.out.log`（默认 manager，50 行） |
| `wb logs requests [-n N]` | 最近请求日志（`GET /api/logs?page=1&size=N`，最多 500） |
| `wb logs tasks [-n N]` | 自动任务记录（`GET /api/task-logs?limit=N`） |

## 通用透传

```bash
wb api <METHOD> <PATH> [--body JSON|@file] [--timeout N]
```

- 自动带登录 cookie，401/403 自动重登一次。
- 例子：
  - `wb api GET /api/stats/by-model`
  - `wb api POST /api/accounts/refresh-tokens`
  - `wb api GET /api/proxy-routes`
  - `wb api POST /api/settings/model-map --body '{"*":"deepseek-v4.1-flash"}'`

常用路由（完整见面板源码 `app/server/routers/*.py`）：

- 账号：`GET /api/accounts`、`POST /api/accounts/{file}/{checkin|test|refresh|clear-cooling|force-cooling|disabled}`、`PUT /api/accounts/{file}/note`、`PUT /api/accounts/{file}/weight`、`DELETE /api/accounts/{file}`、`POST /api/auth/start`、`GET /api/auth/poll?state=...`
- Key：`GET/POST /api/keys`、`PATCH/DELETE /api/keys/{id}`、`GET /api/keys/{id}/usage`、`POST /api/keys/{id}/reveal`
- 设置：`GET /api/settings/*`、`GET/PUT /api/proxy-routes`、`GET /api/proxies`、`GET/POST /api/upstreams`、`GET/POST /api/users`、`GET/POST /api/tokens`
- 统计：`GET /api/stats/{summary,daily,hourly,credits,by-model,by-account,by-key,realtime}`
- 其它：`GET /api/upstream/status`、`POST /api/restart`、`GET /api/logs`、`GET /api/task-logs`、`GET /api/models`、`GET /api/model-catalog`、`GET /api/watchdog/status`、`GET /api/maintenance/database`、`GET /api/security/config`

## 登录 / 配置

| 命令 | 说明 |
|---|---|
| `wb login [--password P] [--username U] [--url URL]` | 保存凭据到 `~/.config/workbuddy/config.json`（0600）并验证 |
| `wb logout` | 删除 `~/.config/workbuddy/cookie` |
| `wb --version` / `wb --help` | 版本 / 帮助 |

密码解析顺序：`WB_ADMIN_PASSWORD` → config.json `password` → `~/.claude/cc-cost-statusline.json` 的 `manager_password` → 状态栏配置 `wb_db` 同目录的 `initial-admin-password.txt` → 默认安装目录 `workbuddy-native/data/manager/initial-admin-password.txt`。

## 退出码

| 码 | 含义 |
|---:|---|
| 0 | 成功 |
| 1 | 失败（API 报错 / 认证失败 / 参数错误 / 未加 --yes） |
| 2 | 用法错误（argparse） |
| 3 | 面板连不上 |
