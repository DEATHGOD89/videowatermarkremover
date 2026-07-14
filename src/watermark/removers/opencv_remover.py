import logging
from typing import Optional

import cv2
import numpy as np

from .base_remover import BaseRemover

logger = logging.getLogger(__name__)


class OpenCVRemover(BaseRemover):

    def __init__(self, method: str = 'telea'):
        self.method = method
        self.video_info = None
        self.inpaint_method = cv2.INPAINT_TELEA if method == 'telea' else cv2.INPAINT_NS

    def prepare(self, video_info: dict) -> None:
        self.video_info = video_info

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
        result = cv2.inpaint(frame, mask, 3, self.inpaint_method)
        return result

    def process_frame_batch(
        self, frames: list[np.ndarray], position: dict[str, int], batch_size: int = 32
    ) -> list[np.ndarray]:
        results = []
        total = len(frames)
        for i in range(0, total, batch_size):
            batch = frames[i:i + batch_size]
            processed = [
                self.remove_watermark(f, mask=self.create_mask(f, position)) for f in batch
            ]
            results.extend(processed)
            logger.debug(f"Batch {i // batch_size + 1}/{(total - 1) // batch_size + 1}")
        return results

    def process_frames(
        self, frames: list[np.ndarray], position: dict[str, int], batch_size: int = 32
    ) -> list[np.ndarray]:
        return self.process_frame_batch(frames, position, batch_size)
