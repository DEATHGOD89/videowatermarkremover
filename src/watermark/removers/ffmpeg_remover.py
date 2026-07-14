import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import numpy as np

from .base_remover import BaseRemover

logger = logging.getLogger(__name__)


class FFmpegRemover(BaseRemover):

    def __init__(self):
        self.video_info = None
        self.temp_dir = tempfile.mkdtemp(prefix="wm_remover_")

    def prepare(self, video_info: dict) -> None:
        self.video_info = video_info

    def remove_watermark(
        self,
        frame: np.ndarray,
        mask: Optional[np.ndarray] = None,
        position: Optional[dict[str, int]] = None
    ) -> np.ndarray:
        return frame

    def process_video(
        self,
        input_path: str,
        output_path: str,
        position: dict[str, int],
        quality: int = 23
    ) -> str:
        x, y = position['x'], position['y']
        w, h = position['width'], position['height']
        frame_w = self.video_info.get('width', 1920) if self.video_info else 1920
        frame_h = self.video_info.get('height', 1080) if self.video_info else 1080
        if x + w >= frame_w:
            w = frame_w - x - 1
        if y + h >= frame_h:
            h = frame_h - y - 1
        if w < 2 or h < 2:
            w = max(2, w)
            h = max(2, h)
            if x + w >= frame_w:
                x = frame_w - w - 1
            if y + h >= frame_h:
                y = frame_h - h - 1
        cmd = [
            'ffmpeg', '-y', '-i', input_path,
            '-vf', f"delogo=x={x}:y={y}:w={w}:h={h}",
            '-c:v', 'libx264',
            '-crf', str(quality),
            '-c:a', 'copy',
            output_path
        ]
        try:
            logger.info(f"Running FFmpeg: {' '.join(cmd)}")
            subprocess.run(cmd, check=True, capture_output=True)
            logger.info(f"Processed: {output_path}")
            return output_path
        except subprocess.CalledProcessError as e:
            logger.error(f"FFmpeg failed: {e.stderr.decode()}")
            raise

    def process_frames(
        self, frames: list, position: dict[str, int], batch_size: int = 32
    ) -> list:
        logger.warning(
            "FFmpeg remover does not support per-frame processing. Use process_video instead.")
        return frames

    def cleanup(self):
        import shutil
        if Path(self.temp_dir).exists():
            shutil.rmtree(self.temp_dir)
