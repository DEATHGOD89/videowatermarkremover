import pytest
import numpy as np
from pathlib import Path
from src.core.video_processor import VideoProcessor, VideoInfo
from src.core.frame_extractor import FrameExtractor
from src.core.video_assembler import VideoAssembler


class TestVideoProcessor:

    def test_initialization(self):
        processor = VideoProcessor(temp_dir="./test_temp")
        assert processor.temp_dir.name == "test_temp"
        processor.cleanup()

    def test_get_video_info_invalid_path(self):
        processor = VideoProcessor(temp_dir="./test_temp_info")
        with pytest.raises(Exception):
            processor.get_video_info("nonexistent.mp4")
        processor.cleanup()


class TestFrameExtractor:

    def test_get_frame_count_invalid(self):
        extractor = FrameExtractor()
        count = extractor.get_frame_count("nonexistent.mp4")
        assert count == 0

    def test_get_fps_invalid(self):
        extractor = FrameExtractor()
        fps = extractor.get_fps("nonexistent.mp4")
        assert fps == 0.0


class TestVideoAssembler:

    def test_initialization(self):
        assembler = VideoAssembler(codec="libx264", quality=23)
        assert assembler.codec == "libx264"
        assert assembler.quality == 23

    def test_from_frames_empty(self):
        assembler = VideoAssembler()
        with pytest.raises(ValueError, match="No frames to assemble"):
            assembler.from_frames([], "output.mp4")
