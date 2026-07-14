import argparse
import logging
import signal
import sys
from pathlib import Path
from typing import Optional

from ..core.video_processor import VideoProcessor
from ..utils.config import ConfigManager
from ..utils.logger import setup_logging
from ..watermark.detectors.static_detector import StaticDetector
from ..watermark.removers.ffmpeg_remover import FFmpegRemover
from ..watermark.removers.lama_remover import LaMaRemover
from ..watermark.removers.opencv_remover import OpenCVRemover

logger = logging.getLogger(__name__)


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Remove watermarks from videos",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('input', help='Input video file path')
    parser.add_argument('-o', '--output', help='Output video file path')
    parser.add_argument(
        '-m', '--method', choices=['ffmpeg', 'opencv', 'lama'],
        default='ffmpeg', help='Watermark removal method (default: ffmpeg)'
    )
    parser.add_argument(
        '-p', '--position', nargs=4, type=int,
        metavar=('X', 'Y', 'W', 'H'),
        help='Manual watermark position: X Y W H'
    )
    parser.add_argument('--no-auto-detect', action='store_false', dest='auto_detect',
                        help='Disable auto-detect watermark position')
    parser.add_argument('--select-roi', action='store_true',
                        help='Drag a bounding box over the watermark using a GUI window')
    parser.add_argument('--no-audio', action='store_true', help='Do not preserve audio')
    parser.add_argument(
        '--quality', type=int, default=23, choices=range(0, 52),
        help='Video quality (CRF 0-51, default: 23)'
    )
    parser.add_argument('--config', help='Path to config file')
    parser.add_argument('-v', '--verbose', action='store_true', help='Enable verbose logging')
    return parser


def run_gui_mode():
    import tkinter as tk
    from tkinter import filedialog, messagebox

    import cv2

    from ..utils.config import ConfigManager
    from ..utils.validators import check_ffmpeg_available

    # Initialize tkinter root and hide it (since we only want dialogs)
    root = tk.Tk()
    root.withdraw()

    # Pre-check FFmpeg
    if not check_ffmpeg_available():
        messagebox.showerror(
            "FFmpeg Error",
            "FFmpeg or FFprobe is not installed or not found in system PATH.\n\n"
            "Please install FFmpeg and add it to your system PATH before running this software."
        )
        return

    # 1. Ask for input video file
    input_path = filedialog.askopenfilename(
        title="Select Video File to Remove Watermark",
        filetypes=[("Video Files", "*.mp4 *.avi *.mov *.mkv *.webm *.flv *.wmv"),
                   ("All Files", "*.*")]
    )
    if not input_path:
        return

    # 2. Ask for removal method (OpenCV Inpaint vs. FFmpeg Delogo)
    method_choice = messagebox.askyesnocancel(
        "Select Processing Method",
        "Choose your watermark removal method:\n\n"
        "Click YES for OpenCV Inpaint (High Quality, slower)\n"
        "Click NO for FFmpeg Delogo (Fastest, simple blur)\n"
        "Click CANCEL to exit."
    )
    if method_choice is None:
        return

    method = 'opencv' if method_choice else 'ffmpeg'

    # 3. Read first frame for ROI selection
    cap = cv2.VideoCapture(input_path)
    ret, frame = cap.read()
    cap.release()
    if not ret:
        messagebox.showerror("Error", "Could not read the first frame of the selected video file.")
        return

    messagebox.showinfo(
        "Watermark Selection",
        "A preview window will open now.\n\n"
        "1. Click and drag your mouse to draw a box around the watermark.\n"
        "2. Press ENTER or SPACE to confirm.\n"
        "3. Press 'c' to cancel selection."
    )

    # Open cv2.selectROI
    win_name = "Drag box over watermark - Press ENTER to confirm"
    cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
    h, w = frame.shape[:2]
    scale = min(1280 / max(1, w), 720 / max(1, h))
    cv2.resizeWindow(win_name, int(w * scale), int(h * scale))
    roi = cv2.selectROI(win_name, frame, fromCenter=False, showCrosshair=True)
    cv2.destroyWindow(win_name)

    x, y, w, h = roi
    if w <= 0 or h <= 0:
        messagebox.showwarning("Cancelled", "No region selected. Process aborted.")
        return

    position = {'x': x, 'y': y, 'width': w, 'height': h}

    # 4. Ask for output path
    p_input = Path(input_path)
    default_output = str(p_input.parent / f"{p_input.stem}_processed{p_input.suffix}")
    output_path = filedialog.asksaveasfilename(
        title="Save Processed Video As",
        initialfile=Path(default_output).name,
        initialdir=str(p_input.parent),
        filetypes=[("Video Files", "*.mp4 *.avi *.mov *.mkv *.webm *.flv *.wmv"),
                   ("All Files", "*.*")]
    )
    if not output_path:
        return

    # 5. Process
    config_manager = ConfigManager()
    config = config_manager.get()
    config.watermark.method = method
    config.watermark.auto_detect = False

    app = WatermarkRemoverApp(config)

    try:
        app.process(input_path, output_path, position=position, auto_detect=False)
        messagebox.showinfo(
            "Success", f"Watermark removed successfully!\n\nSaved to: {output_path}")
    except Exception as e:
        messagebox.showerror("Processing Failed", f"An error occurred during processing:\n\n{e}")


_temp_dirs: list[str] = []


def _signal_handler(signum, frame):
    import shutil
    for d in _temp_dirs:
        shutil.rmtree(d, ignore_errors=True)
    sys.exit(128 + signum)


def cli():
    signal.signal(signal.SIGTERM, _signal_handler)
    signal.signal(signal.SIGINT, _signal_handler)
    if len(sys.argv) == 1:
        parser = create_parser()
        parser.print_help()
        sys.exit(0)

    from ..utils.validators import check_ffmpeg_available
    if not check_ffmpeg_available():
        print("Error: FFmpeg or FFprobe is not installed or not found in system PATH. "
              "Please install FFmpeg and add it to your PATH.", file=sys.stderr)
        sys.exit(1)

    parser = create_parser()
    args = parser.parse_args()
    setup_logging(verbose=args.verbose)
    config_manager = ConfigManager(args.config) if args.config else ConfigManager()
    config = config_manager.get()
    if args.method:
        config.watermark.method = args.method
    if args.quality:
        config.video.quality = args.quality
    if args.no_audio:
        config.video.preserve_audio = False
    if not args.auto_detect:
        config.watermark.auto_detect = False

    position = None
    if args.position:
        position = {
            'x': args.position[0], 'y': args.position[1],
            'width': args.position[2], 'height': args.position[3]
        }
    elif args.select_roi:
        import cv2
        cap = cv2.VideoCapture(args.input)
        ret, frame = cap.read()
        cap.release()
        if not ret:
            print("Error: Could not read first frame of video for ROI selection.", file=sys.stderr)
            sys.exit(1)
        try:
            print("\n=== GUI ROI Selection ===")
            print("1. Click and drag your mouse to draw a box around the watermark.")
            print("2. Press ENTER or SPACE to confirm, or 'c' to cancel.")
            win_name = "Drag box over watermark - Press ENTER to confirm"
            cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
            h, w = frame.shape[:2]
            scale = min(1280 / max(1, w), 720 / max(1, h))
            cv2.resizeWindow(win_name, int(w * scale), int(h * scale))
            roi = cv2.selectROI(win_name, frame, fromCenter=False, showCrosshair=True)
            cv2.destroyWindow(win_name)
            x, y, w, h = roi
            if w > 0 and h > 0:
                position = {'x': x, 'y': y, 'width': w, 'height': h}
                print(f"Selected position: X={x}, Y={y}, W={w}, H={h}")
                config.watermark.auto_detect = False
            else:
                print("Selection cancelled or invalid. Using default/auto-detect mode.")
        except Exception as e:
            print(f"Error opening GUI selection window (e.g. headless environment): {e}",
                  file=sys.stderr)
            sys.exit(1)
    _temp_dirs.append(config.temp_dir)
    app = WatermarkRemoverApp(config)
    try:
        result = app.process(
            args.input, args.output,
            position=position, auto_detect=config.watermark.auto_detect
        )
        print(f"Successfully processed: {result}")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Processing failed: {e}", exc_info=args.verbose)
        sys.exit(1)


class WatermarkRemoverApp:

    def __init__(self, config):
        self.config = config
        self.video_processor = VideoProcessor(temp_dir=self.config.temp_dir)
        self.setup_remover()

    def setup_remover(self):
        method = self.config.watermark.method
        if method == 'ffmpeg':
            self.remover = FFmpegRemover()
        elif method == 'opencv':
            self.remover = OpenCVRemover()
        elif method == 'lama':
            self.remover = LaMaRemover()
        else:
            raise ValueError(f"Unsupported method: {method}")

    def process(
        self, input_path: str, output_path: Optional[str] = None,
        position: Optional[dict] = None, auto_detect: bool = True
    ) -> str:
        input_path = Path(input_path)
        if not input_path.exists():
            raise FileNotFoundError(f"Input video not found: {input_path}")
        if output_path is None:
            output_path = str(input_path.parent / f"{input_path.stem}_processed{input_path.suffix}")
        logger.info(f"Processing: {input_path} -> {output_path}")
        video_info = self.video_processor.get_video_info(str(input_path))
        self.remover.prepare(video_info.__dict__)
        if auto_detect and not position:
            detector = StaticDetector()
            detected = detector.detect(str(input_path))
            if detected:
                position = detected
                logger.info(f"Watermark detected at: {position}")
            else:
                logger.warning("Auto-detection failed, using default position")
                position = self._get_default_position(video_info)
        if not position:
            position = self._get_default_position(video_info)
        if self.config.watermark.method == 'ffmpeg':
            result = self.remover.process_video(
                str(input_path), str(output_path), position,
                quality=self.config.video.quality
            )
        else:
            result = self._process_by_frames(str(input_path), str(output_path), position)
        logger.info(f"Processing complete: {result}")
        return result

    def _process_by_frames(self, input_path: str, output_path: str, position: dict) -> str:
        import cv2
        from tqdm import tqdm
        video_info = self.video_processor.get_video_info(input_path)
        frame_dir = Path(self.config.temp_dir) / "frames"

        try:
            frame_paths = self.video_processor.extract_frames(
                input_path, str(frame_dir), fps=video_info.fps)
            logger.info(f"Extracted {len(frame_paths)} frames")
            frames = []
            for path in tqdm(frame_paths, desc="Loading frames"):
                frame = cv2.imread(path)
                if frame is not None:
                    frames.append(frame)
            processed_frames = self.remover.process_frames(
                frames, position, batch_size=self.config.batch_size
            )
            processed_dir = Path(self.config.temp_dir) / "processed_frames"
            processed_dir.mkdir(exist_ok=True)
            for i, frame in enumerate(tqdm(processed_frames, desc="Saving frames")):
                cv2.imwrite(str(processed_dir / f"frame_{i:06d}.png"), frame)
            audio_path = None
            if self.config.video.preserve_audio:
                audio_path = self.video_processor.extract_audio(input_path)
            result = self.video_processor.assemble_video(
                str(processed_dir / "frame_%06d.png"), output_path,
                fps=video_info.fps, audio_path=audio_path,
                quality=self.config.video.quality
            )
            return result
        finally:
            self.video_processor.cleanup()

    def _get_default_position(self, video_info) -> dict:
        return {
            'x': video_info.width - 200, 'y': video_info.height - 80,
            'width': 180, 'height': 60
        }
