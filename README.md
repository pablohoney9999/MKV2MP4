# MKV to MP4

A small desktop app that batch converts MKV videos to MP4. Each MP4 is saved
next to the original with the same name; originals are never changed.
ffmpeg is built in, so nothing else needs to be installed.

## Using the app
1. Click **Add files…** or **Add folder…** (tick *Include subfolders* if needed).
2. Click **Convert to MP4**.

Most files are copied into MP4 in seconds with no quality loss. Files whose
video or audio can't go in an MP4 are re-encoded to H.264/AAC automatically
(slower, but plays everywhere). Existing MP4s are skipped unless you tick
*Replace existing MP4 files*.

## Building it

**Windows:** install Python from python.org (tick "Add python.exe to PATH"),
optionally install Inno Setup 6 (jrsoftware.org) for a Setup installer, then
double-click `build_windows.bat`.

**Mac:** install Python from python.org, then run `./build_mac.sh` in Terminal.

**No local setup:** push this folder to a GitHub repository, go to
**Actions → Build app → Run workflow**, and download the Windows installer and
Mac app from the finished run.

## Notes
- The app isn't code-signed, so Windows SmartScreen may show "Windows protected
  your PC" — click *More info → Run anyway*. On Mac, right-click → *Open* the
  first time.
- ffmpeg is licensed under the GPL; if you share the app with others, include a
  note that it contains ffmpeg (https://ffmpeg.org).
