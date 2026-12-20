"""Avengers: Secret Wars countdown live stream (16:9, 1280x720) - God Emperor Doom theme.

Draws one frame per second with Pillow and pipes it to FFmpeg,
which pushes it to YouTube over RTMP.

Env vars:
  YOUTUBE_STREAM_KEY  (required) - from YouTube Studio > Go Live > Stream
  RUN_SECONDS         (optional) - how long this run lasts, default 21000 (5h50m)

Needs poster.jpg (Doom poster) and bgsong.mp3 (looping background music) in the same folder.
Without poster.jpg it uses the built-in original cosmic background; without bgsong.mp3 the stream is silent.
"""
import calendar
import os
import subprocess
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

# ---- Config: change the date here if Marvel moves the release ----
IST = ZoneInfo("Asia/Kolkata")
TARGET = datetime(2027, 12, 17, 0, 0, 0, tzinfo=IST)
TITLE = "SECRET WARS IS COMING"
FOOT = "IN THEATERS 17 DECEMBER 2027"
# ------------------------------------------------------------------

W, H = 1280, 720
HERE = os.path.dirname(os.path.abspath(__file__))
POSTER_FILE = os.path.join(HERE, "poster.jpg")
AUDIO_FILE = os.path.join(HERE, "bgsong.mp3")
VOLUME = 0.6  # background music volume (1.0 = original)
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# palette taken from the Doom poster: fog grey, gunmetal, a touch of bronze
INK = (242, 243, 247)       # digits / title (white on dark, like the reference)
GREY = (176, 180, 190)      # labels / footer
ACCENT = (226, 164, 70)    # seconds (bronze armour detail)
LINE = (140, 144, 156)


def font(path, size):
    return ImageFont.truetype(path, size)


def add_months(dt, n):
    y = dt.year + (dt.month - 1 + n) // 12
    m = (dt.month - 1 + n) % 12 + 1
    return dt.replace(year=y, month=m, day=min(dt.day, calendar.monthrange(y, m)[1]))


def split_remaining(now, target):
    """Calendar-aware (months, days, hours, minutes, seconds) or None once it is over."""
    if target <= now:
        return None
    months = 0
    while add_months(now, months + 1) <= target:
        months += 1
    rest = int((target - add_months(now, months)).total_seconds())
    days, rest = divmod(rest, 86400)
    hours, rest = divmod(rest, 3600)
    mins, secs = divmod(rest, 60)
    return months, days, hours, mins, secs


def make_background():
    """Blurred fog from the poster + sharp poster on the left. Returns (image, left_edge)."""
    if os.path.exists(POSTER_FILE):
        p = Image.open(POSTER_FILE).convert("RGB")
        scale = max(W / p.width, H / p.height)
        big = p.resize((int(p.width * scale), int(p.height * scale)), Image.LANCZOS)
        l, t = (big.width - W) // 2, (big.height - H) // 2
        bg = big.crop((l, t, l + W, t + H)).filter(ImageFilter.GaussianBlur(34))
        bg = ImageEnhance.Brightness(bg).enhance(0.28)
        bg = ImageEnhance.Contrast(bg).enhance(0.9)
        ph = 640
        pw = int(p.width * ph / p.height)
        px, py = 60, (H - ph) // 2
        d = ImageDraw.Draw(bg)
        d.rectangle([px - 4, py - 4, px + pw + 3, py + ph + 3], outline=LINE, width=3)
        bg.paste(p.resize((pw, ph), Image.LANCZOS), (px, py))
        return bg, px + pw
    # no poster: original "Battleworld" cosmic background (fully self-made, no Marvel art)
    return make_cosmic_background(), 0


def make_cosmic_background():
    import random
    from PIL import ImageChops
    rnd = random.Random(2027)
    bg = Image.new("RGB", (W, H), (5, 5, 12))

    neb = Image.new("RGB", (W, H), (0, 0, 0))
    nd = ImageDraw.Draw(neb)
    for cx, cy, r, col in [(180, 140, 360, (150, 25, 35)), (1100, 160, 340, (70, 30, 140)),
                           (640, 420, 520, (120, 20, 30)), (1000, 620, 300, (150, 100, 20)),
                           (220, 640, 300, (40, 30, 110))]:
        nd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    neb = neb.filter(ImageFilter.GaussianBlur(130))
    bg = Image.blend(bg, neb, 0.5)

    cracks = Image.new("RGB", (W, H), (0, 0, 0))
    cd = ImageDraw.Draw(cracks)
    for _ in range(9):
        x, y = rnd.choice([(0, rnd.randint(0, H)), (W, rnd.randint(0, H)),
                           (rnd.randint(0, W), 0), (rnd.randint(0, W), H)])
        tx, ty = W / 2 + rnd.randint(-250, 250), H / 2 + rnd.randint(-150, 150)
        pts = [(x, y)]
        steps = rnd.randint(7, 11)
        for k in range(1, steps + 1):
            t = k / steps
            pts.append((x + (tx - x) * t * 0.85 + rnd.randint(-45, 45),
                        y + (ty - y) * t * 0.85 + rnd.randint(-45, 45)))
        cd.line(pts, fill=(255, 170, 40), width=3)
    bg = ImageChops.add(bg, cracks.filter(ImageFilter.GaussianBlur(10)))
    bg = ImageChops.add(bg, cracks.point(lambda v: int(v * 0.55)))

    sd = ImageDraw.Draw(bg)
    for _ in range(260):
        x, y = rnd.randint(0, W - 1), rnd.randint(0, H - 1)
        b = rnd.randint(120, 255)
        r = rnd.choice([0, 0, 0, 1])
        sd.ellipse([x - r, y - r, x + r, y + r], fill=(b, b, min(255, b + 15)))

    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse([-W * 0.25, -H * 0.35, W * 1.25, H * 1.35], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(120))
    return Image.composite(bg, Image.new("RGB", (W, H), (3, 3, 8)), vig)


def centered(d, text, y, fnt, fill, cx):
    w = d.textlength(text, font=fnt)
    d.text((cx - w / 2, y), text, font=fnt, fill=fill)


def build_frame(bg, left_edge, parts, fonts):
    img = bg.copy()
    area_l, area_r = left_edge + 40, W - 40
    cx = (area_l + area_r) // 2
    if left_edge == 0:  # no poster: dark glass panel so the numbers stay readable over the cracks
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).rounded_rectangle([cx - 340, 185, cx + 340, 520], radius=26, fill=(6, 6, 14, 190),
                                             outline=(140, 144, 156, 120), width=2)
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    d = ImageDraw.Draw(img)

    centered(d, TITLE, 215, fonts["title"], INK, cx)
    d.line([(cx - 250, 275), (cx + 250, 275)], fill=LINE, width=2)

    if parts is None:
        centered(d, "IT'S HERE!", 330, fonts["big"], INK, cx)
        return img

    labels = ["MONTHS", "DAYS", "HOURS", "MINUTES", "SECONDS"]
    group_w, sep_w = 96, 34
    total = 5 * group_w + 4 * sep_w
    x = cx - total // 2
    y = 305
    for i, (val, lab) in enumerate(zip(parts, labels)):
        col = ACCENT if i == 4 else INK
        centered(d, f"{val:02d}", y, fonts["num"], col, x + group_w // 2)
        centered(d, lab, y + 92, fonts["label"], GREY, x + group_w // 2)
        x += group_w
        if i < 4:
            centered(d, ":", y - 4, fonts["num"], INK, x + sep_w // 2)
            x += sep_w

    d.line([(cx - 250, 430), (cx + 250, 430)], fill=LINE, width=2)
    centered(d, FOOT, 455, fonts["foot"], GREY, cx)
    return img


def build_ffmpeg_cmd(output, fmt="flv"):
    # background music: loops forever; silent audio if bgsong.mp3 is missing
    if os.path.exists(AUDIO_FILE):
        audio_in = ["-re", "-stream_loop", "-1", "-i", AUDIO_FILE]
    else:
        audio_in = ["-re", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    return [
        "ffmpeg", "-loglevel", "warning", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "1", "-i", "-",
        *audio_in,
        "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage",
        "-pix_fmt", "yuv420p", "-r", "6", "-g", "12", "-keyint_min", "12",
        "-b:v", "1500k", "-maxrate", "1500k", "-bufsize", "3000k",
        "-shortest",
        "-af", f"volume={VOLUME}",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
        "-f", fmt, output,
    ]


def start_ffmpeg(key):
    url = f"rtmp://a.rtmp.youtube.com/live2/{key}"
    return subprocess.Popen(build_ffmpeg_cmd(url), stdin=subprocess.PIPE)


def load_fonts():
    return {
        "title": font(FONT_BOLD, 38),
        "num": font(FONT_BOLD, 66),
        "label": font(FONT_BOLD, 14),
        "foot": font(FONT_REG, 26),
        "big": font(FONT_BOLD, 72),
    }


def main():
    key = os.environ.get("YOUTUBE_STREAM_KEY", "").strip()
    if not key:
        sys.exit("YOUTUBE_STREAM_KEY is not set")
    run_seconds = int(os.environ.get("RUN_SECONDS", "21000"))

    fonts = load_fonts()
    bg, left_edge = make_background()
    proc = start_ffmpeg(key)
    started = time.time()

    try:
        while time.time() - started < run_seconds:
            parts = split_remaining(datetime.now(IST), TARGET)
            frame = build_frame(bg, left_edge, parts, fonts)
            try:
                proc.stdin.write(frame.tobytes())
                proc.stdin.flush()
            except BrokenPipeError:
                sys.exit("FFmpeg stopped (check stream key / YouTube live status)")
            time.sleep(1 - (time.time() % 1))
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.wait(timeout=30)


if __name__ == "__main__":
    main()
