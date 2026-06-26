"""Main video processor orchestrating detection, annotation, and inpainting"""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Optional, Tuple, Dict
from dataclasses import dataclass
from enum import Enum
import logging
import subprocess
import tempfile
import shutil

logger = logging.getLogger(__name__)

from .video_io import VideoIO, VideoInfo
from .detector import WatermarkDetector, DetectionStrategy, DetectionResult
from .inpainter import VideoInpainter, InpaintModel, InpaintConfig
from .mask_manager import MaskManager, MaskSource


class ProcessingMode(Enum):
    """Video processing modes"""
    AUTO = "auto"           # Fully automatic
    MANUAL = "manual"       # Fully manual
    HYBRID = "hybrid"       # Auto detection + manual correction


@dataclass
class ProcessingConfig:
    """Video processing configuration"""
    mode: ProcessingMode = ProcessingMode.HYBRID
    detection_strategy: DetectionStrategy = DetectionStrategy.PERIODIC
    detection_interval: int = 30
    scene_threshold: float = 0.5
    inpaint_model: InpaintModel = InpaintModel.PROPINTER
    fp16: bool = False
    resize_ratio: float = 1.0
    output_width: Optional[int] = None
    output_height: Optional[int] = None
    keep_audio: bool = True
    output_codec: str = "mp4v"
    chunk_size: int = 100  # Number of frames to process at once (for memory management)
    progress_callback: Optional[callable] = None  # Callback for progress updates


@dataclass
class ProcessingResult:
    """Video processing result"""
    output_path: str
    total_frames: int
    processed_frames: int
    detection_count: int
    processing_time: float
    success: bool
    error_message: Optional[str] = None


class VideoProcessor:
    """Main video processing pipeline"""
    
    def __init__(
        self,
        yolo_model: str = "models/yolo.pt",
        inpaint_model: InpaintModel = InpaintModel.PROPINTER,
        device: str = "cuda",
        fp16: bool = False
    ):
        self.device = device
        self.fp16 = fp16
        
        # Initialize components
        self.detector = WatermarkDetector(model_path=yolo_model)
        self.inpainter = VideoInpainter(
            model=inpaint_model,
            device=device,
            fp16=fp16
        )
        self.video_io: Optional[VideoIO] = None
        self.mask_manager: Optional[MaskManager] = None
        
        logger.info(f"VideoProcessor initialized (device={device}, fp16={fp16})")
    
    def load_video(self, video_path: str) -> VideoInfo:
        """Load video file"""
        self.video_io = VideoIO(video_path)
        self.mask_manager = MaskManager(
            frame_shape=(self.video_io.info.height, self.video_io.info.width)
        )
        return self.video_io.info
    
    def detect_watermarks(
        self,
        strategy: DetectionStrategy = DetectionStrategy.PERIODIC,
        interval: int = 30,
        scene_threshold: float = 0.5
    ) -> Dict[int, DetectionResult]:
        """
        Detect watermarks in video
        
        Args:
            strategy: Detection strategy
            interval: Frame interval for periodic detection
            scene_threshold: Scene change threshold
            
        Returns:
            Dictionary of detection results
        """
        if self.video_io is None:
            raise RuntimeError("No video loaded")
        
        logger.info(f"Loading frames for detection (strategy={strategy.value})...")
        
        # For periodic/scene_change, we need to read frames
        if strategy == DetectionStrategy.FIRST_FRAME:
            frames = [self.video_io.read_frame(0)]
        elif strategy == DetectionStrategy.PERIODIC:
            # Read frames at intervals
            frames = []
            for i in range(0, self.video_io.info.total_frames, interval):
                frame = self.video_io.read_frame(i)
                if frame is not None:
                    frames.append(frame)
        elif strategy == DetectionStrategy.SCENE_CHANGE:
            # Read all frames for scene change detection
            # This is memory intensive, so we read in chunks
            frames = self.video_io.read_frames()
        elif strategy == DetectionStrategy.DIFFERENCE:
            frames = self.video_io.read_frames()
        else:
            frames = self.video_io.read_frames()
        
        logger.info(f"Loaded {len(frames)} frames for detection")
        
        # Run detection
        detections = self.detector.detect_video(
            frames,
            strategy=strategy,
            interval=interval,
            scene_threshold=scene_threshold
        )
        
        # Add to mask manager
        for frame_idx, result in detections.items():
            self.mask_manager.add_auto_mask(
                start_frame=frame_idx,
                end_frame=frame_idx,
                mask=result.mask,
                confidence=result.confidence
            )
        
        return detections
    
    def add_manual_mask(
        self,
        start_frame: int,
        end_frame: int,
        mask: np.ndarray,
        label: str = ""
    ) -> str:
        """
        Add manual mask annotation
        
        Args:
            start_frame: Start frame index
            end_frame: End frame index
            mask: Binary mask [H, W]
            label: Optional label
            
        Returns:
            Region ID
        """
        if self.mask_manager is None:
            raise RuntimeError("No video loaded")
        
        return self.mask_manager.add_manual_mask(
            start_frame=start_frame,
            end_frame=end_frame,
            mask=mask,
            label=label
        )
    
    def add_manual_mask_from_file(
        self,
        start_frame: int,
        end_frame: int,
        mask_path: str,
        label: str = ""
    ) -> str:
        """Add manual mask from file"""
        mask = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)
        if mask is None:
            raise FileNotFoundError(f"Mask file not found: {mask_path}")
        
        return self.add_manual_mask(start_frame, end_frame, mask, label)
    
    def process(
        self,
        output_path: str,
        config: Optional[ProcessingConfig] = None
    ) -> ProcessingResult:
        """
        Process video with watermark removal
        
        Args:
            output_path: Output video path
            config: Processing configuration
            
        Returns:
            Processing result
        """
        import time
        start_time = time.time()
        
        if config is None:
            config = ProcessingConfig()
        
        if self.video_io is None:
            raise RuntimeError("No video loaded")
        
        if self.mask_manager is None:
            raise RuntimeError("No video loaded")
        
        try:
            # Step 1: Detection (if auto or hybrid mode)
            detection_count = 0
            if config.mode in [ProcessingMode.AUTO, ProcessingMode.HYBRID]:
                logger.info("Step 1: Detecting watermarks...")
                detections = self.detect_watermarks(
                    strategy=config.detection_strategy,
                    interval=config.detection_interval,
                    scene_threshold=config.scene_threshold
                )
                detection_count = len(detections)
            
            total_frames = self.video_io.info.total_frames
            logger.info(f"Step 2: Processing {total_frames} frames in chunks of {config.chunk_size}...")
            
            # Process in chunks to avoid memory overflow
            temp_output = tempfile.mktemp(suffix=".mp4")
            all_result_frames = []
            
            for chunk_start in range(0, total_frames, config.chunk_size):
                chunk_end = min(chunk_start + config.chunk_size, total_frames)
                chunk_idx = chunk_start // config.chunk_size
                total_chunks = (total_frames + config.chunk_size - 1) // config.chunk_size
                
                logger.info(f"Processing chunk {chunk_idx + 1}/{total_chunks} "
                           f"(frames {chunk_start}-{chunk_end - 1})")
                
                # Report progress
                if config.progress_callback:
                    progress = (chunk_start / total_frames) * 90  # 0-90% for processing
                    config.progress_callback(progress, f"Processing frames {chunk_start}-{chunk_end - 1}")
                
                # Read chunk of frames
                frames = self.video_io.read_frames(chunk_start, chunk_end)
                
                # Generate masks for this chunk
                masks = self.mask_manager.get_masks_for_range(chunk_start, chunk_end - 1)
                
                # Inpaint chunk
                inpaint_config = InpaintConfig(
                    model=config.inpaint_model,
                    fp16=config.fp16,
                    resize_ratio=config.resize_ratio,
                    width=config.output_width,
                    height=config.output_height
                )
                
                chunk_result_frames = self.inpainter.inpaint_video(
                    frames,
                    masks,
                    config=inpaint_config
                )
                
                all_result_frames.extend(chunk_result_frames)
                
                # Free memory
                del frames, masks, chunk_result_frames
                import gc
                gc.collect()
            
            # Step 5: Write output video
            logger.info("Step 5: Writing output video...")
            if config.progress_callback:
                config.progress_callback(90, "Writing output video...")
            
            VideoIO.write_video(
                all_result_frames,
                temp_output,
                fps=self.video_io.info.fps,
                codec=config.output_codec
            )
            
            # Free memory
            del all_result_frames
            import gc
            gc.collect()
            
            # Step 6: Merge audio (if requested)
            if config.keep_audio:
                logger.info("Step 6: Merging audio...")
                if config.progress_callback:
                    config.progress_callback(95, "Merging audio...")
                self._merge_audio(
                    self.video_io.info.path,
                    temp_output,
                    output_path
                )
                # Clean up temp file
                Path(temp_output).unlink(missing_ok=True)
            else:
                # Move temp file to output
                shutil.move(temp_output, output_path)
            
            processing_time = time.time() - start_time
            
            if config.progress_callback:
                config.progress_callback(100, "Complete")
            
            logger.info(f"Processing completed in {processing_time:.2f}s")
            logger.info(f"Output saved to: {output_path}")
            
            return ProcessingResult(
                output_path=output_path,
                total_frames=total_frames,
                processed_frames=total_frames,
                detection_count=detection_count,
                processing_time=processing_time,
                success=True
            )
            
        except Exception as e:
            logger.error(f"Processing failed: {e}")
            import traceback
            traceback.print_exc()
            return ProcessingResult(
                output_path=output_path,
                total_frames=0,
                processed_frames=0,
                detection_count=0,
                processing_time=time.time() - start_time,
                success=False,
                error_message=str(e)
            )
    
    def _merge_audio(
        self,
        original_video: str,
        processed_video: str,
        output_path: str
    ):
        """Merge audio from original video with processed video"""
        try:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Use ffmpeg to merge
            cmd = [
                "ffmpeg", "-y",
                "-i", processed_video,
                "-i", original_video,
                "-c:v", "copy",
                "-c:a", "aac",
                "-map", "0:v:0",
                "-map", "1:a:0?",
                str(output_path)
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                logger.warning(f"ffmpeg audio merge failed: {result.stderr}")
                # Fall back to just copying the video
                shutil.copy2(processed_video, output_path)
            
        except FileNotFoundError:
            logger.warning("ffmpeg not found, skipping audio merge")
            shutil.copy2(processed_video, output_path)
        except Exception as e:
            logger.warning(f"Audio merge failed: {e}")
            shutil.copy2(processed_video, output_path)
    
    def get_preview(
        self,
        frame_index: int,
        show_mask: bool = True
    ) -> np.ndarray:
        """Get preview of a frame with mask overlay"""
        if self.video_io is None:
            raise RuntimeError("No video loaded")
        
        frame = self.video_io.read_frame(frame_index)
        if frame is None:
            raise ValueError(f"Invalid frame index: {frame_index}")
        
        if show_mask and self.mask_manager:
            mask = self.mask_manager.get_mask_for_frame(frame_index)
            if np.any(mask):
                # Create red overlay for mask
                overlay = frame.copy()
                overlay[mask > 0] = [255, 0, 0]  # Red
                frame = cv2.addWeighted(frame, 0.7, overlay, 0.3, 0)
        
        return frame
    
    def release(self):
        """Release resources"""
        if self.video_io:
            self.video_io.release()
        logger.info("VideoProcessor released")
    
    def __del__(self):
        self.release()
