"""FastAPI backend for Video Watermark Remover"""

import uuid
import shutil
from pathlib import Path
from typing import Optional, List
from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from loguru import logger
import cv2
import numpy as np
import base64
import io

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


class SessionInfo(BaseModel):
    """Video session information"""
    session_id: str
    filename: str
    fps: float
    width: int
    height: int
    total_frames: int
    duration: float


class MaskRegionRequest(BaseModel):
    """Mask region request"""
    start_frame: int
    end_frame: int
    mask_base64: str  # Base64 encoded mask image
    label: str = ""


class DetectionRequest(BaseModel):
    """Detection request"""
    strategy: str = "periodic"
    interval: int = 30
    scene_threshold: float = 0.5


class ProcessRequest(BaseModel):
    """Process request"""
    model: str = "propainter"
    fp16: bool = False
    resize_ratio: float = 1.0
    keep_audio: bool = True


@app.get("/")
async def root():
    """Root endpoint"""
    return {"message": "Video Watermark Remover API", "version": "0.1.0"}


@app.post("/api/video/upload", response_model=SessionInfo)
async def upload_video(file: UploadFile = File(...)):
    """Upload video file and create session"""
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
    
    # Get video info
    try:
        from backend.core.video_io import VideoIO
        info = VideoIO.get_video_info(str(video_path))
    except Exception as e:
        shutil.rmtree(session_dir)
        raise HTTPException(status_code=400, detail=f"Failed to read video: {e}")
    
    # Store session
    sessions[session_id] = {
        "video_path": str(video_path),
        "info": info,
        "masks": {},  # region_id -> mask data
        "processor": None
    }
    
    logger.info(f"Session created: {session_id} ({file.filename})")
    
    return SessionInfo(
        session_id=session_id,
        filename=file.filename,
        fps=info.fps,
        width=info.width,
        height=info.height,
        total_frames=info.total_frames,
        duration=info.duration
    )


@app.get("/api/video/{session_id}/frame/{frame_index}")
async def get_frame(session_id: str, frame_index: int):
    """Get a specific frame from video"""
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
        
        # Encode to JPEG
        _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        
        return StreamingResponse(
            io.BytesIO(buffer.tobytes()),
            media_type="image/jpeg"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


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
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/video/{session_id}/detect")
async def detect_watermarks(session_id: str, request: DetectionRequest):
    """Detect watermarks in video"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    
    try:
        from backend.core.detector import WatermarkDetector, DetectionStrategy
        
        # Map strategy
        strategy_map = {
            "first_frame": DetectionStrategy.FIRST_FRAME,
            "periodic": DetectionStrategy.PERIODIC,
            "scene_change": DetectionStrategy.SCENE_CHANGE,
            "difference": DetectionStrategy.DIFFERENCE,
        }
        
        strategy = strategy_map.get(request.strategy, DetectionStrategy.PERIODIC)
        
        # Initialize detector
        detector = WatermarkDetector()
        
        # Read frames for detection
        cap = cv2.VideoCapture(session["video_path"])
        total_frames = session["info"].total_frames
        
        frames = []
        frame_indices = []
        
        if strategy == DetectionStrategy.FIRST_FRAME:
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
        else:
            for i in range(total_frames):
                ret, frame = cap.read()
                if ret:
                    frames.append(frame)
                    frame_indices.append(i)
        
        cap.release()
        
        # Run detection
        detections = detector.detect_video(
            frames,
            strategy=strategy,
            interval=request.interval,
            scene_threshold=request.scene_threshold
        )
        
        # Convert detections to response
        results = []
        for frame_idx, result in detections.items():
            # Encode mask to base64
            _, buffer = cv2.imencode(".png", result.mask)
            mask_base64 = base64.b64encode(buffer).decode("utf-8")
            
            results.append({
                "frame_index": frame_indices[frame_idx] if frame_idx < len(frame_indices) else frame_idx,
                "confidence": result.confidence,
                "bbox": result.bbox,
                "mask": f"data:image/png;base64,{mask_base64}"
            })
        
        # Store masks in session
        for r in results:
            region_id = f"auto_{r['frame_index']}"
            session["masks"][region_id] = {
                "start_frame": r["frame_index"],
                "end_frame": r["frame_index"],
                "mask_data": r["mask"],
                "source": "auto",
                "confidence": r["confidence"]
            }
        
        return {
            "detections": results,
            "total": len(results)
        }
        
    except Exception as e:
        logger.error(f"Detection failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/video/{session_id}/mask")
async def add_mask(session_id: str, request: MaskRegionRequest):
    """Add manual mask region"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    
    # Generate region ID
    region_id = f"manual_{len(session['masks'])}"
    
    # Store mask
    session["masks"][region_id] = {
        "start_frame": request.start_frame,
        "end_frame": request.end_frame,
        "mask_data": request.mask_base64,
        "source": "manual",
        "label": request.label
    }
    
    logger.info(f"Added mask: {region_id} (frames {request.start_frame}-{request.end_frame})")
    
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
            "confidence": mask_data.get("confidence", 1.0)
        })
    
    return {"masks": masks}


@app.post("/api/video/{session_id}/process")
async def process_video(session_id: str, request: ProcessRequest):
    """Process video to remove watermarks"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[session_id]
    
    try:
        from backend.core.processor import VideoProcessor, ProcessingConfig, ProcessingMode
        from backend.core.inpainter import InpaintModel
        
        # Initialize processor
        model = InpaintModel.PROPINTER if request.model == "propainter" else InpaintModel.LAMA
        processor = VideoProcessor(
            inpaint_model=model,
            device="cuda",
            fp16=request.fp16
        )
        
        # Load video
        processor.load_video(session["video_path"])
        
        # Add masks to processor
        for region_id, mask_data in session["masks"].items():
            # Decode mask from base64
            if "data:image" in mask_data["mask_data"]:
                # Remove data URL prefix
                mask_b64 = mask_data["mask_data"].split(",")[1]
            else:
                mask_b64 = mask_data["mask_data"]
            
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
        
        # Configure processing
        config = ProcessingConfig(
            mode=ProcessingMode.HYBRID,
            inpaint_model=model,
            fp16=request.fp16,
            resize_ratio=request.resize_ratio,
            keep_audio=request.keep_audio
        )
        
        # Process video
        output_path = str(OUTPUT_DIR / f"{session_id}_output.mp4")
        result = processor.process(output_path, config)
        
        processor.release()
        
        if result.success:
            return {
                "status": "completed",
                "output_path": output_path,
                "total_frames": result.total_frames,
                "processed_frames": result.processed_frames,
                "processing_time": result.processing_time
            }
        else:
            raise HTTPException(status_code=500, detail=result.error_message)
        
    except Exception as e:
        logger.error(f"Processing failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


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
    
    # Cleanup files
    video_path = Path(session["video_path"])
    if video_path.parent.exists():
        shutil.rmtree(video_path.parent)
    
    output_path = OUTPUT_DIR / f"{session_id}_output.mp4"
    if output_path.exists():
        output_path.unlink()
    
    del sessions[session_id]
    
    return {"status": "ok"}


def run_server(host: str = "0.0.0.0", port: int = 8000):
    """Run the API server"""
    import uvicorn
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run_server()
