"""Secret Wars countdown live stream (16:9, 1280x720, 15 fps) - animated poster version.

Left: the Doom poster, animated: the pale cape floats and ripples, green aura/smoke rises around the
figure, magic glows from the fists. Right: the countdown (same look as before).

Needs next to this file: poster.jpg (and optionally bgsong.mp3 = looping music).
Needs: pip install pillow numpy   and   apt: ffmpeg fonts-dejavu-core

Env vars: YOUTUBE_STREAM_KEY (required), RUN_SECONDS (optional, default 21000 = 5h50m)
"""
import calendar
import math
import os
import random
import subprocess
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

# ---- Config: change the date here if Marvel moves the release ----
IST = ZoneInfo("Asia/Kolkata")
TARGET = datetime(2027, 12, 17, 0, 0, 0, tzinfo=IST)
TITLE = "SECRET WARS IS COMING"
FOOT = "IN THEATERS 17 DECEMBER 2027"
# ------------------------------------------------------------------

W, H = 1280, 720
FPS = 15
LOOP_SECONDS = 6
N = FPS * LOOP_SECONDS
HERE = os.path.dirname(os.path.abspath(__file__))
POSTER_FILE = os.path.join(HERE, "poster.jpg")
AUDIO_FILE = os.path.join(HERE, "bgsong.mp3")
VOLUME = 0.6
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

INK = (242, 243, 247)
GREY = (176, 180, 190)
ACCENT = (226, 164, 70)
LINE = (140, 144, 156)
GREEN = (4, 128, 48)
GREEN_HI = (160, 255, 195)

PH = 640                      # poster height on screen
PX, PY = 60, 40               # poster position


# ---------------------------------------------------------------- countdown maths
def add_months(dt, n):
    y = dt.year + (dt.month - 1 + n) // 12
    m = (dt.month - 1 + n) % 12 + 1
    return dt.replace(year=y, month=m, day=min(dt.day, calendar.monthrange(y, m)[1]))


def split_remaining(now, target):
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


# ---------------------------------------------------------------- poster + backdrop
def load_poster():
    p = Image.open(POSTER_FILE).convert("RGB")
    pw = int(p.width * PH / p.height)
    return p, p.resize((pw, PH), Image.LANCZOS), pw


def make_backdrop(p):
    scale = max(W / p.width, H / p.height)
    big = p.resize((int(p.width * scale), int(p.height * scale)), Image.LANCZOS)
    l, t = (big.width - W) // 2, (big.height - H) // 2
    bg = big.crop((l, t, l + W, t + H)).filter(ImageFilter.GaussianBlur(34))
    bg = ImageEnhance.Brightness(bg).enhance(0.28)
    return ImageEnhance.Contrast(bg).enhance(0.9)


# ---------------------------------------------------------------- cape warp (piecewise mesh)
COLS, ROWS = 22, 64


def warp_poster(src, t):
    """Float the cape: horizontal ripple growing towards the outer/lower parts, plus a gentle float."""
    w, h = src.size
    cx = w * 0.49
    gx = [w * i / COLS for i in range(COLS + 1)]
    gy = [h * j / ROWS for j in range(ROWS + 1)]

    def disp(x, y):
        ys = min(1.0, max(0.0, (y - 0.26 * h) / (0.55 * h)))
        xs = min(1.0, abs(x - cx) / (w / 2))
        side = -1.0 if x < cx else 1.0
        amp = 17 * (ys ** 1.4) * (xs ** 1.5)
        ph = 2 * math.pi * (2 * t - y / 210.0) + (0.0 if side < 0 else 1.3)
        dx = amp * math.sin(ph) + 6 * ys * xs * math.sin(2 * math.pi * t + (0 if side < 0 else 2.1))
        dy = 7 * ys * math.sin(2 * math.pi * t + x / 90.0) * (0.4 + 0.6 * xs)
        return dx, dy

    def clamp(px, py):
        return min(max(px, 0), w), min(max(py, 0), h)

    mesh = []
    for j in range(ROWS):
        for i in range(COLS):
            x0, x1, y0, y1 = gx[i], gx[i + 1], gy[j], gy[j + 1]
            quad = []
            for (cx_, cy_) in ((x0, y0), (x0, y1), (x1, y1), (x1, y0)):   # NW, SW, SE, NE
                dx, dy = disp(cx_, cy_)
                quad.extend(clamp(cx_ + dx, cy_ + dy))
            mesh.append(((int(x0), int(y0), int(x1), int(y1)), quad))
    return src.transform((w, h), Image.MESH, mesh, Image.BILINEAR)


# ---------------------------------------------------------------- loop-safe smoke
HR_W, HR_H = W // 2, H // 2


def periodic_noise(seed, p):
    rng = np.random.default_rng(seed)
    F = np.fft.rfft2(rng.standard_normal((HR_H, HR_W)))
    fy = np.fft.fftfreq(HR_H)[:, None]
    fx = np.fft.rfftfreq(HR_W)[None, :]
    f = np.sqrt(fx ** 2 + fy ** 2) + 1e-3
    amp = 1.0 / f ** p
    amp[0, 0] = 0
    n = np.fft.irfft2(F * amp, s=(HR_H, HR_W))
    n = (n - n.mean()) / (n.std() + 1e-9)
    return np.clip(n / 5 + 0.5, 0, 1).astype(np.float32)


def make_smoke_assets():
    nA, nB = periodic_noise(3, 1.7), periodic_noise(8, 1.4)
    ridgeA = 1 - np.abs(2 * nA - 1)          # thin tendrils
    softB = nB
    # where the smoke is allowed: around the figure, thicker at the bottom, faded before the countdown
    ys, xs = np.mgrid[0:HR_H, 0:HR_W].astype(np.float32)
    X, Y = xs * 2, ys * 2
    axis = PX + 207
    bottom = np.clip((Y - 230) / 480, 0, 1) ** 1.1
    edge = np.exp(-(((np.abs(X - axis) - 150) / 105) ** 2))
    core = np.exp(-(((X - axis) / 140) ** 2))
    fadex = np.clip((610 - X) / 90, 0, 1)
    weight = (0.03 + 0.62 * bottom ** 1.4) * (0.04 * core + 0.95 * edge + 0.05) * fadex
    return ridgeA, softB, weight.astype(np.float32)


def smoke_layers(assets, k, t):
    ridgeA, softB, weight = assets
    a = np.roll(ridgeA, -4 * k, axis=0)            # one wrap per loop
    b = np.roll(softB, -8 * k, axis=0)             # two wraps per loop
    s = np.clip(1.0 * a ** 2.8 + 0.30 * b ** 2.2, 0, 1)
    pulse = 1.0 + 0.25 * math.sin(2 * math.pi * t)
    alpha = np.clip(s * weight * 2.1 * pulse, 0, 0.78)
    hi = np.clip((alpha - 0.30) * 2.6, 0, 1) ** 1.4
    to_img = lambda arr: Image.fromarray((arr * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
    return to_img(alpha), to_img(hi)


# ---------------------------------------------------------------- particles / magic
def make_particles():
    rnd = random.Random(42)
    out = []
    for _ in range(80):
        out.append(dict(x0=PX + rnd.randint(5, 420), y0=rnd.randint(300, 690), rise=rnd.randint(160, 340),
                        m=rnd.choice([1, 1, 2]), ph=rnd.random(), dr=rnd.randint(6, 30), ph2=rnd.random(),
                        r=rnd.choice([2, 2, 3, 4])))
    return out


PARTS = make_particles()
FISTS = [(PX + int(100 * PH / 619), PY + int(350 * PH / 619)),     # left fist
         (PX + int(298 * PH / 619), PY + int(310 * PH / 619))]     # right fist


def particle_pos(p, t):
    u = (p["ph"] + p["m"] * t) % 1.0
    return p["x0"] + p["dr"] * math.sin(2 * math.pi * (u + p["ph2"])), p["y0"] - p["rise"] * u, math.sin(math.pi * u)


def lut(gain):
    return [min(255, int(i * gain)) for i in range(256)]


# ---------------------------------------------------------------- frame rendering
def render_frame(ctx, k):
    t = k / N
    frame = ctx["backdrop"].copy()
    green = Image.new("RGB", (W, H), GREEN)
    green_hi = Image.new("RGB", (W, H), GREEN_HI)

    # animated poster
    poster = warp_poster(ctx["poster_small"], t)
    frame.paste(poster, (PX, PY))

    # rising green smoke / aura
    alpha, hi = smoke_layers(ctx["smoke"], k, t)
    frame = Image.composite(green, frame, alpha)
    frame = Image.composite(green_hi, frame, hi.point(lut(0.42)))

    # magic from the fists + sparks (glow layer, half-res)
    en = Image.new("L", (HR_W, HR_H), 0)
    ed = ImageDraw.Draw(en)
    orbs = []
    for i, (fx, fy) in enumerate(FISTS):
        r = 14 + 4 * math.sin(2 * math.pi * 2 * t + i * 1.7)
        orbs.append((fx, fy, r))
        ed.ellipse([(fx - r * 2.0) / 2, (fy - r * 2.0) / 2, (fx + r * 2.0) / 2, (fy + r * 2.0) / 2], fill=255)
    bolts = []
    for i, (fx, fy, r) in enumerate(orbs):
        rr = random.Random((k // 2) * 17 + i)
        for _ in range(2):
            ang = rr.uniform(0, 2 * math.pi)
            ln = rr.uniform(40, 90)
            pts = [(fx, fy)]
            for s_ in range(1, 5):
                pts.append((fx + math.cos(ang) * ln * s_ / 4 + rr.uniform(-8, 8),
                            fy + math.sin(ang) * ln * s_ / 4 + rr.uniform(-8, 8)))
            bolts.append(pts)
            ed.line([(x / 2, y / 2) for x, y in pts], fill=255, width=4)
    for p in PARTS:
        x, y, a = particle_pos(p, t)
        r = p["r"] * (0.5 + a)
        ed.ellipse([(x - r * 2) / 2, (y - r * 2) / 2, (x + r * 2) / 2, (y + r * 2) / 2], fill=int(210 * a))
    en = en.filter(ImageFilter.GaussianBlur(7)).resize((W, H))
    frame = Image.composite(green_hi, frame, en.point(lut(0.95)))

    d = ImageDraw.Draw(frame)
    for (fx, fy, r) in orbs:
        rc = r * 0.45
        d.ellipse([fx - rc, fy - rc, fx + rc, fy + rc], fill=(215, 255, 230))
    for pts in bolts:
        d.line(pts, fill=(205, 255, 225), width=2)
    for p in PARTS:
        x, y, a = particle_pos(p, t)
        r = p["r"] * (0.4 + 0.8 * a)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(int(120 * a), int(255 * a), int(170 * a)))

    # keep every effect INSIDE the poster frame: paste only the frame area onto the clean backdrop
    pw = ctx["pw"]
    out = ctx["backdrop"].copy()
    out.paste(frame.crop((PX, PY, PX + pw, PY + PH)), (PX, PY))
    ImageDraw.Draw(out).rectangle([PX - 4, PY - 4, PX + pw + 3, PY + PH + 3], outline=(70, 190, 120), width=3)
    return out


def make_context():
    p, small, pw = load_poster()
    return dict(poster_small=small, pw=pw, backdrop=make_backdrop(p), smoke=make_smoke_assets())


# ---------------------------------------------------------------- countdown overlay (once per second)
def load_fonts():
    f = ImageFont.truetype
    return {"title": f(FONT_BOLD, 38), "num": f(FONT_BOLD, 66), "label": f(FONT_BOLD, 14),
            "foot": f(FONT_REG, 26), "big": f(FONT_BOLD, 72)}


def centered(d, text, y, fnt, fill, cx):
    d.text((cx - d.textlength(text, font=fnt) / 2, y), text, font=fnt, fill=fill)


def make_overlay(parts, fonts, left_edge):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    cx = (left_edge + 40 + W - 40) // 2
    centered(d, TITLE, 215, fonts["title"], INK, cx)
    d.line([(cx - 250, 275), (cx + 250, 275)], fill=LINE, width=2)
    if parts is None:
        centered(d, "IT'S HERE!", 330, fonts["big"], INK, cx)
    else:
        labels = ["MONTHS", "DAYS", "HOURS", "MINUTES", "SECONDS"]
        gw, sw = 96, 34
        x = cx - (5 * gw + 4 * sw) // 2
        y = 305
        for i, (val, lab) in enumerate(zip(parts, labels)):
            col = ACCENT if i == 4 else INK
            centered(d, f"{val:02d}", y, fonts["num"], col, x + gw // 2)
            centered(d, lab, y + 92, fonts["label"], GREY, x + gw // 2)
            x += gw
            if i < 4:
                centered(d, ":", y - 4, fonts["num"], INK, x + sw // 2)
                x += sw
        d.line([(cx - 250, 430), (cx + 250, 430)], fill=LINE, width=2)
        centered(d, FOOT, 455, fonts["foot"], GREY, cx)
    return ov.convert("RGB"), ov.split()[3]


# ---------------------------------------------------------------- streaming
def build_ffmpeg_cmd(output, fmt="flv", audio=True):
    if audio and os.path.exists(AUDIO_FILE):
        audio_in = ["-re", "-stream_loop", "-1", "-i", AUDIO_FILE]
    else:
        audio_in = ["-re", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    return [
        "ffmpeg", "-loglevel", "warning", "-y",
        "-thread_queue_size", "512",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        *audio_in,
        "-c:v", "libx264", "-preset", "veryfast",
        "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", str(FPS * 2), "-keyint_min", str(FPS * 2),
        "-b:v", "2500k", "-maxrate", "2500k", "-bufsize", "5000k",
        "-shortest",
        "-af", f"volume={VOLUME}",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
        "-f", fmt, output,
    ]


def start_ffmpeg(key):
    return subprocess.Popen(build_ffmpeg_cmd(f"rtmp://a.rtmp.youtube.com/live2/{key}"), stdin=subprocess.PIPE)


def main():
    key = os.environ.get("YOUTUBE_STREAM_KEY", "").strip()
    if not key:
        sys.exit("YOUTUBE_STREAM_KEY is not set")
    if not os.path.exists(POSTER_FILE):
        sys.exit("poster.jpg is missing")
    run_seconds = int(os.environ.get("RUN_SECONDS", "21000"))

    fonts = load_fonts()
    ctx = make_context()
    left_edge = PX + ctx["pw"]
    print("rendering animation loop...", flush=True)
    frames = [render_frame(ctx, k).tobytes() for k in range(N)]
    print("loop ready, starting stream", flush=True)

    proc = start_ffmpeg(key)
    started = time.monotonic()
    n, last_sec, ov_rgb, ov_a = 0, None, None, None
    try:
        while time.monotonic() - started < run_seconds:
            now = datetime.now(IST)
            if now.second != last_sec:
                last_sec = now.second
                ov_rgb, ov_a = make_overlay(split_remaining(now, TARGET), fonts, left_edge)
            img = Image.frombytes("RGB", (W, H), frames[n % N])
            img.paste(ov_rgb, (0, 0), ov_a)
            try:
                proc.stdin.write(img.tobytes())
                proc.stdin.flush()
            except BrokenPipeError:
                sys.exit("FFmpeg stopped (check stream key / YouTube live status)")
            n += 1
            delay = started + n / FPS - time.monotonic()
            if delay > 0:
                time.sleep(delay)
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.wait(timeout=30)


if __name__ == "__main__":
    main()
