#!/usr/bin/env bash
# Bash 环境下启动局域网服务
# 使用方式：cd web_tester && bash run.sh

cd "$(dirname "$0")" || exit 1

# 获取本机局域网 IP（优先方法）
LOCAL_IP=$(python3 -c "
import socket
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(('8.8.8.8', 80))
    ip = s.getsockname()[0]
    s.close()
    print(ip)
except Exception:
    print('127.0.0.1')
" 2>/dev/null || python -c "
import socket
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(('8.8.8.8', 80))
    ip = s.getsockname()[0]
    s.close()
    print(ip)
except Exception:
    print('127.0.0.1')
")

echo "========================================"
echo "  three_sum 在线测试服务"
echo "========================================"
echo ""
echo "  本机地址:   http://127.0.0.1:5000"
echo "  局域网地址: http://${LOCAL_IP}:5000"
echo ""
echo "========================================"
echo "  按 Ctrl+C 停止服务"
echo "========================================"
echo ""

export PYTHONIOENCODING=utf-8
source venv/Scripts/activate 2>/dev/null || source venv/bin/activate 2>/dev/null

python app.py --host 0.0.0.0 --port 5000
