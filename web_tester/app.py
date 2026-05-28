import os
import sys
import shutil
import tempfile
import subprocess
from pathlib import Path
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

# 项目根目录（包含 test_three_sum.py 的目录）
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
TEST_FILE = PROJECT_ROOT / "test_three_sum.py"


def run_test_on_code(file_content: bytes) -> dict:
    """
    将用户上传的代码保存为 three_num.py，复制测试文件到临时目录并执行。
    返回包含 stdout、stderr、returncode 的字典。
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        # 1. 保存用户代码为 three_num.py（测试文件 import 的名称）
        user_module = tmpdir / "three_num.py"
        user_module.write_bytes(file_content)

        # 2. 复制测试文件到临时目录
        test_copy = tmpdir / "test_three_sum.py"
        shutil.copy(TEST_FILE, test_copy)

        # 3. 执行测试
        try:
            proc = subprocess.run(
                [sys.executable, str(test_copy)],
                cwd=str(tmpdir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "stdout": "",
                "stderr": "测试运行超时（限制 30 秒）",
                "returncode": -1,
            }
        except Exception as e:
            return {
                "success": False,
                "stdout": "",
                "stderr": f"运行测试时发生异常: {e}",
                "returncode": -1,
            }

        return {
            "success": proc.returncode == 0,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "returncode": proc.returncode,
        }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/test", methods=["POST"])
def api_test():
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "未接收到文件"}), 400

    uploaded = request.files["file"]
    if uploaded.filename == "":
        return jsonify({"ok": False, "error": "文件名为空"}), 400

    if not uploaded.filename.endswith(".py"):
        return jsonify({"ok": False, "error": "请上传 .py 文件"}), 400

    file_content = uploaded.read()
    if len(file_content) == 0:
        return jsonify({"ok": False, "error": "文件内容为空"}), 400

    result = run_test_on_code(file_content)
    return jsonify({
        "ok": True,
        "filename": uploaded.filename,
        "result": result,
    })


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0", help="绑定的地址，默认 0.0.0.0 允许局域网访问")
    parser.add_argument("--port", type=int, default=5000, help="端口号")
    parser.add_argument("--debug", action="store_true", help="开启调试模式")
    args = parser.parse_args()
    print(f"服务启动中...")
    print(f"局域网内可通过 http://<你的IP>:{args.port} 访问")
    app.run(debug=args.debug, host=args.host, port=args.port)
