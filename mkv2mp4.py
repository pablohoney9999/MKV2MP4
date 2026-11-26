#!/usr/bin/env python3
"""
MKV to MP4 — a small desktop app that batch converts MKV files to MP4,
saving each one next to the original with the same name.

ffmpeg is bundled through the imageio-ffmpeg package, so the built app
needs nothing else installed.
"""

import os
import queue
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

APP_NAME = "MKV to MP4"

# ---------------------------------------------------------------------------
# ffmpeg helpers (no GUI code here, so this part can be tested on its own)
# ---------------------------------------------------------------------------

# Stop ffmpeg from flashing a console window on Windows.
_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def find_ffmpeg():
    """Return the bundled ffmpeg, falling back to one on the PATH."""
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass
    return shutil.which("ffmpeg")


def get_duration(ffmpeg, src):
    """Read the video length in seconds from ffmpeg's info output."""
    proc = subprocess.run([ffmpeg, "-hide_banner", "-i", str(src)],
                          capture_output=True, text=True, errors="replace",
                          creationflags=_NO_WINDOW)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not m:
        return None
    h, mnt, s = m.groups()
    return int(h) * 3600 + int(mnt) * 60 + float(s)


# Each attempt is tried in order until one works.
ATTEMPTS = [
    ("Copied (with subtitles)",
     ["-map", "0:v", "-map", "0:a?", "-map", "0:s?",
      "-c", "copy", "-c:s", "mov_text"]),
    ("Copied (subtitles dropped)",
     ["-map", "0:v", "-map", "0:a?", "-c", "copy"]),
    ("Re-encoded to H.264/AAC",
     ["-map", "0:v:0", "-map", "0:a?",
      "-c:v", "libx264", "-crf", "20", "-preset", "medium",
      "-c:a", "aac", "-b:a", "192k"]),
]


class Cancelled(Exception):
    pass


def convert_file(ffmpeg, src, dst, on_progress=None, cancel_event=None,
                 on_process=None):
    """
    Convert one file. Returns a short description of the method used.
    on_progress(fraction 0..1) is called during conversion.
    Raises Cancelled or RuntimeError.
    """
    duration = get_duration(ffmpeg, src)
    last_error = ""

    for label, opts in ATTEMPTS:
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats",
               "-y", "-i", str(src), *opts, "-movflags", "+faststart",
               "-progress", "pipe:1", str(dst)]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True,
                                errors="replace", creationflags=_NO_WINDOW)
        if on_process:
            on_process(proc)

        # Collect errors in the background so the pipe never fills up.
        err_lines = []
        t = threading.Thread(target=lambda: err_lines.extend(proc.stderr),
                             daemon=True)
        t.start()

        for line in proc.stdout:
            if cancel_event is not None and cancel_event.is_set():
                proc.kill()
                break
            if line.startswith("out_time_us=") and duration and on_progress:
                try:
                    secs = int(line.split("=", 1)[1]) / 1_000_000
                    on_progress(max(0.0, min(1.0, secs / duration)))
                except ValueError:
                    pass

        proc.wait()
        t.join(timeout=2)

        if cancel_event is not None and cancel_event.is_set():
            _remove(dst)
            raise Cancelled()

        if proc.returncode == 0:
            if on_progress:
                on_progress(1.0)
            return label

        last_error = "".join(err_lines).strip()
        _remove(dst)
        if on_progress:
            on_progress(0.0)

    raise RuntimeError(last_error.splitlines()[-1] if last_error
                       else "ffmpeg could not convert this file")


def _remove(path):
    try:
        Path(path).unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass


def collect_mkvs(paths, recursive):
    """Turn a mix of files and folders into a sorted list of MKV files."""
    found = set()
    for p in paths:
        p = Path(p)
        if p.is_file() and p.suffix.lower() == ".mkv":
            found.add(p.resolve())
        elif p.is_dir():
            pattern = "**/*" if recursive else "*"
            for f in p.glob(pattern):
                if f.is_file() and f.suffix.lower() == ".mkv":
                    found.add(f.resolve())
    return sorted(found, key=lambda f: str(f).lower())


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title(APP_NAME)
    root.geometry("720x520")
    root.minsize(560, 420)

    style = ttk.Style()
    if "vista" in style.theme_names():
        style.theme_use("vista")
    elif "clam" in style.theme_names():
        style.theme_use("clam")

    ffmpeg = find_ffmpeg()

    sources = []                # files and folders the user added
    events = queue.Queue()      # worker thread -> GUI messages
    cancel_event = threading.Event()
    state = {"proc": None, "running": False}

    recursive_var = tk.BooleanVar(value=False)
    overwrite_var = tk.BooleanVar(value=False)
    status_var = tk.StringVar(value="Add MKV files or a folder to get started.")

    # --- layout -----------------------------------------------------------
    main = ttk.Frame(root, padding=14)
    main.pack(fill="both", expand=True)

    top = ttk.Frame(main)
    top.pack(fill="x")
    add_files_btn = ttk.Button(top, text="Add files…")
    add_folder_btn = ttk.Button(top, text="Add folder…")
    clear_btn = ttk.Button(top, text="Clear list")
    add_files_btn.pack(side="left")
    add_folder_btn.pack(side="left", padx=(6, 0))
    clear_btn.pack(side="left", padx=(6, 0))

    list_frame = ttk.Frame(main)
    list_frame.pack(fill="both", expand=True, pady=(10, 0))
    cols = ("file", "status")
    tree = ttk.Treeview(list_frame, columns=cols, show="headings",
                        selectmode="extended")
    tree.heading("file", text="File")
    tree.heading("status", text="Status")
    tree.column("file", width=460, anchor="w")
    tree.column("status", width=200, anchor="w")
    vsb = ttk.Scrollbar(list_frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    tree.pack(side="left", fill="both", expand=True)
    vsb.pack(side="right", fill="y")

    opts = ttk.Frame(main)
    opts.pack(fill="x", pady=(10, 0))
    recursive_cb = ttk.Checkbutton(opts, text="Include subfolders",
                                   variable=recursive_var)
    overwrite_cb = ttk.Checkbutton(opts, text="Replace existing MP4 files",
                                   variable=overwrite_var)
    recursive_cb.pack(side="left")
    overwrite_cb.pack(side="left", padx=(16, 0))

    ttk.Label(main, text="Current file").pack(anchor="w", pady=(12, 2))
    file_bar = ttk.Progressbar(main, maximum=1.0)
    file_bar.pack(fill="x")
    ttk.Label(main, text="All files").pack(anchor="w", pady=(8, 2))
    total_bar = ttk.Progressbar(main, maximum=1.0)
    total_bar.pack(fill="x")

    bottom = ttk.Frame(main)
    bottom.pack(fill="x", pady=(12, 0))
    ttk.Label(bottom, textvariable=status_var).pack(side="left")
    start_btn = ttk.Button(bottom, text="Convert to MP4")
    cancel_btn = ttk.Button(bottom, text="Cancel", state="disabled")
    start_btn.pack(side="right")
    cancel_btn.pack(side="right", padx=(0, 6))

    # --- list handling ----------------------------------------------------
    row_for_file = {}

    def refresh_list():
        tree.delete(*tree.get_children())
        row_for_file.clear()
        files = collect_mkvs(sources, recursive_var.get())
        for f in files:
            mp4 = f.with_suffix(".mp4")
            status = "MP4 exists — will skip" if (
                mp4.exists() and not overwrite_var.get()) else "Ready"
            row_for_file[f] = tree.insert("", "end", values=(str(f), status))
        if files:
            status_var.set(f"{len(files)} MKV file(s) ready.")
        elif sources:
            status_var.set("No MKV files found in what you added.")
        else:
            status_var.set("Add MKV files or a folder to get started.")
        return files

    def add_files():
        paths = filedialog.askopenfilenames(
            title="Choose MKV files",
            filetypes=[("MKV video", "*.mkv"), ("All files", "*.*")])
        if paths:
            sources.extend(paths)
            refresh_list()

    def add_folder():
        path = filedialog.askdirectory(title="Choose a folder with MKV files")
        if path:
            sources.append(path)
            refresh_list()

    def clear_list():
        sources.clear()
        refresh_list()
        file_bar["value"] = 0
        total_bar["value"] = 0

    add_files_btn.configure(command=add_files)
    add_folder_btn.configure(command=add_folder)
    clear_btn.configure(command=clear_list)
    recursive_cb.configure(command=refresh_list)
    overwrite_cb.configure(command=refresh_list)

    # --- conversion -------------------------------------------------------
    def set_running(running):
        state["running"] = running
        s = "disabled" if running else "normal"
        for w in (add_files_btn, add_folder_btn, clear_btn, recursive_cb,
                  overwrite_cb, start_btn):
            w.configure(state=s)
        cancel_btn.configure(state="normal" if running else "disabled")

    def worker(files, overwrite):
        done = skipped = failed = 0
        n = len(files)
        for i, src in enumerate(files):
            if cancel_event.is_set():
                break
            dst = src.with_suffix(".mp4")
            if dst.exists() and not overwrite:
                skipped += 1
                events.put(("row", src, "Skipped (MP4 exists)"))
                events.put(("total", (i + 1) / n))
                continue

            events.put(("row", src, "Converting…"))
            events.put(("status", f"Converting {i + 1} of {n}: {src.name}"))

            def progress(frac, i=i):
                events.put(("file", frac))
                events.put(("total", (i + frac) / n))

            try:
                method = convert_file(
                    ffmpeg, src, dst, on_progress=progress,
                    cancel_event=cancel_event,
                    on_process=lambda p: state.__setitem__("proc", p))
                done += 1
                events.put(("row", src, f"Done — {method}"))
            except Cancelled:
                events.put(("row", src, "Cancelled"))
                break
            except Exception as e:
                failed += 1
                events.put(("row", src, f"Failed: {e}"))
            events.put(("total", (i + 1) / n))

        events.put(("finished", done, skipped, failed,
                    cancel_event.is_set()))

    def start():
        if not ffmpeg:
            messagebox.showerror(APP_NAME, "ffmpeg could not be found. "
                                 "Reinstall the app and try again.")
            return
        files = refresh_list()
        if not files:
            messagebox.showinfo(APP_NAME, "Add some MKV files or a folder "
                                "first.")
            return
        cancel_event.clear()
        file_bar["value"] = 0
        total_bar["value"] = 0
        set_running(True)
        threading.Thread(target=worker,
                         args=(files, overwrite_var.get()),
                         daemon=True).start()

    def cancel():
        cancel_event.set()
        p = state.get("proc")
        if p and p.poll() is None:
            try:
                p.kill()
            except Exception:
                pass
        status_var.set("Cancelling…")

    start_btn.configure(command=start)
    cancel_btn.configure(command=cancel)

    def poll_events():
        try:
            while True:
                ev = events.get_nowait()
                kind = ev[0]
                if kind == "row":
                    _, f, text = ev
                    rid = row_for_file.get(f)
                    if rid:
                        tree.set(rid, "status", text)
                        tree.see(rid)
                elif kind == "file":
                    file_bar["value"] = ev[1]
                elif kind == "total":
                    total_bar["value"] = ev[1]
                elif kind == "status":
                    status_var.set(ev[1])
                elif kind == "finished":
                    _, done, skipped, failed, was_cancelled = ev
                    set_running(False)
                    summary = (f"{done} converted, {skipped} skipped, "
                               f"{failed} failed.")
                    status_var.set(("Cancelled. " if was_cancelled
                                    else "Finished. ") + summary)
        except queue.Empty:
            pass
        root.after(100, poll_events)

    def on_close():
        if state["running"]:
            if not messagebox.askyesno(
                    APP_NAME, "A conversion is running. Stop it and quit?"):
                return
            cancel()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    # Allow passing files/folders on the command line, or dropping them
    # onto the app icon (Windows passes them as arguments).
    if len(sys.argv) > 1:
        sources.extend(sys.argv[1:])
        refresh_list()

    poll_events()
    root.mainloop()


if __name__ == "__main__":
    run_gui()
