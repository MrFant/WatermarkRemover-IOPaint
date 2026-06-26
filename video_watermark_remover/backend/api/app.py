"""FastAPI backend for Video Watermark Remover"""

import uuid
import shutil
import sys
from pathlib import Path
from typing import Optional, List, Dict
from queue import Queue

# Fix import path
current_dir = Path(__file__).parent
backend_dir = current_dir.parent
project_dir = backend_dir.parent
sys.path.insert(0, str(project_dir))

from fastapi import FastAPI, UploadFile, File, HTTPException, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
import cv2
import numpy as np
import base64
import io
import threading
import time

# Configure logging
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Video Watermark Remover API",
    description="API for video watermark detection and removal",
    version="0.1.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Storage paths
UPLOAD_DIR = Path("uploads")
OUTPUT_DIR = Path("outputs")
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# In-memory session storage
sessions = {}

# Progress queues for SSE
progress_queues: Dict[str, Queue] = {}

# Global detector instance
_detector = None
_detector_lock = threading.Lock()


def get_detector():
    """Get or create global detector instance"""
    global _detector
    with _detector_lock:
        if _detector is None:
            logger.info("Initializing YOLO detector...")
            try:
                from backend.core.detector import WatermarkDetector
                
                # Try multiple paths for YOLO model
                possible_paths = [
                    Path(__file__).parent.parent.parent / "models" / "yolo.pt",
                    Path(__file__).parent.parent / "models" / "yolo.pt",
                    Path("models/yolo.pt"),
                    Path.home() / ".cache" / "yolo" / "watermark.pt",
                ]
                
                yolo_path = None
                for p in possible_paths:
                    if p.exists():
                        yolo_path = p
                        break
                
                if yolo_path is None:
                    # Create a default detector without model (will return None for detections)
                    logger.warning("YOLO model not found. Detection will be unavailable.")
                    logger.info("Please place yolo.pt in one of these locations:")
                    for p in possible_paths:
                        logger.info(f"  - {p.parent}")
                    _detector = WatermarkDetector(model_path="models/yolo.pt")
                    return _detector
                
                logger.info(f"Loading YOLO model from: {yolo_path}")
                _detector = WatermarkDetector(model_path=str(yolo_path))
                
                if _detector.model is None:
                    logger.error("YOLO model failed to load")
                    raise RuntimeError("YOLO model failed to load")
                
                logger.info("YOLO detector initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize detector: {e}")
                raise
        return _detector


# Request/Response models
class SessionInfo(BaseModel):
    session_id: str
    filename: str
    fps: float
    width: int
    height: int
    total_frames: int
    duration: float


class MaskRegionRequest(BaseModel):
    start_frame: int
    end_frame: int
    mask_base64: str
    label: str = ""


class DetectionRequest(BaseModel):
    strategy: str = "periodic"
    interval: int = 30
    scene_threshold: float = 0.5


class ProcessRequest(BaseModel):
    model: str = "propainter"
    fp16: bool = False
    resize_ratio: float = 1.0
    keep_audio: bool = True


# Middleware for logging
@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"Request: {request.method} {request.url.path}")
    response = await call_next(request)
    logger.info(f"Response: {response.status_code}")
    return response


@app.get("/")
async def root():
    """Root endpoint"""
    logger.info("Root endpoint called")
    return {"message": "Video Watermark Remover API", "version": "0.1.0"}


@app.post("/api/video/upload", response_model=SessionInfo)
async def upload_video(file: UploadFile = File(...)):
    """Upload video file and create session"""
    logger.info(f"Upload request received: {file.filename}")
    
    # Validate file type
    allowed_types = [".mp4", ".avi", ".mov", ".mkv", ".wmv"]
    suffix = Path(file.filename).suffix.lower()
    if suffix not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {suffix}. Allowed: {allowed_types}"
        )
    
    # Create session
    session_id = str(uuid.uuid4())[:8]
    session_dir = UPLOAD_DIR / session_id
    session_dir.mkdir(exist_ok=True)
    
    # Save uploaded file
    video_path = session_dir / f"input{suffix}"
    with open(video_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    
    logger.info(f"Video saved to: {video_path}")
    
    # Get video info
    try:
        from backend.core.video_io import VideoIO
        info = VideoIO.get_video_info(str(video_path))
    except Exception as e:
        logger.error(f"Failed to read video: {e}")
        shutil.rmtree(session_dir)
        raise HTTPException(status_code=400, detail=f"Failed to read video: {e}")
    
    # Store session
    sessions[session_id] = {
        "video_path": str(video_path),
        "info": info,
        "masks": {},
        "processor": None
    }
    
    logger.info(f"Session created: {session_id} ({file.filename}), frames={info.total_frames}, fps={info.fps}")
    
    return SessionInfo(
        session_id=session_id,
        filename=file.filename,
        fps=info.fps,
        width=info.width,
        height=info.height,
        total_frames=info.total_frames,
        duration=info.duration
    )


@app.get("/api/video/{session_id}/frame/{frame_index}/base64")
async def get_frame_base64(session_id: str, frame_index: int):
    """Get a specific frame as base64"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    video_path = session["video_path"]
    
    try:
        cap = cv2.VideoCapture(video_path)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        ret, frame = cap.read()
        cap.release()
        
        if not ret:
            raise HTTPException(status_code=400, detail="Failed to read frame")
        
        # Encode to base64
        _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        base64_str = base64.b64encode(buffer).decode("utf-8")
        
        return {"frame_index": frame_index, "image": f"data:image/jpeg;base64,{base64_str}"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error reading frame {frame_index}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/video/{session_id}/detect")
async def detect_watermarks(session_id: str, request: DetectionRequest):
    """Detect watermarks in video"""
    logger.info(f"=== DETECTION REQUEST ===")
    logger.info(f"Session: {session_id}")
    logger.info(f"Strategy: {request.strategy}, Interval: {request.interval}")
    
    if session_id not in sessions:
        logger.error(f"Session not found: {session_id}")
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    video_path = session["video_path"]
    total_frames = session["info"].total_frames
    
    logger.info(f"Video: {video_path}, Total frames: {total_frames}")
    
    # Get detector
    try:
        detector = get_detector()
        logger.info(f"Detector ready, model loaded: {detector.model is not None}")
    except Exception as e:
        logger.error(f"Detector initialization failed: {e}")
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to load YOLO model: {str(e)}"
        )
    
    # Read frames
    from backend.core.detector import DetectionStrategy
    
    strategy_map = {
        "first_frame": DetectionStrategy.FIRST_FRAME,
        "periodic": DetectionStrategy.PERIODIC,
        "scene_change": DetectionStrategy.SCENE_CHANGE,
        "difference": DetectionStrategy.DIFFERENCE,
    }
    strategy = strategy_map.get(request.strategy, DetectionStrategy.PERIODIC)
    
    logger.info(f"Reading frames with strategy: {strategy.value}")
    
    frames = []
    frame_indices = []
    
    try:
        cap = cv2.VideoCapture(video_path)
        
        if strategy == DetectionStrategy.FIRST_FRAME:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = cap.read()
            if ret:
                frames.append(frame)
                frame_indices.append(0)
        elif strategy == DetectionStrategy.PERIODIC:
            for i in range(0, total_frames, request.interval):
                cap.set(cv2.CAP_PROP_POS_FRAMES, i)
                ret, frame = cap.read()
                if ret:
                    frames.append(frame)
                    frame_indices.append(i)
                    if len(frames) >= 50:  # Limit frames
                        break
        else:
            for i in range(0, min(total_frames, 100)):
                cap.set(cv2.CAP_PROP_POS_FRAMES, i)
                ret, frame = cap.read()
                if ret:
                    frames.append(frame)
                    frame_indices.append(i)
        
        cap.release()
    except Exception as e:
        logger.error(f"Error reading frames: {e}")
        raise HTTPException(status_code=500, detail=f"Error reading frames: {str(e)}")
    
    if not frames:
        logger.error("No frames could be read")
        raise HTTPException(status_code=400, detail="No frames could be read from video")
    
    logger.info(f"Read {len(frames)} frames for detection")
    
    # Run detection
    try:
        detections = detector.detect_video(
            frames,
            strategy=strategy,
            interval=request.interval,
            scene_threshold=request.scene_threshold
        )
        logger.info(f"Detection complete: {len(detections)} watermarks found")
    except Exception as e:
        logger.error(f"Detection failed: {e}")
        raise HTTPException(status_code=500, detail=f"Detection failed: {str(e)}")
    
    # Convert detections to response
    results = []
    for frame_idx, result in detections.items():
        _, buffer = cv2.imencode(".png", result.mask)
        mask_base64 = base64.b64encode(buffer).decode("utf-8")
        
        real_frame_idx = frame_indices[frame_idx] if frame_idx < len(frame_indices) else frame_idx
        
        results.append({
            "frame_index": real_frame_idx,
            "confidence": result.confidence,
            "bbox": result.bbox,
            "mask": f"data:image/png;base64,{mask_base64}"
        })
        
        # Store mask in session
        region_id = f"auto_{real_frame_idx}"
        session["masks"][region_id] = {
            "start_frame": real_frame_idx,
            "end_frame": real_frame_idx,
            "mask_data": f"data:image/png;base64,{mask_base64}",
            "source": "auto",
            "confidence": result.confidence
        }
    
    logger.info(f"Returning {len(results)} detections")
    
    return {
        "detections": results,
        "total": len(results)
    }


@app.post("/api/video/{session_id}/mask")
async def add_mask(session_id: str, request: MaskRegionRequest):
    """Add manual mask region"""
    logger.info(f"Add mask request: session={session_id}, frames={request.start_frame}-{request.end_frame}")
    
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    region_id = f"manual_{len(session['masks'])}"
    
    session["masks"][region_id] = {
        "start_frame": request.start_frame,
        "end_frame": request.end_frame,
        "mask_data": request.mask_base64,
        "source": "manual",
        "label": request.label
    }
    
    logger.info(f"Mask added: {region_id}")
    return {"region_id": region_id, "status": "ok"}


@app.delete("/api/video/{session_id}/mask/{region_id}")
async def delete_mask(session_id: str, region_id: str):
    """Delete mask region"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    if region_id not in session["masks"]:
        raise HTTPException(status_code=404, detail="Region not found")
    
    del session["masks"][region_id]
    return {"status": "ok"}


@app.get("/api/video/{session_id}/masks")
async def list_masks(session_id: str):
    """List all mask regions"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    
    masks = []
    for region_id, mask_data in session["masks"].items():
        masks.append({
            "region_id": region_id,
            "start_frame": mask_data["start_frame"],
            "end_frame": mask_data["end_frame"],
            "source": mask_data["source"],
            "label": mask_data.get("label", ""),
            "confidence": mask_data.get("confidence", 1.0),
            "mask_data": mask_data.get("mask_data", "")
        })
    
    return {"masks": masks}


@app.post("/api/video/{session_id}/process")
async def process_video(session_id: str, request: ProcessRequest):
    """Process video to remove watermarks (background task with progress)"""
    logger.info(f"=== PROCESS REQUEST ===")
    logger.info(f"Session: {session_id}, Model: {request.model}")
    
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    
    if not session["masks"]:
        raise HTTPException(status_code=400, detail="No masks defined. Please detect or add masks first.")
    
    # Check if already processing
    if session.get("is_processing"):
        raise HTTPException(status_code=409, detail="Video is already being processed")
    
    session["is_processing"] = True
    session["progress"] = 0
    session["progress_message"] = "Starting..."
    
    # Create progress queue
    progress_queue = Queue()
    progress_queues[session_id] = progress_queue
    
    def progress_callback(progress, message):
        session["progress"] = progress
        session["progress_message"] = message
        progress_queue.put({"progress": progress, "message": message})
    
    def process_in_background():
        try:
            from backend.core.processor import VideoProcessor, ProcessingConfig, ProcessingMode
            from backend.core.inpainter import InpaintModel
            
            model = InpaintModel.PROPINTER if request.model == "propainter" else InpaintModel.LAMA
            
            logger.info(f"Initializing processor with model: {model.value}")
            processor = VideoProcessor(
                inpaint_model=model,
                device="cuda",
                fp16=request.fp16
            )
            
            logger.info("Loading video...")
            processor.load_video(session["video_path"])
            
            # Add masks
            for region_id, mask_data in session["masks"].items():
                mask_b64 = mask_data["mask_data"]
                if "data:image" in mask_b64:
                    mask_b64 = mask_b64.split(",")[1]
                
                mask_bytes = base64.b64decode(mask_b64)
                mask_array = cv2.imdecode(
                    np.frombuffer(mask_bytes, np.uint8),
                    cv2.IMREAD_GRAYSCALE
                )
                
                processor.add_manual_mask(
                    start_frame=mask_data["start_frame"],
                    end_frame=mask_data["end_frame"],
                    mask=mask_array,
                    label=mask_data.get("label", "")
                )
            
            config = ProcessingConfig(
                mode=ProcessingMode.HYBRID,
                inpaint_model=model,
                fp16=request.fp16,
                resize_ratio=request.resize_ratio,
                keep_audio=request.keep_audio,
                progress_callback=progress_callback
            )
            
            output_path = str(OUTPUT_DIR / f"{session_id}_output.mp4")
            logger.info(f"Starting processing, output: {output_path}")
            
            result = processor.process(output_path, config)
            processor.release()
            
            if result.success:
                logger.info(f"Processing complete: {result.processed_frames} frames in {result.processing_time:.2f}s")
                session["output_path"] = output_path
                session["processing_result"] = {
                    "total_frames": result.total_frames,
                    "processed_frames": result.processed_frames,
                    "processing_time": result.processing_time
                }
                progress_queue.put({"progress": 100, "message": "Complete", "status": "completed"})
            else:
                logger.error(f"Processing failed: {result.error_message}")
                progress_queue.put({"progress": -1, "message": result.error_message, "status": "failed"})
            
        except Exception as e:
            logger.error(f"Processing error: {e}")
            import traceback
            traceback.print_exc()
            progress_queue.put({"progress": -1, "message": str(e), "status": "failed"})
        finally:
            session["is_processing"] = False
    
    # Start background thread
    thread = threading.Thread(target=process_in_background, daemon=True)
    thread.start()
    
    return {
        "status": "processing",
        "session_id": session_id,
        "message": "Video processing started"
    }


@app.get("/api/video/{session_id}/progress")
async def get_progress(session_id: str):
    """Get processing progress (SSE endpoint)"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    
    async def event_generator():
        queue = progress_queues.get(session_id)
        if queue is None:
            # Return current status
            yield f"data: {json.dumps({'progress': session.get('progress', 0), 'message': session.get('progress_message', 'Idle')})}\n\n"
            return
        
        while True:
            try:
                # Check for new message with timeout
                try:
                    msg = queue.get(timeout=0.5)
                except:
                    # Send keepalive
                    msg = {"progress": session.get("progress", 0), "message": session.get("progress_message", "")}
                
                yield f"data: {json.dumps(msg)}\n\n"
                
                # If complete or failed, stop
                if msg.get("status") in ("completed", "failed"):
                    break
                    
            except Exception as e:
                logger.error(f"SSE error: {e}")
                break
    
    import json
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@app.get("/api/video/{session_id}/status")
async def get_status(session_id: str):
    """Get current processing status"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    return {
        "is_processing": session.get("is_processing", False),
        "progress": session.get("progress", 0),
        "message": session.get("progress_message", ""),
        "has_output": Path(session.get("output_path", "")).exists() if session.get("output_path") else False
    }


@app.get("/api/video/{session_id}/download")
async def download_result(session_id: str):
    """Download processed video"""
    output_path = OUTPUT_DIR / f"{session_id}_output.mp4"
    
    if not output_path.exists():
        raise HTTPException(status_code=404, detail="Output not found")
    
    return FileResponse(
        path=str(output_path),
        media_type="video/mp4",
        filename=f"watermark_removed_{session_id}.mp4"
    )


@app.delete("/api/video/{session_id}")
async def delete_session(session_id: str):
    """Delete session and cleanup"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    
    video_path = Path(session["video_path"])
    if video_path.parent.exists():
        shutil.rmtree(video_path.parent)
    
    output_path = OUTPUT_DIR / f"{session_id}_output.mp4"
    if output_path.exists():
        output_path.unlink()
    
    del sessions[session_id]
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    logger.info("Starting Video Watermark Remover API...")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
