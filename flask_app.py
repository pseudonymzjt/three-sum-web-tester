"""
three_sum 算法可视化平台
========================
基于 Flask 的后端，支持：
  - 文件上传 + 动态加载用户代码
  - sys.settrace 自动追踪执行过程
  - 标准化测试 + 录制可视化 steps
  - 返回 JSON 供前端动画回放

运行方式：
  python flask_app.py [--port 5000] [--debug]
"""

import os
import sys
import json
import types
import shutil
import tempfile
import subprocess
import traceback
from pathlib import Path
from flask import Flask, render_template, request, jsonify

# ---------------------------------------------------------------------------
# 项目路径
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent.resolve()
TEMPLATE_DIR = BASE_DIR / "templates"
TEST_FILE = BASE_DIR / "test_three_sum.py"

app = Flask(__name__, template_folder=str(TEMPLATE_DIR))
app.config["MAX_CONTENT_LENGTH"] = 512 * 1024  # 512 KB

# ---------------------------------------------------------------------------
# 全局 token 机制：每次上传生成一个 token，前端通过 token 获取录制结果
# ---------------------------------------------------------------------------
_recordings: dict[str, dict] = {}


# ===================================================================
#  Trace 引擎
# ===================================================================
class ThreeSumTracer:
    """
    使用 sys.settrace 追踪 three_sum 函数的执行过程。

    策略说明：
      执行前先深度复制一份 nums 列表，确保快照不被原地修改污染。
      每一行（包括进入函数的第一行）都会记录：
        - line     : 当前行号
        - nums     : nums 数组的深拷贝快照
        - pointers : 当前帧中所有「疑似指针」的变量
        - found    : 当前是否已找到解（即 ret 非空）
    """

    def __init__(self, func: types.FunctionType, nums: list, target: int):
        self.func = func
        self.nums_original = nums
        self.target = target
        self.steps: list[dict] = []
        self._func_filename = func.__code__.co_filename
        self._func_first_line = func.__code__.co_firstlineno
        # 用于检测函数返回
        self._in_scope = False
        self._last_line = None
        # 记录变量变化历史，辅助指针识别
        self._var_history: dict[str, list] = {}

    def _is_pointer_like(self, name: str, value, arr_len: int) -> bool:
        """判断一个变量是否可能是数组下标指针。

        策略：
          - 排除已知数值型变量名（total, sum, complement 等）
          - 优先识别常用指针名（i, j, k, left, right, l, r）
          - 非优选名要求值在范围内且在历史中发生过变化（至少2个不同值）
        """
        if name.startswith("_"):
            return False
        if not isinstance(value, int):
            return False
        # 排除已知的非指针变量名（数值、长度等）
        EXCLUDED = {
            "target", "t", "total", "sum", "n", "arr_len", "length", "m", "target_val",
            "complement", "complement_val", "diff", "remainder",
            "v1", "v2", "v3", "val", "value", "curr_val",
            "current", "num", "number", "idx_val",
            "s",  # sum 的缩写
            "minimum", "maximum", "min_val", "max_val",
            "count", "cnt", "counter", "index", "idx",
        }
        if name in EXCLUDED:
            return False
        # 优先识别的指针名
        PREFERRED = {"i", "j", "k", "left", "right", "l", "r", "p", "q"}
        is_preferred = name in PREFERRED
        # 检查下标范围
        in_range = (0 <= value < arr_len) or (arr_len > 0 and -arr_len <= value < 0)
        if not in_range:
            return False
        # 优选名直接接受
        if is_preferred:
            return True
        # 非优选名要求历史中有过变化
        history = self._var_history.get(name, [])
        if len(set(history)) >= 2:
            return True
        return False

    def _is_value_like(self, name: str, value) -> bool:
        """判断一个变量是否代表一个「数值」而非指针（用于 values 字段）。"""
        if not isinstance(value, int):
            return False
        if name.startswith("_"):
            return False
        # 指针类变量名不应归入 values
        if name in {"i", "j", "k", "left", "right", "l", "r", "p", "q"}:
            return False
        # 明显是数值的变量名
        VALUE_NAMES = {
            "total", "sum", "s", "complement", "diff", "remainder",
            "v1", "v2", "v3", "val", "value", "curr_val",
            "current", "num", "number", "m", "target", "t",
            "minimum", "maximum", "min_val", "max_val",
            "count", "cnt", "counter", "index", "idx",
        }
        if name in VALUE_NAMES:
            return True
        # 所有其他整型变量（非指针名，不在索引范围内）都可能是数值
        return True

    def _capture_snapshot(self, frame) -> dict:
        """从 frame 中提取 nums 快照、指针变量和数值变量。"""
        local_vars = frame.f_locals
        arr_len = len(self.nums_original)

        # 优先找真正的 nums 列表
        nums_snapshot = None
        for k, v in local_vars.items():
            if k == "nums" and isinstance(v, (list, tuple)):
                nums_snapshot = list(v)
                break

        if nums_snapshot is None:
            nums_snapshot = list(self.nums_original)

        # 记录所有整型变量的值变化（用于后续指针识别）
        for k, v in local_vars.items():
            if isinstance(v, int) and not k.startswith("_"):
                if k not in self._var_history:
                    self._var_history[k] = []
                self._var_history[k].append(v)

        # 识别指针（索引类变量）
        pointers = {}
        # 识别数值类变量
        values = {}
        for k, v in local_vars.items():
            if isinstance(v, int) and not k.startswith("_"):
                if self._is_pointer_like(k, v, len(nums_snapshot)):
                    pointers[k] = v
                elif self._is_value_like(k, v):
                    values[k] = v

        # 检查是否已经找到解——扫描所有可能的结果列表变量
        found = False
        result_list = []
        # 更全面的结果变量名列表
        result_keys = ("ret", "result", "res", "out", "output", "ans", "answer", "solutions", "sol")
        for key in result_keys:
            val = local_vars.get(key)
            if val is not None and isinstance(val, (list, tuple)):
                result_list = val
                if len(val) > 0:
                    found = True
                break

        # 如果 result_list 仍为空，再尝试查找任意名为这三个的变量
        if not result_list:
            # 对于 three_sum 结果通常存储在 result 中
            pass

        # 获取 target/m 的值
        target_val = values.get("target") or values.get("m") or self.target

        # 从 pointers 中获取三个指针的值用于 debug 计算
        i_val = pointers.get("i") or pointers.get("left")
        left_val = pointers.get("left") or pointers.get("j")
        right_val = pointers.get("right") or pointers.get("k", pointers.get("r"))
        total_val = values.get("total") or values.get("sum") or values.get("s")

        debug_payload = {}
        # 计算三个操作数的具体值
        op1_val = op2_val = op3_val = None

        if i_val is not None and isinstance(i_val, int) and 0 <= i_val < len(nums_snapshot):
            op1_val = nums_snapshot[i_val]
        if left_val is not None and isinstance(left_val, int) and 0 <= left_val < len(nums_snapshot):
            op2_val = nums_snapshot[left_val]
        if right_val is not None and isinstance(right_val, int) and 0 <= right_val < len(nums_snapshot):
            op3_val = nums_snapshot[right_val]

        if total_val is not None and op1_val is not None and op2_val is not None and op3_val is not None:
            debug_payload["calc"] = f"total = {op1_val} + {op2_val} + {op3_val} = {total_val}"
            tg = target_val if target_val is not None else self.target
            if total_val < tg:
                debug_payload["compare"] = f"total ({total_val}) < target ({tg}) → left++"
            elif total_val > tg:
                debug_payload["compare"] = f"total ({total_val}) > target ({tg}) → right--"
            else:
                debug_payload["compare"] = f"total ({total_val}) == target ({tg}) → 找到一组解!"

        # 收集已找到的三元组
        triplets = []
        if isinstance(result_list, list):
            for item in result_list:
                if isinstance(item, (list, tuple)) and len(item) == 3:
                    triplets.append(list(item))

        return {
            "line": frame.f_lineno,
            "nums": nums_snapshot,
            "pointers": pointers,
            "values": values,   # ← 新增：专门记录数值类变量
            "found": found,
            "debug": debug_payload,
            "target_val": target_val if target_val is not None else self.target,
            "result_triplets": triplets,
        }

    def _trace_callback(self, frame, event, arg):
        """sys.settrace 回调。"""
        # 只追踪目标函数的调用
        if frame.f_code.co_filename != self._func_filename:
            return self._trace_callback

        if event == "call":
            self._in_scope = True
            # 记录函数入口
            snap = self._capture_snapshot(frame)
            self.steps.append(snap)
            return self._trace_callback

        elif event == "line":
            if not self._in_scope:
                return self._trace_callback
            # 去重：如果连续两行行号相同，跳过重复记录
            snap = self._capture_snapshot(frame)
            if self._last_line != frame.f_lineno:
                self.steps.append(snap)
            self._last_line = frame.f_lineno
            return self._trace_callback

        elif event == "return":
            if self._in_scope:
                self._in_scope = False
                # 记录返回前的最后状态
                snap = self._capture_snapshot(frame)
                # 将返回值写入 found 和 result_triplets
                if isinstance(arg, list):
                    if len(arg) > 0:
                        snap["found"] = True
                        # 也更新 result_triplets
                        triplets = []
                        for item in arg:
                            if isinstance(item, (list, tuple)) and len(item) == 3:
                                triplets.append(list(item))
                        if triplets:
                            snap["result_triplets"] = triplets
                self.steps.append(snap)
            return self._trace_callback

        return self._trace_callback

    def run(self) -> list[dict]:
        """执行函数并返回 steps。"""
        # 重置
        self.steps = []
        self._in_scope = False
        self._last_line = None

        # 安装 tracer
        old_trace = sys.gettrace()
        sys.settrace(self._trace_callback)

        try:
            # 执行
            _ = self.func(list(self.nums_original), self.target)
        except Exception:
            # 即使报错也保留已录制的步骤
            pass
        finally:
            sys.settrace(old_trace)

        # 将 found 状态向后传播：一旦某步找到解，后续所有步骤也标记为 found
        found_ever = False
        for step in self.steps:
            if step.get("found"):
                found_ever = True
            elif found_ever:
                step["found"] = True

        return self.steps


# ===================================================================
#  标准化测试（与 test_three_sum.py 一致）
# ===================================================================
def _load_user_module(file_path: str):
    """动态加载用户上传的 .py 文件。"""
    file_path = str(Path(file_path).resolve())
    dir_name = os.path.dirname(file_path)
    base_name = os.path.splitext(os.path.basename(file_path))[0]

    # 从临时目录导入
    if dir_name not in sys.path:
        sys.path.insert(0, dir_name)

    # 清除缓存
    for key in list(sys.modules.keys()):
        if "three_num" in key or base_name in key:
            del sys.modules[key]

    spec = importlib.util.spec_from_file_location("three_num", file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载模块: {file_path}")

    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# 延迟 import，因为 flask_app.py 启动时不依赖 importlib
import importlib.util


def standard_test_cases() -> list[dict]:
    """返回与 test_three_sum.py 完全一致的测试用例。"""
    return [
        {"name": "基本有解（短数组）", "nums": [2, -1, 0, 3, -2, 5], "target": 0,
         "expected": [[-2, -1, 3], [-2, 0, 2]]},
        {"name": "target 在数组中但无解", "nums": [10, 20, 30], "target": 10, "expected": []},
        {"name": "target 不在数组中", "nums": [1, 2, 3, 4, 5], "target": 100, "expected": []},
        {"name": "数组长度不足", "nums": [1, 2], "target": 1, "expected": []},
        {"name": "大量重复元素且有解", "nums": [-2, -2, 0, 0, 1, 1, 2, 2, 3, 3], "target": 1,
         "expected": [[-2, 0, 3], [-2, 1, 2]]},
        {"name": "大数值范围", "nums": [1000000, 500000, -500000, 0, 200000, -200000], "target": 1000000,
         "expected": [[-500000, 500000, 1000000], [-200000, 200000, 1000000]]},
        {"name": "全相同元素", "nums": [5, 5, 5, 5, 5], "target": 5, "expected": []},
        {"name": "仅含两个不同值", "nums": [1, 1, 2, 2], "target": 1, "expected": []},
        {"name": "混合正数、负数与零", "nums": [-5, -3, -1, 0, 2, 4, 6], "target": 0,
         "expected": [[-5, -1, 6], [-3, -1, 4]]},
        {"name": "中等长度数组（10个元素）", "nums": [10, 20, 30, 40, 50, 60, 70, 80, 90, 100], "target": 60,
         "expected": [[10, 20, 30]]},
        {"name": "空数组", "nums": [], "target": 0, "expected": []},
        {"name": "单元素数组", "nums": [5], "target": 5, "expected": []},
        {"name": "双元素数组", "nums": [1, 2], "target": 2, "expected": []},
        {"name": "含重复元素，多组解且值互异",
         "nums": [-3, -1, -1, 0, 1, 2, 3, 4], "target": 1,
         "expected": [[-3, 0, 4], [-3, 1, 3], [-1, 0, 2]]},
        {"name": "target 为负数，解非正且互异",
         "nums": [-10, -8, -5, -3, -2, 0, 1], "target": -10,
         "expected": [[-8, -3, 1], [-5, -3, -2], [-8, -2, 0]]},
        {"name": "大跨度正负数，target 为正多解",
         "nums": [-100, -50, 0, 50, 100, 150], "target": 100,
         "expected": [[-100, 50, 150], [-50, 0, 150], [-50, 50, 100]]},
        {"name": "多重复值，仅一组互异解",
         "nums": [-2, -2, -2, 1, 1, 3, 3, 4], "target": 3,
         "expected": [[-2, 1, 4]]},
        {"name": "target 为最小值，无解",
         "nums": [-5, 1, 2, 3, 4], "target": -5, "expected": []},
        {"name": "target 为最大值，无解",
         "nums": [1, 2, 3, 4, 10], "target": 10, "expected": []},
        {"name": "全部正数，target 较小多解",
         "nums": [1, 2, 3, 4, 5, 6, 7], "target": 6,
         "expected": [[1, 2, 3]]},
        {"name": "存在相同数值但必须排除：数值互异约束",
         "nums": [0, 0, 0, 1, -1, 2, -2], "target": 0,
         "expected": [[-1, 0, 1], [-2, 0, 2]]},
        {"name": "高频重复元素下的过滤：只取数值互异组合",
         "nums": [2, 2, 2, 2, 4, 4, 0, -2, 6], "target": 4,
         "expected": [[6, 0, -2], [-2, 2, 4]]},
        {"name": "Target 为 0 且数组包含大量 0",
         "nums": [0, 0, 0, 0, 0, 5, -5, 2, -2], "target": 0,
         "expected": [[5, -5, 0], [2, -2, 0]]},
        {"name": "所有组合都含有重复数值：应返回空",
         "nums": [5, 5, 2, 2, 8, 8], "target": 12, "expected": []},
        {"name": "密集连续解：确保去重和互异同时生效",
         "nums": [-4, -3, -2, -1, 0, 1, 2, 3, 4], "target": 0,
         "expected": [[-4, 0, 4], [-4, 1, 3], [-3, -1, 4], [-3, 0, 3],
                       [-3, 1, 2], [-2, -1, 3], [-2, 0, 2], [-1, 0, 1]]},
        {"name": "包含负数的互异组合",
         "nums": [-10, -5, 0, 5, 10, 15, 20], "target": 5,
         "expected": [[-10, -5, 20], [-10, 0, 15], [-10, 5, 10], [-5, 0, 10]]},
        {"name": "只有一组解且正好跨越正负零",
         "nums": [-100, 50, 50, 0, 100], "target": 0,
         "expected": [[100, 0, -100]]},
        {"name": "极多重复元素的假象组合（所有合法和均包含重复元素）",
         "nums": [0, 2, 4, 4, 4, 5, 5, 6, 6, 10], "target": 10,
         "expected": [[0, 4, 6]]},
        {"name": "Target自身构成解且跨越0的复杂组合",
         "nums": [-8, -3, -2, 0, 2, 3, 5, 8], "target": 5,
         "expected": [[-8, 5, 8], [-3, 0, 8], [-3, 3, 5], [-2, 2, 5], [0, 2, 3]]},
        {"name": "超密集正向解（无重复数字，组合数量极大）",
         "nums": [1, 2, 3, 4, 5, 6, 7, 8, 9, 15], "target": 15,
         "expected": [[1, 5, 9], [1, 6, 8], [2, 4, 9], [2, 5, 8],
                       [2, 6, 7], [3, 4, 8], [3, 5, 7], [4, 5, 6]]},
        {"name": "全负数带零的精密匹配",
         "nums": [-20, -15, -12, -10, -8, -5, -4, -3, -2, -1, 0], "target": -10,
         "expected": [[-8, -2, 0], [-5, -4, -1], [-5, -3, -2]]},
        {"name": "中心对称数组（交织大量0的推导）",
         "nums": [100, 10, 20, 30, 40, -10, -20, -30, -40, 0], "target": 0,
         "expected": [[-40, 0, 40], [-30, 0, 30], [-20, 0, 20],
                       [-10, 0, 10], [-40, 10, 30], [-30, 10, 20],
                       [-30, -10, 40], [-20, -10, 30]]},
        {"name": "偶数陷阱（大量成对重复负数和正数，去重极易漏解或越界）",
         "nums": [-4, -4, -3, -3, -2, -2, -1, -1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6],
         "target": 6,
         "expected": [[-4, 4, 6], [-3, 3, 6], [-3, 4, 5], [-2, 2, 6],
                       [-2, 3, 5], [-1, 2, 5], [-1, 3, 4]]},
        {"name": "Target存在但不为0，且没有0参与的复杂组合",
         "nums": [-5, -4, -3, -1, 1, 2, 4, 6, 8], "target": 1,
         "expected": [[-5, 2, 4], [-4, -1, 6], [-4, 1, 4], [-4, -3, 8]]},
        {"name": "指数级跨度（利用量级阻断任何求和可能）",
         "nums": [1, 10, 100, 1000, 10000], "target": 10, "expected": []},
        {"name": "Target自身唯一，且必须组合另外两个相等的假象",
         "nums": [7, 2, 2, 3, 5, 9, 0], "target": 7,
         "expected": [[0, 2, 5]]},
        {"name": "大量连续0的干扰",
         "nums": [0, 0, 0, 0, 0, 0, 0], "target": 0, "expected": []},
    ]


def run_standard_tests(three_sum_func) -> dict:
    """对用户函数运行标准测试，返回测试结果统计。"""
    test_cases = standard_test_cases()
    passed = 0
    total = len(test_cases)
    details = []

    for case in test_cases:
        try:
            actual = three_sum_func(list(case["nums"]), case["target"])
        except Exception as e:
            actual = f"ERROR: {e}"

        # 比较（排序后比较，忽略顺序）
        if isinstance(actual, list):
            normalized_actual = sorted(sorted(item) for item in actual)
            normalized_expected = sorted(sorted(item) for item in case["expected"])
            is_pass = normalized_actual == normalized_expected
        else:
            is_pass = False

        if is_pass:
            passed += 1

        details.append({
            "name": case["name"],
            "nums": case["nums"],
            "target": case["target"],
            "expected": case["expected"],
            "actual": actual if isinstance(actual, list) else str(actual),
            "pass": is_pass,
        })

    return {
        "passed": passed,
        "total": total,
        "ratio": round(passed / total * 100, 1) if total > 0 else 0,
        "all_pass": passed == total,
        "details": details,
    }


# ===================================================================
#  主入口：录制 + 测试
# ===================================================================
def process_user_code(file_content: bytes, custom_overrides: tuple = None) -> dict:
    """
    完整的处理流程：
      1. 将用户代码写入临时文件
      2. 动态加载模块，获取 three_sum 函数
      3. 运行标准测试
      4. 录制典型用例的 trace steps（用于可视化回放）
      5. 清理并返回结果

    custom_overrides: (custom_nums, custom_target) 可选，用于自定义输入录制
    """
    result = {
        "test_result": None,
        "steps": None,
        "error": None,
        "source_code": file_content.decode("utf-8", errors="replace"),
    }

    # 写入临时文件
    tmp_dir = Path(tempfile.mkdtemp())
    user_file = tmp_dir / "three_num.py"
    user_file.write_bytes(file_content)

    try:
        # 动态加载
        mod = _load_user_module(str(user_file))
        if not hasattr(mod, "three_sum"):
            result["error"] = "文件中未找到 three_sum(nums, target) 函数"
            return result

        func = mod.three_sum
        if not callable(func):
            result["error"] = "three_sum 不是可调用的函数"
            return result

        # 保存源码行号映射
        source_lines = result["source_code"].splitlines()

        # 1. 标准化测试
        test_result = run_standard_tests(func)
        result["test_result"] = test_result

        # 2. 录制典型用例的执行过程（用于可视化回放）
        recording_case = None
        if custom_overrides:
            custom_nums, custom_target = custom_overrides
            recording_case = {"name": "自定义输入", "nums": custom_nums, "target": custom_target, "expected": []}
        else:
            # 找一个合适的用例来录制（有解的）
            for case in standard_test_cases():
                if len(case["expected"]) > 0 and len(case["nums"]) >= 3:
                    recording_case = case
                    break

        if recording_case is None:
            # fallback: 用第一个用例
            recording_case = standard_test_cases()[0]

        try:
            tracer = ThreeSumTracer(func, recording_case["nums"], recording_case["target"])
            steps = tracer.run()
            result["steps"] = {
                "case": recording_case,
                "steps": steps,
                "source_lines": source_lines,
            }
        except Exception as e:
            result["steps"] = {
                "case": recording_case,
                "steps": [],
                "source_lines": source_lines,
                "error": str(e),
            }

    except Exception as e:
        result["error"] = f"加载或执行出错: {e}\n{traceback.format_exc()}"
    finally:
        # 清理
        try:
            shutil.rmtree(tmp_dir)
        except Exception:
            pass
        # 清理 sys.path
        sys.path = [p for p in sys.path if str(tmp_dir) not in p]

    return result


# ===================================================================
#  Flask 路由
# ===================================================================
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/test", methods=["POST"])
def api_test():
    """
    上传文件 → 测试 + 录制 → 返回 JSON。
    与旧版 app.py 兼容。
    """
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

    # 处理
    try:
        data = process_user_code(file_content)
    except Exception as e:
        return jsonify({"ok": False, "error": f"处理异常: {e}"}), 500

    return jsonify({
        "ok": True,
        "filename": uploaded.filename,
        "result": data,
    })


@app.route("/api/visualize", methods=["POST"])
def api_visualize():
    """
    专门用于可视化录制的接口。
    支持 POST form-data 字段：
      - file: .py 文件（可选，默认定时使用标准测试的录制用例）
      - nums: 自定义数组（JSON 字符串，如 "[2, -1, 0, 3, -2, 5]"）
      - target: 自定义目标值（整数）
    """
    file_content = None
    if "file" in request.files:
        uploaded = request.files["file"]
        if uploaded.filename != "":
            file_content = uploaded.read()

    if file_content is None:
        # 没有上传文件时，使用默认模板代码
        default_code = '''def three_sum(nums, target):
    nums.sort()
    result = []
    n = len(nums)
    for i in range(n - 2):
        if i > 0 and nums[i] == nums[i - 1]:
            continue
        left, right = i + 1, n - 1
        while left < right:
            total = nums[i] + nums[left] + nums[right]
            if total < target:
                left += 1
            elif total > target:
                right -= 1
            else:
                result.append([nums[i], nums[left], nums[right]])
                while left < right and nums[left] == nums[left + 1]:
                    left += 1
                while left < right and nums[right] == nums[right - 1]:
                    right -= 1
                left += 1
                right -= 1
    return result
'''
        file_content = default_code.encode("utf-8")

    # 支持自定义输入
    custom_nums = request.form.get("nums")
    custom_target = request.form.get("target")
    use_custom = False

    if custom_nums and custom_target:
        try:
            custom_nums_list = json.loads(custom_nums)
            custom_target_int = int(custom_target)
            if isinstance(custom_nums_list, list):
                use_custom = True
        except (json.JSONDecodeError, ValueError, TypeError):
            pass

    try:
        data = process_user_code(file_content, custom_overrides=(custom_nums_list, custom_target_int) if use_custom else None)
    except Exception as e:
        return jsonify({"ok": False, "error": f"处理异常: {e}"}), 500

    if data.get("error"):
        return jsonify({"ok": False, "error": data["error"]}), 400

    return jsonify({
        "ok": True,
        "test_result": data.get("test_result"),
        "steps_data": data.get("steps"),
        "source_code": data.get("source_code"),
    })


# ===================================================================
#  入口
# ===================================================================
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="three_sum 算法可视化平台")
    parser.add_argument("--host", default="0.0.0.0", help="绑定地址")
    parser.add_argument("--port", type=int, default=5000, help="端口号")
    parser.add_argument("--debug", action="store_true", help="调试模式")
    args = parser.parse_args()

    print("=" * 50)
    print("  three_sum 算法可视化平台")
    print("=" * 50)
    print(f"  地址: http://127.0.0.1:{args.port}")
    print(f"  支持上传 .py 文件并动画回放执行过程")
    print("=" * 50)

    app.run(debug=args.debug, host=args.host, port=args.port)
