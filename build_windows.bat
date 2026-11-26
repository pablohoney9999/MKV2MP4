@echo off
REM Builds "MKV to MP4" for Windows, with ffmpeg included.
REM Needs Python 3.9+ from python.org (tick "Add python.exe to PATH").
REM If Inno Setup 6 is installed, it also makes a Setup installer.

cd /d "%~dp0"
echo Installing build tools...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt || goto :error

echo Building the app...
python -m PyInstaller --noconfirm --clean --windowed --name "MKV to MP4" ^
  --collect-all imageio_ffmpeg mkv2mp4.py || goto :error

set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist %ISCC% (
  echo Building the installer...
  %ISCC% installer.iss || goto :error
  echo.
  echo Done. Installer: "%~dp0Output\MKV-to-MP4-Setup.exe"
) else (
  echo.
  echo Done. App folder: "%~dp0dist\MKV to MP4"
  echo Run "MKV to MP4.exe" inside it. Install Inno Setup 6 to also get a Setup installer.
)
pause
exit /b 0

:error
echo.
echo Build failed - see the messages above.
pause
exit /b 1
