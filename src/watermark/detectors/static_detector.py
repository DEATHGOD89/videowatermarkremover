import logging
from typing import Optional

import cv2
import numpy as np

from .base_detector import BaseDetector

logger = logging.getLogger(__name__)


class StaticDetector(BaseDetector):

    def __init__(self, threshold: float = 0.7, sample_frames: int = 50):
        self.threshold = threshold
        self.sample_frames = sample_frames
        self._confidence = 0.0

    def detect(
        self, video_path: str, method: str = 'variance'
    ) -> Optional[dict[str, int]]:
        if method == 'variance':
            return self._detect_by_variance(video_path)
        elif method == 'edge':
            return self._detect_by_edge_density(video_path)
        else:
            raise ValueError(f"Unknown detection method: {method}")

    def get_confidence(self) -> float:
        return self._confidence

    def _detect_by_variance(self, video_path: str) -> Optional[dict[str, int]]:
        cap = cv2.VideoCapture(video_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        sample_count = min(self.sample_frames, total_frames)
        frames = []
        for i in range(sample_count):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(i * total_frames / sample_count))
            ret, frame = cap.read()
            if ret:
                frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
        cap.release()
        if not frames:
            return None
        stack = np.stack(frames, axis=0)
        variance = np.var(stack, axis=0)
        low_var = variance < (np.mean(variance) * 0.3)
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(
            low_var.astype(np.uint8) * 255, connectivity=4
        )
        if num_labels > 1:
            areas = stats[1:, cv2.CC_STAT_AREA]
            largest_idx = np.argmax(areas) + 1
            largest_area = areas[largest_idx - 1]
            if largest_area > 100:
                x = stats[largest_idx, cv2.CC_STAT_LEFT]
                y = stats[largest_idx, cv2.CC_STAT_TOP]
                w = stats[largest_idx, cv2.CC_STAT_WIDTH]
                h = stats[largest_idx, cv2.CC_STAT_HEIGHT]
                padding = 10
                self._confidence = min(1.0, largest_area / 5000)
                return {
                    'x': max(0, x - padding),
                    'y': max(0, y - padding),
                    'width': min(low_var.shape[1] - x, w + 2 * padding),
                    'height': min(low_var.shape[0] - y, h + 2 * padding)
                }
        self._confidence = 0.0
        return None

    def _detect_by_edge_density(self, video_path: str) -> Optional[dict[str, int]]:
        cap = cv2.VideoCapture(video_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames <= 0:
            cap.release()
            return None

        sample_count = min(self.sample_frames, total_frames)
        edge_maps = []
        for i in range(sample_count):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(i * total_frames / sample_count))
            ret, frame = cap.read()
            if ret:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                edges = cv2.Canny(gray, 50, 150)
                edge_maps.append(edges)
        cap.release()

        if not edge_maps:
            return None

        # Accumulate edge maps and find average edge density
        stack = np.stack(edge_maps, axis=0)
        avg_edges = np.mean(stack, axis=0)

        # Keep edges that appear consistently (using threshold)
        stable_edges = (avg_edges > (255.0 * self.threshold)).astype(np.uint8) * 255

        # Apply morphological closing to connect separated edges
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15))
        closed = cv2.morphologyEx(stable_edges, cv2.MORPH_CLOSE, kernel)

        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(
            closed, connectivity=4
        )

        if num_labels > 1:
            areas = stats[1:, cv2.CC_STAT_AREA]
            largest_idx = np.argmax(areas) + 1
            largest_area = areas[largest_idx - 1]
            if largest_area > 100:
                x = stats[largest_idx, cv2.CC_STAT_LEFT]
                y = stats[largest_idx, cv2.CC_STAT_TOP]
                w = stats[largest_idx, cv2.CC_STAT_WIDTH]
                h = stats[largest_idx, cv2.CC_STAT_HEIGHT]
                padding = 10
                self._confidence = min(1.0, largest_area / 5000)
                return {
                    'x': max(0, x - padding),
                    'y': max(0, y - padding),
                    'width': min(closed.shape[1] - x, w + 2 * padding),
                    'height': min(closed.shape[0] - y, h + 2 * padding)
                }
        self._confidence = 0.0
        return None
