#!/usr/bin/env bash
# 一键启动 workbuddy-manager（管理面板）+ workbuddy2api（上游网关）两个容器。
# 数据目录默认 ~/workbuddy/data（可用 WORKBUDDY_DATA 覆盖；状态栏脚本会自动找这个路径）。
# 需要已可用的 docker（macOS 上可用 Colima：brew install colima docker && colima start --cpu 2 --memory 1）
set -euo pipefail

DOCKER="$(command -v docker || true)"
[ -n "$DOCKER" ] || DOCKER=/opt/homebrew/bin/docker
[ -x "$DOCKER" ] || { echo "找不到 docker，请先安装 Docker / Colima"; exit 1; }

DATA="${WORKBUDDY_DATA:-$HOME/workbuddy/data}"
mkdir -p "$DATA"
"$DOCKER" network create workbuddy >/dev/null 2>&1 || true

if ! "$DOCKER" ps -a --format '{{.Names}}' | grep -qx workbuddy-manager; then
  "$DOCKER" run -d --name workbuddy-manager --restart unless-stopped --network workbuddy \
    --memory 512m --memory-swap 512m -p 127.0.0.1:7864:7864 \
    -e TZ=Asia/Shanghai \
    -e WB_DATA_DIR=/opt/workbuddy/manager \
    -e WB_AUTH_DIR=/opt/workbuddy/workbuddy2api/auths \
    -e WB_UPSTREAM_CONFIG=/opt/workbuddy/workbuddy2api/config.json \
    -e WB2API_BASE=http://workbuddy2api:7863 \
    -e WB2API_CONTAINER=workbuddy2api \
    -e PUID=10001 -e PGID=10001 \
    -v "$DATA:/opt/workbuddy" \
    ghcr.io/ithtelab/workbuddy-manager:latest >/dev/null
else
  "$DOCKER" start workbuddy-manager >/dev/null 2>&1 || true
fi

echo "等待 workbuddy-manager 健康..."
for i in $(seq 1 40); do
  st="$("$DOCKER" inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' workbuddy-manager 2>/dev/null || echo starting)"
  [ "$st" = "healthy" ] && break
  sleep 2
done
echo "workbuddy-manager: $st"

if ! "$DOCKER" ps -a --format '{{.Names}}' | grep -qx workbuddy2api; then
  "$DOCKER" run -d --name workbuddy2api --restart unless-stopped --network workbuddy \
    --memory 384m --memory-swap 384m --workdir /conf -e TZ=Asia/Shanghai \
    -v "$DATA/workbuddy2api:/conf" \
    --entrypoint /app/wb2api \
    ghcr.io/ithtelab/workbuddy2api:latest -config /conf/config.json >/dev/null
else
  "$DOCKER" start workbuddy2api >/dev/null 2>&1 || true
fi
sleep 3
"$DOCKER" ps -a --format '{{.Names}} | {{.Status}}' | grep -E 'workbuddy' || true

echo
echo "面板: http://127.0.0.1:7864"
if [ -f "$DATA/manager/initial-admin-password.txt" ]; then
  echo "初始管理员密码文件: $DATA/manager/initial-admin-password.txt"
else
  echo "初始管理员密码可从日志里找 (grep -A2 密码 <(docker logs workbuddy-manager 2>&1))"
fi
echo "数据目录: $DATA  （manager.db: $DATA/manager/manager.db）"
echo "注意: workbuddy2api 容器显示 unhealthy 多半是其自带健康检查没带 API Key 返回 401，以面板 /api/upstream/status 的 connected:true 为准。"
