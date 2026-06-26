# AGENTS.md — WatermarkRemover-IOPaint

## Project Overview

Fork of [Sanster/IOPaint](https://github.com/Sanster/IOPaint) (v1.6.0) with two additions:
1. **YOLO Watermark Detection Plugin** — auto-detect watermarks in images via YOLO, integrated into IOPaint's plugin system
2. **Video Watermark Remover** (`video_watermark_remover/`) — standalone sub-project for video watermark removal using YOLO + ProPainter

## Architecture

```
WatermarkRemover-IOPaint/
├── iopaint/                    # Original IOPaint (modified)
│   ├── plugins/
│   │   └── yolo_watermark.py   # NEW: YOLO watermark detection plugin
│   ├── api.py                  # Modified: YOLO plugin config pass-through
│   ├── cli.py                  # Modified: --enable-yolo-watermark CLI flags
│   ├── schema.py               # Modified: YOLO config fields in ApiConfig
│   └── plugins/__init__.py     # Modified: YOLOWatermark registration
├── models/
│   └── yolo.pt                 # YOLO watermark detection model weights
├── web_app/                    # Frontend (React + Vite + Tailwind)
│   └── src/
│       ├── components/
│       │   ├── Editor.tsx      # Modified: auto-YOLO, mask list panel, clearMask
│       │   └── Plugins.tsx     # Modified: YOLOWatermark plugin UI entry
│       └── lib/
│           ├── states.ts       # Modified: removeExtraMask, clearMask actions
│           └── types.ts
├── video_watermark_remover/    # NEW: Video watermark removal sub-project
│   ├── backend/
│   │   ├── api/app.py          # FastAPI web backend
│   │   └── core/               # detector, inpainter, processor, video_io, mask_manager
│   ├── frontend/               # Vue3 + Vite + Tailwind web UI
│   ├── cli.py                  # CLI interface
│   └── configs/default.yaml
└── test_yolo_plugin.py         # Test for YOLO plugin
```

## Key Modifications (diff from upstream IOPaint v1.6.0)

### 1. YOLO Watermark Plugin (image)

| File | Change |
|------|--------|
| `iopaint/plugins/yolo_watermark.py` | New plugin: runs YOLO inference, generates mask from bounding boxes |
| `iopaint/plugins/__init__.py` | Registers `YOLOWatermark` in `build_plugins()` |
| `iopaint/schema.py` | `ApiConfig` +6 fields: `enable_yolo_watermark`, model path, conf, iou, max_detections, expand |
| `iopaint/cli.py` | CLI options: `--enable-yolo-watermark`, `--yolo-watermark-model`, etc. |
| `iopaint/api.py` | Passes YOLO config to `build_plugins()` |
| `web_app/src/components/Plugins.tsx` | `YOLOWatermark` enum + UI entry in plugin dropdown |
| `web_app/src/components/Editor.tsx` | Auto-YOLO on image load, per-mask Layers panel with ✕ remove |
| `web_app/src/lib/states.ts` | `removeExtraMask(index)`, `clearMask()` actions |

### 2. Video Watermark Remover (video)

Entirely new `video_watermark_remover/` directory. See its own `README.md` for details.

## Development Setup

### Prerequisites

- **Python**: 3.12.x (miniconda recommended). System `python` may point to UV's 3.13 which lacks dependencies.
- **Node.js**: for frontend build
- **CUDA**: for GPU inference (optional)

### Python Environment

```powershell
# Use miniconda Python (NOT system python)
E:\miniconda\python.exe -m pip install -r requirements.txt

# For video watermark remover
cd video_watermark_remover
E:\miniconda\python.exe -m pip install -r requirements.txt
```

### Frontend Build

```powershell
cd web_app
npm install
npm run build

# Copy dist to iopaint serving directory
# IMPORTANT: clear old assets first to avoid stale files
Remove-Item ..\iopaint\web_app\assets\* -Force
Copy-Item dist\* ..\iopaint\web_app\ -Recurse -Force
```

### Start Server

```powershell
# Image inpainting with YOLO watermark detection
E:\miniconda\python.exe main.py start --model=lama --device=cuda --port=8080 --enable-yolo-watermark
```

## Frontend Changes Detail

### Editor.tsx additions

1. **Auto-YOLO effect** — `useEffect` on `[isOriginalLoaded, file]`: when image loads and `YOLOWatermark` is in `serverConfig.plugins`, auto-calls `clearMask()` then `runRenderablePlugin(true, 'YOLOWatermark')`. Only fires on first load (`renders.length === 0`).

2. **Mask list panel** — Bottom toolbar Layers icon with badge count. Clicking opens a panel showing each `extraMask` with thumbnail + ✕ remove button. Uses `removeExtraMask(index)` from store.

3. **clearMask integration** — `clearMask()` called at start of auto-YOLO effect to prevent mask accumulation across image switches.

### states.ts additions

- `removeExtraMask(index: number)` — uses `filter` (not `splice`) to create new array, ensuring zustand shallow comparison detects the change
- `clearMask()` — already existed in IOPaint, now exposed to Editor.tsx

## Pitfalls

1. **Python path**: `python` in PATH is UV's 3.13, not miniconda 3.12. Always use `E:\miniconda\python.exe` explicitly.
2. **Frontend dist sync**: After `npm run build`, must clear `iopaint/web_app/assets/` before copying — old JS/CSS files with different hashes will accumulate.
3. **PowerShell encoding**: `Set-Content` without `-Encoding UTF8` corrupts Chinese characters in comments. Always use `[System.IO.File]::WriteAllLines()` with `[System.Text.UTF8Encoding]::new($false)`.
4. **Immer + zustand**: Use `filter` (creates new array) instead of `splice` (mutates draft) for array state updates — `splice` may not trigger zustand's shallow equality check.
5. **File changes go to WSL**: PowerShell edits via `MCP FileSystem` modify Windows files. The `patch` tool from hermes_tools operates on WSL filesystem — don't use it for Windows paths.
