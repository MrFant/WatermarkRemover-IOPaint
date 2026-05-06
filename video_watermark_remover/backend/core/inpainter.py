"""Video inpainting using ProPainter and other models"""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from loguru import logger


class InpaintModel(Enum):
    """Available inpainting models"""
    PROPINTER = "propainter"
    LAMA = "lama"


@dataclass
class InpaintConfig:
    """Inpainting configuration"""
    model: InpaintModel = InpaintModel.PROPINTER
    fp16: bool = False
    resize_ratio: float = 1.0
    width: Optional[int] = None
    height: Optional[int] = None
    subvideo_length: int = 80
    neighbor_length: int = 10
    ref_stride: int = 10


class VideoInpainter:
    """Video inpainting with ProPainter"""
    
    def __init__(
        self,
        model: InpaintModel = InpaintModel.PROPINTER,
        device: str = "cuda",
        fp16: bool = False
    ):
        self.model_type = model
        self.device = device
        self.fp16 = fp16
        self.model = None
        
        self._load_model()
    
    def _load_model(self):
        """Load inpainting model"""
        if self.model_type == InpaintModel.PROPINTER:
            self._load_propainter()
        elif self.model_type == InpaintModel.LAMA:
            self._load_lama()
    
    def _load_propainter(self):
        """Load ProPainter model"""
        try:
            import sys
            from pathlib import Path
            
            # Add ProPainter to path if exists
            propainter_path = Path(__file__).parent.parent.parent / "ProPainter"
            if propainter_path.exists():
                sys.path.insert(0, str(propainter_path))
            
            from model.propainter import ProPainter
            
            # Model weights path
            weights_dir = Path(__file__).parent.parent / "models" / "propainter"
            weights_dir.mkdir(parents=True, exist_ok=True)
            
            model_path = weights_dir / "ProPainter.pth"
            if not model_path.exists():
                logger.warning(f"ProPainter weights not found at {model_path}")
                logger.info("Please download from: https://github.com/sczhou/ProPainter/releases")
                return
            
            logger.info("Loading ProPainter model...")
            self.model = ProPainter(
                model_path=str(model_path),
                device=self.device,
                fp16=self.fp16
            )
            logger.info("ProPainter model loaded successfully")
            
        except ImportError as e:
            logger.warning(f"ProPainter not available: {e}")
            logger.info("Install with: pip install propainter")
        except Exception as e:
            logger.error(f"Failed to load ProPainter: {e}")
    
    def _load_lama(self):
        """Load LaMa model for frame-by-frame inpainting"""
        try:
            # Use IOPaint's LaMa model
            import sys
            iopaint_path = Path(__file__).parent.parent.parent
            if iopaint_path.exists():
                sys.path.insert(0, str(iopaint_path))
            
            from iopaint.model.lama import LaMa
            
            logger.info("Loading LaMa model...")
            self.model = LaMa(device=self.device)
            logger.info("LaMa model loaded successfully")
            
        except ImportError as e:
            logger.warning(f"LaMa not available: {e}")
        except Exception as e:
            logger.error(f"Failed to load LaMa: {e}")
    
    def inpaint_video(
        self,
        frames: List[np.ndarray],
        masks: List[np.ndarray],
        config: Optional[InpaintConfig] = None
    ) -> List[np.ndarray]:
        """
        Inpaint video frames using masks
        
        Args:
            frames: List of RGB frames [H, W, 3]
            masks: List of binary masks [H, W], 255 = watermark area
            config: Inpainting configuration
            
        Returns:
            List of inpainted RGB frames
        """
        if config is None:
            config = InpaintConfig()
        
        if len(frames) != len(masks):
            raise ValueError(f"Frame count ({len(frames)}) != mask count ({len(masks)})")
        
        if not frames:
            return []
        
        logger.info(f"Inpainting {len(frames)} frames with {self.model_type.value}")
        
        if self.model_type == InpaintModel.PROPINTER:
            return self._inpaint_propainter(frames, masks, config)
        elif self.model_type == InpaintModel.LAMA:
            return self._inpaint_lama(frames, masks)
        else:
            raise ValueError(f"Unknown model: {self.model_type}")
    
    def _inpaint_propainter(
        self,
        frames: List[np.ndarray],
        masks: List[np.ndarray],
        config: InpaintConfig
    ) -> List[np.ndarray]:
        """Inpaint using ProPainter"""
        if self.model is None:
            logger.warning("ProPainter not loaded, falling back to LaMa")
            return self._inpaint_lama(frames, masks)
        
        try:
            # Resize if needed
            if config.resize_ratio != 1.0:
                frames = [cv2.resize(f, None, fx=config.resize_ratio, fy=config.resize_ratio) 
                         for f in frames]
                masks = [cv2.resize(m, None, fx=config.resize_ratio, fy=config.resize_ratio) 
                        for m in masks]
            
            if config.width and config.height:
                frames = [cv2.resize(f, (config.width, config.height)) for f in frames]
                masks = [cv2.resize(m, (config.width, config.height)) for m in masks]
            
            # Run ProPainter
            results = self.model.inpaint(
                frames,
                masks,
                subvideo_length=config.subvideo_length,
                neighbor_length=config.neighbor_length,
                ref_stride=config.ref_stride
            )
            
            logger.info("ProPainter inpainting completed")
            return results
            
        except Exception as e:
            logger.error(f"ProPainter failed: {e}")
            logger.info("Falling back to LaMa for frame-by-frame inpainting")
            return self._inpaint_lama(frames, masks)
    
    def _inpaint_lama(
        self,
        frames: List[np.ndarray],
        masks: List[np.ndarray]
    ) -> List[np.ndarray]:
        """Inpaint using LaMa (frame by frame)"""
        if self.model is None:
            logger.error("No inpainting model available")
            return frames
        
        results = []
        total = len(frames)
        
        for i, (frame, mask) in enumerate(zip(frames, masks)):
            if i % 10 == 0:
                logger.info(f"Inpainting frame {i}/{total}")
            
            try:
                # LaMa expects RGB input and grayscale mask
                result = self.model(frame, mask)
                
                # Ensure result is RGB
                if len(result.shape) == 3 and result.shape[2] == 3:
                    result = cv2.cvtColor(result, cv2.COLOR_BGR2RGB)
                
                results.append(result)
            except Exception as e:
                logger.warning(f"Failed to inpaint frame {i}: {e}")
                results.append(frame)
        
        logger.info("LaMa inpainting completed")
        return results
    
    def inpaint_single_frame(
        self,
        frame: np.ndarray,
        mask: np.ndarray
    ) -> np.ndarray:
        """Inpaint a single frame"""
        if self.model is None:
            logger.error("No inpainting model available")
            return frame
        
        try:
            if self.model_type == InpaintModel.LAMA:
                result = self.model(frame, mask)
                if len(result.shape) == 3 and result.shape[2] == 3:
                    result = cv2.cvtColor(result, cv2.COLOR_BGR2RGB)
                return result
            else:
                # For ProPainter, use single frame
                return self._inpaint_lama([frame], [mask])[0]
        except Exception as e:
            logger.error(f"Failed to inpaint frame: {e}")
            return frame
    
    @staticmethod
    def download_model(model: InpaintModel, target_dir: str):
        """Download model weights"""
        import urllib.request
        
        target_dir = Path(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        
        urls = {
            InpaintModel.PROPINTER: {
                "ProPainter.pth": "https://github.com/sczhou/ProPainter/releases/download/v0.1.0/ProPainter.pth",
                "recurrent_flow_completion.pth": "https://github.com/sczhou/ProPainter/releases/download/v0.1.0/recurrent_flow_completion.pth",
                "raft-things.pth": "https://github.com/sczhou/ProPainter/releases/download/v0.1.0/raft-things.pth"
            }
        }
        
        if model not in urls:
            logger.warning(f"No download URL for {model}")
            return
        
        for filename, url in urls[model].items():
            target_path = target_dir / filename
            if target_path.exists():
                logger.info(f"Already downloaded: {filename}")
                continue
            
            logger.info(f"Downloading {filename}...")
            try:
                urllib.request.urlretrieve(url, str(target_path))
                logger.info(f"Downloaded: {filename}")
            except Exception as e:
                logger.error(f"Failed to download {filename}: {e}")
