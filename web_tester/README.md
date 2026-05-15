# three_sum 在线测试网页

基于 Flask 的 Web 应用，用于上传 `three_sum` 的 Python 实现并自动运行 `test_three_sum.py` 判题。

**核心特性**：
- 测试代码只存在于服务端（你的电脑），他人只需要浏览器即可访问。
- 支持**本机**、**局域网**、**公网**三种访问方式。

---

## 目录结构

```
web_tester/
├── app.py                  # Flask 后端
├── run.bat                 # Windows CMD 启动脚本（显示局域网 IP）
├── run.sh                  # Bash/Git Bash 启动脚本（显示局域网 IP）
├── run_public.py           # 公网启动脚本（含 ngrok 自动穿透）
├── templates/
│   └── index.html          # 前端页面
├── venv/                   # Python 虚拟环境
└── README.md               # 本文件
```

---

## 前置要求

- Python 3.x
- 已安装依赖：`pip install flask`（已装在 `venv` 中）

---

## 启动方式

### 方式一：本机使用

直接运行：

```bash
cd web_tester
source venv/Scripts/activate   # Windows Git Bash
source venv/bin/activate       # Linux / macOS
python app.py
```

浏览器打开 `http://127.0.0.1:5000` 即可使用。

---

### 方式二：局域网访问（推荐同 WiFi / 内网使用）

启动后会同时监听 `127.0.0.1` 和本机局域网 IP，同一局域网内的设备均可访问。

#### Windows（CMD / PowerShell）

```batch
cd web_tester
run.bat
```

#### Bash / Git Bash / WSL / Linux / macOS

```bash
cd web_tester
bash run.sh
```

启动后终端会显示类似如下信息：

```
========================================
  three_sum 在线测试服务
========================================

  本机地址:   http://127.0.0.1:5000
  局域网地址: http://192.168.x.x:5000

========================================
  按 Ctrl+C 停止服务
========================================
```

> ⚠️ 这里的 `192.168.x.x` 是**示例占位符**，实际运行时请查看终端输出的真实 IP。

**把局域网地址（如 `http://192.168.x.x:5000`）发给同一 WiFi / 校园网 / 实验室的同学**，他们用手机或电脑浏览器打开即可上传测试。

---

### 方式三：公网访问（任何有网的人都能打开）

如果你和对方不在同一个局域网，可以使用 **ngrok 内网穿透**。

#### 1. 安装 ngrok

访问 https://ngrok.com/download 下载 `ngrok.exe`：
- **Windows**：将 `ngrok.exe` 放到 `web_tester/` 目录下（或加入系统 PATH）。
- **Linux / macOS**：下载后放到 `/usr/local/bin` 或 `web_tester/` 目录下。

#### 2. 配置 Token（首次使用）

在 ngrok 官网注册账号，获取 authtoken，执行：

```bash
ngrok config add-authtoken <你的token>
```

#### 3. 启动公网服务

```bash
cd web_tester
source venv/Scripts/activate   # 或 source venv/bin/activate
python run_public.py
```

启动后会自动生成类似 `https://xxxx.ngrok-free.app` 的公网链接：

```
 🌐 公网地址: https://abcd1234.ngrok-free.app
    把此链接发给他人即可访问！
```

**把这个链接发给任何人，他们在全球任何有网的地方用浏览器打开即可使用**，无需安装 Python，无需下载任何测试代码。

> ⚠️ **安全提醒**：ngrok 链接会暴露你的本机服务，测试完成后请及时关闭服务，不要长期运行。

---

## 他人如何使用

无论通过哪种方式分享地址，对方只需要：

1. 用浏览器（Chrome / Edge / Safari / 手机浏览器均可）打开你分享的链接。
2. 上传写好的 `.py` 文件。
3. 点击「开始测试」。
4. 查看测试结果。

对方设备上**不需要**安装 Python、不需要 `test_three_sum.py`、不需要任何环境。

---

## 上传文件要求

上传的 `.py` 文件需要定义函数：

```python
def three_sum(nums: list[int], target: int) -> list[list[int]]:
    # 你的实现
    pass
```

文件会被服务端当作 `three_num.py` 动态导入并执行测试。

---

## 常见问题

### Q1：对方在局域网内无法打开链接？

- 检查你和对方是否连接了**同一个路由器 / 同一个 WiFi**。
- 检查 Windows 防火墙是否放行了 **5000 端口**：
  - 设置 → 更新与安全 → Windows 安全中心 → 防火墙和网络保护 → 允许应用通过防火墙 → 允许 Python 通过专用/公用网络。
- 某些校园网 / 公共 WiFi 会隔离设备（AP 隔离），此时请使用 ngrok 公网方式。

### Q2：启动时报 `No module named 'flask'`？

```bash
cd web_tester
source venv/Scripts/activate   # 激活虚拟环境
pip install flask
```

### Q3：run.bat 在 Git Bash 中无法执行？

`.bat` 文件是 Windows CMD 专用脚本，在 Git Bash 中请使用：

```bash
cd web_tester
bash run.sh
```

### Q4：如何关闭服务？

在运行服务的终端窗口按 **Ctrl+C** 即可停止 Flask。

如果使用了 ngrok，建议同时结束 ngrok 进程：

```bash
taskkill /F /IM ngrok.exe   # Windows
pkill ngrok                  # Linux / macOS
```

---

## 注意事项

1. **防火墙**：局域网分享时，若他人无法访问，优先检查防火墙设置。
2. **安全性**：ngrok 公网链接具有全球可访问性，**用完后立即关闭服务**。
3. **并发**：Flask 开发服务器并发能力有限，适合小范围教学 / 测试场景。如需高并发，请使用 gunicorn 等生产服务器。
