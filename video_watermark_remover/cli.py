"""Command-line interface for Video Watermark Remover"""

import sys
from pathlib import Path

# Ensure project root is in sys.path for absolute imports
_project_dir = Path(__file__).parent
if str(_project_dir) not in sys.path:
    sys.path.insert(0, str(_project_dir))

import typer
from typing import Optional
from enum import Enum
from loguru import logger

app = typer.Typer(
    name="video-watermark-remover",
    help="Remove watermarks from videos using AI",
    add_completion=False
)


class Device(str, Enum):
    """Device options"""
    cpu = "cpu"
    cuda = "cuda"


class Strategy(str, Enum):
    """Detection strategy options"""
    first_frame = "first_frame"
    periodic = "periodic"
    scene_change = "scene_change"
    difference = "difference"


class Model(str, Enum):
    """Inpainting model options"""
    propainter = "propainter"
    lama = "lama"


@app.command()
def process(
    input: Path = typer.Option(..., "--input", "-i", help="Input video path"),
    output: Path = typer.Option(..., "--output", "-o", help="Output video path"),
    model: Model = typer.Option(Model.propainter, "--model", "-m", help="Inpainting model"),
    yolo_model: str = typer.Option("models/yolo.pt", "--yolo-model", help="YOLO model path"),
    device: Device = typer.Option(Device.cuda, "--device", "-d", help="Device to use"),
    fp16: bool = typer.Option(False, "--fp16", help="Use half precision"),
    strategy: Strategy = typer.Option(Strategy.periodic, "--strategy", "-s", help="Detection strategy"),
    interval: int = typer.Option(30, "--interval", help="Detection interval for periodic strategy"),
    resize: float = typer.Option(1.0, "--resize", help="Resize ratio for processing"),
    width: Optional[int] = typer.Option(None, "--width", help="Output width"),
    height: Optional[int] = typer.Option(None, "--height", help="Output height"),
    no_audio: bool = typer.Option(False, "--no-audio", help="Don't keep audio"),
):
    """Process video to remove watermarks"""
    from backend.core.processor import (
        VideoProcessor,
        ProcessingConfig,
        ProcessingMode,
    )
    from backend.core.detector import DetectionStrategy
    from backend.core.inpainter import InpaintModel
    
    # Map CLI options to enums
    strategy_map = {
        Strategy.first_frame: DetectionStrategy.FIRST_FRAME,
        Strategy.periodic: DetectionStrategy.PERIODIC,
        Strategy.scene_change: DetectionStrategy.SCENE_CHANGE,
        Strategy.difference: DetectionStrategy.DIFFERENCE,
    }
    
    model_map = {
        Model.propainter: InpaintModel.PROPINTER,
        Model.lama: InpaintModel.LAMA,
    }
    
    # Validate input
    if not input.exists():
        logger.error(f"Input video not found: {input}")
        raise typer.Exit(1)
    
    output.parent.mkdir(parents=True, exist_ok=True)
    
    # Create processor
    logger.info(f"Initializing processor (device={device.value}, fp16={fp16})...")
    processor = VideoProcessor(
        yolo_model=yolo_model,
        inpaint_model=model_map[model],
        device=device.value,
        fp16=fp16
    )
    
    # Load video
    logger.info(f"Loading video: {input}")
    info = processor.load_video(str(input))
    logger.info(f"Video info: {info.width}x{info.height} @ {info.fps}fps, "
                f"{info.total_frames} frames, {info.duration:.2f}s")
    
    # Configure processing
    config = ProcessingConfig(
        mode=ProcessingMode.AUTO,
        detection_strategy=strategy_map[strategy],
        detection_interval=interval,
        inpaint_model=model_map[model],
        fp16=fp16,
        resize_ratio=resize,
        output_width=width,
        output_height=height,
        keep_audio=not no_audio
    )
    
    # Process video
    logger.info("Starting video processing...")
    result = processor.process(str(output), config)
    
    if result.success:
        logger.info(f"✓ Processing completed successfully!")
        logger.info(f"  Output: {result.output_path}")
        logger.info(f"  Frames: {result.processed_frames}/{result.total_frames}")
        logger.info(f"  Detections: {result.detection_count}")
        logger.info(f"  Time: {result.processing_time:.2f}s")
    else:
        logger.error(f"✗ Processing failed: {result.error_message}")
        raise typer.Exit(1)
    
    processor.release()


@app.command()
def detect(
    input: Path = typer.Option(..., "--input", "-i", help="Input video path"),
    output: Path = typer.Option(..., "--output", "-o", help="Output mask directory"),
    yolo_model: str = typer.Option("models/yolo.pt", "--yolo-model", help="YOLO model path"),
    strategy: Strategy = typer.Option(Strategy.periodic, "--strategy", "-s", help="Detection strategy"),
    interval: int = typer.Option(30, "--interval", help="Detection interval"),
):
    """Detect watermarks in video (detection only)"""
    from backend.core.detector import WatermarkDetector, DetectionStrategy
    from backend.core.video_io import VideoIO
    
    # Map strategy
    strategy_map = {
        Strategy.first_frame: DetectionStrategy.FIRST_FRAME,
        Strategy.periodic: DetectionStrategy.PERIODIC,
        Strategy.scene_change: DetectionStrategy.SCENE_CHANGE,
        Strategy.difference: DetectionStrategy.DIFFERENCE,
    }
    
    if not input.exists():
        logger.error(f"Input video not found: {input}")
        raise typer.Exit(1)
    
    output.mkdir(parents=True, exist_ok=True)
    
    # Load video
    logger.info(f"Loading video: {input}")
    video_io = VideoIO(str(input))
    logger.info(f"Video: {video_io.info.width}x{video_io.info.height} @ {video_io.info.fps}fps")
    
    # Initialize detector
    detector = WatermarkDetector(model_path=yolo_model)
    
    # Read frames for detection
    logger.info(f"Reading frames (strategy={strategy.value})...")
    if strategy == Strategy.first_frame:
        frames = [video_io.read_frame(0)]
    elif strategy == Strategy.periodic:
        frames = []
        for i in range(0, video_io.info.total_frames, interval):
            frame = video_io.read_frame(i)
            if frame is not None:
                frames.append(frame)
    else:
        frames = video_io.read_frames()
    
    logger.info(f"Loaded {len(frames)} frames")
    
    # Detect watermarks
    logger.info("Detecting watermarks...")
    detections = detector.detect_video(
        frames,
        strategy=strategy_map[strategy],
        interval=interval
    )
    
    # Save masks
    logger.info(f"Saving {len(detections)} masks to {output}")
    import cv2
    import numpy as np
    
    for frame_idx, result in detections.items():
        mask_path = output / f"mask_{frame_idx:06d}.png"
        cv2.imwrite(str(mask_path), result.mask)
        logger.debug(f"Saved mask: {mask_path}")
    
    # Save summary
    summary_path = output / "detections.json"
    import json
    summary = {
        "video": str(input),
        "strategy": strategy.value,
        "total_detections": len(detections),
        "detections": [
            {
                "frame": idx,
                "confidence": result.confidence,
                "bbox": result.bbox
            }
            for idx, result in detections.items()
        ]
    }
    
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2)
    
    logger.info(f"✓ Detection completed! Found {len(detections)} watermarks")
    video_io.release()


@app.command()
def info(
    input: Path = typer.Argument(..., help="Video file path"),
):
    """Show video information"""
    from ..backend.core.video_io import VideoIO
    
    if not input.exists():
        logger.error(f"Video not found: {input}")
        raise typer.Exit(1)
    
    info = VideoIO.get_video_info(str(input))
    
    typer.echo(f"\nVideo Information:")
    typer.echo(f"  Path:      {info.path}")
    typer.echo(f"  Resolution: {info.width}x{info.height}")
    typer.echo(f"  FPS:       {info.fps}")
    typer.echo(f"  Frames:    {info.total_frames}")
    typer.echo(f"  Duration:  {info.duration:.2f}s")
    typer.echo(f"  Codec:     {info.codec}")
    typer.echo()


@app.command()
def download_models(
    model: Model = typer.Option(Model.propainter, "--model", "-m", help="Model to download"),
    output: Path = typer.Option(Path("models"), "--output", "-o", help="Output directory"),
):
    """Download model weights"""
    from backend.core.inpainter import VideoInpainter, InpaintModel
    
    model_map = {
        Model.propainter: InpaintModel.PROPINTER,
        Model.lama: InpaintModel.LAMA,
    }
    
    logger.info(f"Downloading {model.value} model to {output}")
    VideoInpainter.download_model(model_map[model], str(output))
    logger.info("Download completed!")


def main():
    """Main entry point"""
    app()


if __name__ == "__main__":
    main()
