@echo off
title Watermark Remover
cd /d "%~dp0"
echo ==============================
echo  Video Watermark Remover
echo ==============================
echo.
set /p input="Drop video file here: "
if "%input%"=="" exit /b
set /p pos="Position (X Y W H) or leave blank for auto: "
echo.
if "%pos%"=="" (
    "%~dp0dist\watermark-remover.exe" "%input%" --no-audio
) else (
    "%~dp0dist\watermark-remover.exe" "%input%" --no-audio -p %pos%
)
echo.
echo Done! Check the same folder as your video.
pause
