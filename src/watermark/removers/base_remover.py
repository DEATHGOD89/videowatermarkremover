from abc import ABC, abstractmethod
from typing import Optional

import numpy as np


class BaseRemover(ABC):

    @abstractmethod
    def remove_watermark(
        self,
        frame: np.ndarray,
        mask: Optional[np.ndarray] = None,
        position: Optional[dict[str, int]] = None
    ) -> np.ndarray:
        pass

    @abstractmethod
    def prepare(self, video_info: dict) -> None:
        pass

    def get_supported_formats(self) -> list:
        return ['mp4', 'avi', 'mov', 'mkv']
