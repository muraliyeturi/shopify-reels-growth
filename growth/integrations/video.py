"""Render a 1080x1920 vertical MP4 from product images + plan text (Pillow + ffmpeg)."""
from __future__ import annotations

import io
import platform
import shutil
import subprocess
import textwrap
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def _load_images(urls: list[str], title: str) -> list[Image.Image]:
    imgs = []
    for url in urls[:4]:
        try:
            r = httpx.get(url, timeout=30, follow_redirects=True)
            r.raise_for_status()
            imgs.append(Image.open(io.BytesIO(r.content)).convert("RGB"))
        except Exception:
            continue
    if not imgs:  # placeholder for dry runs / products without images
        img = Image.new("RGB", (W, W), (40, 40, 48))
        d = ImageDraw.Draw(img)
        for y in range(W):
            d.line([(0, y), (W, y)], fill=(40 + y // 12, 60 + y // 20, 110 + y // 18))
        d.text((W // 2, W // 2), title, font=_font(72), fill="white", anchor="mm")
        imgs.append(img)
    return imgs


def _cover(img: Image.Image, w: int, h: int) -> Image.Image:
    scale = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * scale) + 1, int(img.height * scale) + 1))
    left, top = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


def _slide(img: Image.Image, text: str, big: bool = False, footer: str = "") -> Image.Image:
    bg = _cover(img, W, H).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", (W, H), (0, 0, 0)), 0.35)
    fg = img.copy()
    fg.thumbnail((W - 80, int(H * 0.55)))
    bg.paste(fg, ((W - fg.width) // 2, int(H * 0.38)))

    d = ImageDraw.Draw(bg)
    font = _font(92 if big else 70)
    lines = textwrap.wrap(text, width=16 if big else 22)
    y = int(H * 0.12)
    for line in lines:
        box = d.textbbox((W // 2, y), line, font=font, anchor="ma")
        d.rounded_rectangle((box[0] - 24, box[1] - 14, box[2] + 24, box[3] + 14), radius=18, fill=(255, 255, 255))
        d.text((W // 2, y), line, font=font, fill=(15, 15, 20), anchor="ma")
        y = box[3] + 40
    if footer:
        d.text((W // 2, H - 220), footer, font=_font(56), fill="white", anchor="mm")
    return bg


def _voiceover(text: str, out: Path) -> Path | None:
    if platform.system() != "Darwin" or not shutil.which("say"):
        return None
    subprocess.run(["say", "-o", str(out), text], check=True)
    return out


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg  # bundled static binary fallback
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:
        raise RuntimeError("ffmpeg not found. `pip install imageio-ffmpeg` or install ffmpeg") from e


def render_reel(plan: dict, product: dict, out_dir: Path, voiceover: str = "none") -> Path:
    ffmpeg = _ffmpeg()

    work = out_dir / product["handle"]
    work.mkdir(parents=True, exist_ok=True)
    imgs = _load_images(product.get("image_urls", []), product["title"])
    price = f"{product.get('currency', '')} {product['price']}".strip()

    frames: list[tuple[Image.Image, float]] = [(_slide(imgs[0], plan["hook"], big=True), 2.2)]
    for i, beat in enumerate(plan["beats"]):
        frames.append((_slide(imgs[(i + 1) % len(imgs)], beat), 2.6))
    frames.append((_slide(imgs[0], plan["cta"], big=True, footer=f"{product['title']} · {price}"), 2.8))

    concat = work / "slides.txt"
    with concat.open("w") as f:
        for i, (frame, dur) in enumerate(frames):
            p = work / f"slide_{i:02d}.png"
            frame.save(p)
            f.write(f"file '{p.resolve()}'\nduration {dur}\n")
        f.write(f"file '{(work / f'slide_{len(frames) - 1:02d}.png').resolve()}'\n")  # concat demuxer quirk

    audio = _voiceover(plan["voiceover"], work / "voice.aiff") if voiceover == "say" else None
    out = work / f"{product['handle']}.mp4"
    cmd = [ffmpeg, "-nostdin", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat)]
    cmd += ["-i", str(audio)] if audio else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    cmd += [
        "-vf", "fps=30,format=yuv420p", "-af", "apad", "-shortest",
        "-c:v", "libx264", "-profile:v", "high", "-crf", "20",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out),
    ]
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)
    return out
