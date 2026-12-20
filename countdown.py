"""Avengers: Secret Wars countdown live stream (16:9, 1280x720).

Draws one frame per second with Pillow and pipes it to FFmpeg,
which pushes it to YouTube over RTMP.

Env vars:
  YOUTUBE_STREAM_KEY  (required) - from YouTube Studio > Go Live > Stream
  RUN_SECONDS         (optional) - how long this run lasts, default 21000 (5h50m)
"""
import os
import subprocess
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

# ---- Config: change the date here if Marvel moves the release ----
TARGET = datetime(2027, 12, 17, 0, 0, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
TITLE = "AVENGERS: SECRET WARS"
SUBTITLE = "RELEASE DATE COUNTDOWN"
FOOT = "IN THEATERS 17 DECEMBER 2027"
# ------------------------------------------------------------------

W, H = 1280, 720
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

GOLD = (245, 197, 66)
RED = (214, 40, 40)
WHITE = (240, 240, 245)
GREY = (150, 150, 165)
BOX = (22, 22, 32)


def font(path, size):
    return ImageFont.truetype(path, size)


def make_background():
    """Dark vertical gradient with a red glow, drawn once."""
    bg = Image.new("RGB", (W, H))
    px = bg.load()
    for y in range(H):
        t = y / H
        base = int(8 + 14 * t)
        for x in range(W):
            dx = (x - W / 2) / (W / 2)
            glow = max(0.0, 1 - (dx * dx + ((y - H * 0.55) / H) ** 2 * 3)) * 38
            px[x, y] = (min(255, int(base + glow)), base, int(base + glow * 0.2))
    return bg


def centered(draw, text, y, fnt, fill, cx=W // 2):
    w = draw.textlength(text, font=fnt)
    draw.text((cx - w / 2, y), text, font=fnt, fill=fill)


def build_frame(bg, remaining, fonts):
    img = bg.copy()
    d = ImageDraw.Draw(img)

    centered(d, TITLE, 70, fonts["title"], GOLD)
    centered(d, SUBTITLE, 150, fonts["sub"], RED)

    if remaining < 0:
        centered(d, "IT'S HERE!", 300, fonts["title"], WHITE)
        centered(d, FOOT, 640, fonts["foot"], GREY)
        return img

    days, rem = divmod(remaining, 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    units = [("DAYS", f"{days:03d}"), ("HOURS", f"{hours:02d}"),
             ("MINUTES", f"{mins:02d}"), ("SECONDS", f"{secs:02d}")]

    box_w, box_h, gap = 250, 250, 40
    total = len(units) * box_w + (len(units) - 1) * gap
    x0 = (W - total) // 2
    y0 = 250
    for i, (label, value) in enumerate(units):
        x = x0 + i * (box_w + gap)
        d.rounded_rectangle([x, y0, x + box_w, y0 + box_h], radius=22,
                            fill=BOX, outline=GOLD, width=3)
        centered(d, value, y0 + 35, fonts["num"], WHITE, cx=x + box_w // 2)
        centered(d, label, y0 + 190, fonts["label"], GREY, cx=x + box_w // 2)

    centered(d, FOOT, 600, fonts["foot"], GREY)
    return img


def start_ffmpeg(key):
    url = f"rtmp://a.rtmp.youtube.com/live2/{key}"
    cmd = [
        "ffmpeg", "-loglevel", "warning",
        # video from stdin: 1 raw frame per second
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "1", "-i", "-",
        # silent audio (YouTube prefers streams with an audio track)
        "-re", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage",
        "-pix_fmt", "yuv420p", "-r", "6", "-g", "12", "-keyint_min", "12",
        "-b:v", "1500k", "-maxrate", "1500k", "-bufsize", "3000k",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
        "-f", "flv", url,
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def main():
    key = os.environ.get("YOUTUBE_STREAM_KEY", "").strip()
    if not key:
        sys.exit("YOUTUBE_STREAM_KEY is not set")
    run_seconds = int(os.environ.get("RUN_SECONDS", "21000"))

    fonts = {
        "title": font(FONT_BOLD, 76),
        "sub": font(FONT_BOLD, 34),
        "num": font(FONT_BOLD, 120),
        "label": font(FONT_BOLD, 28),
        "foot": font(FONT_REG, 30),
    }
    bg = make_background()
    proc = start_ffmpeg(key)
    started = time.time()

    try:
        while time.time() - started < run_seconds:
            now = datetime.now(ZoneInfo("Asia/Kolkata"))
            remaining = int((TARGET - now).total_seconds())
            frame = build_frame(bg, remaining, fonts)
            try:
                proc.stdin.write(frame.tobytes())
                proc.stdin.flush()
            except BrokenPipeError:
                sys.exit("FFmpeg stopped (check stream key / YouTube live status)")
            # sleep until the next whole second
            time.sleep(1 - (time.time() % 1))
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.wait(timeout=30)


if __name__ == "__main__":
    main()
