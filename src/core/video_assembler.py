import logging
import subprocess
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)


class VideoAssembler:

    def __init__(self, codec: str = "libx264", quality: int = 23):
        self.codec = codec
        self.quality = quality

    def from_frames(
        self,
        frames: list[np.ndarray],
        output_path: str,
        fps: float = 30.0,
        audio_path: Optional[str] = None
    ) -> str:
        if not frames:
            raise ValueError("No frames to assemble")
        height, width = frames[0].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        for frame in frames:
            out.write(frame)
        out.release()
        if audio_path and Path(audio_path).exists():
            self._mux_audio(output_path, audio_path)
        return output_path

    def from_image_pattern(
        self,
        pattern: str,
        output_path: str,
        fps: float = 30.0,
        audio_path: Optional[str] = None
    ) -> str:
        cmd = [
            'ffmpeg', '-y', '-framerate', str(fps),
            '-i', pattern
        ]
        if audio_path and Path(audio_path).exists():
            cmd.extend(['-i', audio_path])
        cmd.extend([
            '-c:v', self.codec,
            '-crf', str(self.quality),
            '-pix_fmt', 'yuv420p'
        ])
        if audio_path and Path(audio_path).exists():
            cmd.extend(['-c:a', 'aac'])
        cmd.append(output_path)
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            return output_path
        except subprocess.CalledProcessError as e:
            logger.error(f"Assembly failed: {e.stderr.decode()}")
            raise

    def _mux_audio(self, video_path: str, audio_path: str) -> str:
        stem = Path(video_path).stem
        suffix = Path(video_path).suffix
        output = str(Path(video_path).parent / f"{stem}_with_audio{suffix}")
        cmd = [
            'ffmpeg', '-y', '-i', video_path, '-i', audio_path,
            '-c:v', 'copy', '-c:a', 'aac', '-map', '0:v:0', '-map', '1:a:0',
            output
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            Path(video_path).unlink()
            Path(output).rename(video_path)
            return video_path
        except subprocess.CalledProcessError as e:
            logger.error(f"Audio muxing failed: {e.stderr.decode()}")
            raise
