"""Tests for video watermark remover"""

import pytest
import numpy as np
from pathlib import Path
import tempfile
import os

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
    
    def test_video_io_nonexistent_file(self):
        """Test VideoIO with non-existent file"""
        from backend.core.video_io import VideoIO
        
        with pytest.raises(FileNotFoundError):
            VideoIO("nonexistent_video.mp4")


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
    
    def test_detection_result_dataclass(self):
        """Test DetectionResult dataclass"""
        from backend.core.detector import DetectionResult
        
        mask = np.zeros((100, 100), dtype=np.uint8)
        mask[20:40, 30:60] = 255
        
        result = DetectionResult(
            frame_index=10,
            mask=mask,
            confidence=0.85,
            bbox=(30, 20, 60, 40)
        )
        
        assert result.frame_index == 10
        assert result.confidence == 0.85
        assert result.bbox == (30, 20, 60, 40)
        assert np.sum(result.mask) > 0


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
    
    def test_update_region(self):
        """Test updating region"""
        from backend.core.mask_manager import MaskManager
        
        manager = MaskManager(frame_shape=(100, 100))
        mask = np.zeros((100, 100), dtype=np.uint8)
        
        region_id = manager.add_manual_mask(10, 20, mask)
        
        # Update region
        result = manager.update_region(
            region_id,
            start_frame=15,
            end_frame=25
        )
        assert result is True
        assert manager.regions[region_id].start_frame == 15
        assert manager.regions[region_id].end_frame == 25
        
        # Try to update non-existent region
        result = manager.update_region("non_existent", start_frame=0)
        assert result is False
    
    def test_get_masks_for_range(self):
        """Test getting masks for frame range"""
        from backend.core.mask_manager import MaskManager
        
        manager = MaskManager(frame_shape=(100, 100))
        
        # Add mask
        mask = np.zeros((100, 100), dtype=np.uint8)
        mask[20:40, 30:60] = 255
        manager.add_manual_mask(5, 15, mask)
        
        # Get masks for range
        masks = manager.get_masks_for_range(0, 20)
        assert len(masks) == 21  # 0 to 20 inclusive
        
        # Frames 5-15 should have mask
        for i in range(5, 16):
            assert np.sum(masks[i]) > 0
        
        # Frames outside range should be empty
        assert np.sum(masks[0]) == 0
        assert np.sum(masks[20]) == 0
    
    def test_masks_similarity(self):
        """Test mask similarity check"""
        from backend.core.mask_manager import MaskManager
        
        mask1 = np.zeros((100, 100), dtype=np.uint8)
        mask1[20:40, 30:60] = 255
        
        # Same mask
        mask2 = mask1.copy()
        assert MaskManager._masks_similar(mask1, mask2) == True
        
        # Different mask
        mask3 = np.zeros((100, 100), dtype=np.uint8)
        mask3[60:80, 70:90] = 255
        assert MaskManager._masks_similar(mask1, mask3) == False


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
        
        assert config.mode.value == "hybrid"
        assert config.fp16 is False
        assert config.resize_ratio == 1.0
        assert config.keep_audio is True
        assert config.chunk_size == 100
    
    def test_processing_config_custom(self):
        """Test ProcessingConfig with custom values"""
        from backend.core.processor import ProcessingConfig, ProcessingMode
        from backend.core.detector import DetectionStrategy
        
        def dummy_callback(progress, message):
            pass
        
        config = ProcessingConfig(
            mode=ProcessingMode.AUTO,
            detection_strategy=DetectionStrategy.FIRST_FRAME,
            chunk_size=50,
            progress_callback=dummy_callback
        )
        
        assert config.mode.value == "auto"
        assert config.detection_strategy.value == "first_frame"
        assert config.chunk_size == 50
        assert config.progress_callback == dummy_callback


class TestInpainter:
    """Test video inpainter"""
    
    def test_inpaint_model_enum(self):
        """Test InpaintModel enum"""
        from backend.core.inpainter import InpaintModel
        
        assert InpaintModel.PROPINTER.value == "propainter"
        assert InpaintModel.LAMA.value == "lama"
    
    def test_inpaint_config_defaults(self):
        """Test InpaintConfig defaults"""
        from backend.core.inpainter import InpaintConfig
        
        config = InpaintConfig()
        
        assert config.model.value == "propainter"
        assert config.fp16 is False
        assert config.resize_ratio == 1.0
        assert config.subvideo_length == 80
    
    def test_standalone_inpainter_init(self):
        """Test StandaloneInpainter initialization"""
        from backend.core.inpainter import VideoInpainter, InpaintModel
        
        # This should create a standalone inpainter even without LaMa
        inpainter = VideoInpainter(
            model=InpaintModel.LAMA,
            device="cpu"
        )
        
        # Model should be initialized (as StandaloneInpainter)
        assert inpainter.model is not None
    
    def test_single_frame_inpaint(self):
        """Test inpainting a single frame"""
        from backend.core.inpainter import VideoInpainter, InpaintModel
        
        inpainter = VideoInpainter(
            model=InpaintModel.LAMA,
            device="cpu"
        )
        
        # Create test frame and mask
        frame = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        mask = np.zeros((100, 100), dtype=np.uint8)
        mask[20:40, 30:60] = 255
        
        result = inpainter.inpaint_single_frame(frame, mask)
        
        assert result.shape == frame.shape
        assert result.dtype == np.uint8


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
