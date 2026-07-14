from abc import ABC, abstractmethod
from typing import Optional


class BaseDetector(ABC):

    @abstractmethod
    def detect(self, video_path: str, **kwargs) -> Optional[dict[str, int]]:
        pass

    @abstractmethod
    def get_confidence(self) -> float:
        pass
