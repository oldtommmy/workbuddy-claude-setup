---
name: workbuddy-api
description: 排查和配置本机 workbuddy 网关（workbuddy-manager 面板 :7864 + 上游 :7863，给 Claude / cc-switch 提供模型代理）。当用户说 workbuddy 连不上、报错、没额度、要刷新积分、签到、看账号冷却、扫码加号或重登、查请求日志、建或停用 API Key、改模型映射、看用量、想切换账号（国内版/国际版）或换模型（如“切到 gpt”），或想不开面板网页就改 workbuddy 配置时使用。命令是 `wb`。
---

# workbuddy-api

`wb` CLI 封装本机 workbuddy-manager（`http://127.0.0.1:7864`）的管理 API，用于排查和免 GUI 配置。
完整命令清单与参数见 `references/commands.md`。

## 何时用

- workbuddy 不可用，或 Claude / cc-switch 请求报 401、403、429、5xx、无可用账号
- 查账号状态（冷却、停用、积分、需重登）、签到、刷新积分、加账号 / 重登（扫码）
- 查最近请求日志、上游状态、用量统计
- 管理 API Key（建 / 删 / 启停 / 用量 / 明文）、模型映射、其它设置项
- 用户要求做配置但不想（或不能）打开面板网页

## 排查顺序（只读优先）

0. **首次部署 / 用户问「怎么帮我装好 Claude、cc-switch、workbuddy」**：跑 `wb env --json`（若还没 `install.sh`，用 `python3 <仓库>/workbuddy-api/cli/wb env --json`）。它只读检查 macOS、Python 3.11+、Claude.app、Claude Code CLI、cc-switch、后端目录、二进制架构、bootstrap、面板运行与管理员登录，并返回每项的 `fix`（安装/修复命令）与 `download`（官方下载地址）。**安装任何软件或改系统设置前必须先征得用户同意**；完整闭环（检查 → 帮装 → 部署后端 → 登录加号建 key → 接 Claude/cc-switch → 教会用户日常用 `/wb-model` 切模型与排查）按仓库根目录 `AGENTS.md` 执行。
1. `wb status` — 一屏总览（面板 / 上游 / 账号 / 今日用量 / 密钥）。退出码 3 = 面板连不上：
   先 `wb service status`，没起就 `wb service start`（或打开菜单栏 WorkBuddy 应用）。
2. 有问题再 `wb doctor` — 逐项 `[OK ] / [WARN] / [FAIL]`，有 FAIL 时 exit 1，按提示走。
3. 按症状继续：

| 症状 | 下一步 |
|---|---|
| 401 / 403 | `wb keys` 看 key 是否启用、是否过期（`wb keys usage <id>`）；核对 cc-switch 里填的 key 与前缀 |
| 429 / 无可用账号 / 很慢 | `wb upstream` 看 connected / healthy / cooling；`wb accounts` 看谁冷却、积分是否为 0；`wb logs requests -n 20` 看最近失败原因（`错误` 列） |
| 账号冷却 / 熔断 | `wb accounts show <id>`；`wb accounts clear-cooling <id>` 清除（会短暂重启上游） |
| 账号凭证过期 / 需重登 | `wb accounts show <id>` 显示需重登 → `wb accounts login --uid <id>` 重登（打印链接并自动打开浏览器登录页）；只是 token 快到期可 `wb accounts refresh <id> --yes` |
| 上游未连接 | `wb logs upstream -n 50` 查原因，然后 `wb restart --yes` |
| 某个账号疑似不可用 | `wb accounts test <id>`（真实探测一次） |
| 用量统计异常 | `wb doctor` 的「用量统计」项；`wb stats` 看 `用量健康` |
| 不确定接口 | `wb api GET /api/...` 透传，鉴权自动处理 |

## 常用免 GUI 配置

```bash
wb accounts login                    # 添加账号：给登录链接并自动用浏览器打开登录页（--realm global 国际版）
wb accounts login --realm global --region HK   # 国际版新号（地区必填：HK/MO/SG/TH/PH/MY/ID，否则聊天报 14017）
wb accounts login --uid 2ec9ff86     # 重登指定账号
wb accounts note 2ec9ff86 备用号     # 备注（不带文字 = 清除）
wb accounts checkin 2ec9ff86         # 签到（checkin-all 全部）
wb accounts refresh-credits          # 刷新积分（--cached 只用缓存）
wb keys create my-agent --quota-credit 500 --expires-days 30
wb keys disable 2                    # 停用 / wb keys enable 2 启用
wb model-map set sonnet=deepseek-v4.1-flash
wb model-map unset sonnet            # 或 wb model-map 查看
wb switch status                     # 当前走国内版还是国际版账号、实际调用哪个模型（见下节）
wb switch global                     # 一键切到国际版账号（不改 cc-switch，靠模型映射）
wb switch cn                         # 一键切回国内版默认模型
wb switch use global:gpt-6.3-astra  # 换模型：让 Claude Code 实际用 gpt（cc-switch 不用改）
wb accounts weight 2ec9ff86 2        # 账号权重乘数（同版本多号时调抽中概率；0 = 恢复默认）
wb settings list                     # 可读写的设置项；wb settings get <名称> / set <名称> <JSON|@文件>
wb accounts export -o backup.zip     # 导出全部账号凭证
```

## 切换账号 / 换模型（`wb switch`）

网关没有「当前账号」开关：账号按版本分池，**模型名决定走哪个池**（裸名 / `cn:` → 国内版账号；`global:` 前缀 → 国际版账号）。
cc-switch 发的是裸模型名（槽位：`deepseek-v4.1-flash` = Sonnet/Haiku，`kimi-k3.1-pro` = Opus），
所以 `wb switch` 用面板「模型映射」改写槽位，**不需要动 cc-switch**：

```bash
wb switch                            # = wb switch status：当前模式、cc-switch 档位 → 槽位、实际调用、各版本账号与积分
wb switch global                     # 切到国际版：槽位 → global:<槽位原名>（模型不变，只换账号池）
wb switch cn                         # 切回国内版默认：删除槽位映射（裸名 → deepseek-v4.1-flash / kimi-k3.1-pro）
wb switch use <模型>                 # 换模型：把槽位映射到指定模型（cc-switch 和 Claude 设置都不用改）
wb switch use global:gpt-6.3-astra   # 例：全部槽位 → global:gpt-6.3-astra（国际版）
wb switch use cn:glm-5.4 --slot opus # 只切 Opus 档位（--slot sonnet|opus|haiku|... 或槽位模型名）
wb switch use global:gpt-6-luna --dry-run   # 只看会改什么
# 终端里不带参数运行 wb-model 可进方向键交互菜单（打字筛选、Enter 确认、Esc 返回）；wb-model menu-data 输出 JSON 菜单数据
# 用户也可以直接在 Claude 里输入斜杠命令（已安装，参数同 wb-model 脚本）：
#   /wb-model                              弹出点选二级菜单（选档位 → 选模型）
#   /wb-model gpt-6-luna                   全部槽位换模型
#   /wb-model sonnet global:gpt-6-luna      只切 Sonnet 档位
#   /wb-model cn                           恢复国内版默认
wb models --search gpt [--realm global|cn]  # 在两个版本目录里搜模型（带倍率、上下文），agent 用它挑候选
wb switch models                     # 槽位列表（默认只读 cc-switch 数据库自动探测）
wb switch models set deepseek-v4.1-flash kimi-k3.1-pro   # 写死列表到 ~/.config/workbuddy/config.json
wb switch models add glm-5.4 / remove glm-5.4 / reset     # reset = 清除本地设置恢复自动探测
```

**用户说「换到/切到某模型」（如“切到 gpt”）时的流程**：

1. `wb models --search <关键词>` 看有哪些候选（`global:` 前缀 = 国际版账号池；倍率 x0.00 是免费），必要时把候选和倍率列给用户选
2. `wb switch use <目标>`：裸名自动查两边目录——只有一边有就用那一边；**两边都有会报错**，此时按用户想用的账号池/倍率加 `cn:` 或 `global:` 前缀重试；查不到时命令会给出相近模型候选
3. 验证：`wb switch status`（或下一条请求后 `wb logs requests -n 3` 看 `mapped_model` / `realm`）
4. 切回默认：`wb switch cn`；只换账号池不换模型：`wb switch global` / `wb switch cn`

其它规则：

- 槽位列表来源：`config.json` 的 `switch_models` → 只读 `~/.cc-switch/cc-switch.db` 里指向本面板的 Claude 供应商 env（去掉 `[1m]` 后缀）→ 内置默认（`deepseek-v4.1-flash, kimi-k3.1-pro`）。
- `wb switch global` 遇到目标版本目录里没有的槽位会报错拒绝（`--skip-missing` 跳过）；`wb switch cn` 恢复默认同样校验。
- 同版本多账号：平滑加权轮询，`wb accounts weight <id> <0.1–100>` 设乘数（0 = 恢复默认 1.0；会触发上游重载）；`wb accounts disable/enable` 可把某个号移出/放回池子。
- 切换是网关级：所有发裸模型名的客户端都会跟着变；单次请求仍可显式带 `cn:` / `global:` 前缀（如 `cn:glm-5.4`）。

## 签到 / 做任务（`wb tasks`）

```bash
wb tasks                         # 总览：每日计划、上游调度、令牌刷新计划、定时领奖、上次任务执行
wb tasks run preview --wait      # 只读预览：看哪些任务可做 / 已领（建议先跑）
wb tasks run claim --wait        # 领奖（幂等写入）
wb tasks run full --confirm --wait   # 点亮 + 领奖（会伪造活跃上报，有风控风险；先 preview 并征得用户同意）
wb tasks status / wb tasks stop  # 看进度 / 停掉正在跑的任务
wb tasks plan                    # 每日任务计划（checkin / compensation / claim / full）
wb tasks plan set checkin on --hour 9    # 改开关与整点（整表 PUT，其余项保持不变）
wb tasks plan run claim          # 立即执行某个每日任务
wb tasks claim-schedule on --hours 10,22 # 定时领奖（task-claim-schedule）
wb tasks refresh-plan on --interval-days 5 --hour 3   # 令牌刷新计划
wb tasks refresh-now             # 立即全量刷新令牌（真续期）
wb tasks scheduler               # 上游 / 面板两套调度重叠状态
wb tasks scheduler keep upstream # 只保留一套（upstream | panel）
wb tasks skip 2ec9ff86 --yes     # 账号不参与定时任务（--off 恢复）
wb tasks claim-compensation      # 所有账号领一次活动补偿
wb tasks logs [-n 20]            # 任务记录（= wb logs tasks）；logs collect / logs clear --yes
wb tasks checkin-logs [--uid ID] [--days 7]   # 签到记录；checkin-logs clear --yes
```

- `wb tasks run <mode>` 不带 `--wait` 只发起；`--wait` 会等到结束并打印任务摘要（已领取 / 待处理 / 跳过 / 失败）。
- 任务脚本不可用时 `wb tasks status` 会打印 `unavailable_reason`（本机已把 `data/workbuddy2api/scripts` 链接到 `app/upstream/scripts`，正常可用）。

## 输出与退出码

- 默认输出给人看的紧凑文本；`--json` 可放命令前或后，输出原始 JSON 供程序解析。
- 退出码：`0` 成功 · `1` 失败（接口 / 认证 / 参数）· `3` 面板连不上。
- 账号 `<id>` 可填 ID（uid 前 8 位）、昵称或完整文件名（`wb accounts` 列表里的 ID 列）。

## 写操作纪律

- 只读命令可自由执行：`status` `doctor` `accounts` `accounts show/credits/test` `upstream` `models` `stats` `keys` `keys usage` `model-map` `settings get/list` `switch` / `switch status` / `switch models` `env` `logs ...`
- **先向用户说明影响并征得同意，再加 `--yes`**：
  - `wb restart --yes`（重启上游，中断进行中的请求）
  - `wb accounts force-cooling <id> --seconds N --yes`（账号退出轮换）
  - `wb accounts disable <id> --yes`（账号退出转发）
  - `wb accounts refresh <id> --yes`（续期凭证并重载上游）
  - `wb accounts delete <id> --yes`（不可恢复：凭证与备注都会丢）
  - `wb keys delete <id> --yes`（用这个 key 的客户端立即失效）
  - `wb keys reveal <id> --yes`（显示密钥明文并记审计）
  - `wb tasks skip <id> --yes`（账号不再参与上游定时任务：签到 / 保活 / 旅行等；`--off` 恢复不需 --yes）
  - `wb tasks logs clear --yes` / `wb tasks checkin-logs clear --yes`（清空记录）
  - `wb tasks run claim --wait`（对腾讯发起领奖写入）；`wb tasks run full --confirm` 会伪造活跃上报，**必须用户明确同意**，且先跑 `preview`
- 无需 `--yes` 但会触发外部调用、短暂重启上游或改变配置：`wb accounts clear-cooling`、`wb accounts refresh-credits`（不带 `--cached` 时强制查腾讯）、`wb accounts checkin-all`、`wb accounts weight`（触发上游重载）、`wb model-map set/unset`、`wb settings set`、`wb switch global|cn` / `wb switch use <模型>`（`--dry-run` 只读；不带则改模型映射：影响所有经网关的裸名请求，先确认用户要切哪个模型/版本）、`wb switch models set|add|remove|reset`（改本地配置）、`wb tasks plan set`、`wb tasks claim-schedule on|off`、`wb tasks refresh-plan on|off`、`wb tasks scheduler keep`、`wb tasks plan run <task>`、`wb tasks refresh-now`、`wb tasks claim-compensation`
- **`wb accounts login` 是交互操作**：默认打印登录链接并自动用默认浏览器打开登录页（不在终端画二维码）。执行前告诉用户「会打开一个登录网页，在页面扫码或用账号登录」；如果只想拿链接（例如要发给手机扫码），用 `wb accounts login --no-open`（或加 `--no-wait` 只发起不等待，把链接给用户，之后不要重复跑新 `login`，每个 state 5 分钟有效）。需要终端二维码时显式加 `--qr`。
- 不要把 `wbk_` 密钥明文写进回复或日志；`wb keys create` 的明文只给用户看一次。
- 不要直接改 `manager.db` 或账号 JSON 文件——用 `wb` / `wb api`，冷却计算、上游重载、缓存失效这些副作用都在服务端。

## 认证与配置

- 地址默认 `http://127.0.0.1:7864`；可用 `--url`（写在子命令前）、`WB_MANAGER_URL` 或 `~/.config/workbuddy/config.json` 的 `url` 覆盖。
- 密码来源：`WB_ADMIN_PASSWORD` → config.json `password` → `~/.claude/cc-cost-statusline.json` 的 `manager_password` / `wb_db` 旁的 `initial-admin-password.txt` → 默认安装目录的 `initial-admin-password.txt`。
- cookie 缓存在 `~/.config/workbuddy/cookie`（0600），过期自动重登；没有自己的 cookie 时会复用 `~/.claude/cc-cost-statusline.cookie`。
- `wb login --password <管理员密码>` 保存凭据并验证；`wb logout` 清本地 cookie。
- 配置文件：`~/.config/workbuddy/config.json`（`url` / `username` / `password` / `workbuddy_dir` / `switch_models`，0600）。

## 限制（用 `wb api` 兜底或走面板）

- 代理线路（`/api/proxy-routes`）、多上游（`/api/upstreams`）、用户（`/api/users`）、管理 API Token（`/api/tokens`）、watchdog 规则、pg-sync、系统更新等没有专门命令 → `wb api`
- playground、图表等可视化界面仍需打开面板 `http://127.0.0.1:7864`
