#!/bin/bash
# Builds "MKV to MP4.app" for macOS, with ffmpeg included.
# Needs Python 3.9+ (from python.org recommended, it includes Tk).
set -e
cd "$(dirname "$0")"
python3 -m pip install -r requirements.txt
python3 -m PyInstaller --noconfirm --clean --windowed --name "MKV to MP4" \
  --collect-all imageio_ffmpeg mkv2mp4.py
cd dist && ditto -c -k --keepParent "MKV to MP4.app" "MKV-to-MP4-mac.zip"
echo
echo "Done: dist/MKV to MP4.app (zipped as dist/MKV-to-MP4-mac.zip)"
echo "Drag the app into Applications. First launch: right-click it and choose Open."
