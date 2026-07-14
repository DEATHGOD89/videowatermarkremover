import os
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, Field, field_validator


class WatermarkConfig(BaseModel):
    method: str = Field(default="ffmpeg", description="Removal method: ffmpeg, opencv, lama")
    position: Optional[dict[str, int]] = Field(
        default=None, description="Manual position: {x, y, width, height}")
    auto_detect: bool = Field(default=True, description="Auto-detect watermark")
    detection_threshold: float = Field(default=0.7, ge=0, le=1)

    @field_validator('method')
    @classmethod
    def validate_method(cls, v):
        allowed = ['ffmpeg', 'opencv', 'lama']
        if v not in allowed:
            raise ValueError(f"Method must be one of {allowed}")
        return v


class VideoConfig(BaseModel):
    quality: int = Field(default=23, ge=0, le=51, description="CRF quality (0-51)")
    codec: str = Field(default="libx264")
    preserve_audio: bool = Field(default=True)
    output_format: str = Field(default="mp4")
    fps: Optional[int] = Field(default=None)


class ProcessingConfig(BaseModel):
    video: VideoConfig = Field(default_factory=VideoConfig)
    watermark: WatermarkConfig = Field(default_factory=WatermarkConfig)
    temp_dir: str = Field(default="./temp")
    batch_size: int = Field(default=32, description="Frames per batch")
    num_workers: int = Field(default=4)
    verbose: bool = Field(default=False)


class ConfigManager:

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or os.getenv("CONFIG_PATH", "config/default.yaml")
        self.config = self._load_config()

    def _load_config(self) -> ProcessingConfig:
        config_dict = {}
        if Path(self.config_path).exists():
            with open(self.config_path) as f:
                config_dict = yaml.safe_load(f) or {}
        env_config = self._load_from_env()
        self._deep_merge(config_dict, env_config)
        return ProcessingConfig(**config_dict)

    def _load_from_env(self) -> dict[str, Any]:
        env_config = {}
        if os.getenv("WM_METHOD"):
            env_config.setdefault("watermark", {})["method"] = os.getenv("WM_METHOD")
        if os.getenv("WM_AUTO_DETECT"):
            val = os.getenv("WM_AUTO_DETECT").lower() == "true"
            env_config.setdefault("watermark", {})["auto_detect"] = val
        if os.getenv("VIDEO_QUALITY"):
            env_config.setdefault("video", {})["quality"] = int(os.getenv("VIDEO_QUALITY"))
        if os.getenv("PRESERVE_AUDIO"):
            val = os.getenv("PRESERVE_AUDIO").lower() == "true"
            env_config.setdefault("video", {})["preserve_audio"] = val
        if os.getenv("TEMP_DIR"):
            env_config["temp_dir"] = os.getenv("TEMP_DIR")
        if os.getenv("BATCH_SIZE"):
            env_config["batch_size"] = int(os.getenv("BATCH_SIZE"))
        if os.getenv("NUM_WORKERS"):
            env_config["num_workers"] = int(os.getenv("NUM_WORKERS"))
        return env_config

    def _deep_merge(self, base: dict, override: dict) -> None:
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = value

    def get(self) -> ProcessingConfig:
        return self.config
