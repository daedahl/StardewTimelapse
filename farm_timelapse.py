#!/usr/bin/env python3
"""Main orchestrator -- iterates git commits and renders farm frames."""

import argparse
import subprocess
import sys
import time
from pathlib import Path

from parse_save import parse_save
from render_frame import render_frame

DEFAULT_SAVE_REPO = Path("/home/USERNAME/.config/StardewValley/Saves/YourFarm_123456789")
DEFAULT_SAVE_FILE = "YourFarm_123456789"
DEFAULT_FRAMES_DIR = Path(__file__).parent / "frames"


def get_commits(save_repo: Path) -> list[tuple[str, str]]:
    """Get all commits in chronological order. Returns [(hash, message), ...]."""
    result = subprocess.run(
        ["git", "log", "--oneline", "--reverse"],
        capture_output=True, text=True, cwd=save_repo
    )
    if result.returncode != 0:
        print(f"git log failed: {result.stderr}", file=sys.stderr)
        sys.exit(1)

    commits = []
    for line in result.stdout.strip().split("\n"):
        if not line.strip():
            continue
        parts = line.split(" ", 1)
        commits.append((parts[0], parts[1] if len(parts) > 1 else ""))
    return commits


def get_save_xml(commit_hash: str, save_repo: Path, save_file: str) -> bytes:
    """Extract save XML from a git commit."""
    result = subprocess.run(
        ["git", "show", f"{commit_hash}:{save_file}"],
        capture_output=True, cwd=save_repo
    )
    if result.returncode != 0:
        raise RuntimeError(f"git show failed for {commit_hash}: {result.stderr.decode()}")
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description="Render farm timelapse frames from a git-tracked save.")
    parser.add_argument("--save-repo", type=Path, default=DEFAULT_SAVE_REPO,
                        help="Path to the git-tracked save directory")
    parser.add_argument("--save-file", default=DEFAULT_SAVE_FILE,
                        help="Name of the save file inside the repo")
    parser.add_argument("--frames-dir", type=Path, default=DEFAULT_FRAMES_DIR,
                        help="Output directory for rendered frames")
    args = parser.parse_args()

    save_repo = args.save_repo.resolve()
    save_file = args.save_file
    frames_dir = args.frames_dir.resolve()

    frames_dir.mkdir(parents=True, exist_ok=True)

    commits = get_commits(save_repo)
    total = len(commits)
    print(f"Found {total} commits to process")

    start_time = time.time()

    for i, (commit_hash, message) in enumerate(commits):
        frame_path = frames_dir / f"frame_{i:04d}.png"

        # Skip if frame already exists
        if frame_path.exists():
            print(f"[{i+1}/{total}] SKIP (exists): {message}")
            continue

        try:
            xml_bytes = get_save_xml(commit_hash, save_repo, save_file)
            state = parse_save(xml_bytes)
            img = render_frame(state, i)
            img.save(str(frame_path), "PNG")

            elapsed = time.time() - start_time
            rate = (i + 1) / elapsed if elapsed > 0 else 0
            eta = (total - i - 1) / rate if rate > 0 else 0
            print(f"[{i+1}/{total}] {message} -> {frame_path.name} "
                  f"({rate:.1f} fps, ETA {eta:.0f}s)")
        except Exception as e:
            print(f"[{i+1}/{total}] ERROR on {commit_hash}: {e}", file=sys.stderr)
            continue

    elapsed = time.time() - start_time
    print(f"\nDone! {total} frames in {elapsed:.1f}s ({total/elapsed:.1f} fps)")


if __name__ == "__main__":
    main()
