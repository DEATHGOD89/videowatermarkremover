import logging
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Optional

import ffmpeg

logger = logging.getLogger(__name__)


@dataclass
class VideoInfo:
    width: int
    height: int
    fps: float
    frame_count: int
    duration: float
    codec: str
    has_audio: bool


class VideoProcessor:

    def __init__(self, temp_dir: str = "./temp"):
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(exist_ok=True, parents=True)

    def get_video_info(self, video_path: str) -> VideoInfo:
        try:
            probe = ffmpeg.probe(video_path)
            try:
                video_stream = next(
                    stream for stream in probe['streams']
                    if stream['codec_type'] == 'video'
                )
            except StopIteration:
                raise ValueError("No video stream found in the input file.")

            r_frame_rate = video_stream.get('r_frame_rate', '30/1')
            try:
                fps = float(Fraction(r_frame_rate))
            except (ValueError, ZeroDivisionError):
                fps = 30.0

            return VideoInfo(
                width=int(video_stream['width']),
                height=int(video_stream['height']),
                fps=fps,
                frame_count=int(video_stream.get('nb_frames', 0)),
                duration=float(probe['format']['duration']),
                codec=video_stream.get('codec_name', 'unknown'),
                has_audio=any(s['codec_type'] == 'audio' for s in probe['streams'])
            )
        except Exception as e:
            logger.error(f"Failed to probe video: {e}")
            raise

    def extract_frames(
        self,
        video_path: str,
        output_dir: Optional[str] = None,
        start_frame: int = 0,
        end_frame: Optional[int] = None,
        fps: Optional[float] = None
    ) -> list[str]:
        output_dir = output_dir or str(self.temp_dir / "frames")
        Path(output_dir).mkdir(exist_ok=True, parents=True)
        cmd = [
            'ffmpeg', '-y', '-i', video_path,
            '-start_number', str(start_frame)
        ]
        if fps:
            cmd.extend(['-vf', f"fps={fps}"])
        if end_frame:
            cmd.extend(['-vframes', str(end_frame - start_frame)])
        output_pattern = str(Path(output_dir) / 'frame_%06d.png')
        cmd.append(output_pattern)
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=300)
            frames = sorted(Path(output_dir).glob('frame_*.png'))
            return [str(f) for f in frames]
        except subprocess.TimeoutExpired:
            logger.error("Frame extraction timed out")
            raise
        except subprocess.CalledProcessError as e:
            logger.error(f"Frame extraction failed: {e.stderr.decode()}")
            raise

    def extract_audio(self, video_path: str, output_path: Optional[str] = None) -> Optional[str]:
        if not output_path:
            output_path = str(self.temp_dir / "audio.aac")
        cmd = ['ffmpeg', '-y', '-i', video_path, '-vn', '-acodec', 'copy', output_path]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=120)
            return output_path
        except subprocess.TimeoutExpired:
            logger.warning("Audio extraction timed out")
            return None
        except subprocess.CalledProcessError as e:
            stderr = e.stderr.decode()
            logger.warning(
                f"Audio extraction with copy failed, attempting to re-encode: {stderr}")
            fallback_cmd = ['ffmpeg', '-y', '-i', video_path, '-vn', '-acodec', 'aac', output_path]
            try:
                subprocess.run(fallback_cmd, check=True, capture_output=True, timeout=120)
                return output_path
            except subprocess.TimeoutExpired:
                logger.error("Audio re-encode timed out")
                return None
            except subprocess.CalledProcessError as fe:
                logger.error(f"Audio extraction fallback re-encode failed: {fe.stderr.decode()}")
                return None

    def assemble_video(
        self,
        frame_pattern: str,
        output_path: str,
        fps: float = 30.0,
        audio_path: Optional[str] = None,
        quality: int = 23
    ) -> str:
        cmd = [
            'ffmpeg', '-y', '-framerate', str(fps),
            '-i', frame_pattern
        ]
        if audio_path and Path(audio_path).exists():
            cmd.extend(['-i', audio_path])
        cmd.extend([
            '-c:v', 'libx264',
            '-crf', str(quality),
            '-pix_fmt', 'yuv420p'
        ])
        if audio_path and Path(audio_path).exists():
            cmd.extend(['-c:a', 'aac'])
        cmd.append(output_path)
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=300)
            return output_path
        except subprocess.TimeoutExpired:
            logger.error("Video assembly timed out")
            raise
        except subprocess.CalledProcessError as e:
            logger.error(f"Video assembly failed: {e.stderr.decode()}")
            raise

    def cleanup(self):
        import shutil
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
