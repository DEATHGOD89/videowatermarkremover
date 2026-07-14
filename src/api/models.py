from typing import Optional

from pydantic import BaseModel, Field, field_validator


class WatermarkRequest(BaseModel):
    video_path: str = Field(..., description="Path to input video")
    output_path: Optional[str] = Field(None, description="Path for output video")
    method: str = Field(default="ffmpeg", description="Removal method: ffmpeg, opencv, lama")
    position: Optional[dict[str, int]] = Field(
        None, description="Watermark position {x, y, width, height}"
    )
    auto_detect: bool = Field(default=True, description="Auto-detect watermark")
    quality: int = Field(default=23, ge=0, le=51, description="CRF quality")
    preserve_audio: bool = Field(default=True)

    @field_validator('method')
    @classmethod
    def validate_method(cls, v):
        allowed = ['ffmpeg', 'opencv', 'lama']
        if v not in allowed:
            raise ValueError(f"Method must be one of {allowed}")
        return v


class WatermarkResponse(BaseModel):
    success: bool
    output_path: Optional[str] = None
    message: str
    processing_time: Optional[float] = None
    video_info: Optional[dict] = None


class VideoInfoResponse(BaseModel):
    success: bool
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
    frame_count: Optional[int] = None
    duration: Optional[float] = None
    codec: Optional[str] = None
    has_audio: Optional[bool] = None
    message: Optional[str] = None


class ErrorResponse(BaseModel):
    success: bool = False
    error: str
    detail: Optional[str] = None


class VideoInfoRequest(BaseModel):
    video_path: str = Field(..., description="Path to video file")


class DetectWatermarkRequest(BaseModel):
    video_path: str = Field(..., description="Path to video file")
