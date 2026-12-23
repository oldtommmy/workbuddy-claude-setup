# workbuddy-claude-setup

状态栏安装/配置脚本 + 完整教程。和 `../workbuddy-native/`（wb-api 原生后端）、`../cc-cost-statusline/` 配套使用；**仓库不包含账号数据、密钥，也不包含 Claude Desktop / CC Switch 应用本体**。

## 文件

| 文件 | 作用 |
|---|---|
| `PROMPT.md` | 给新机器上 agent 的完整部署教程（检查/下载 Claude Desktop 与 CC Switch、登录、wb-api 启动、CC Switch 供应商与 Routing 配置、状态栏安装、验收与排查） |
| `install.sh` | `sudo install` 状态栏程序到 `/usr/local/bin/cc-cost-statusline`（root:wheel 755） |
| `configure.py` | 自动定位 Claude 桌面端 `configLibrary/<appliedId>.json`，备份并写入顶层 `sessionStatusLine` |
| `install-launcher.sh` | 把 `../wb-api.app` 复制到桌面并记录 workbuddy-native 路径（`~/.config/wb-api/root`） |
| `uninstall.sh` | 删除 `/usr/local/bin/cc-cost-statusline`（配置用 `configure.py --remove` 移除） |
| `cc-cost-statusline.py` | 状态栏程序副本 |
| `skill/SKILL.md` | Claude Code skill 说明 |
| `setup-workbuddy.sh` | 可选的 Docker/Colima 旧方案（默认不需要） |

## 快速步骤

```bash
# 1. 启动 wb-api 原生后端（在 ../workbuddy-native）
cd ../workbuddy-native
./bootstrap.sh && ./workbuddy start

# 2. 面板登录（http://127.0.0.1:7864）→ 扫码添加账号 → 创建 API Key

# 3. 在 CC Switch 里添加 workbuddy 自定义供应商并启用 Routing
#    Base URL: http://127.0.0.1:7864（不要带 /v1）
#    Sonnet → deepseek-v4.1-flash, Opus → kimi-k3.1-pro, Haiku → deepseek-v4.1-flash
#    完全退出并重开 Claude Desktop

# 4. 安装状态栏（在 workbuddy-claude-setup）
bash install.sh
python3 configure.py
# 写 ~/.claude/cc-cost-statusline.json（wb_db 指向 workbuddy-native/data/manager/manager.db）
# 重启 Claude Desktop
```

## 没装 Claude Desktop / CC Switch 时

本目录不包含这些 App，请按 `PROMPT.md` 第 0 步安装：

```bash
brew install --cask claude          # 或 https://claude.com/download
brew install --cask cc-switch       # 或 https://github.com/farion1231/cc-switch/releases
brew install --cask claude-code     # 可选：Claude Code CLI
brew install python@3.12
```

第一次使用 Claude Desktop 时打开应用用 Claude 账号登录（邮箱/Google/组织 SSO + 验证码），再进 Code 标签页；CC Switch 本身不需要注册，自定义供应商直接填 API Key 即可（官方订阅则切到 `Claude Official` 后在 Claude 里完成 OAuth 登录）。

## 状态栏行为

- 显示：`实际模型 │ 会话 ¥费用 · 积分 │ 今日 ¥费用 · 积分 │ 余 积分`
- 有新 workbuddy 请求时自动调用本机 manager 拉实时余额（5 秒冷却；无新请求不重复请求上游）
- 新对话没有请求记录前输出空行，不显示
- 数据源：`~/.cc-switch/cc-switch.db` + `manager.db`（`wb_db` 路径不能在 `~/Desktop` 下）
- 配置：`~/.claude/cc-cost-statusline.json`（`wb_db`、`usd_cny`、`manager_url`、可选 `manager_password`）
