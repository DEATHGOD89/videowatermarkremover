import logging
from collections.abc import Generator
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)


class FrameExtractor:

    def __init__(self, target_fps: Optional[float] = None):
        self.target_fps = target_fps

    def extract_all(self, video_path: str) -> Generator[np.ndarray, None, None]:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {video_path}")
        original_fps = cap.get(cv2.CAP_PROP_FPS)
        frame_skip = 1
        if self.target_fps and self.target_fps < original_fps:
            frame_skip = int(round(original_fps / self.target_fps))
        frame_idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            if frame_idx % frame_skip == 0:
                yield frame
            frame_idx += 1
        cap.release()

    def extract_range(
        self, video_path: str, start: int, end: int
    ) -> list[np.ndarray]:
        frames = []
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {video_path}")
        cap.set(cv2.CAP_PROP_POS_FRAMES, start)
        for _ in range(end - start):
            ret, frame = cap.read()
            if not ret:
                break
            frames.append(frame)
        cap.release()
        return frames

    def get_frame_count(self, video_path: str) -> int:
        cap = cv2.VideoCapture(video_path)
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()
        return max(0, count)

    def get_fps(self, video_path: str) -> float:
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        cap.release()
        return max(0.0, fps)
