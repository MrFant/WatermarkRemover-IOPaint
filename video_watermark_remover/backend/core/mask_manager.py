"""Mask management for video watermark removal"""

import cv2
import numpy as np
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger
import json
from pathlib import Path


class MaskSource(Enum):
    """Source of mask"""
    AUTO = "auto"          # Auto-detected by YOLO
    MANUAL = "manual"      # Manually annotated
    IMPORTED = "imported"  # Imported from file


@dataclass
class MaskRegion:
    """A mask region with time range"""
    id: str
    start_frame: int
    end_frame: int
    mask: np.ndarray  # Binary mask [H, W]
    source: MaskSource
    label: str = ""
    confidence: float = 1.0
    
    def to_dict(self):
        """Convert to dictionary (without mask data)"""
        return {
            "id": self.id,
            "start_frame": self.start_frame,
            "end_frame": self.end_frame,
            "source": self.source.value,
            "label": self.label,
            "confidence": self.confidence
        }


class MaskManager:
    """Manage and merge masks from different sources"""
    
    def __init__(self, frame_shape: Tuple[int, int]):
        """
        Initialize mask manager
        
        Args:
            frame_shape: (height, width) of video frames
        """
        self.frame_shape = frame_shape
        self.regions: Dict[str, MaskRegion] = {}
        self._next_id = 0
    
    def _generate_id(self) -> str:
        """Generate unique region ID"""
        self._next_id += 1
        return f"region_{self._next_id}"
    
    def add_auto_mask(
        self,
        start_frame: int,
        end_frame: int,
        mask: np.ndarray,
        confidence: float = 1.0
    ) -> str:
        """
        Add auto-detected mask region
        
        Args:
            start_frame: Start frame index
            end_frame: End frame index
            mask: Binary mask [H, W]
            confidence: Detection confidence
            
        Returns:
            Region ID
        """
        region_id = self._generate_id()
        
        # Resize mask if needed
        if mask.shape[:2] != self.frame_shape:
            mask = cv2.resize(mask, (self.frame_shape[1], self.frame_shape[0]))
        
        region = MaskRegion(
            id=region_id,
            start_frame=start_frame,
            end_frame=end_frame,
            mask=mask,
            source=MaskSource.AUTO,
            confidence=confidence
        )
        
        self.regions[region_id] = region
        logger.info(f"Added auto mask: {region_id} (frames {start_frame}-{end_frame})")
        return region_id
    
    def add_manual_mask(
        self,
        start_frame: int,
        end_frame: int,
        mask: np.ndarray,
        label: str = ""
    ) -> str:
        """
        Add manually annotated mask region
        
        Args:
            start_frame: Start frame index
            end_frame: End frame index
            mask: Binary mask [H, W]
            label: Optional label
            
        Returns:
            Region ID
        """
        region_id = self._generate_id()
        
        # Resize mask if needed
        if mask.shape[:2] != self.frame_shape:
            mask = cv2.resize(mask, (self.frame_shape[1], self.frame_shape[0]))
        
        region = MaskRegion(
            id=region_id,
            start_frame=start_frame,
            end_frame=end_frame,
            mask=mask,
            source=MaskSource.MANUAL,
            label=label
        )
        
        self.regions[region_id] = region
        logger.info(f"Added manual mask: {region_id} (frames {start_frame}-{end_frame})")
        return region_id
    
    def remove_region(self, region_id: str) -> bool:
        """Remove a mask region"""
        if region_id in self.regions:
            del self.regions[region_id]
            logger.info(f"Removed region: {region_id}")
            return True
        return False
    
    def update_region(
        self,
        region_id: str,
        start_frame: Optional[int] = None,
        end_frame: Optional[int] = None,
        mask: Optional[np.ndarray] = None
    ) -> bool:
        """Update mask region"""
        if region_id not in self.regions:
            return False
        
        region = self.regions[region_id]
        
        if start_frame is not None:
            region.start_frame = start_frame
        if end_frame is not None:
            region.end_frame = end_frame
        if mask is not None:
            if mask.shape[:2] != self.frame_shape:
                mask = cv2.resize(mask, (self.frame_shape[1], self.frame_shape[0]))
            region.mask = mask
        
        logger.info(f"Updated region: {region_id}")
        return True
    
    def get_region(self, region_id: str) -> Optional[MaskRegion]:
        """Get mask region by ID"""
        return self.regions.get(region_id)
    
    def get_all_regions(self) -> List[MaskRegion]:
        """Get all mask regions"""
        return list(self.regions.values())
    
    def get_mask_for_frame(self, frame_index: int) -> np.ndarray:
        """
        Get merged mask for a specific frame
        
        Args:
            frame_index: Frame index
            
        Returns:
            Merged binary mask [H, W]
        """
        h, w = self.frame_shape
        merged_mask = np.zeros((h, w), dtype=np.uint8)
        
        for region in self.regions.values():
            if region.start_frame <= frame_index <= region.end_frame:
                # OR operation to merge masks
                merged_mask = cv2.bitwise_or(merged_mask, region.mask)
        
        return merged_mask
    
    def get_masks_for_range(
        self,
        start_frame: int,
        end_frame: int
    ) -> List[np.ndarray]:
        """
        Get masks for a range of frames
        
        Args:
            start_frame: Start frame index
            end_frame: End frame index
            
        Returns:
            List of masks
        """
        masks = []
        for i in range(start_frame, end_frame + 1):
            masks.append(self.get_mask_for_frame(i))
        return masks
    
    def merge_with_auto_detection(
        self,
        auto_detections: Dict[int, np.ndarray],
        total_frames: int
    ):
        """
        Merge with auto-detected masks
        
        Args:
            auto_detections: Dictionary mapping frame index to mask
            total_frames: Total number of frames
        """
        if not auto_detections:
            return
        
        # Find contiguous regions from auto detections
        sorted_indices = sorted(auto_detections.keys())
        
        if not sorted_indices:
            return
        
        # Create regions from detections
        start_idx = sorted_indices[0]
        current_mask = auto_detections[start_idx].copy()
        
        for i in range(1, len(sorted_indices)):
            idx = sorted_indices[i]
            
            # Check if masks are similar (same region)
            if self._masks_similar(current_mask, auto_detections[idx]):
                # Extend current region
                continue
            else:
                # Save current region and start new one
                self.add_auto_mask(
                    start_idx,
                    sorted_indices[i - 1],
                    current_mask
                )
                start_idx = idx
                current_mask = auto_detections[idx].copy()
        
        # Save last region
        self.add_auto_mask(
            start_idx,
            sorted_indices[-1],
            current_mask
        )
    
    @staticmethod
    def _masks_similar(mask1: np.ndarray, mask2: np.ndarray, threshold: float = 0.8) -> bool:
        """Check if two masks are similar"""
        if mask1.shape != mask2.shape:
            return False
        
        intersection = cv2.bitwise_and(mask1, mask2)
        union = cv2.bitwise_or(mask1, mask2)
        
        if np.sum(union) == 0:
            return True
        
        iou = np.sum(intersection) / np.sum(union)
        return iou > threshold
    
    def export_masks(self, output_dir: str, prefix: str = "mask"):
        """Export masks to files"""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        for region_id, region in self.regions.items():
            filename = f"{prefix}_{region_id}_{region.start_frame}_{region.end_frame}.png"
            filepath = output_dir / filename
            cv2.imwrite(str(filepath), region.mask)
            logger.info(f"Exported mask: {filepath}")
    
    def save_project(self, filepath: str):
        """Save mask project to JSON"""
        project = {
            "frame_shape": self.frame_shape,
            "regions": []
        }
        
        for region_id, region in self.regions.items():
            project["regions"].append({
                "id": region.id,
                "start_frame": region.start_frame,
                "end_frame": region.end_frame,
                "source": region.source.value,
                "label": region.label,
                "confidence": region.confidence,
                "mask_file": f"masks/{region_id}.png"
            })
        
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        # Save JSON
        with open(filepath, 'w') as f:
            json.dump(project, f, indent=2)
        
        # Save mask images
        masks_dir = filepath.parent / "masks"
        masks_dir.mkdir(exist_ok=True)
        
        for region_id, region in self.regions.items():
            mask_path = masks_dir / f"{region_id}.png"
            cv2.imwrite(str(mask_path), region.mask)
        
        logger.info(f"Saved project: {filepath}")
    
    def load_project(self, filepath: str):
        """Load mask project from JSON"""
        filepath = Path(filepath)
        
        with open(filepath, 'r') as f:
            project = json.load(f)
        
        self.frame_shape = tuple(project["frame_shape"])
        self.regions.clear()
        
        masks_dir = filepath.parent / "masks"
        
        for region_data in project["regions"]:
            mask_path = masks_dir / f"{region_data['id']}.png"
            if mask_path.exists():
                mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
                
                region = MaskRegion(
                    id=region_data["id"],
                    start_frame=region_data["start_frame"],
                    end_frame=region_data["end_frame"],
                    mask=mask,
                    source=MaskSource(region_data["source"]),
                    label=region_data.get("label", ""),
                    confidence=region_data.get("confidence", 1.0)
                )
                
                self.regions[region.id] = region
        
        logger.info(f"Loaded project: {len(self.regions)} regions")
