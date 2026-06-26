"""Watermark detection using YOLO and scene analysis"""

import cv2
import numpy as np
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class DetectionStrategy(Enum):
    """Detection strategy options"""
    FIRST_FRAME = "first_frame"      # Only detect on first frame
    PERIODIC = "periodic"            # Detect every N frames
    SCENE_CHANGE = "scene_change"    # Detect at scene changes
    DIFFERENCE = "difference"        # Detect when frame difference is high
    ALL_FRAMES = "all_frames"        # Detect on every frame


@dataclass
class DetectionResult:
    """Detection result for a single frame"""
    frame_index: int
    mask: np.ndarray  # Binary mask, 255 = watermark, 0 = background
    confidence: float
    bbox: Optional[Tuple[int, int, int, int]] = None  # x1, y1, x2, y2


class WatermarkDetector:
    """Watermark detection with multiple strategies"""
    
    def __init__(
        self,
        model_path: str = "models/yolo.pt",
        conf_threshold: float = 0.6,
        iou_threshold: float = 0.45,
        max_detections: int = 1,
        expand_pixels: int = 5
    ):
        self.model_path = model_path
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.max_detections = max_detections
        self.expand_pixels = expand_pixels
        self.model = None
        
        self._load_model()
    
    def _load_model(self):
        """Load YOLO model"""
        try:
            from ultralytics import YOLO
            logger.info(f"Loading YOLO model: {self.model_path}")
            self.model = YOLO(self.model_path)
            logger.info("YOLO model loaded successfully")
        except ImportError:
            logger.warning("ultralytics not installed, YOLO detection unavailable")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
    
    def detect_frame(self, frame: np.ndarray) -> Optional[DetectionResult]:
        """Detect watermark in a single frame"""
        if self.model is None:
            logger.warning("YOLO model not loaded")
            return None
        
        h, w = frame.shape[:2]
        
        # Run YOLO detection
        results = self.model.predict(
            frame,
            conf=self.conf_threshold,
            iou=self.iou_threshold,
            max_det=self.max_detections,
            verbose=False,
        )
        
        # Process results
        mask = np.zeros((h, w), dtype=np.uint8)
        best_detection = None
        best_confidence = 0
        
        for result in results:
            for box in result.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                conf = float(box.conf[0])
                
                # Expand bounding box
                x1 = max(0, x1 - self.expand_pixels)
                y1 = max(0, y1 - self.expand_pixels)
                x2 = min(w, x2 + self.expand_pixels)
                y2 = min(h, y2 + self.expand_pixels)
                
                # Fill mask
                mask[y1:y2, x1:x2] = 255
                
                if conf > best_confidence:
                    best_confidence = conf
                    best_detection = DetectionResult(
                        frame_index=0,
                        mask=mask.copy(),
                        confidence=conf,
                        bbox=(x1, y1, x2, y2)
                    )
        
        return best_detection
    
    def detect_video(
        self,
        frames: List[np.ndarray],
        strategy: DetectionStrategy = DetectionStrategy.PERIODIC,
        interval: int = 30,
        scene_threshold: float = 0.5
    ) -> Dict[int, DetectionResult]:
        """
        Detect watermarks in video using specified strategy
        
        Args:
            frames: List of video frames
            strategy: Detection strategy
            interval: Frame interval for periodic detection
            threshold: Scene change threshold
            
        Returns:
            Dictionary mapping frame index to detection result
        """
        detections = {}
        total_frames = len(frames)
        
        logger.info(f"Detecting watermarks with strategy: {strategy.value}")
        
        if strategy == DetectionStrategy.FIRST_FRAME:
            # Only detect first frame
            result = self.detect_frame(frames[0])
            if result:
                result.frame_index = 0
                detections[0] = result
        
        elif strategy == DetectionStrategy.PERIODIC:
            # Detect every N frames
            for i in range(0, total_frames, interval):
                result = self.detect_frame(frames[i])
                if result:
                    result.frame_index = i
                    detections[i] = result
                    logger.debug(f"Detected watermark at frame {i}")
        
        elif strategy == DetectionStrategy.SCENE_CHANGE:
            # Detect at scene changes
            scene_changes = self._detect_scene_changes(frames, scene_threshold)
            logger.info(f"Found {len(scene_changes)} scene changes")
            
            # Also detect first frame
            result = self.detect_frame(frames[0])
            if result:
                result.frame_index = 0
                detections[0] = result
            
            for idx in scene_changes:
                result = self.detect_frame(frames[idx])
                if result:
                    result.frame_index = idx
                    detections[idx] = result
                    logger.debug(f"Detected watermark at scene change frame {idx}")
        
        elif strategy == DetectionStrategy.DIFFERENCE:
            # Detect when frame difference is high
            prev_hist = None
            for i, frame in enumerate(frames):
                hist = cv2.calcHist([frame], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3)
                hist = cv2.normalize(hist, hist).flatten()
                
                if prev_hist is not None:
                    diff = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA)
                    if diff > scene_threshold:
                        result = self.detect_frame(frame)
                        if result:
                            result.frame_index = i
                            detections[i] = result
                            logger.debug(f"Detected watermark at frame {i} (diff={diff:.3f})")
                
                prev_hist = hist
        
        elif strategy == DetectionStrategy.ALL_FRAMES:
            # Detect on every frame
            for i, frame in enumerate(frames):
                result = self.detect_frame(frame)
                if result:
                    result.frame_index = i
                    detections[i] = result
        
        logger.info(f"Detected watermarks in {len(detections)} frames")
        return detections
    
    def _detect_scene_changes(
        self,
        frames: List[np.ndarray],
        threshold: float = 0.5
    ) -> List[int]:
        """Detect scene change points using histogram comparison"""
        scene_changes = []
        prev_hist = None
        
        for i, frame in enumerate(frames):
            # Calculate histogram
            hist = cv2.calcHist([frame], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3)
            hist = cv2.normalize(hist, hist).flatten()
            
            if prev_hist is not None:
                diff = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA)
                if diff > threshold:
                    scene_changes.append(i)
            
            prev_hist = hist
        
        return scene_changes
    
    def interpolate_masks(
        self,
        detections: Dict[int, DetectionResult],
        total_frames: int,
        frame_shape: Tuple[int, int]
    ) -> List[np.ndarray]:
        """
        Interpolate masks between detected frames
        
        Args:
            detections: Dictionary of detection results
            total_frames: Total number of frames
            frame_shape: (height, width) of frames
            
        Returns:
            List of masks for each frame
        """
        if not detections:
            return [np.zeros(frame_shape, dtype=np.uint8)] * total_frames
        
        h, w = frame_shape
        masks = []
        sorted_indices = sorted(detections.keys())
        
        for frame_idx in range(total_frames):
            # Find nearest detection
            nearest_idx = self._find_nearest(sorted_indices, frame_idx)
            mask = detections[nearest_idx].mask
            
            # Resize mask if needed
            if mask.shape != (h, w):
                mask = cv2.resize(mask, (w, h))
            
            masks.append(mask)
        
        return masks
    
    @staticmethod
    def _find_nearest(sorted_list: List[int], value: int) -> int:
        """Find nearest value in sorted list"""
        import bisect
        pos = bisect.bisect_left(sorted_list, value)
        
        if pos == 0:
            return sorted_list[0]
        if pos == len(sorted_list):
            return sorted_list[-1]
        
        before = sorted_list[pos - 1]
        after = sorted_list[pos]
        
        if after - value < value - before:
            return after
        return before
    
    def update_params(
        self,
        conf_threshold: Optional[float] = None,
        iou_threshold: Optional[float] = None,
        max_detections: Optional[int] = None,
        expand_pixels: Optional[int] = None
    ):
        """Update detection parameters"""
        if conf_threshold is not None:
            self.conf_threshold = conf_threshold
        if iou_threshold is not None:
            self.iou_threshold = iou_threshold
        if max_detections is not None:
            self.max_detections = max_detections
        if expand_pixels is not None:
            self.expand_pixels = expand_pixels
