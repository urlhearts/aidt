# 项目部署指南 (Windows Server)

由于您的环境是 Windows Server（腾讯云），以下是专门针对 Windows 环境的部署方案。

## 方案一：一键启动脚本 (推荐)

项目根目录提供了以下脚本：
*   **`run_server.bat`**: 启动后端服务。
*   **`build_frontend.bat`**: 构建前端静态资源 (仅在修改前端代码后需要运行)。

### 1. 环境准备
确保您的 Windows Server 已安装以下软件：
- **Python 3.10+**: [下载地址](https://www.python.org/downloads/) (安装时务必勾选 "Add Python to PATH")
- **Node.js 18+**: [下载地址](https://nodejs.org/) (用于构建前端)
- **Git** (可选): 用于拉取代码。

### 2. 获取代码
将整个项目文件夹上传到服务器（例如 `C:\Projects\PID_Project`）。

### 3. 构建前端 (可选)
如果这是首次部署或前端代码有更新，请先运行：
```cmd
build_frontend.bat
```
脚本会自动安装依赖并将构建好的文件输出到 `backend/static` 目录。

### 4. 运行服务
双击运行根目录下的 `run_server.bat` 文件。
脚本会自动：
1. 检查 Python 环境。
2. 使用清华源加速安装所有依赖库。
3. 启动 Web 服务，监听 `0.0.0.0:8000`。

看到如下提示即表示成功：
```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

---

## 方案二：手动命令行部署

如果你希望手动控制每一步，请按以下步骤操作：

### 1. 打开命令提示符 (CMD) 或 PowerShell
进入项目目录：
```cmd
cd C:\path\to\project
```

### 2. 安装依赖
进入 backend 目录并安装依赖：
```cmd
cd backend
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

> **注意**: 如果安装 `opencv-python` 速度较慢，请耐心等待或尝试多次。

### 3. 启动服务
在 `backend` 目录下运行：
```cmd
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

---

## 关键配置与注意事项

### 1. 防火墙设置 (必做)
为了让公网能访问您的服务，必须在腾讯云控制台和服务器内部防火墙开放端口。

*   **腾讯云安全组**:
    1. 登录腾讯云控制台 -> 云服务器 -> 安全组。
    2. 找到实例关联的安全组，添加入站规则。
    3. 协议端口: `TCP:8000`，来源: `0.0.0.0/0`，策略: `允许`。

*   **Windows 防火墙**:
    1. 在服务器上搜索 "高级安全 Windows Defender 防火墙"。
    2. 点击 "入站规则" -> "新建规则"。
    3. 选择 "端口" -> "TCP" -> 特定本地端口: `8000`。
    4. 选择 "允许连接" -> 下一步 -> 命名为 "PID Project Web" -> 完成。

### 2. AutoCAD 集成 (可选)
本项目包含与 AutoCAD 交互的功能 (`dwg.py`)。
*   **如果服务器安装了 AutoCAD**: 项目会自动检测并尝试调用 AutoCAD COM 接口进行图纸生成。请确保 AutoCAD 已激活且能正常运行。
*   **如果未安装 AutoCAD**: 项目会自动降级运行，跳过 AutoCAD 相关功能，不会报错。

### 3. 后台运行 (生产环境建议)
为了防止关闭远程桌面后服务停止，建议使用以下工具将服务作为 Windows 服务运行：

#### 方法 A: 使用 NSSM (推荐)
1. 下载 [NSSM](https://nssm.cc/download)。
2. 解压并将 `nssm.exe` 放入系统路径或项目目录。
3. 以管理员身份运行 CMD：
   ```cmd
   nssm install PIDService
   ```
4. 在弹出的窗口中：
   *   **Path**: 选择您的 `python.exe` 路径 (例如 `C:\Python310\python.exe`)。
   *   **Startup directory**: 选择项目的 `backend` 目录。
   *   **Arguments**: 输入 `-m uvicorn main:app --host 0.0.0.0 --port 8000`。
5. 点击 "Install service"。
6. 启动服务：`nssm start PIDService`。

#### 方法 B: 使用任务计划程序
1. 打开 "任务计划程序"。
2. 创建基本任务 -> "当计算机启动时" -> "启动程序"。
3. 程序或脚本选择 `run_server.bat`。
4. 完成后，在属性中勾选 "不管用户是否登录都要运行"。

---

## 常见问题排查

**Q: 访问 http://公网IP:8000 无法连接？**
A: 请依次检查：
1. 服务是否在运行（CMD 窗口是否有报错）。
2. 腾讯云安全组是否开放了 8000 端口。
3. Windows 服务器防火墙是否开放了 8000 端口。

**Q: 提示 `ModuleNotFoundError: No module named 'win32com'`？**
A: 这是一个 Windows 专用库，通常包含在 `pywin32` 包中。脚本会自动安装它。如果报错，请手动运行 `pip install pywin32`。

**Q: 提示 `DLL load failed` (OpenCV 相关)？**
A: 请安装 Visual C++ Redistributable 运行时库 (vc_redist.x64.exe)，这是 OpenCV 在 Windows 上的必要依赖。
