import pytest
import numpy as np
from src.watermark.detectors.static_detector import StaticDetector
from src.watermark.detectors.manual_detector import ManualDetector
from src.watermark.removers.opencv_remover import OpenCVRemover
from src.watermark.removers.ffmpeg_remover import FFmpegRemover
from src.watermark.mask_generator import MaskGenerator
from src.utils.validators import validate_path_security


class TestStaticDetector:

    def test_initialization(self):
        detector = StaticDetector(threshold=0.5, sample_frames=10)
        assert detector.threshold == 0.5
        assert detector.sample_frames == 10
        assert detector.get_confidence() == 0.0

    def test_detect_nonexistent_video(self):
        detector = StaticDetector()
        result = detector.detect("nonexistent.mp4")
        assert result is None

    def test_detect_edge_density_nonexistent_video(self):
        detector = StaticDetector()
        result = detector.detect("nonexistent.mp4", method='edge')
        assert result is None

    def test_detect_edge_density_unknown_method(self):
        detector = StaticDetector()
        with pytest.raises(ValueError, match="Unknown detection method: invalid"):
            detector.detect("any.mp4", method='invalid')


class TestManualDetector:

    def test_manual_position(self):
        detector = ManualDetector.from_coordinates(100, 50, 200, 80)
        result = detector.detect("any.mp4")
        assert result == {'x': 100, 'y': 50, 'width': 200, 'height': 80}
        assert detector.get_confidence() == 1.0


class TestOpenCVRemover:

    def test_initialization(self):
        remover = OpenCVRemover(method='telea')
        assert remover.method == 'telea'

    def test_create_mask(self):
        remover = OpenCVRemover()
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        position = {'x': 100, 'y': 50, 'width': 200, 'height': 80}
        mask = remover.create_mask(frame, position)
        assert mask.shape == (480, 640)
        assert mask.dtype == np.uint8
        assert mask[50:130, 100:300].sum() > 0
        assert mask[0:50, :].sum() == 0

    def test_remove_watermark_no_mask_or_position(self):
        remover = OpenCVRemover()
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        with pytest.raises(ValueError, match="Either mask or position must be provided"):
            remover.remove_watermark(frame)

    def test_remove_watermark_with_position(self):
        remover = OpenCVRemover()
        frame = np.ones((100, 100, 3), dtype=np.uint8) * 255
        position = {'x': 10, 'y': 10, 'width': 20, 'height': 20}
        result = remover.remove_watermark(frame, position=position)
        assert result.shape == frame.shape


class TestFFmpegRemover:

    def test_initialization(self):
        remover = FFmpegRemover()
        assert remover.video_info is None

    def test_get_supported_formats(self):
        remover = FFmpegRemover()
        formats = remover.get_supported_formats()
        assert 'mp4' in formats
        assert 'avi' in formats


class TestMaskGenerator:

    def test_from_position(self):
        mask = MaskGenerator.from_position((480, 640, 3), {'x': 100, 'y': 50, 'width': 200, 'height': 80})
        assert mask.shape == (480, 640)
        assert mask[50:130, 100:300].sum() > 0

    def test_dilate_mask(self):
        mask = np.zeros((100, 100), dtype=np.uint8)
        mask[40:60, 40:60] = 255
        dilated = MaskGenerator.dilate_mask(mask, kernel_size=5, iterations=1)
        assert dilated.sum() > mask.sum()

    def test_erode_mask(self):
        mask = np.zeros((100, 100), dtype=np.uint8)
        mask[40:60, 40:60] = 255
        eroded = MaskGenerator.erode_mask(mask, kernel_size=3, iterations=1)
        assert eroded.sum() < mask.sum()


class TestPathSecurity:

    def test_valid_paths(self):
        import tempfile
        from pathlib import Path
        workspace = Path(__file__).resolve().parent.parent
        assert validate_path_security(str(workspace / "main.py")) == str(workspace / "main.py")
        
        temp_dir = Path(tempfile.gettempdir())
        temp_file = temp_dir / "temp_video.mp4"
        assert validate_path_security(str(temp_file)) == str(temp_file.resolve())

    def test_invalid_path(self):
        import sys
        invalid_path = "C:/Windows/System32/cmd.exe" if sys.platform == 'win32' else "/etc/passwd"
        with pytest.raises(PermissionError):
            validate_path_security(invalid_path)
