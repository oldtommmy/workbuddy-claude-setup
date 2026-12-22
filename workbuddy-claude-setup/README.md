# workbuddy 轻量原生网关 + Claude 状态栏配置包

在 macOS 上部署「workbuddy 轻量原生后端 + cc-switch + Claude 桌面端费用状态栏」所需的脚本与完整教程（仓库不含任何账号数据或密钥）。

## 包内目录

| 路径 | 作用 |
|---|---|
| `PROMPT.md` | 完整的部署教程（从克隆仓库到验收、排查） |
| `../workbuddy-native/` | 轻量原生后端（无 Docker/无 VM）：控制脚本、Go 上游二进制、面板源码、bootstrap 脚本、数据模板 |
| `../cc-cost-statusline/` | 状态栏独立包：脚本 + README + skill + 安装/卸载脚本 |
| `install.sh` / `configure.py` | 安装状态栏到 `/usr/local/bin` / 写入 Claude 桌面端顶层 `sessionStatusLine` 配置 |
| `setup-workbuddy.sh` | 可选的 Docker/Colima 旧方案（默认不需要） |

## 最快上手（原生版）

不要把仓库放在 `~/Desktop`（Claude 状态栏子进程读不到 `~/Desktop` 下的数据库）：

```bash
cd ~
git clone https://github.com/oldtommmy/workbuddy-claude-setup.git
cd workbuddy-claude-setup/workbuddy-native
./bootstrap.sh        # 创建 .venv、安装依赖、生成 config.json（随机 api_key）
./workbuddy start     # 启动上游 :7863 + 面板 :7864
./workbuddy status    # 健康检查；首次账号数为 0

cd ../workbuddy-claude-setup
bash install.sh       # 安装状态栏到 /usr/local/bin（需要管理员密码）
python3 configure.py  # 写入 Claude 桌面端顶层 sessionStatusLine 配置
```

然后按 `PROMPT.md` 第 2–4 步完成面板登录/扫码添加账号/创建 API Key，并写 `~/.claude/cc-cost-statusline.json` 的 `wb_db`，重启 Claude 桌面端。

## 关键值

- 面板：`http://127.0.0.1:7864`（仅本机）；初始密码首次启动时生成在 `workbuddy-native/data/manager/initial-admin-password.txt`
- cc-switch 供应商地址：`http://127.0.0.1:7864`（**不带 `/v1`**）
- 状态栏显示：`实际模型 │ 会话 ¥费用 · 积分 │ 今日 ¥费用 · 积分 │ 余 积分`
- 状态栏配置键：`sessionStatusLine` 必须在 configLibrary JSON 的**顶层**
- 状态栏实时余额：有新请求时自动调用本机 manager `POST /api/accounts/refresh-credits?force=true`
- 新对话没有请求记录时状态栏不显示
- 数据目录：`workbuddy-native/data/`（运行后生成账号登录态、API Key、面板数据库，请勿提交或公开分享）