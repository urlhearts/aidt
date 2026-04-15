# PID 智能图纸系统 (PID Intelligent Drawing System)

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Vue](https://img.shields.io/badge/frontend-Vue3-green.svg)
![Python](https://img.shields.io/badge/backend-FastAPI-yellow.svg)

## 📖 项目简介 (Introduction)

**PID 智能图纸系统** 是一款集成了 AI 识别与 Web 编辑功能的现代化工程图纸处理工具。它致力于解决传统 PID（管道仪表流程图）数字化困难的问题，通过计算机视觉技术自动识别图纸中的元器件与管线，并提供强大的在线编辑功能，支持将识别结果导出为可编辑的工程文件（DXF/DWG、JSON、SVG 等）。

本项目特别适用于化工、石油、能源等行业的工程图纸数字化与重绘工作。

## ✨ 核心功能 (Key Features)

*   **智能识别 (Intelligent Detection)**
    *   **OCR 文字识别**：基于 PaddleOCR，精准识别图纸中的标签与文字。
    *   **元器件检测**：自动定位阀门、泵、储罐等设备符号。
    *   **管线拓扑提取**：智能识别水平、垂直及倾斜管线，并自动处理交叉与连接关系。

*   **可视化编辑器 (Visual Editor)**
    *   **Web 画布**：基于 SVG/Canvas 的高性能绘图引擎。
    *   **交互编辑**：支持拖拽、缩放、连线自动吸附、属性修改。
    *   **符号库管理**：内置丰富的 PID 标准符号库，支持自定义扩展。

*   **多格式导出 (Export)**
    *   **CAD 兼容**：一键导出 `.dwg` / `.dxf` 格式，完美兼容 AutoCAD。
    *   **矢量图形**：支持导出 `.svg` 与高清 `.pdf`。
    *   **BOM 表生成**：自动统计元器件与管线数量，生成 Excel 材料清单。

## 🛠️ 技术栈 (Tech Stack)

### 前端 (Frontend)
*   **框架**: Vue 3 + Vite
*   **状态管理**: Pinia
*   **样式**: CSS3 Variables (支持深色模式)
*   **图形库**: HTML5 Canvas / SVG

### 后端 (Backend)
*   **框架**: FastAPI (Python)
*   **计算机视觉**: OpenCV, NumPy
*   **OCR**: PaddleOCR
*   **CAD 处理**: ezdxf
*   **数据处理**: Pandas, OpenPyXL

## 📂 目录结构 (Directory Structure)

```bash
PID_project3/
├── frontend/           # Vue 3 前端项目
│   ├── src/            # 源代码
│   ├── public/         # 静态资源
│   └── package.json    # 依赖配置
├── backend/            # Python 后端服务
│   ├── main.py         # FastAPI 入口文件
│   ├── dwg.py          # CAD 导出逻辑
│   ├── utils/          # 工具函数库 (CV算法等)
│   ├── input/          # 输入图片目录
│   └── output/         # 处理结果目录
└── README.md           # 项目说明文档
```

## 🚀 快速开始 (Quick Start)

### 1. 环境准备
*   Node.js (v16+)
*   Python (v3.8+)
*   Visual Studio Code (推荐)

### 2. 后端启动
进入 `backend` 目录并安装依赖（建议使用虚拟环境）：

```bash
cd backend
# 安装依赖 (假设有 requirements.txt，或手动安装核心库)
pip install fastapi uvicorn opencv-python paddleocr ezdxf python-dotenv openpyxl

# 启动服务
uvicorn main:app --reload --host 0.0.0.0 --port 8002
```

### 3. 前端启动
进入 `frontend` 目录：

```bash
cd frontend
# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

打开浏览器访问 `http://localhost:5173` 即可使用。

## 📝 使用指南
1.  **导入图纸**：点击工具栏的“导入”按钮，上传图片或 PDF 文件。
2.  **智能转换**：点击“转成可编辑图纸”，系统将自动识别图元和管线。
3.  **校对编辑**：
    *   使用选择工具 `(V)` 调整元件位置。
    *   使用连线工具 `(L)` 补充遗漏管线。
    *   右键点击元件可快速替换符号（支持水平/垂直方向自动适配）。
4.  **导出成果**：点击“导出”按钮，选择需要的格式（DWG/PDF/BOM）进行下载。

---
*Developed by [Your Team/Name]*
