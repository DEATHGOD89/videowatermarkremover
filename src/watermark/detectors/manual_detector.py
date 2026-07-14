from typing import Optional

from .base_detector import BaseDetector


class ManualDetector(BaseDetector):

    def __init__(self, position: dict[str, int]):
        self.position = position
        self._confidence = 1.0

    def detect(self, video_path: str, **kwargs) -> Optional[dict[str, int]]:
        return self.position

    def get_confidence(self) -> float:
        return self._confidence

    @classmethod
    def from_coordinates(cls, x: int, y: int, width: int, height: int) -> 'ManualDetector':
        return cls(position={'x': x, 'y': y, 'width': width, 'height': height})
