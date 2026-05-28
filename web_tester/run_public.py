#!/usr/bin/env python3
"""
启动 Flask 服务并通过 ngrok 暴露到公网。
他人只需浏览器访问 ngrok 生成的 https 链接即可使用。
"""
import os
import sys
import time
import subprocess
import socket


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def main():
    port = 5000
    local_ip = get_local_ip()

    print("=" * 50)
    print(" three_sum 在线测试 - 公网启动脚本")
    print("=" * 50)
    print()
    print(f" 本机地址:   http://127.0.0.1:{port}")
    print(f" 局域网地址: http://{local_ip}:{port}")
    print()

    # 检查 ngrok
    ngrok_cmd = None
    for cmd in ["ngrok", "ngrok.exe"]:
        if subprocess.run([cmd, "version"], capture_output=True).returncode == 0:
            ngrok_cmd = cmd
            break

    if ngrok_cmd is None:
        print("⚠️  未检测到 ngrok，将只启动局域网服务。")
        print("   如需公网访问，请先安装 ngrok：https://ngrok.com/download")
        print("   安装后运行: ngrok config add-authtoken <你的token>")
        print()
    else:
        print("✅ 检测到 ngrok，正在启动公网隧道...")
        # 启动 ngrok 后台进程
        ngrok_proc = subprocess.Popen(
            [ngrok_cmd, "http", str(port)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # 等待 ngrok 启动并获取 URL
        time.sleep(3)
        try:
            import urllib.request
            with urllib.request.urlopen("http://127.0.0.1:4040/api/tunnels") as resp:
                import json
                data = json.loads(resp.read().decode())
                public_url = data["tunnels"][0]["public_url"]
                print(f" 🌐 公网地址: {public_url}")
                print("    把此链接发给他人即可访问！")
        except Exception as e:
            print(f" ⚠️ 获取 ngrok 公网地址失败: {e}")
        print()

    print("=" * 50)
    print(" 按 Ctrl+C 停止服务")
    print("=" * 50)
    print()

    # 启动 Flask
    os.environ["PYTHONIOENCODING"] = "utf-8"
    flask_proc = subprocess.Popen(
        [sys.executable, "app.py", "--host", "0.0.0.0", "--port", str(port)],
    )
    try:
        flask_proc.wait()
    except KeyboardInterrupt:
        print("\n正在关闭服务...")
        flask_proc.terminate()
        if ngrok_cmd:
            subprocess.run(["taskkill", "/F", "/IM", "ngrok.exe"], capture_output=True)


if __name__ == "__main__":
    main()
