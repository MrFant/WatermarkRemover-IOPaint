"""Tests for video watermark remover"""

import pytest
import numpy as np
from pathlib import Path

# Add parent directory to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestVideoIO:
    """Test video I/O utilities"""
    
    def test_video_info_creation(self):
        """Test VideoInfo dataclass"""
        from backend.core.video_io import VideoInfo
        
        info = VideoInfo(
            path="test.mp4",
            fps=30.0,
            width=1920,
            height=1080,
            total_frames=900,
            duration=30.0,
            codec="mp4v"
        )
        
        assert info.fps == 30.0
        assert info.width == 1920
        assert info.height == 1080
        assert info.total_frames == 900
        assert info.duration == 30.0


class TestDetector:
    """Test watermark detector"""
    
    def test_detection_strategy_enum(self):
        """Test DetectionStrategy enum"""
        from backend.core.detector import DetectionStrategy
        
        assert DetectionStrategy.FIRST_FRAME.value == "first_frame"
        assert DetectionStrategy.PERIODIC.value == "periodic"
        assert DetectionStrategy.SCENE_CHANGE.value == "scene_change"
        assert DetectionStrategy.DIFFERENCE.value == "difference"
    
    def test_find_nearest(self):
        """Test _find_nearest static method"""
        from backend.core.detector import WatermarkDetector
        
        sorted_list = [0, 10, 20, 30, 40, 50]
        
        assert WatermarkDetector._find_nearest(sorted_list, 5) == 0
        assert WatermarkDetector._find_nearest(sorted_list, 12) == 10
        assert WatermarkDetector._find_nearest(sorted_list, 25) == 20
        assert WatermarkDetector._find_nearest(sorted_list, 55) == 50


class TestMaskManager:
    """Test mask manager"""
    
    def test_mask_manager_init(self):
        """Test MaskManager initialization"""
        from backend.core.mask_manager import MaskManager
        
        manager = MaskManager(frame_shape=(1080, 1920))
        assert manager.frame_shape == (1080, 1920)
        assert len(manager.regions) == 0
    
    def test_add_manual_mask(self):
        """Test adding manual mask"""
        from backend.core.mask_manager import MaskManager
        
        manager = MaskManager(frame_shape=(100, 100))
        mask = np.zeros((100, 100), dtype=np.uint8)
        mask[20:40, 30:60] = 255
        
        region_id = manager.add_manual_mask(
            start_frame=10,
            end_frame=20,
            mask=mask,
            label="test"
        )
        
        assert region_id in manager.regions
        assert manager.regions[region_id].start_frame == 10
        assert manager.regions[region_id].end_frame == 20
        assert manager.regions[region_id].label == "test"
    
    def test_get_mask_for_frame(self):
        """Test getting mask for specific frame"""
        from backend.core.mask_manager import MaskManager
        
        manager = MaskManager(frame_shape=(100, 100))
        
        # Add mask for frames 10-20
        mask1 = np.zeros((100, 100), dtype=np.uint8)
        mask1[20:40, 30:60] = 255
        manager.add_manual_mask(10, 20, mask1)
        
        # Add mask for frames 30-40
        mask2 = np.zeros((100, 100), dtype=np.uint8)
        mask2[50:70, 60:80] = 255
        manager.add_manual_mask(30, 40, mask2)
        
        # Test frame 5 (no mask)
        result = manager.get_mask_for_frame(5)
        assert np.sum(result) == 0
        
        # Test frame 15 (in first mask)
        result = manager.get_mask_for_frame(15)
        assert np.sum(result) > 0
        
        # Test frame 35 (in second mask)
        result = manager.get_mask_for_frame(35)
        assert np.sum(result) > 0
    
    def test_remove_region(self):
        """Test removing region"""
        from backend.core.mask_manager import MaskManager
        
        manager = MaskManager(frame_shape=(100, 100))
        mask = np.zeros((100, 100), dtype=np.uint8)
        
        region_id = manager.add_manual_mask(10, 20, mask)
        assert region_id in manager.regions
        
        result = manager.remove_region(region_id)
        assert result is True
        assert region_id not in manager.regions
        
        # Try to remove non-existent region
        result = manager.remove_region("non_existent")
        assert result is False


class TestProcessingConfig:
    """Test processing configuration"""
    
    def test_processing_mode_enum(self):
        """Test ProcessingMode enum"""
        from backend.core.processor import ProcessingMode
        
        assert ProcessingMode.AUTO.value == "auto"
        assert ProcessingMode.MANUAL.value == "manual"
        assert ProcessingMode.HYBRID.value == "hybrid"
    
    def test_processing_config_defaults(self):
        """Test ProcessingConfig defaults"""
        from backend.core.processor import ProcessingConfig
        
        config = ProcessingConfig()
        
        assert config.mode == ProcessingMode.HYBRID
        assert config.fp16 is False
        assert config.resize_ratio == 1.0
        assert config.keep_audio is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
