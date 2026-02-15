#!/usr/bin/env python3
"""Assembles frame PNGs into GIF and MP4."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

DEFAULT_FRAMES_DIR = Path(__file__).parent / "frames"
DEFAULT_OUTPUT_DIR = Path(__file__).parent / "output"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()  # bundled binary, no snap restrictions

FPS = 5
FRAME_DURATION_MS = 1000 // FPS  # 200ms per frame

SEASON_TITLES = {
    0:   "SPRING - YEAR 1",
    28:  "SUMMER - YEAR 1",
    56:  "FALL - YEAR 1",
    84:  "WINTER - YEAR 1",
    112: "SPRING - YEAR 2",
    140: "SUMMER - YEAR 2",
    168: "FALL - YEAR 2",
}


def make_title_card(text: str, width: int, height: int) -> Image.Image:
    img = Image.new("RGBA", (width, height), (20, 20, 20, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)
    except (IOError, OSError):
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((width - tw) // 2, (height - th) // 2), text,
              fill=(255, 255, 255, 255), font=font)
    return img


def get_frames(frames_dir: Path) -> list[Path]:
    frames = sorted(frames_dir.glob("frame_*.png"))
    if not frames:
        print("No frames found in", frames_dir, file=sys.stderr)
        sys.exit(1)
    return frames


def make_gif(frames_dir: Path, output_dir: Path):
    frames = get_frames(frames_dir)
    print(f"Creating GIF from {len(frames)} frames...")

    first = Image.open(frames[0])
    w, h = first.size
    first.close()

    images = []
    durations = []

    for i, fp in enumerate(frames):
        if i in SEASON_TITLES:
            title = make_title_card(SEASON_TITLES[i], w, h)
            for _ in range(3):
                images.append(title.convert("RGB"))
                durations.append(500)
        img = Image.open(fp).convert("RGB")
        images.append(img)
        durations.append(FRAME_DURATION_MS)

    output_dir.mkdir(parents=True, exist_ok=True)
    gif_path = output_dir / "farm_timelapse.gif"

    images[0].save(
        str(gif_path),
        save_all=True,
        append_images=images[1:],
        duration=durations,
        loop=0,
        optimize=False,
    )
    size_mb = gif_path.stat().st_size / 1024 / 1024
    print(f"GIF saved: {gif_path} ({size_mb:.1f} MB)")


def make_mp4(frames_dir: Path, output_dir: Path):
    """Create MP4 by piping raw frames to bundled ffmpeg via stdin."""
    frames = get_frames(frames_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    mp4_path = output_dir / "farm_timelapse.mp4"

    first = Image.open(frames[0])
    w, h = first.size
    first.close()

    # Build ordered frame list with title cards inserted
    frame_sources = []  # list of (path_or_None, title_text_or_None)
    for i, fp in enumerate(frames):
        if i in SEASON_TITLES:
            for _ in range(8):  # ~1.6s at 5fps
                frame_sources.append((None, SEASON_TITLES[i]))
        frame_sources.append((fp, None))

    cmd = [
        FFMPEG, "-y",
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{w}x{h}",
        "-r", str(FPS),
        "-i", "pipe:0",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "18",
        str(mp4_path)
    ]

    print(f"Encoding MP4 ({len(frame_sources)} frames via pipe to bundled ffmpeg)...")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)

    write_ok = True
    try:
        for i, (path, title_text) in enumerate(frame_sources):
            if title_text:
                img = make_title_card(title_text, w, h).convert("RGB")
            else:
                img = Image.open(path).convert("RGB")
            proc.stdin.write(img.tobytes())
            if (i + 1) % 50 == 0:
                print(f"  Piped {i + 1}/{len(frame_sources)} frames...")
    except BrokenPipeError:
        write_ok = False

    try:
        proc.stdin.close()
    except (BrokenPipeError, OSError):
        pass

    proc.wait()
    stderr = proc.stderr.read()

    if proc.returncode != 0 or not write_ok:
        print(f"ffmpeg error (rc={proc.returncode}): {stderr.decode()}", file=sys.stderr)
        sys.exit(1)

    size_mb = mp4_path.stat().st_size / 1024 / 1024
    print(f"MP4 saved: {mp4_path} ({size_mb:.1f} MB)")


def main():
    parser = argparse.ArgumentParser(description="Assemble rendered frames into GIF and/or MP4.")
    parser.add_argument("--frames-dir", type=Path, default=DEFAULT_FRAMES_DIR,
                        help="Directory containing frame_*.png files")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR,
                        help="Output directory for GIF/MP4")
    parser.add_argument("-g", "--gif-only", action="store_true", help="Only produce GIF")
    parser.add_argument("-m", "--mp4-only", action="store_true", help="Only produce MP4")
    args = parser.parse_args()

    frames_dir = args.frames_dir.resolve()
    output_dir = args.output_dir.resolve()

    if args.gif_only:
        make_gif(frames_dir, output_dir)
    elif args.mp4_only:
        make_mp4(frames_dir, output_dir)
    else:
        make_gif(frames_dir, output_dir)
        make_mp4(frames_dir, output_dir)


if __name__ == "__main__":
    main()
