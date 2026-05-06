"""Core modules for video processing"""

from .video_io import VideoIO
from .detector import WatermarkDetector
from .inpainter import VideoInpainter
from .mask_manager import MaskManager
from .processor import VideoProcessor, ProcessingConfig, ProcessingMode

__all__ = [
    "VideoIO",
    "WatermarkDetector",
    "VideoInpainter",
    "MaskManager",
    "VideoProcessor",
    "ProcessingConfig",
    "ProcessingMode",
]
