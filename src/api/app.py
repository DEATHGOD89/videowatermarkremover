import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import router

origins = os.getenv("CORS_ORIGINS", "").split(",") if os.getenv("CORS_ORIGINS") else ["*"]

app = FastAPI(
    title="Video Watermark Remover API",
    description="Remove watermarks from videos",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
async def root():
    return {
        "service": "Video Watermark Remover",
        "version": "1.0.0",
        "endpoints": {
            "POST /api/v1/remove": "Remove watermark from video",
            "POST /api/v1/upload": "Upload and process video",
            "POST /api/v1/info": "Get video information",
            "POST /api/v1/detect": "Detect watermark position"
        }
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}
