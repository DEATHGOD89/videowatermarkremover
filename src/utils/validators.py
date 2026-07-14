from pathlib import Path
from typing import Optional


def validate_video_path(path: str) -> str:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Video file not found: {path}")
    allowed_extensions = {'.mp4', '.avi', '.mov', '.mkv', '.webm', '.flv', '.wmv'}
    if p.suffix.lower() not in allowed_extensions:
        raise ValueError(
            f"Unsupported video format '{p.suffix}'. "
            f"Supported: {', '.join(allowed_extensions)}"
        )
    return str(p.resolve())


def validate_position(
    position: dict[str, int], frame_shape: Optional[tuple[int, int]] = None
) -> dict[str, int]:
    required_keys = {'x', 'y', 'width', 'height'}
    if not all(k in position for k in required_keys):
        raise ValueError(f"Position must contain keys: {required_keys}")
    for key in required_keys:
        if position[key] < 0:
            raise ValueError(f"Position '{key}' must be non-negative, got {position[key]}")
    if frame_shape:
        h, w = frame_shape[:2]
        if position['x'] + position['width'] > w:
            raise ValueError(f"Watermark exceeds frame width ({w}px)")
        if position['y'] + position['height'] > h:
            raise ValueError(f"Watermark exceeds frame height ({h}px)")
    return position


def validate_output_path(path: str, overwrite: bool = False) -> str:
    p = Path(path)
    if p.exists() and not overwrite:
        raise FileExistsError(
            f"Output file already exists: {path}. Use overwrite=True to overwrite.")
    p.parent.mkdir(exist_ok=True, parents=True)
    return str(p.resolve())


def validate_quality(quality: int) -> int:
    if not 0 <= quality <= 51:
        raise ValueError(f"Quality (CRF) must be between 0 and 51, got {quality}")
    return quality


def validate_batch_size(size: int) -> int:
    if size < 1:
        raise ValueError(f"Batch size must be >= 1, got {size}")
    return size


def check_ffmpeg_available() -> bool:
    import shutil
    return shutil.which('ffmpeg') is not None and shutil.which('ffprobe') is not None


def validate_path_security(path: str, base_dir: Optional[Path] = None) -> str:
    if base_dir is None:
        base_dir = Path(__file__).resolve().parent.parent.parent

    p = Path(path).resolve()
    base_dir = base_dir.resolve()

    import tempfile
    temp_dir = Path(tempfile.gettempdir()).resolve()

    is_under_workspace = False
    try:
        p.relative_to(base_dir)
        is_under_workspace = True
    except ValueError:
        pass

    is_under_temp = False
    try:
        p.relative_to(temp_dir)
        is_under_temp = True
    except ValueError:
        pass

    try:
        configured_temp = Path("./temp").resolve()
        p.relative_to(configured_temp)
        is_under_temp = True
    except ValueError:
        pass

    if not (is_under_workspace or is_under_temp):
        msg = (
            f"Access denied: path '{path}' is outside the"
            " allowed workspace or temporary directories."
        )
        raise PermissionError(msg)
    return str(p)
