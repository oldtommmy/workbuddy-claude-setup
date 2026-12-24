# cc-cost-statusline

给 **Claude 桌面端** 输入框上方加一行实时费用状态栏：显示「实际模型 │ 本会话今日费用 │ 本轮费用 │ 缓存命中率 │ 积分 国内 · 国际」。

示例（带 ANSI 颜色）：

```
Deepseek-V4.1-Flash │ 今日 ¥5.74 │ 本轮 ¥0.22 │ 缓存命中 98% │ 积分 国内 1552 · 国际 350
```

- **模型**：面板 `request_logs.mapped_model`（真正发往上游的模型）；已去掉 `global:` / `cn:` 前缀和开头版本标签；展示名按 `-` 分段首字母大写（`deepseek-v4.1-flash` → `Deepseek-V4.1-Flash`、`kimi-k3.2-flash` → `Kimi-K3.2-Flash`）。
- **今日**：**本会话**当天的真实扣费（`request_logs.cost` 人民币，不加 `~`）。面板 `request_logs` 没有 session_id，本会话归属靠 cc-switch 的 `proxy_request_logs.session_id` 配对；没装 cc-switch（直连）时退化为网关当日合计（所有会话/客户端之和）。
- **本轮**：本会话最近一次用户提问（`~/.claude/projects/*/<cli>.jsonl` 里最后一条真实 user 消息）之后的真实花费；没有 cc-switch 时用价格表/美元列估算。
- **缓存命中率**：本会话 `cache_read / (input + cache_read + cache_write)`（来自 cc-switch 的 token 统计，保留 1 位小数）；直连时用面板今日 `cache_hit / (hit + miss + write)` 汇总。
- **积分**：`国内 X` 始终显示；只有登录了国际版账号（`data/workbuddy2api/auths/` 里存在国际版凭证）才显示 `· 国际 Y`（中间用间隔号 `·` 分隔），否则连同分隔符一起省略。

桌面端限制：只显示第一行、最多 200 字符，只支持 ANSI 31–36 / 91–96 前景色，超时 10 秒。新对话还没有任何请求记录时输出空行，不显示状态栏。

## 目录

| 文件 | 作用 |
|---|---|
| `cc-cost-statusline.py` | 状态栏程序本体（Python 3 标准库，无第三方依赖） |
| `install.sh` | 用 `sudo install` 装到 `/usr/local/bin/cc-cost-statusline`（root:wheel 755） |
| `configure.py` | 读写 Claude 桌面端 configLibrary 里的 `sessionStatusLine` 配置（自动备份） |
| `uninstall.sh` | 删除 `/usr/local/bin/cc-cost-statusline` |
| `skill/SKILL.md` | 可直接作为 Claude Code skill 使用的说明（拷到 `~/.claude/skills/cc-cost-statusline/`） |

## 安装

1. 安装程序（需要管理员密码）：

   ```bash
   bash install.sh
   ```

   桌面端安全校验要求程序文件及其每一级父目录都归 root 所有、组和其他用户不可写；`/usr/local/bin` 默认满足。

2. 写入配置（顶层键 `sessionStatusLine`，**不要**放在 `appearance` 下）：

   ```bash
   python3 configure.py
   ```

   它读取 `~/Library/Application Support/Claude-3p/configLibrary/_meta.json` 的 `appliedId`，在对应配置 JSON 的**顶层**写入：

   ```json
   "sessionStatusLine": { "command": "/usr/local/bin/cc-cost-statusline" }
   ```

3. 重启 Claude 桌面端。之后在「会话打开 / 一轮结束 / 窗口获得焦点 / 切换模型」时刷新。

## 数据来源与实时余额

- `~/.cc-switch/cc-switch.db`（可选，仅在装了 cc-switch 时）：`proxy_request_logs` 里桌面端传进来的 `local_xxx` 会话 id 先经
  `~/Library/Application Support/Claude-3p/claude-code-sessions/*/*/local_xxx.json` 映射到 `cliSessionId`；用来做本会话归属和 `request_model` 提示。
  没装 cc-switch（直连 `~/.claude/settings.json` → 网关）也能用：只显示今日合计 + 余额。
- workbuddy-manager 面板的 `manager.db`（`request_logs` 表）：上游返回的真实扣费 `credit`（积分）和 `cost`（人民币），以及 `cache_hit_tokens/cache_miss_tokens/cache_write_tokens`。
  通过时间戳（±4s）+ prompt/completion token 数把 cc-switch 的每条请求与面板日志一一配对，得到本会话「今日」和「本轮」（最近一次用户提问之后）的真实费用。
- **实时余额**：状态栏渲染时若发现 `request_logs` 有新请求（或距上次查询超过 10 分钟），会调用本机 manager 的
  `POST /api/accounts/refresh-credits?force=true` 向腾讯拉取最新积分并写回 `credits_snapshot`，随后从快照读取；
  没有新请求时不重复请求上游（5 秒冷却）。管理员会话 cookie 缓存在 `~/.claude/cc-cost-statusline.cookie`，
  最近一次实时查询状态在 `~/.claude/cc-cost-statusline.balance.json`；manager 未启动时自动退回本地快照。

## 需要改的地方

- **workbuddy-manager 数据库路径**：`~/.claude/cc-cost-statusline.json` 的 `wb_db`，也可用环境变量 `CC_WB_DB`。
  默认候选列表包含 `$WB_NATIVE_DIR/data/manager/manager.db`、`~/Library/Application Support/workbuddy-native-data/manager/manager.db`、
  `~/workbuddy-claude-setup/workbuddy-native/data/manager/manager.db`、`~/workbuddy/data/manager/manager.db`。Claude 桌面端启动的子进程读不到 `~/Desktop`，数据目录不要放在桌面下。
- **manager 地址 / 管理员密码**：`~/.claude/cc-cost-statusline.json` 可选 `manager_url`（默认 `http://127.0.0.1:7864`）、
  `manager_password`（默认读取 manager 数据目录的 `initial-admin-password.txt`）。
- **汇率**：`usd_cny`（默认 7.1）。桌面端启动程序时只给最小 PATH，环境变量不会传进去，要长期改请写配置文件。

## 排查

- 程序是否被调用：看 `~/.claude/cc-cost-statusline.last`，包含最后一行 stdin JSON、渲染出的纯文本和 `ERR` 错误。
- 桌面端日志：`~/Library/Logs/Claude-3p/main.log`，搜 `statusline` / `sessionStatusLine` / `Ignoring local configuration value`。
- 手动测试：

  ```bash
  echo '{"session_id":"local_xxx","model":{"id":"claude-sonnet-5","display_name":"Sonnet 5"}}' \
    | /usr/local/bin/cc-cost-statusline | cat -v
  ```

## 卸载

```bash
python3 configure.py --remove
bash uninstall.sh
```

然后重启 Claude 桌面端。
