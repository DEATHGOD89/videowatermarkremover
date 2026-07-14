import logging
from pathlib import Path
from typing import Optional

import cv2

from ..core.video_processor import VideoProcessor
from ..utils.config import ConfigManager
from .commands import WatermarkRemoverApp

logger = logging.getLogger(__name__)


class InteractiveMode:

    def __init__(self):
        self.config = ConfigManager().get()
        self.video_processor = VideoProcessor(temp_dir=self.config.temp_dir)

    def run(self):
        print("=" * 50)
        print("Video Watermark Remover - Interactive Mode")
        print("=" * 50)
        video_path = self._prompt_video()
        method = self._prompt_method()
        position = self._prompt_position(video_path)
        output_path = self._prompt_output(video_path)
        self.config.watermark.method = method
        if position:
            self.config.watermark.position = position
            self.config.watermark.auto_detect = False
        app = WatermarkRemoverApp(self.config)
        print("\nProcessing...")
        result = app.process(video_path, output_path, position=position, auto_detect=not position)
        print(f"\nDone! Output saved to: {result}")

    def _prompt_video(self) -> str:
        while True:
            path = input("Enter video path: ").strip()
            p = Path(path)
            if p.exists():
                return str(p.resolve())
            print(f"File not found: {path}")

    def _prompt_method(self) -> str:
        print("\nSelect removal method:")
        print("  1) FFmpeg delogo (fast, simple)")
        print("  2) OpenCV inpainting (balanced)")
        print("  3) LaMa deep learning (best quality, requires GPU)")
        while True:
            choice = input("Method [1-3] (default: 1): ").strip()
            if not choice:
                return 'ffmpeg'
            if choice == '1':
                return 'ffmpeg'
            elif choice == '2':
                return 'opencv'
            elif choice == '3':
                return 'lama'
            print("Invalid choice. Enter 1, 2, or 3.")

    def _prompt_position(self, video_path: str) -> Optional[dict[str, int]]:
        print("\nWatermark detection:")
        print("  1) Auto-detect")
        print("  2) Manual position")
        print("  3) Drag bounding box on frame (GUI)")
        while True:
            choice = input("Choice [1-3] (default: 1): ").strip()
            if not choice or choice == '1':
                return None
            elif choice == '2':
                return self._prompt_manual_position()
            elif choice == '3':
                return self._select_roi_gui(video_path)
            print("Invalid choice.")

    def _prompt_manual_position(self) -> dict[str, int]:
        print("\nEnter watermark position (pixels):")
        while True:
            try:
                x = int(input("  X offset: ").strip())
                y = int(input("  Y offset: ").strip())
                w = int(input("  Width: ").strip())
                h = int(input("  Height: ").strip())
                if w <= 0 or h <= 0:
                    print("Width and height must be positive. Try again.")
                    continue
                return {'x': x, 'y': y, 'width': w, 'height': h}
            except ValueError:
                print("Invalid input. Please enter integers only.")

    def _select_roi_gui(self, video_path: str) -> dict[str, int]:
        cap = cv2.VideoCapture(video_path)
        ret, frame = cap.read()
        cap.release()
        if not ret:
            logger.warning("Could not read first frame, using default position")
            info = self.video_processor.get_video_info(video_path)
            return {'x': info.width - 200, 'y': info.height - 80, 'width': 180, 'height': 60}

        try:
            print("\n=== GUI Selection ===")
            print("1. A window will open showing the first frame.")
            print("2. Click and drag your mouse to draw a box around the watermark.")
            print("3. Press ENTER or SPACE to confirm, or 'c' to cancel.")
            win_name = "Drag box over watermark - Press ENTER to confirm"
            cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
            h_frame, w_frame = frame.shape[:2]
            scale = min(1280 / max(1, w_frame), 720 / max(1, h_frame))
            cv2.resizeWindow(win_name, int(w_frame * scale), int(h_frame * scale))
            roi = cv2.selectROI(win_name, frame, fromCenter=False, showCrosshair=True)
            cv2.destroyWindow(win_name)

            x, y, w, h = roi
            if w > 0 and h > 0:
                print(f"Selected position: X={x}, Y={y}, W={w}, H={h}")
                return {'x': x, 'y': y, 'width': w, 'height': h}
            else:
                print("Selection cancelled or invalid. Using manual input instead.")
        except Exception as e:
            logger.warning(f"Could not open GUI window for frame selection: {e}")
            print("\nHeadless or non-GUI environment detected. Falling back to manual coordinates.")
        return self._prompt_manual_position()

    def _prompt_output(self, input_path: str) -> str:
        stem = Path(input_path).stem
        suffix = Path(input_path).suffix
        default = str(Path(input_path).parent / f"{stem}_processed{suffix}")
        output = input(f"Output path (default: {default}): ").strip()
        return output if output else default
