import asyncio
import logging
import os
import time
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.security.api_key import APIKeyHeader

from ..cli.commands import WatermarkRemoverApp
from ..core.video_processor import VideoProcessor
from ..utils.config import ConfigManager
from ..watermark.detectors.static_detector import StaticDetector
from .models import (
    DetectWatermarkRequest,
    VideoInfoRequest,
    VideoInfoResponse,
    WatermarkRequest,
    WatermarkResponse,
)

logger = logging.getLogger(__name__)

API_KEY_NAME = "X-API-Key"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)


async def get_api_key(api_key: Optional[str] = Depends(api_key_header)):
    expected_key = os.getenv("API_KEY")
    if expected_key:
        if api_key != expected_key:
            raise HTTPException(
                status_code=403,
                detail="Could not validate credentials"
            )
    return api_key


router = APIRouter(
    prefix="/api/v1",
    tags=["watermark"],
    dependencies=[Depends(get_api_key)]
)


@router.post("/remove", response_model=WatermarkResponse)
async def remove_watermark(request: WatermarkRequest):
    from ..utils.validators import validate_path_security
    validate_path_security(request.video_path)
    if request.output_path:
        validate_path_security(request.output_path)

    start_time = time.time()
    try:
        config = ConfigManager().get()
        config.watermark.method = request.method
        config.watermark.auto_detect = request.auto_detect
        config.video.quality = request.quality
        config.video.preserve_audio = request.preserve_audio

        app = WatermarkRemoverApp(config)

        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(
            None,
            lambda: app.process(
                request.video_path,
                request.output_path,
                position=request.position,
                auto_detect=request.auto_detect
            )
        )

        processing_time = time.time() - start_time
        return WatermarkResponse(
            success=True,
            output_path=result,
            message="Watermark removed successfully",
            processing_time=round(processing_time, 2)
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Processing failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload", response_model=WatermarkResponse)
async def upload_and_process(
    file: UploadFile = File(...),
    method: str = Form("ffmpeg"),
    auto_detect: bool = Form(True),
    quality: int = Form(23),
    preserve_audio: bool = Form(True)
):
    from ..utils.validators import validate_path_security
    upload_dir = Path("uploads")
    upload_dir.mkdir(exist_ok=True)

    # Avoid directory traversal via safe filename parsing
    safe_filename = Path(file.filename).name
    file_path = upload_dir / safe_filename
    validate_path_security(str(file_path))

    content = await file.read()

    def save_file(path, data):
        with open(path, "wb") as f:
            f.write(data)

    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, save_file, file_path, content)

    request = WatermarkRequest(
        video_path=str(file_path),
        method=method,
        auto_detect=auto_detect,
        quality=quality,
        preserve_audio=preserve_audio
    )
    return await remove_watermark(request)


@router.post("/info", response_model=VideoInfoResponse)
async def get_video_info(request: VideoInfoRequest):
    from ..utils.validators import validate_path_security
    validate_path_security(request.video_path)

    try:
        processor = VideoProcessor()
        loop = asyncio.get_running_loop()
        info = await loop.run_in_executor(None, processor.get_video_info, request.video_path)
        return VideoInfoResponse(
            success=True,
            width=info.width,
            height=info.height,
            fps=info.fps,
            frame_count=info.frame_count,
            duration=info.duration,
            codec=info.codec,
            has_audio=info.has_audio
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/detect", response_model=dict)
async def detect_watermark(request: DetectWatermarkRequest):
    from ..utils.validators import validate_path_security
    validate_path_security(request.video_path)

    try:
        detector = StaticDetector()
        loop = asyncio.get_running_loop()
        position = await loop.run_in_executor(None, detector.detect, request.video_path)
        if position:
            return {
                "success": True,
                "position": position,
                "confidence": detector.get_confidence()
            }
        return {"success": False, "message": "No watermark detected"}
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
