# Video Watermark Remover

Remove watermarks from videos using FFmpeg, OpenCV inpainting, or LaMa deep learning.

## Features

- **Multiple methods**: FFmpeg delogo (fast), OpenCV inpainting (balanced), LaMa (best quality)
- **Auto-detection**: Automatically detects static watermarks
- **Manual mode**: Specify watermark position manually
- **Audio preservation**: Keeps original audio track
- **Batch processing**: Memory-efficient frame-by-frame processing
- **CLI & API**: Command-line and REST API interfaces
- **Docker support**: Containerized with optional GPU acceleration

## Quick Start

```bash
pip install -r requirements/prod.txt
python main.py input.mp4 --auto-detect
```

## Usage

```bash
# Basic with auto-detection
python main.py input.mp4 -o output.mp4 --auto-detect

# Manual position
python main.py input.mp4 -p 100 50 200 80

# OpenCV inpainting
python main.py input.mp4 -m opencv -p 100 50 200 80

# LaMa deep learning
python main.py input.mp4 -m lama -p 100 50 200 80

# Custom config
python main.py input.mp4 --config config/production.yaml
```

## Methods

| Method | Speed | Quality | Requirement |
|--------|-------|---------|-------------|
| ffmpeg | Fastest | Good | FFmpeg |
| opencv | Fast | Better | opencv-python |
| lama | Slow | Best | PyTorch + GPU |

## Docker

```bash
docker build -t watermark-remover -f docker/Dockerfile .
docker run --gpus all -v $(pwd):/app watermark-remover input.mp4 -o output.mp4 -m lama --auto-detect
```

## Project Structure

```
src/
  core/          Video I/O, frame extraction, assembly
  watermark/     Detectors, removers, mask generation
  utils/         Config, logging, validation, progress
  cli/           CLI interface
  api/           FastAPI REST endpoints
tests/           Unit tests
config/          YAML configuration files
docker/          Dockerfile and compose
```

## License

MIT
