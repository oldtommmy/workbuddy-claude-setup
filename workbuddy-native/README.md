# workbuddy-native

workbuddy-manager（Web 管理面板）+ workbuddy2api（上游反代网关）的 **macOS 原生（无 Docker / 无虚拟机）** 部署，一条命令启停。
内存实测约 80–110MB（Docker/Colima 约 1.1GB）。

## 首次使用（新机器）

要求：macOS（Apple Silicon 直接用内置 arm64 二进制；Intel 会自动用 Go 重建，需 `brew install go`）、Python 3.11+（推荐 `brew install python@3.12`）。不需要 Docker。

> 交给 agent 从零装机 / 想用 `wb` CLI 与 `/wb-model` 换模型：见仓库根目录 [`AGENTS.md`](../AGENTS.md)。一键自检 `wb env`（或 `python3 ../workbuddy-api/cli/wb env`）。

```bash
# 1) 解压到非 Desktop 目录（如 ~/coding/tools），不要在 ~/Desktop 下运行
cd workbuddy-native
./bootstrap.sh        # 幂等：创建 .venv、安装依赖、生成 config.json（随机 api_key）、链接做任务脚本、按需用 Go 重建二进制
./workbuddy start     # 启动上游(:7863) + 面板(:7864)，等待健康后返回（首次会自动先跑 bootstrap.sh）
./workbuddy status    # 进程 PID / RSS / 健康 / 账号数（首次为 0）
```

- 面板：http://127.0.0.1:7864 （仅监听本机）
- 管理员：`admin`，首次启动自动生成密码并写入 `data/manager/initial-admin-password.txt`
- 在面板「账号」页扫码添加 workbuddy 账号；登录态保存到 `data/workbuddy2api/auths/`
- 仓库不包含任何账号数据、API Key、管理员密码或历史请求数据库；`data/` 下的产物请不要提交到公开仓库

## 常用命令

```bash
./workbuddy start
./workbuddy status
./workbuddy stop
./workbuddy restart
./workbuddy restart-upstream
./workbuddy logs manager -f   # 面板日志；upstream 业务日志；chat 逐请求对话日志
./workbuddy logs upstream
./workbuddy logs chat
./workbuddy open              # 打开 http://127.0.0.1:7864
```

登录自启（可选）：`./workbuddy install-agent`（写入 `~/Library/LaunchAgents/com.workbuddy.native.plist`，登录时执行 `workbuddy start`）；`./workbuddy uninstall-agent` 移除。

## 目录结构

```
workbuddy-native/
├── workbuddy                 # 统一控制脚本（start/stop/restart/status/logs/open/install-agent）
├── bootstrap.sh              # 新机器首次运行（幂等）：.venv + 依赖 + config.json + scripts 链接 + 按需 Go 编译
├── .env                      # 原生模式环境变量（WB2API_MODE=native 等，全部用 $ROOT 解析）
├── app/                      # 官方 release v2.12.8（server/ 面板源码 + 已构建 web/out + upstream/ 源码）
├── bin/workbuddy2api         # 由 app/upstream 编译的 Go 二进制（CGO_ENABLED=0，arm64）
├── cc-cost-statusline.py     # 状态栏脚本副本（最新版）
├── .venv/                    # Python 虚拟环境（打包时未包含，用 bootstrap.sh 重建）
├── data/
│   ├── manager/              # 首次启动生成：manager.db、users.json、initial-admin-password.txt 等
│   └── workbuddy2api/        # config.example.json、start/stop 脚本；bootstrap.sh 生成 config.json 与 auths/
├── logs/manager.log          # 面板 stdout/stderr
└── run/                      # PID 文件
```

`data/workbuddy2api/start-workbuddy2api.sh` / `stop-workbuddy2api.sh` 是面板「重载上游」调用的原生启停脚本：
stdout 追加到 `data/server.out.log`（逐请求对话行），stderr 追加到 `data/server.err.log`（业务日志）；
`./workbuddy start` 也是调用它们。

## 原生模式要点（与 Docker 版的差异）

- 上游由 `bin/workbuddy2api -config data/workbuddy2api/config.json` 在 `data/workbuddy2api/` 目录下运行（配置里的 `./auths`、`./data/state.json` 是相对路径）。
- 面板环境变量见 `.env`：`WB2API_MODE=native`、`WB_AUTH_DIR/WB_UPSTREAM_CONFIG/WB2API_START_SCRIPT/WB2API_STOP_SCRIPT`、`WB2API_LOG_FILE`（stderr 业务日志）、`WB2API_CHAT_LOG_FILE`（stdout 对话日志，账号回填用）。
- 面板保存设置后的「自动重载上游」在 native 模式下调用启停脚本，**可用**；网页「一键更新」仍不可用，升级见下。
- 数据目录不能放在 `~/Desktop` 下，否则 Claude 桌面端启动的状态栏进程读不到 `manager.db`（`authorization denied`）。

## 升级

```bash
./workbuddy stop
# 下载新版本 release tar.gz 并解压覆盖 app/（保留 data/ 与 .env）
tar xzf workbuddy-manager-vX.Y.Z.tar.gz -C app --strip-components=1
# 重建上游二进制 + 更新 Python 依赖（需要 Go 时才重建二进制）
(cd app/upstream && CGO_ENABLED=0 /opt/homebrew/bin/go build -o ../../bin/workbuddy2api ./cmd/server)
.venv/bin/python -m pip install -r app/server/requirements.txt
./workbuddy start
```

## 与其他组件的衔接

- `wb` CLI / skill（`../workbuddy-api/`）：`bash ../workbuddy-api/install.sh` 后 `wb status` / `wb doctor` / `wb accounts login` / `wb-model`（换模型不用动 cc-switch）；`wb service start|stop|restart|status` 等价于本目录 `./workbuddy`。
- cc-switch：供应商 `workbuddy` 请求地址 `http://127.0.0.1:7864`（不要带 `/v1`），Sonnet→`deepseek-v4.1-flash`、Opus→`kimi-k3.1-pro`，无需改动（换模型用 `/wb-model`）。不装 cc-switch 也可直连 `~/.claude/settings.json`，见 `AGENTS.md`。
- 状态栏（`../cc-cost-statusline/`）：脚本默认自动找 `~/workbuddy-claude-setup/workbuddy-native/data/manager/manager.db`、`$WB_NATIVE_DIR/data/manager/manager.db`、`~/workbuddy/data/manager/manager.db`；其它位置在 `~/.claude/cc-cost-statusline.json` 里配 `wb_db`（绝对路径，且不要在 `~/Desktop` 下），`manager_url` 默认 `http://127.0.0.1:7864`。脚本会在有新请求时调用本机 manager 拉取实时余额。
- 旧 Docker 方案脚本在 `../workbuddy-claude-setup/setup-workbuddy.sh`（可选）。

## 排查

- `./workbuddy status`；`./workbuddy logs manager | upstream | chat`
- 上游 `:7863/healthz` 无鉴权时返回 401 属正常（带 config.json 里的 api_key 才是 200）；面板 `/api/upstream/status` 的 `connected:true` 为准。
- 端口被占用：先 `lsof -nP -iTCP:7864 -sTCP:LISTEN`，`./workbuddy stop` 后重试。
- 上游启动失败看 `data/workbuddy2api/data/server.err.log`；面板启动失败看 `logs/manager.log`。
- 新机器 `./bootstrap.sh` 失败：确认 Python 3.11+ 可用、网络能访问 PyPI（可先 `export https_proxy=...` 再跑）。