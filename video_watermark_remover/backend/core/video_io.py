"""Video I/O utilities for reading and writing video files"""

import cv2
import numpy as np
from pathlib import Path
from typing import Optional, Tuple, List
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class VideoInfo:
    """Video metadata"""
    path: str
    fps: float
    width: int
    height: int
    total_frames: int
    duration: float  # seconds
    codec: str


class VideoIO:
    """Video input/output utilities"""
    
    def __init__(self, video_path: str):
        self.video_path = Path(video_path)
        if not self.video_path.exists():
            raise FileNotFoundError(f"Video not found: {video_path}")
        
        self.cap = cv2.VideoCapture(str(self.video_path))
        if not self.cap.isOpened():
            raise RuntimeError(f"Failed to open video: {video_path}")
        
        self._info = self._extract_info()
        logger.info(f"Loaded video: {self._info.width}x{self._info.height} "
                    f"@ {self._info.fps}fps, {self._info.total_frames} frames, "
                    f"{self._info.duration:.2f}s")
    
    def _extract_info(self) -> VideoInfo:
        """Extract video metadata"""
        fps = self.cap.get(cv2.CAP_PROP_FPS)
        width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0
        
        # Get codec
        fourcc = int(self.cap.get(cv2.CAP_PROP_FOURCC))
        codec = "".join([chr((fourcc >> 8 * i) & 0xFF) for i in range(4)])
        
        return VideoInfo(
            path=str(self.video_path),
            fps=fps,
            width=width,
            height=height,
            total_frames=total_frames,
            duration=duration,
            codec=codec
        )
    
    @property
    def info(self) -> VideoInfo:
        """Get video information"""
        return self._info
    
    def read_frame(self, frame_index: int) -> Optional[np.ndarray]:
        """Read a specific frame by index"""
        if frame_index < 0 or frame_index >= self._info.total_frames:
            return None
        
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        ret, frame = self.cap.read()
        return frame if ret else None
    
    def read_frame_at_time(self, time_seconds: float) -> Optional[np.ndarray]:
        """Read frame at specific time (seconds)"""
        frame_index = int(time_seconds * self._info.fps)
        return self.read_frame(frame_index)
    
    def read_frames(self, start: int = 0, end: Optional[int] = None) -> List[np.ndarray]:
        """Read a range of frames"""
        if end is None:
            end = self._info.total_frames
        
        frames = []
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, start)
        
        for i in range(start, min(end, self._info.total_frames)):
            ret, frame = self.cap.read()
            if not ret:
                break
            frames.append(frame)
        
        return frames
    
    def time_to_frame(self, time_seconds: float) -> int:
        """Convert time (seconds) to frame index"""
        return int(time_seconds * self._info.fps)
    
    def frame_to_time(self, frame_index: int) -> float:
        """Convert frame index to time (seconds)"""
        return frame_index / self._info.fps
    
    def release(self):
        """Release video capture"""
        if self.cap is not None:
            self.cap.release()
    
    def __del__(self):
        self.release()
    
    @staticmethod
    def write_video(
        frames: List[np.ndarray],
        output_path: str,
        fps: float = 30.0,
        codec: str = "mp4v"
    ) -> str:
        """Write frames to video file"""
        if not frames:
            raise ValueError("No frames to write")
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        height, width = frames[0].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*codec)
        
        writer = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))
        
        for frame in frames:
            if frame.shape[2] == 3:  # RGB to BGR for OpenCV
                frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
            writer.write(frame)
        
        writer.release()
        logger.info(f"Video saved to: {output_path}")
        return str(output_path)
    
    @staticmethod
    def get_video_info(video_path: str) -> VideoInfo:
        """Get video info without keeping the capture open"""
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise RuntimeError(f"Failed to open video: {video_path}")
        
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0
        
        fourcc = int(cap.get(cv2.CAP_PROP_FOURCC))
        codec = "".join([chr((fourcc >> 8 * i) & 0xFF) for i in range(4)])
        
        cap.release()
        
        return VideoInfo(
            path=str(video_path),
            fps=fps,
            width=width,
            height=height,
            total_frames=total_frames,
            duration=duration,
            codec=codec
        )
