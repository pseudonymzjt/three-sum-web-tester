# Three Sum Web Tester

基于 Flask 的 Web 应用，用于上传 `three_sum` 的 Python 实现并自动运行测试判题，同时包含完整的 `three_sum` 算法实现与单元测试。

---

## 仓库结构

```
.
├── three_num.py              # three_sum 算法实现（t ∈ A，值互异，去重）
├── test_three_sum.py         # 12 组单元测试（覆盖边界、长数组、大数值等）
├── web_tester/               # Flask 在线测试 Web 服务
│   ├── app.py                # Flask 后端
│   ├── run.bat               # Windows 启动脚本
│   ├── run.sh                # Bash 启动脚本
│   ├── run_public.py         # 公网启动脚本（含 ngrok 穿透）
│   ├── templates/
│   │   └── index.html        # 前端页面
│   └── README.md             # Web 服务使用说明
├── .gitignore
└── README.md                 # 本文件
```

---

## 算法要求

`three_sum(nums, target)` 需满足：

1. 给定整型数组 `A`，元素可重复；
2. 目标值 `t` 必须属于 `A`；
3. 求解所有不重复三元组 `(a, b, c)`，其中 `a, b, c` 取自 **不同位置** 且 **值两两不同**；
4. `a + b + c = t`；
5. 输出结果按升序排列且无重复三元组；
6. 若不存在满足条件的三元组，返回空列表。

---

## 本地测试

```bash
python test_three_sum.py
```

当前包含 12 组测试用例，覆盖：
- 基本有解、无解、target 不在数组中
- 数组长度不足（< 3）、空数组、单元素数组
- 大量重复元素、全相同元素、仅含两个不同值
- 大数值范围（±1e6）、混合正数/负数/零
- 中等长度数组（10 个元素）

---

## Web 在线测试

进入 `web_tester/` 目录，按其中的 [README.md](web_tester/README.md) 启动 Flask 服务即可。

支持三种访问方式：
- **本机**：`http://127.0.0.1:5000`
- **局域网**：同一 WiFi 内设备共享
- **公网**：通过 ngrok 内网穿透

---

## License

MIT License
