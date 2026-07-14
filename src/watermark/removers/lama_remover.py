import logging
import tempfile
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from PIL import Image

from .base_remover import BaseRemover

logger = logging.getLogger(__name__)


class LaMaRemover(BaseRemover):

    _model_cache: dict[str, object] = {}

    def __init__(self, model_path: Optional[str] = None):
        import torch
        self.model_path = model_path
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = None
        self.video_info = None
        self.temp_dir = tempfile.mkdtemp(prefix="lama_")

    def prepare(self, video_info: dict) -> None:
        self.video_info = video_info
        self._load_model()

    def _load_model(self):
        cache_key = str(self.device)
        if cache_key in self._model_cache:
            self.model = self._model_cache[cache_key]
            logger.info(f"Using cached LaMa model on {self.device}")
            return
        try:
            from lama_cleaner import LaMaCleaner
            self.model = LaMaCleaner(device=self.device)
            self._model_cache[cache_key] = self.model
            logger.info(f"LaMa model loaded on {self.device}")
        except ImportError:
            logger.error("lama-cleaner not installed. Install with: pip install lama-cleaner")
            raise

    def create_mask(self, frame: np.ndarray, position: dict[str, int]) -> np.ndarray:
        from ..mask_generator import MaskGenerator
        return MaskGenerator.from_position(frame.shape, position)

    def remove_watermark(
        self,
        frame: np.ndarray,
        mask: Optional[np.ndarray] = None,
        position: Optional[dict[str, int]] = None
    ) -> np.ndarray:
        if mask is None and position is None:
            raise ValueError("Either mask or position must be provided")
        if mask is None:
            mask = self.create_mask(frame, position)
        img_pil = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        mask_pil = Image.fromarray(mask)
        result = self.model(img_pil, mask_pil)
        result = np.array(result)
        result = cv2.cvtColor(result, cv2.COLOR_RGB2BGR)
        return result

    def process_frames(
        self, frames: list[np.ndarray], position: dict[str, int], batch_size: int = 8
    ) -> list[np.ndarray]:
        results = []
        total = len(frames)
        for i in range(0, total, batch_size):
            batch = frames[i:i + batch_size]
            processed = []
            for frame in batch:
                mask = self.create_mask(frame, position)
                processed.append(self.remove_watermark(frame, mask=mask))
            results.extend(processed)
            logger.info(f"Processed {min(i + batch_size, total)}/{total} frames")
        return results

    def cleanup(self):
        import shutil
        if Path(self.temp_dir).exists():
            shutil.rmtree(self.temp_dir)
