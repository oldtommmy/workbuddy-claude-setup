---
name: cc-cost-statusline
description: Install, reconfigure, or troubleshoot the Claude Desktop session status line (the cost strip above the message box) that shows the actual upstream model, session/today workbuddy spend in CNY and credits, and the live credit balance. Use when the user asks to set up, reinstall, update, restyle, or fix that status line, or asks why it stopped showing.
---

# cc-cost-statusline

Status-line program for Claude Desktop (`sessionStatusLine` setting) backed by workbuddy-manager's SQLite DB, the local manager API, and optionally cc-switch's DB:

- workbuddy-manager `manager.db` → real upstream charge (`credit` 积分 / `cost` 人民币), today's totals, `credits_snapshot`, and the real routed model (`request_logs.mapped_model` + `realm`, incl. `global:` routing) + per-realm balances
- `~/.cc-switch/cc-switch.db` (optional, only when cc-switch is installed) → per-session request rows / `request_model` → actual `model` mapping, USD cost fallback; without it the line still shows today's totals + balance (+ 本轮 from panel rows)
- `~/Library/Application Support/Claude-3p/claude-code-sessions/*/*/<local_sid>.json` → `cliSessionId` mapping
- `POST http://127.0.0.1:7864/api/accounts/refresh-credits?force=true` → live Tencent credit balance, only when new `request_logs` appeared since the last fetch (5 s cooldown, 10 min fallback refresh)

Output format (one line): actual upstream model as routed by the gateway (no `global:`/`cn:` prefix, no leading realm tag; display name title-cased per `-` segment, e.g. `Deepseek-V4.1-Flash`) │ this session's today real spend in CNY │ this turn's real spend in CNY (requests since the latest user prompt in the session transcript) │ this session's prompt cache hit rate (`cache_read / (input + cache_read + cache_write)`, 1 decimal) │ credit balances: `积分 国内 X`, plus `· 国际 Y` (middle dot separator) only when an international account is logged in (otherwise that part and the separator are omitted entirely). No session total segment, no `~` estimate prefix.

```
Deepseek-V4.1-Flash │ 今日 ¥5.74 │ 本轮 ¥0.22 │ 缓存命中 98% │ 积分 国内 1552 · 国际 350
```

A new conversation with no proxy request rows prints an empty line (hidden). With cc-switch absent (direct connection) today's spend is the gateway-wide total for today, 本轮 sums today's panel rows since the last user prompt, and the cache hit rate uses today's panel `cache_hit / (hit + miss + write)` totals.

## Layout

Package files live together (this SKILL.md sits in `skill/` inside the package):

- `cc-cost-statusline.py` — the program (stdlib only)
- `install.sh` — `sudo install -m 755 -o root -g wheel ... /usr/local/bin/cc-cost-statusline`
- `configure.py` — edits the active `~/Library/Application Support/Claude-3p/configLibrary/<appliedId>.json` (with backup)
- `uninstall.sh`

## Install / fix

1. `bash install.sh` (needs the user's admin password; Claude cannot run sudo itself — ask the user to run it in Terminal).
2. `python3 configure.py` — writes **top-level** `"sessionStatusLine": {"command": "/usr/local/bin/cc-cost-statusline"}`. Never nest it under `"appearance"`: the desktop app rejects that key (`Ignoring local configuration value "appearance"` in `~/Library/Logs/Claude-3p/main.log`).
3. Restart Claude Desktop.
4. Verify: `~/.claude/cc-cost-statusline.last` mtime updates on session open / turn end / focus / model change; output is one line ≤200 chars using only ANSI 31–36 or 91–96 colors.

Run a manual check:
`echo '{"session_id":"local_xxx","model":{"id":"claude-sonnet-5","display_name":"Sonnet 5"}}' | /usr/local/bin/cc-cost-statusline | cat -v`

## Constraints & gotchas

- The app runs the program as the signed-in user with `cwd=/` and minimal `PATH=/usr/bin:/bin:/usr/sbin:/sbin`; the program path and every parent dir must be root-owned and not group/other-writable (hence `/usr/local/bin`). Env vars from the shell are NOT passed through.
- Output: first non-empty line, max 200 chars, 10 s timeout; only ANSI fg codes 31–36 and 91–96 render color.
- stdin JSON: `{"session_id","model":{"id","display_name"},"cost":{...}}`; `session_id` is `local_<uuid>` — map via the session metadata file's `cliSessionId`.
- The app-spawned process cannot read files under `~/Desktop` / `~/Documents` / `~/Downloads` (TCC; SQLite reports `authorization denied`). Clone the repo under the home directory (e.g. `~/workbuddy-claude-setup`: the script auto-finds `~/workbuddy-claude-setup/workbuddy-native/data/manager/manager.db`, `$WB_NATIVE_DIR/data/manager/manager.db`, `~/Library/Application Support/workbuddy-native-data/manager/manager.db`, `~/workbuddy/data/manager/manager.db`) or set `wb_db` in `~/.claude/cc-cost-statusline.json`.
- Live balance refresh uses a cached admin cookie at `~/.claude/cc-cost-statusline.cookie` and state at `~/.claude/cc-cost-statusline.balance.json`; optional config keys `manager_url`, `manager_password`, `usd_cny`, `wb_db`, `cc_db`. If manager is down it falls back to the stored snapshot. Per-realm balances map snapshot uid → realm via `request_logs.account` (`昵称(uid8)`) or the account file in `data/workbuddy2api/auths/`; accounts not yet seen default to `cn`.
- Edits to the configLibrary file need a restart of Claude Desktop.
