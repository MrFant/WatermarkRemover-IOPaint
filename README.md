# WatermarkRemover-IOPaint

基于 [IOPaint](https://github.com/Sanster/IOPaint) v1.6.0 的二次开发，专注于**图片和视频水印去除**。

## 相比原版 IOPaint 新增了什么

### 1. YOLO 水印自动检测（图片）

原版 IOPaint 需要手动用画笔涂抹水印区域才能擦除。新增了 YOLO 水印检测插件：

- **自动检测**：打开图片后自动运行 YOLO 模型识别水印位置，生成遮罩
- **遮罩管理**：底部工具栏 Layers 按钮，可查看所有遮罩的缩略图，单独移除某个遮罩
- **手动补充**：自动检测后仍可用画笔手动添加或修改遮罩区域
- **一键擦除**：遮罩确认后松手即自动擦除（默认模式）

### 2. 视频水印去除

独立子项目 `video_watermark_remover/`，支持：

- **YOLO 水印检测**：自动检测视频中的水印位置
- **多种检测策略**：首帧检测、定期检测、场景切换检测、差异检测
- **手动标注**：Web 界面支持时间段选择和区域标注
- **ProPainter 修复**：使用专业视频修复模型
- **音频保留**：处理后保留原始音频

## 快速开始

### 环境要求

- Python 3.12（推荐 miniconda）
- NVIDIA GPU + CUDA（推荐，CPU 也可运行）
- Node.js（仅前端开发需要）

### 安装

```bash
# 安装 Python 依赖
pip install -r requirements.txt

# 下载 YOLO 模型（models/yolo.pt 已包含在仓库中）
```

### 启动（图片去水印）

```bash
# 启动 WebUI，启用 YOLO 水印检测
python main.py start --model=lama --device=cuda --port=8080 --enable-yolo-watermark
```

打开浏览器访问 `http://localhost:8080`，打开图片后自动检测水印。

### YOLO 插件参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--enable-yolo-watermark` | false | 启用 YOLO 水印检测 |
| `--yolo-watermark-model` | `models/yolo.pt` | 模型路径 |
| `--yolo-watermark-conf` | 0.6 | 置信度阈值 |
| `--yolo-watermark-iou` | 0.45 | IOU 阈值 |
| `--yolo-watermark-max-detections` | 1 | 最大检测数量 |
| `--yolo-watermark-expand` | 5 | 检测框向外扩展像素数 |

### 启动（视频去水印）

```bash
cd video_watermark_remover

# 安装依赖
pip install -r requirements.txt

# 命令行处理
python cli.py process --input video.mp4 --output output.mp4

# 仅检测水印
python cli.py detect --input video.mp4 --output masks/
```

## 使用流程

### 图片去水印

1. 启动服务（带 `--enable-yolo-watermark`）
2. 打开图片 → 自动运行 YOLO 检测水印
3. 底部 Layers 按钮查看检测到的遮罩，可单独 ✕ 移除误检的遮罩
4. 用画笔手动补充未检测到的水印区域
5. 松手自动擦除，Ctrl+S 保存

### 视频去水印

1. 使用 CLI 或 Web 界面上传视频
2. 选择检测策略（自动/手动）
3. 预览和调整检测结果
4. 处理并下载

## 项目结构

```
WatermarkRemover-IOPaint/
├── iopaint/                    # IOPaint 核心（已修改）
│   └── plugins/
│       └── yolo_watermark.py   # YOLO 水印检测插件
├── models/
│   └── yolo.pt                 # YOLO 模型权重
├── web_app/                    # 前端（React + Vite）
│   └── src/components/
│       ├── Editor.tsx          # 编辑器（自动 YOLO + 遮罩管理）
│       └── Plugins.tsx         # 插件 UI
├── video_watermark_remover/    # 视频水印去除子项目
│   ├── backend/                # FastAPI 后端
│   ├── frontend/               # Vue3 前端
│   ├── cli.py                  # CLI 接口
│   └── configs/                # 配置文件
├── AGENTS.md                   # 开发文档
└── README.md                   # 本文件
```

## 许可证

继承原项目 Apache License 2.0。
