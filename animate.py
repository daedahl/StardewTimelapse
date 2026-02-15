#!/usr/bin/env python3
"""Assembles frame PNGs into GIF and MP4."""

import argparse
import subprocess
import sys
from pathlib import Path
import imageio_ffmpeg

DEFAULT_FRAMES_DIR = Path(__file__).parent / "frames"
DEFAULT_OUTPUT_DIR = Path(__file__).parent / "output"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()  # bundled binary, no snap restrictions


def get_frames(frames_dir: Path) -> list[Path]:
    frames = sorted(frames_dir.glob("frame_*.png"))
    if not frames:
        print("No frames found in", frames_dir, file=sys.stderr)
        sys.exit(1)
    return frames


def _run_ffmpeg(cmd: list[str], label: str):
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        print(f"{label} error: {result.stderr.decode()}", file=sys.stderr)
        sys.exit(1)


def make_gif(frames_dir: Path, output_dir: Path):
    """Create GIF via ffmpeg two-pass palettegen/paletteuse (global palette, no dithering)."""
    frames = get_frames(frames_dir)
    print(f"Creating GIF from {len(frames)} frames...")

    output_dir.mkdir(parents=True, exist_ok=True)
    gif_path = output_dir / "farm_timelapse.gif"
    palette_path = output_dir / ".palette.png"
    frame_pattern = str(frames_dir / "frame_%04d.png")
    input_args = ["-framerate", "1000/667", "-i", frame_pattern]

    # Pass 1: generate global palette from all frames
    _run_ffmpeg(
        [FFMPEG, "-y"] + input_args
        + ["-vf", "palettegen=stats_mode=full", str(palette_path)],
        "palettegen",
    )

    # Pass 2: encode GIF using the global palette (no dithering)
    _run_ffmpeg(
        [FFMPEG, "-y"] + input_args
        + ["-i", str(palette_path),
           "-lavfi", "paletteuse=dither=none",
           "-loop", "0", str(gif_path)],
        "paletteuse",
    )
    palette_path.unlink(missing_ok=True)

    size_mb = gif_path.stat().st_size / 1024 / 1024
    print(f"GIF saved: {gif_path} ({size_mb:.1f} MB)")


def make_mp4(frames_dir: Path, output_dir: Path):
    """Create MP4 from frame PNGs via bundled ffmpeg."""
    frames = get_frames(frames_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    mp4_path = output_dir / "farm_timelapse.mp4"
    frame_pattern = str(frames_dir / "frame_%04d.png")

    print(f"Encoding MP4 ({len(frames)} frames)...")
    _run_ffmpeg(
        [FFMPEG, "-y",
         "-framerate", "1000/667", "-i", frame_pattern,
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
         str(mp4_path)],
        "ffmpeg",
    )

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
