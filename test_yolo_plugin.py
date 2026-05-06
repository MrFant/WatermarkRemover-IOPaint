#!/usr/bin/env python
"""Test YOLO watermark plugin"""

import sys
sys.path.insert(0, '.')

from iopaint.plugins.yolo_watermark import YOLOWatermark
from iopaint.schema import RunPluginRequest
import numpy as np
import cv2

def test_yolo_plugin():
    print("Testing YOLO Watermark Plugin...")
    
    # Initialize plugin
    plugin = YOLOWatermark(
        model_path="models/yolo.pt",
        conf_threshold=0.6,
        iou_threshold=0.45,
        max_detections=1,
        expand_pixels=5,
    )
    
    print(f"Plugin name: {plugin.name}")
    print(f"Support gen mask: {plugin.support_gen_mask}")
    
    # Create a test image (black image with white rectangle)
    test_img = np.zeros((480, 640, 3), dtype=np.uint8)
    cv2.rectangle(test_img, (100, 100), (200, 200), (255, 255, 255), -1)
    
    # Create a mock request
    req = RunPluginRequest(
        name="YOLOWatermark",
        image="test",
    )
    
    # Generate mask
    print("Generating mask...")
    mask = plugin.gen_mask(test_img, req)
    
    print(f"Mask shape: {mask.shape}")
    print(f"Mask dtype: {mask.dtype}")
    print(f"Non-zero pixels: {np.count_nonzero(mask)}")
    
    print("\n✅ YOLO Watermark Plugin test completed successfully!")

if __name__ == "__main__":
    test_yolo_plugin()
