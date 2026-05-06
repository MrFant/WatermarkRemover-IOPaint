# Video Watermark Remover

基于AI的视频水印去除工具，支持自动检测和手动标注。

## 功能特性

- **YOLO水印检测**：自动检测视频中的水印位置
- **多种检测策略**：首帧检测、定期检测、场景切换检测、差异检测
- **手动标注**：支持时间段选择和区域标注
- **ProPainter修复**：使用专业视频修复模型
- **音频保留**：处理后保留原始音频

## 安装

```bash
# 安装依赖
pip install -r requirements.txt

# 下载模型
python cli.py download-models --model propainter
```

## 使用方法

### 命令行模式

```bash
# 处理视频（自动检测）
python cli.py process --input video.mp4 --output output.mp4

# 指定检测策略
python cli.py process --input video.mp4 --output output.mp4 --strategy periodic --interval 30

# 仅检测水印
python cli.py detect --input video.mp4 --output masks/

# 查看视频信息
python cli.py info video.mp4
```

### Python API

```python
from backend.core import VideoProcessor, ProcessingConfig, ProcessingMode

# 创建处理器
processor = VideoProcessor(
    yolo_model="models/yolo.pt",
    device="cuda"
)

# 加载视频
processor.load_video("input.mp4")

# 自动检测水印
processor.detect_watermarks(strategy="periodic", interval=30)

# 添加手动标注（可选）
processor.add_manual_mask(
    start_frame=100,
    end_frame=200,
    mask=mask_array,
    label="watermark"
)

# 处理视频
result = processor.process("output.mp4")
```

## 检测策略

| 策略 | 说明 | 适用场景 |
|------|------|----------|
| `first_frame` | 仅检测首帧 | 静态水印，从头到尾都在 |
| `periodic` | 每N帧检测一次 | 水印持续时间较长 |
| `scene_change` | 场景切换时检测 | 水印在场景切换时出现 |
| `difference` | 帧差异大时检测 | 水印突然出现/消失 |

## 项目结构

```
video_watermark_remover/
├── backend/
│   ├── api/          # FastAPI接口（Web模式）
│   ├── core/         # 核心处理模块
│   │   ├── video_io.py      # 视频读写
│   │   ├── detector.py      # 水印检测
│   │   ├── inpainter.py     # 视频修复
│   │   ├── mask_manager.py  # 遮罩管理
│   │   └── processor.py     # 主处理器
│   └── models/       # 模型文件
├── frontend/         # 前端界面（Web模式）
├── configs/          # 配置文件
├── tests/            # 测试
├── cli.py            # 命令行接口
└── setup.py          # 安装配置
```

## 许可证

MIT License

## 致谢

- [ProPainter](https://github.com/sczhou/ProPainter) - 视频修复模型
- [IOPaint](https://github.com/Sanster/IOPaint) - 图像修复框架
- [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) - 目标检测
