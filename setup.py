from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements/prod.txt") as f:
    requirements = [line.strip() for line in f if line.strip() and not line.startswith("#")]

setup(
    name="video-watermark-remover",
    version="1.0.0",
    description="Remove watermarks from videos using FFmpeg, OpenCV, or deep learning",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/yourusername/video-watermark-remover",
    packages=find_packages(include=["src", "src.*"]),
    python_requires=">=3.9",
    install_requires=requirements,
    extras_require={
        "lama": ["torch>=2.5.0", "lama-cleaner>=1.2.5"],
        "dev": [
            "pytest>=9.0.0",
            "pytest-cov>=7.0.0",
            "black>=26.0.0",
            "ruff>=0.15.0",
            "mypy>=2.0.0",
        ],
        "api": ["fastapi>=0.136.0", "uvicorn>=0.50.0"],
    },
    entry_points={
        "console_scripts": [
            "watermark-remover=src.cli.commands:cli",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Multimedia :: Video",
    ],
)
