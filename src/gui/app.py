import io
import logging
import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

import cv2
import numpy as np
from PIL import Image, ImageTk

from ..cli.commands import WatermarkRemoverApp
from ..core.video_processor import VideoInfo, VideoProcessor
from ..utils.config import ConfigManager
from ..utils.validators import check_ffmpeg_available

logger = logging.getLogger(__name__)


class QueueLogHandler(logging.Handler):
    def __init__(self, text_widget: tk.Text, log_queue: queue.Queue):
        super().__init__()
        self.text_widget = text_widget
        self.log_queue = log_queue
        self.setFormatter(logging.Formatter(
            '%(asctime)s | %(levelname)-8s | %(message)s',
            datefmt='%H:%M:%S'
        ))

    def emit(self, record):
        self.log_queue.put(self.format(record))


class TextRedirector(io.StringIO):
    def __init__(self, log_queue: queue.Queue):
        super().__init__()
        self.log_queue = log_queue

    def write(self, s):
        if s.strip():
            self.log_queue.put(s.replace('\r', ''))

    def flush(self):
        pass


class WatermarkRemoverGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Video Watermark Remover")
        self.root.geometry("1300x800")
        self.root.minsize(1000, 600)

        self.video_path: Optional[str] = None
        self.cap: Optional[cv2.VideoCapture] = None
        self.video_info_cache: Optional[VideoInfo] = None
        self.total_frames: int = 0
        self.video_fps: float = 30.0
        self.current_frame_idx: int = 0
        self.current_frame: Optional[np.ndarray] = None

        self.orig_size: tuple[int, int] = (0, 0)
        self.scale_factor: float = 1.0
        self.display_offset: tuple[float, float] = (0.0, 0.0)

        self.is_playing: bool = False
        self._play_after_id: Optional[str] = None

        self.roi: Optional[dict[str, int]] = None
        self.roi_mode: bool = False
        self.roi_start_canvas: Optional[tuple[float, float]] = None
        self.roi_end_canvas: Optional[tuple[float, float]] = None

        self.is_processing: bool = False
        self.output_path: Optional[str] = None

        self.log_queue: queue.Queue = queue.Queue()

        if not check_ffmpeg_available():
            messagebox.showerror(
                "FFmpeg Error",
                "FFmpeg or FFprobe is not installed or not found in system PATH.\n\n"
                "Please install FFmpeg and add it to your system PATH before running this software."
            )
            sys.exit(1)

        self.config = ConfigManager().get()
        self.video_processor = VideoProcessor(temp_dir=self.config.temp_dir)

        self._build_ui()
        self._redirect_output()
        self._poll_log_queue()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind('<space>', lambda e: self._toggle_play())
        self.root.bind('<Left>', lambda e: self._step_frame(-1))
        self.root.bind('<Right>', lambda e: self._step_frame(1))
        self.root.bind('<Control-o>', lambda e: self.open_video())
        self.root.bind('<Escape>', lambda e: self._cancel_roi() if self.roi_mode else None)

    def _build_ui(self):
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Open Video...", command=self.open_video, accelerator="Ctrl+O")
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close)
        menubar.add_cascade(label="File", menu=file_menu)
        self.root.config(menu=menubar)

        self.main_pane = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.main_pane.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self._build_preview_panel()
        self._build_controls_panel()
        self._build_terminal()

    def _build_preview_panel(self):
        preview_frame = ttk.Frame(self.main_pane)
        self.main_pane.add(preview_frame, weight=3)

        self.canvas = tk.Canvas(preview_frame, bg='black', highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind('<ButtonPress-1>', self._on_canvas_press)
        self.canvas.bind('<B1-Motion>', self._on_canvas_drag)
        self.canvas.bind('<ButtonRelease-1>', self._on_canvas_release)
        self.canvas.bind('<Configure>', lambda e: self._redisplay_current_frame())

        bar = ttk.Frame(preview_frame)
        bar.pack(fill=tk.X, pady=(5, 0))

        self.play_btn = ttk.Button(bar, text="\u25b6 Play", width=8, command=self._toggle_play)
        self.play_btn.pack(side=tk.LEFT, padx=(0, 5))

        for sym, delta in [("\u23ee", -10), ("\u25c0", -1), ("\u25b6", 1), ("\u23ed", 10)]:
            btn = ttk.Button(bar, text=sym, width=3, command=lambda d=delta: self._step_frame(d))
            btn.pack(side=tk.LEFT, padx=1)

        self.frame_label = ttk.Label(bar, text="Frame: 0 / 0")
        self.frame_label.pack(side=tk.LEFT, padx=(10, 0))

        self.time_label = ttk.Label(bar, text="00:00 / 00:00")
        self.time_label.pack(side=tk.LEFT, padx=(10, 0))

        self.seek_var = tk.IntVar(value=0)
        self.seek_slider = ttk.Scale(bar, from_=0, to=100, orient=tk.HORIZONTAL,
                                      variable=self.seek_var, command=self._on_seek)
        self.seek_slider.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(10, 0))

    def _build_controls_panel(self):
        controls_frame = ttk.Frame(self.main_pane, width=260)
        self.main_pane.add(controls_frame, weight=1)

        method_frame = ttk.LabelFrame(controls_frame, text="Removal Method", padding=10)
        method_frame.pack(fill=tk.X, pady=(0, 10))

        self.method_var = tk.StringVar(value=self.config.watermark.method)
        for text, value in [
            ("FFmpeg Delogo (Fastest)", "ffmpeg"),
            ("OpenCV Inpaint (Balanced)", "opencv"),
            ("LaMa Deep Learning (Best)", "lama")
        ]:
            rb = ttk.Radiobutton(method_frame, text=text, variable=self.method_var, value=value)
            rb.pack(anchor=tk.W, pady=2)

        quality_frame = ttk.LabelFrame(controls_frame, text="Video Quality (CRF)", padding=10)
        quality_frame.pack(fill=tk.X, pady=(0, 10))

        qrow = ttk.Frame(quality_frame)
        qrow.pack(fill=tk.X)
        ttk.Label(qrow, text="Best (0)").pack(side=tk.LEFT)
        self.quality_var = tk.IntVar(value=self.config.video.quality)
        ttk.Scale(qrow, from_=0, to=51, orient=tk.HORIZONTAL,
                   variable=self.quality_var).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        ttk.Label(qrow, text="Worst (51)").pack(side=tk.LEFT)
        self.quality_label = ttk.Label(quality_frame, text=f"CRF: {self.quality_var.get()}")
        self.quality_label.pack()
        def _update_q(*_):
            self.quality_label.config(text=f"CRF: {self.quality_var.get()}")
        self.quality_var.trace_add('write', _update_q)

        opt_frame = ttk.LabelFrame(controls_frame, text="Options", padding=10)
        opt_frame.pack(fill=tk.X, pady=(0, 10))

        self.audio_var = tk.BooleanVar(value=self.config.video.preserve_audio)
        ttk.Checkbutton(opt_frame, text="Preserve Audio", variable=self.audio_var).pack(anchor=tk.W)

        self.auto_detect_var = tk.BooleanVar(value=True)
        self.auto_detect_cb = ttk.Checkbutton(
            opt_frame, text="Auto-Detect Watermark",
            variable=self.auto_detect_var, command=self._on_auto_detect_toggle)
        self.auto_detect_cb.pack(anchor=tk.W)

        roi_frame = ttk.LabelFrame(controls_frame, text="Watermark Area", padding=10)
        roi_frame.pack(fill=tk.X, pady=(0, 10))

        self.roi_btn = ttk.Button(roi_frame, text="\u2727 Select Area on Video",
                                   command=self._start_roi_selection, state=tk.DISABLED)
        self.roi_btn.pack(fill=tk.X, pady=(0, 5))

        self.roi_label = ttk.Label(roi_frame, text="No area selected", foreground="gray")
        self.roi_label.pack()

        proc_frame = ttk.LabelFrame(controls_frame, text="Process", padding=10)
        proc_frame.pack(fill=tk.X, pady=(0, 10))

        self.process_btn = ttk.Button(proc_frame, text="\u25b6 Remove Watermark",
                                       command=self._remove_watermark, state=tk.DISABLED)
        self.process_btn.pack(fill=tk.X, pady=(0, 5))

        self.progress = ttk.Progressbar(proc_frame, mode='indeterminate')
        self.progress.pack(fill=tk.X, pady=(0, 5))

        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(proc_frame, textvariable=self.status_var, foreground="#555").pack()

        self.open_output_btn = ttk.Button(proc_frame, text="\U0001f4c1 Open Output File",
                                           command=self._open_output, state=tk.DISABLED)
        self.open_output_btn.pack(fill=tk.X, pady=(5, 0))

    def _build_terminal(self):
        term_frame = ttk.LabelFrame(self.root, text="Terminal Output", padding=5)
        term_frame.pack(fill=tk.X, padx=5, pady=(0, 5))

        tf = ttk.Frame(term_frame)
        tf.pack(fill=tk.X)

        self.terminal = tk.Text(tf, height=6, state=tk.DISABLED, bg='#1e1e1e', fg='#d4d4d4',
                                 font=('Consolas', 9), wrap=tk.WORD, padx=5, pady=5)
        self.terminal.pack(side=tk.LEFT, fill=tk.X, expand=True)

        scrollbar = ttk.Scrollbar(tf, orient=tk.VERTICAL, command=self.terminal.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.terminal.config(yscrollcommand=scrollbar.set)

        ttk.Button(term_frame, text="Clear", command=lambda: self._write_to_terminal('', clear=True)
                   ).pack(anchor=tk.E, pady=(2, 0))

    def _redirect_output(self):
        root_logger = logging.getLogger()
        root_logger.addHandler(QueueLogHandler(self.terminal, self.log_queue))
        root_logger.setLevel(logging.DEBUG)

        sys.stdout = TextRedirector(self.log_queue)
        sys.stderr = TextRedirector(self.log_queue)

    def _poll_log_queue(self):
        try:
            while True:
                msg = self.log_queue.get_nowait()
                self._write_to_terminal(msg + '\n')
        except queue.Empty:
            pass
        self.root.after(100, self._poll_log_queue)

    def _write_to_terminal(self, text: str, clear: bool = False):
        self.terminal.config(state=tk.NORMAL)
        if clear:
            self.terminal.delete('1.0', tk.END)
        self.terminal.insert(tk.END, text)
        self.terminal.see(tk.END)
        self.terminal.config(state=tk.DISABLED)

    def open_video(self, filepath: Optional[str] = None):
        if filepath is None:
            filepath = filedialog.askopenfilename(
                title="Select Video File",
                filetypes=[("Video Files", "*.mp4 *.avi *.mov *.mkv *.webm *.flv *.wmv"),
                           ("All Files", "*.*")]
            )
            if not filepath:
                return

        self._close_video()

        cap = cv2.VideoCapture(filepath)
        if not cap.isOpened():
            messagebox.showerror("Error", f"Could not open video file:\n{filepath}")
            return

        self.cap = cap
        self.video_path = filepath
        self.total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.video_fps = max(cap.get(cv2.CAP_PROP_FPS), 1.0)
        self.orig_size = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                          int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
        self.current_frame_idx = 0
        self.roi = None
        self.roi_label.config(text="No area selected", foreground="gray")
        self.output_path = None
        self.open_output_btn.config(state=tk.DISABLED)

        self.roi_btn.config(state=tk.NORMAL)
        self.process_btn.config(state=tk.NORMAL)

        try:
            self.video_info_cache = self.video_processor.get_video_info(filepath)
        except Exception:
            self.video_info_cache = None

        self._read_and_display_frame(0)

        if self.total_frames > 0:
            self.seek_slider.config(to=self.total_frames - 1)

        name = Path(filepath).name
        res = f"{self.orig_size[0]}x{self.orig_size[1]}"
        logging.info(f"Opened video: {name} ({res}, {self.video_fps:.2f} fps)")

    def _close_video(self):
        self.is_playing = False
        if self._play_after_id:
            self.root.after_cancel(self._play_after_id)
            self._play_after_id = None
        if self.cap:
            self.cap.release()
            self.cap = None
        self.current_frame = None
        self.current_frame_idx = 0
        self.total_frames = 0
        self.canvas.delete("all")
        self.play_btn.config(text="\u25b6 Play")
        self.frame_label.config(text="Frame: 0 / 0")
        self.time_label.config(text="00:00 / 00:00")
        self.seek_var.set(0)
        self.roi_btn.config(state=tk.DISABLED)
        self.process_btn.config(state=tk.DISABLED)

    def _read_and_display_frame(self, frame_idx: int):
        if not self.cap:
            return
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ret, frame = self.cap.read()
        if not ret:
            return
        self.current_frame = frame
        self.current_frame_idx = frame_idx
        self._display_frame(frame)
        self._update_frame_info()

    def _display_frame(self, frame: np.ndarray):
        cw = max(self.canvas.winfo_width(), 10)
        ch = max(self.canvas.winfo_height(), 10)

        h, w = frame.shape[:2]
        scale = min(cw / w, ch / h)
        nw, nh = int(w * scale), int(h * scale)
        ox = (cw - nw) / 2
        oy = (ch - nh) / 2

        self.scale_factor = scale
        self.display_offset = (ox, oy)

        resized = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_AREA)
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)
        self._photo = ImageTk.PhotoImage(img)

        self.canvas.delete("all")
        self.canvas.create_image(ox, oy, anchor=tk.NW, image=self._photo)

        self._draw_roi_overlay()

        if self.roi_mode and self.roi_start_canvas and self.roi_end_canvas:
            self._draw_temp_roi()

    def _redisplay_current_frame(self):
        if self.current_frame is not None:
            self._display_frame(self.current_frame)

    def _update_frame_info(self):
        total = max(0, self.total_frames - 1)
        self.frame_label.config(text=f"Frame: {self.current_frame_idx} / {total}")
        if self.video_fps > 0:
            ct = self.current_frame_idx / self.video_fps
            tt = total / self.video_fps if total > 0 else 0
            self.time_label.config(text=f"{self._fmt_time(ct)} / {self._fmt_time(tt)}")
        self.seek_var.set(self.current_frame_idx)

    @staticmethod
    def _fmt_time(seconds: float) -> str:
        m, s = divmod(int(seconds), 60)
        h, m = divmod(m, 60)
        if h > 0:
            return f"{h}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    def _toggle_play(self):
        if not self.cap:
            return
        if self.is_playing:
            self._pause_video()
        else:
            self._play_video()

    def _play_video(self):
        if not self.cap:
            return
        if self.current_frame_idx >= self.total_frames - 1:
            self._read_and_display_frame(0)
        self.is_playing = True
        self.play_btn.config(text="\u23f8 Pause")
        self._play_loop()

    def _play_loop(self):
        if not self.is_playing or not self.cap:
            return
        nxt = self.current_frame_idx + 1
        if nxt >= self.total_frames:
            self._pause_video()
            return
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, nxt)
        ret, frame = self.cap.read()
        if ret:
            self.current_frame = frame
            self.current_frame_idx = nxt
            self._display_frame(frame)
            self._update_frame_info()
        self._play_after_id = self.root.after(int(1000 / self.video_fps), self._play_loop)

    def _pause_video(self):
        self.is_playing = False
        self.play_btn.config(text="\u25b6 Play")
        if self._play_after_id:
            self.root.after_cancel(self._play_after_id)
            self._play_after_id = None

    def _step_frame(self, delta: int):
        if not self.cap:
            return
        self._pause_video()
        nxt = max(0, min(self.current_frame_idx + delta, self.total_frames - 1))
        self._read_and_display_frame(nxt)

    def _on_seek(self, value):
        if not self.cap or self.is_playing:
            return
        idx = int(float(value))
        if idx != self.current_frame_idx:
            idx = max(0, min(idx, self.total_frames - 1))
            self._read_and_display_frame(idx)

    def _on_auto_detect_toggle(self):
        if self.auto_detect_var.get():
            self.roi = None
            self.roi_label.config(text="No area selected (auto-detect)", foreground="orange")

    def _start_roi_selection(self):
        if self.current_frame is None:
            return
        self._pause_video()
        self.roi_mode = True
        self.roi = None
        self.roi_start_canvas = None
        self.roi_end_canvas = None
        self.roi_btn.config(text="\u2727 Click & Drag on Video")
        self.canvas.config(cursor="crosshair")
        self.status_var.set("Drag a rectangle around the watermark on the video")
        self.auto_detect_var.set(False)

    def _cancel_roi(self):
        self.roi_mode = False
        self.roi_start_canvas = None
        self.roi_end_canvas = None
        self.roi = None
        self.roi_btn.config(text="\u2727 Select Area on Video")
        self.canvas.config(cursor="")
        self.roi_label.config(text="No area selected", foreground="gray")
        self.status_var.set("Ready")
        if self.current_frame is not None:
            self._display_frame(self.current_frame)

    def _on_canvas_press(self, event):
        if not self.roi_mode or self.current_frame is None:
            return
        self.roi_start_canvas = (event.x, event.y)
        self.roi_end_canvas = (event.x, event.y)

    def _on_canvas_drag(self, event):
        if not self.roi_mode or self.roi_start_canvas is None:
            return
        self.roi_end_canvas = (event.x, event.y)
        if self.current_frame is not None:
            self._display_frame(self.current_frame)

    def _on_canvas_release(self, event):
        if not self.roi_mode or self.roi_start_canvas is None:
            return
        self.roi_end_canvas = (event.x, event.y)

        x1, y1 = self.roi_start_canvas
        x2, y2 = self.roi_end_canvas
        cx, cy = min(x1, x2), min(y1, y2)
        cw, ch = abs(x2 - x1), abs(y2 - y1)

        if cw < 5 or ch < 5:
            self.roi_label.config(text="Selection too small, try again", foreground="red")
            self.roi_start_canvas = None
            self.roi_end_canvas = None
            return

        ox, oy = self.display_offset
        sc = self.scale_factor
        vx = int((cx - ox) / sc)
        vy = int((cy - oy) / sc)
        vw = int(cw / sc)
        vh = int(ch / sc)

        vw_, vh_ = self.orig_size
        vx = max(0, min(vx, vw_ - 1))
        vy = max(0, min(vy, vh_ - 1))
        vw = max(1, min(vw, vw_ - vx))
        vh = max(1, min(vh, vh_ - vy))

        self.roi = {'x': vx, 'y': vy, 'width': vw, 'height': vh}

        self.roi_label.config(text=f"X={vx}, Y={vy}, W={vw}, H={vh}", foreground="green")
        self.roi_btn.config(text="\u2727 Redraw Area")
        self.canvas.config(cursor="")
        self.status_var.set(f"Watermark area: {vw}x{vh} at ({vx}, {vy})")

        self.roi_mode = False
        self.roi_start_canvas = None
        self.roi_end_canvas = None

        if self.current_frame is not None:
            self._display_frame(self.current_frame)

        logging.info(f"ROI selected: {self.roi}")

    def _draw_roi_overlay(self):
        if self.roi is None or self.current_frame is None:
            return
        ox, oy = self.display_offset
        sc = self.scale_factor
        cx = int(self.roi['x'] * sc + ox)
        cy = int(self.roi['y'] * sc + oy)
        cw = int(self.roi['width'] * sc)
        ch = int(self.roi['height'] * sc)

        self.canvas.create_rectangle(cx, cy, cx + cw, cy + ch,
                                      outline='#00ff00', width=2, dash=(6, 3), tag='roi')
        self.canvas.create_text(cx + cw // 2, cy - 10, text="Watermark",
                                 fill='#00ff00', font=('Arial', 9, 'bold'), tag='roi')

    def _draw_temp_roi(self):
        if not self.roi_start_canvas or not self.roi_end_canvas:
            return
        x1, y1 = self.roi_start_canvas
        x2, y2 = self.roi_end_canvas
        self.canvas.create_rectangle(x1, y1, x2, y2,
                                      outline='#ff4444', width=2, dash=(4, 4), tag='temp_roi')
        w = abs(x2 - x1)
        h = abs(y2 - y1)
        sc = self.scale_factor
        vw = int(w / sc) if sc > 0 else 0
        vh = int(h / sc) if sc > 0 else 0
        self.canvas.create_text((x1 + x2) // 2, min(y1, y2) - 10,
                                 text=f"{vw}\u00d7{vh}", fill='#ff4444',
                                 font=('Arial', 9, 'bold'), tag='temp_roi')

    def _remove_watermark(self):
        if self.is_processing or not self.video_path:
            return

        if not self.roi and not self.auto_detect_var.get():
            messagebox.showwarning("No Area Selected",
                                    "Please select a watermark area on the video "
                                    "or enable auto-detect.")
            return

        self.is_processing = True
        self.process_btn.config(state=tk.DISABLED)
        self.progress.start(10)
        self.status_var.set("Processing...")
        self._write_to_terminal("=" * 60 + "\n")
        logging.info("Starting watermark removal...")

        self.config.watermark.method = self.method_var.get()
        self.config.video.quality = self.quality_var.get()
        self.config.video.preserve_audio = self.audio_var.get()

        t = threading.Thread(target=self._process_thread, daemon=True)
        t.start()

    def _process_thread(self):
        try:
            app = WatermarkRemoverApp(self.config)
            result = app.process(
                self.video_path,
                None,
                position=self.roi,
                auto_detect=self.auto_detect_var.get() and self.roi is None
            )
            self.root.after(0, self._on_processing_done, result, None)
        except Exception as e:
            self.root.after(0, self._on_processing_done, None, str(e))

    def _on_processing_done(self, result: Optional[str], error: Optional[str]):
        self.is_processing = False
        self.progress.stop()
        self.process_btn.config(state=tk.NORMAL)

        if error:
            self.status_var.set("Processing failed")
            logging.error(f"Processing failed: {error}")
            messagebox.showerror("Processing Failed", f"An error occurred:\n\n{error}")
        else:
            self.output_path = result
            self.status_var.set("Done! Watermark removed successfully.")
            self.open_output_btn.config(state=tk.NORMAL)
            logging.info(f"Watermark removed successfully: {result}")
            messagebox.showinfo(
                "Success", f"Watermark removed successfully!\n\nSaved to:\n{result}")

    def _open_output(self):
        if self.output_path and Path(self.output_path).exists():
            import subprocess
            import sys as _sys
            if _sys.platform == 'win32':
                os.startfile(self.output_path)
            elif _sys.platform == 'darwin':
                subprocess.run(['open', self.output_path], check=False)
            else:
                subprocess.run(['xdg-open', self.output_path], check=False)

    def _on_close(self):
        self._pause_video()
        if self.cap:
            self.cap.release()
        try:
            self.video_processor.cleanup()
        except Exception:
            pass
        self.root.destroy()


def launch_gui():
    root = tk.Tk()
    try:
        s = ttk.Style()
        s.theme_use('vista')
    except Exception:
        pass
    WatermarkRemoverGUI(root)
    root.mainloop()
