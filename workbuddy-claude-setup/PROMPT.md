# 任务：在新 Mac 上配好轻量 workbuddy 网关 + Claude Code / cc-switch + Claude 桌面端费用状态栏

你是一名在本机 macOS 终端里工作的 agent。把本压缩包解压到这台新 Mac 后，按下面步骤部署并验证。
不用 Docker、不用虚拟机；后端使用包内的 `workbuddy-native/`（macOS 原生部署，内存约 80–110MB）。

## 压缩包结构

```
workbuddy-claude-setup/        安装脚本、本教程、README、状态栏 skill
cc-cost-statusline/            状态栏独立拷贝（脚本 + install/configure/uninstall）
workbuddy-native/              轻量原生后端（仓库不含任何账号数据与密钥）
  ├── workbuddy                统一控制脚本：start / stop / restart / status / logs / open
  ├── bootstrap.sh             首次运行：创建 .venv、安装依赖、生成 config.json（随机 api_key）
  ├── .env                     原生模式环境变量（全部用 $ROOT 相对解析）
  ├── app/                     官方 release v2.12.8 面板源码 + 已构建 web/out
  ├── bin/workbuddy2api        Apple Silicon 原生二进制（Go 编译）
  ├── cc-cost-statusline.py    状态栏脚本副本
  └── data/                    首次运行/面板操作后生成：
      ├── manager/             manager.db、users.json、initial-admin-password.txt（首次启动自动生成）
      └── workbuddy2api/       config.example.json、start/stop 脚本；config.json 与 auths/ 由 bootstrap/扫码生成
```

> 注意：仓库不含账号登录态、API Key、管理员密码或历史请求数据库。运行后生成的 `data/manager/`、`data/workbuddy2api/auths/`、`data/workbuddy2api/config.json` 属于本地私密数据，**不要提交或公开分享**。

## 0. 环境要求

- macOS（Apple Silicon；`bin/workbuddy2api` 是 arm64 二进制。若是 Intel Mac，需要 `brew install go` 后在 `app/upstream` 中重新 `CGO_ENABLED=0 go build -o ../../bin/workbuddy2api ./cmd/server`）
- Python 3.11+：`brew install python@3.12`（`bootstrap.sh` 会自动找 `/opt/homebrew/bin/python3.12`）
- 已安装 Claude Desktop（Claude Code / 3p 版均可）与 cc-switch
- 可选：`curl`、`python3`（系统自带即可）
- 不需要 Docker / Colima / 虚拟机

## 1. 放置位置（重要）

**不要解压到 `~/Desktop` 下面**：Claude 桌面端启动的状态栏子进程受系统权限限制，读不到桌面目录下的 SQLite（会报 `authorization denied`，余额和积分会缺失）。

推荐解压到家目录或普通工程目录：

```bash
mkdir -p ~/coding/tools
cd ~/coding/tools
unzip /path/to/workbuddy-claude-setup.zip
```

下面假设解压后路径为：

```
~/coding/tools/workbuddy-claude-setup
~/coding/tools/workbuddy-native
~/coding/tools/cc-cost-statusline
```

如果你已经在别处运行过 workbuddy-native 且数据在桌面下，把数据目录挪到 `~/Library/Application Support/workbuddy-native-data` 并在项目内留软链（并同步改状态栏 `wb_db`）。全新解压不需要做这一步。

## 2. 启动轻量原生后端

```bash
cd ~/coding/tools/workbuddy-native
./bootstrap.sh          # 仅首次：创建 .venv 并 pip install -r app/server/requirements.txt
./workbuddy start       # 启动上游 :7863 + 面板 :7864，等待健康后返回
./workbuddy status      # 应看到面板/上游运行中、端口 200、账号数 >= 1
```

验证：

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:7864/healthz   # 期望 200
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:7863/healthz   # 401 也正常（无鉴权时）
```

- 面板地址：`http://127.0.0.1:7864`（仅监听本机）
- 管理员账号：`admin`，首次启动会随机生成密码并写入 `data/manager/initial-admin-password.txt`
- 首次启动时账号数为 0：浏览器打开面板 →「账号」→ 添加账号 → 用微信/QQ 扫码授权；登录态保存在 `data/workbuddy2api/auths/`
- 可选后台常驻：`./workbuddy install-agent`（写 `~/Library/LaunchAgents/com.workbuddy.native.plist`，登录时自动 `start`）；`./workbuddy uninstall-agent` 移除
- 常用命令：

```bash
./workbuddy stop
./workbuddy restart
./workbuddy restart-upstream
./workbuddy logs manager -f     # 面板日志
./workbuddy logs upstream       # 上游业务日志
./workbuddy logs chat           # 逐请求对话日志
./workbuddy open                # 打开面板
```

验证面板与上游连接（需要管理员登录后的 cookie）：

```bash
PW=$(cat data/manager/initial-admin-password.txt)
curl -s -c /tmp/wbm.cookie -H 'Content-Type: application/json' \
  -d "{\"username\":\"admin\",\"password\":\"$PW\"}" http://127.0.0.1:7864/api/login
curl -s -b /tmp/wbm.cookie http://127.0.0.1:7864/api/upstream/status   # 期望含 "connected":true
curl -s -b /tmp/wbm.cookie http://127.0.0.1:7864/api/accounts         # 扫码后 total >= 1

# 创建供 cc-switch 使用的 API Key（返回 wbk_...）
curl -s -b /tmp/wbm.cookie -H 'Content-Type: application/json' -d '{"name":"cc"}' http://127.0.0.1:7864/api/keys
```

## 3. 配置 cc-switch（Claude Code → workbuddy 网关）

在 cc-switch 中编辑/新建 Claude 供应商 `workbuddy`：

| 配置项 | 值 |
|---|---|
| 请求地址（Base URL） | `http://127.0.0.1:7864`（**不要带 `/v1`**；cc-switch 会自己拼 `/v1/messages`，带 `/v1` 会变成 `/v1/v1/messages` 返回 405） |
| 接口类型 | Anthropic Messages（原生） |
| Sonnet 映射 | 实际请求模型 `deepseek-v4.1-flash` |
| Opus 映射 | 实际请求模型 `kimi-k3.1-pro` |
| Haiku 映射（若有） | 实际请求模型 `deepseek-v4.1-flash` |

要点：

- 实际请求模型名必须**全小写连字符**；若上游返回 503 `model service info not found`，换成面板/上游当前可用的模型名，不要用大写或自己加后缀。
- 在面板「API Key」里创建一个 key（上面那条 `POST /api/keys {"name":"cc"}` 会返回 `wbk_...`），cc-switch 的鉴权 token 填它或按 cc-switch 界面要求填。
- 验证网关（把 `wbk_...` 换成面板生成的 key）：

```bash
curl -s http://127.0.0.1:7864/v1/messages \
  -H "Authorization: Bearer wbk_..." \
  -H "anthropic-version: 2023-06-01" \
  -H "Content-Type: application/json" \
  -d '{"model":"deepseek-v4.1-flash","max_tokens":4,"messages":[{"role":"user","content":"hi"}]}'
# 期望返回 200 和 JSON 内容
```

- Claude Code / 桌面端需要走 cc-switch 代理（默认 `http://127.0.0.1:15721`），并在 cc-switch 里把 Claude 当前供应商切到 `workbuddy`。

## 4. 安装 Claude 桌面端费用状态栏

状态栏显示一行：`实际模型 │ 会话 ¥费用 · 积分 │ 今日 ¥费用 · 积分 │ 余 积分`，颜色只用 ANSI 31–36 / 91–96；新对话没有请求记录时输出空行（不显示）；有新消耗时会自动向本机 manager 拉取腾讯实时积分（有 5 秒冷却，无新请求不重复请求上游）。

1. 安装到 root 属主位置（桌面端安全校验要求程序及父目录不能被其他用户写；`/usr/local/bin` 默认满足）：

```bash
cd ~/coding/tools/workbuddy-claude-setup
bash install.sh        # 等价于 sudo install -m 755 -o root -g wheel cc-cost-statusline.py /usr/local/bin/cc-cost-statusline
```

2. 写状态栏配置（顶层键 `sessionStatusLine`，绝不能放在 `appearance` 下）：

```bash
python3 configure.py
```

3. 写数据源配置 `~/.claude/cc-cost-statusline.json`（`wb_db` 指向你的 workbuddy-native 数据；如果 manager 管理员密码不是初始密码，再加 `manager_password`）：

```bash
python3 - <<'PY'
import json, os
cfg = {
    "wb_db": os.path.expanduser("~/coding/tools/workbuddy-native/data/manager/manager.db"),
    "usd_cny": 7.1,
    "manager_url": "http://127.0.0.1:7864"
}
p = os.path.expanduser("~/.claude/cc-cost-statusline.json")
os.makedirs(os.path.dirname(p), exist_ok=True)
json.dump(cfg, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("已写入", p, cfg)
PY
```

   - 确保 `wb_db` 路径不在 `~/Desktop` 下（见第 1 步）。
   - 如果目录不是上面这个路径，把 `wb_db` 改成实际路径。
   - `manager_url` 默认 `http://127.0.0.1:7864`；`usd_cny` 默认 7.1；`manager_password` 默认读 manager 数据目录的 `initial-admin-password.txt`。

4. 重启 Claude 桌面端。

5. 验证：

```bash
# 触发一次并查看调试信息（包含原始 payload、渲染文本、ERR）
cat ~/.claude/cc-cost-statusline.last

# 手动测试当前会话（用你实际的 local_xxx session id）
echo '{"session_id":"local_xxx","model":{"id":"claude-sonnet-5","display_name":"Sonnet 5"}}' \
  | /usr/local/bin/cc-cost-statusline | cat -v
```

正常输出类似：

```
deepseek-v4.1-flash │ 会话 ¥4.28 · 222 积分 │ 今日 ¥4.28 · 222 积分 │ 余 1587 积分
```

## 5. 端到端验收清单

- `./workbuddy status`：面板 200、上游 200；扫码后账号数 ≥ 1
- 面板 API：`/api/upstream/status` 含 `"connected": true`；`/api/accounts`（带 cookie）`total >= 1`；`/api/keys` 能生成 `wbk_...`
- cc-switch 里用 `workbuddy` 发一条消息：`~/.cc-switch/cc-switch.db` 的 `proxy_request_logs` 最新行 `status_code=200`
- 状态栏：在 Claude 桌面端当前会话应显示 `实际模型 │ 会话 ¥… · … 积分 │ 今日 ¥… · … 积分 │ 余 … 积分`；有新的消耗后余额会更新；新开对话在没有第一条请求前不显示
- 若状态栏只显示 `¥` 没有积分，或 `.last` 里 `ERR` 有 `authorization denied`：检查 `wb_db` 是否在桌面目录、manager 是否在运行（`./workbuddy status`）
- 若状态栏不刷新：检查 `~/.claude/cc-cost-statusline.last` 的修改时间，以及 Claude 桌面端 `configLibrary/<appliedId>.json` 顶层是否有 `sessionStatusLine`

## 6. 迁移 / 日常注意

- 状态栏脚本在 manager 有新请求时调用 `POST /api/accounts/refresh-credits?force=true` 拉取实时余额；管理员会话 cookie 缓存在 `~/.claude/cc-cost-statusline.cookie`，最近查询状态在 `~/.claude/cc-cost-statusline.balance.json`（自动生成，不要放进压缩包/ZIP 分享）。
- 换机器后若账号登录态过期：打开面板重新扫码；面板启动后上游会自动重载。
- 升级 workbuddy-manager：下载新 release 解压覆盖 `app/`（保留 `data/` 与 `.env`），重建 `bin/workbuddy2api`（如有 Go 源码变更）并 `./workbuddy restart`。详见 `workbuddy-native/README.md`。
- 本包还附带 `workbuddy-claude-setup/setup-workbuddy.sh`（Docker/Colima 旧方案，可选，仅在你不想用原生版时参考）。

## 7. 常见问题

| 现象 | 处理 |
|---|---|
| 状态栏显示估算或缺余额 | 多半是 `wb_db` 指向 `~/Desktop/...` 或 manager 没启动；看 `~/.claude/cc-cost-statusline.last` 的 `ERR` |
| cc-switch 请求 405 | 请求地址去掉 `/v1` |
| 上游 503 `model service info not found` | 模型名必须全小写且当前可用，不要自行加 `-1214` 等后缀；用面板/上游返回的模型名 |
| `:7863/healthz` 返回 401 | 正常：上游健康检查不带 API Key 会 401，以面板 `/api/upstream/status` 的 `connected:true` 为准 |
| 面板端口 7864 被占用 | `lsof -nP -iTCP:7864 -sTCP:LISTEN`，先 `./workbuddy stop` 再启动 |
| 状态栏新对话不显示 | 预期行为：新对话没有请求记录前不显示，发出第一条请求后出现 |
| 状态栏余额一直不更新 | 确认 manager 在运行；若改了管理员密码，在 `~/.claude/cc-cost-statusline.json` 加 `manager_password`，或删除 cookie 文件让其重新登录 |

最后向用户汇报：面板地址、cc-switch 当前配置、状态栏实测输出（打码密钥/密码）、以及是否所有验收项通过。