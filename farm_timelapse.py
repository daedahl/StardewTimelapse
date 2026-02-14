#!/usr/bin/env python3
"""Main orchestrator -- iterates git commits and renders farm frames."""

import subprocess
import sys
import time
from pathlib import Path

from parse_save import parse_save
from render_frame import render_frame

SAVE_REPO = Path("/home/USERNAME/.config/StardewValley/Saves/YourFarm_123456789")
SAVE_FILE = "YourFarm_123456789"
FRAMES_DIR = Path(__file__).parent / "frames"


def get_commits() -> list[tuple[str, str]]:
    """Get all commits in chronological order. Returns [(hash, message), ...]."""
    result = subprocess.run(
        ["git", "log", "--oneline", "--reverse"],
        capture_output=True, text=True, cwd=SAVE_REPO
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


def get_save_xml(commit_hash: str) -> bytes:
    """Extract save XML from a git commit."""
    result = subprocess.run(
        ["git", "show", f"{commit_hash}:{SAVE_FILE}"],
        capture_output=True, cwd=SAVE_REPO
    )
    if result.returncode != 0:
        raise RuntimeError(f"git show failed for {commit_hash}: {result.stderr.decode()}")
    return result.stdout


def main():
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)

    commits = get_commits()
    total = len(commits)
    print(f"Found {total} commits to process")

    start_time = time.time()

    for i, (commit_hash, message) in enumerate(commits):
        frame_path = FRAMES_DIR / f"frame_{i:04d}.png"

        # Skip if frame already exists
        if frame_path.exists():
            print(f"[{i+1}/{total}] SKIP (exists): {message}")
            continue

        try:
            xml_bytes = get_save_xml(commit_hash)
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
