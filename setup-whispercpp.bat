@echo off
title Whisper.cpp Setup - Muse Voice ke liye
cd /d %~dp0
echo ==================================================
echo   Whisper.cpp setup (naya awaz-pehchan engine)
echo ==================================================
if not exist whispercpp mkdir whispercpp
echo.
echo 1/2: Program download ho raha hai (~9 MB)...
curl -L -o whisper-bin.zip "https://github.com/ggerganov/whisper.cpp/releases/download/v1.8.2/whisper-bin-x64.zip"
powershell -NoProfile -Command "Expand-Archive -Force -Path 'whisper-bin.zip' -DestinationPath 'whispercpp'"
echo.
echo 2/2: Model download ho raha hai (466 MB - kuch minute)...
curl -L -o whispercpp\ggml-small.bin "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin"
echo.
echo ==================================================
echo   CHECK:
if exist whispercpp\Release\whisper-cli.exe (echo   PROGRAM MIL GAYA: whisper-cli.exe) else (echo   *** PROGRAM NAHI MILA ***)
if exist whispercpp\ggml-small.bin (echo   MODEL MIL GAYA: ggml-small.bin) else (echo   *** MODEL NAHI MILA ***)
echo ==================================================
echo   Agar dono MIL GAYA aye to setup mukammal hai.
echo   Ab start-voice.bat chalao.
echo   Agar NAHI MILA aye to is window ki photo bhejo.
echo ==================================================
pause
