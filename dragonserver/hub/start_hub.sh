#!/bin/bash
# 龙族共享知识库 - 一键启动（含 Cloudflare Tunnel）
# 适配任意部署路径：脚本所在目录即服务目录
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
PY="${PYTHON:-python3}"

# 创建共享目录（与 sharing_server.py 中的 SHARE_DIRECTORY 对应）
mkdir -p data/{memory,skills,resources,logs,upload}

echo "🚀 启动龙族共享知识库服务器 (端口 3001)..."
"$PY" "$SCRIPT_DIR/sharing_server.py" &
SERVER_PID=$!
echo "  PID: $SERVER_PID"

sleep 1

echo "🌐 启动 Cloudflare Tunnel..."
"$SCRIPT_DIR/cloudflared" tunnel --url http://localhost:3001 &
TUNNEL_PID=$!
sleep 5

echo "✅ 服务已启动！按 Ctrl+C 停止"
trap "kill $SERVER_PID $TUNNEL_PID 2>/dev/null; echo '服务已停止'" SIGINT SIGTERM
wait
