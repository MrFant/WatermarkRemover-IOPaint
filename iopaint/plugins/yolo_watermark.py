from typing import List, Optional
import numpy as np
import cv2
from loguru import logger
from iopaint.plugins.base_plugin import BasePlugin
from iopaint.schema import RunPluginRequest


class YOLOWatermark(BasePlugin):
    name = "YOLOWatermark"
    support_gen_mask = True

    def __init__(
        self,
        model_path: str = "models/yolo.pt",
        conf_threshold: float = 0.6,
        iou_threshold: float = 0.45,
        max_detections: int = 1,
        expand_pixels: int = 5,
    ):
        self.model_path = model_path
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.max_detections = max_detections
        self.expand_pixels = expand_pixels
        self._init_model()

    def _init_model(self):
        try:
            from ultralytics import YOLO
            logger.info(f"Loading YOLO watermark model: {self.model_path}")
            self.model = YOLO(self.model_path)
            logger.info("YOLO watermark model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
            raise

    def gen_mask(self, rgb_np_img, req: RunPluginRequest) -> np.ndarray:
        h, w = rgb_np_img.shape[:2]

        # Run YOLO detection
        results = self.model.predict(
            rgb_np_img,
            conf=self.conf_threshold,
            iou=self.iou_threshold,
            max_det=self.max_detections,
            verbose=False,
        )

        # Generate mask
        mask = np.zeros((h, w), dtype=np.uint8)

        detections = []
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
                detections.append({
                    "bbox": [x1, y1, x2, y2],
                    "confidence": conf,
                })

        if detections:
            logger.info(f"Detected {len(detections)} watermark(s)")
            for det in detections:
                logger.debug(f"  - bbox: {det['bbox']}, conf: {det['confidence']:.3f}")
        else:
            logger.info("No watermarks detected")

        return mask

    def switch_model(self, new_model_path: str):
        if self.model_path != new_model_path:
            logger.info(f"Switching YOLO model from {self.model_path} to {new_model_path}")
            self.model_path = new_model_path
            self._init_model()

    def update_params(
        self,
        conf_threshold: Optional[float] = None,
        iou_threshold: Optional[float] = None,
        max_detections: Optional[int] = None,
        expand_pixels: Optional[int] = None,
    ):
        if conf_threshold is not None:
            self.conf_threshold = conf_threshold
        if iou_threshold is not None:
            self.iou_threshold = iou_threshold
        if max_detections is not None:
            self.max_detections = max_detections
        if expand_pixels is not None:
            self.expand_pixels = expand_pixels
