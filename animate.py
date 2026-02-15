#!/usr/bin/env python3
"""Assembles frame PNGs into GIF and MP4."""

import argparse
import subprocess
import sys
from pathlib import Path
from PIL import Image
import imageio_ffmpeg

DEFAULT_FRAMES_DIR = Path(__file__).parent / "frames"
DEFAULT_OUTPUT_DIR = Path(__file__).parent / "output"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()  # bundled binary, no snap restrictions

FRAME_DURATION_MS = 667  # 0.667s per frame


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
    for fp in frames:
        images.append(Image.open(fp).convert("RGB"))

    output_dir.mkdir(parents=True, exist_ok=True)
    gif_path = output_dir / "farm_timelapse.gif"

    images[0].save(
        str(gif_path),
        save_all=True,
        append_images=images[1:],
        duration=FRAME_DURATION_MS,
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

    cmd = [
        FFMPEG, "-y",
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{w}x{h}",
        "-r", "1000/667",
        "-i", "pipe:0",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "18",
        str(mp4_path)
    ]

    print(f"Encoding MP4 ({len(frames)} frames via pipe to bundled ffmpeg)...")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)

    write_ok = True
    try:
        for i, fp in enumerate(frames):
            img = Image.open(fp).convert("RGB")
            proc.stdin.write(img.tobytes())
            if (i + 1) % 50 == 0:
                print(f"  Piped {i + 1}/{len(frames)} frames...")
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
