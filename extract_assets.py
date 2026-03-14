#!/usr/bin/env python3
"""One-time XNB → PNG extraction for needed sprite sheets."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).parent
DEFAULT_CONTENT_DIR = Path.home() / ".steam/debian-installation/steamapps/common/Stardew Valley/Content"
ASSETS_DIR = PROJECT_DIR / "assets"
EXTRACT_SCRIPT = PROJECT_DIR / "extract_xnb.mjs"

# Map of output subdirectory -> list of XNB files relative to Content dir
XNB_FILES = {
    "": [
        "TileSheets/crops",
        "TileSheets/Craftables",
        "Maps/springobjects",
        "TerrainFeatures/hoeDirt",
        "TerrainFeatures/hoeDirtDark",
        "TerrainFeatures/hoeDirtSnow",
        "TerrainFeatures/grass",
        "TerrainFeatures/Flooring",
        "LooseSprites/Cursors",
        "TileSheets/bushes",
    ],
    "trees": [
        "TerrainFeatures/tree1_spring",
        "TerrainFeatures/tree1_summer",
        "TerrainFeatures/tree1_fall",
        "TerrainFeatures/tree1_winter",
        "TerrainFeatures/tree2_spring",
        "TerrainFeatures/tree2_summer",
        "TerrainFeatures/tree2_fall",
        "TerrainFeatures/tree2_winter",
        "TerrainFeatures/tree3_spring",
        "TerrainFeatures/tree3_fall",
        "TerrainFeatures/tree3_winter",
        "TerrainFeatures/tree8_spring",
        "TerrainFeatures/tree8_summer",
        "TerrainFeatures/tree8_fall",
        "TerrainFeatures/tree8_winter",
        "TerrainFeatures/mushroom_tree",
    ],
    "buildings": [
        "Buildings/Barn",
        "Buildings/Big Barn",
        "Buildings/Deluxe Barn",
        "Buildings/Coop",
        "Buildings/Big Coop",
        "Buildings/Deluxe Coop",
        "Buildings/Greenhouse",
        "Buildings/Silo",
        "Buildings/Shipping Bin",
        "Buildings/Stable",
        "Buildings/Shed",
        "Buildings/Big Shed",
        "Buildings/Well",
        "Buildings/Mill",
        "Buildings/Slime Hutch",
        "Buildings/Fish Pond",
        "Buildings/houses",
    ],
    "fences": [
        "LooseSprites/Fence1",   # wood (whichType=1)
        "LooseSprites/Fence2",   # stone (whichType=2)
        "LooseSprites/Fence3",   # iron (whichType=3)
        "LooseSprites/Fence5",   # hardwood (whichType=5)
    ],
    "seasonal": [
        "Maps/spring_outdoorsTileSheet",
        "Maps/summer_outdoorsTileSheet",
        "Maps/fall_outdoorsTileSheet",
        "Maps/winter_outdoorsTileSheet",
        "Maps/spring_outdoorTileSheet_extra",
        "Maps/summer_outdoorTileSheet_extra",
        "Maps/fall_outdoorTileSheet_extra",
        "Maps/winter_outdoorTileSheet_extra",
        "Maps/spring_outdoorsTileSheet2",
        "Maps/summer_outdoorsTileSheet2",
        "Maps/fall_outdoorsTileSheet2",
        "Maps/winter_outdoorsTileSheet2",
    ],
}

# Non-PNG XNB files (output extension differs from .png)
XNB_FILES_TBIN = {
    "": [
        "Maps/Farm",
    ],
}


def extract_file(xnb_rel: str, output_subdir: str, ext: str = ".png") -> bool:
    xnb_path = CONTENT_DIR / (xnb_rel + ".xnb")
    if not xnb_path.exists():
        print(f"  SKIP (not found): {xnb_path}")
        return False

    name = Path(xnb_rel).name
    if output_subdir:
        out_dir = ASSETS_DIR / output_subdir
    else:
        out_dir = ASSETS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / (name + ext)

    if out_path.exists():
        print(f"  EXISTS: {out_path}")
        return True

    result = subprocess.run(
        ["node", str(EXTRACT_SCRIPT), str(xnb_path), str(out_path)],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        print(f"  OK: {name}.xnb -> {out_path.relative_to(PROJECT_DIR)}")
        return True
    else:
        print(f"  FAIL: {name}.xnb: {result.stderr.strip()}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Extract Stardew Valley XNB assets to PNG.")
    parser.add_argument("--content-dir", type=Path,
                        default=os.environ.get("SDV_CONTENT_DIR", DEFAULT_CONTENT_DIR),
                        help="Path to Stardew Valley Content directory")
    args = parser.parse_args()

    global CONTENT_DIR
    CONTENT_DIR = Path(args.content_dir)

    print("Extracting Stardew Valley assets...")
    print(f"Content dir: {CONTENT_DIR}")
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    total = 0
    ok = 0
    for subdir, files in XNB_FILES.items():
        for xnb_rel in files:
            total += 1
            if extract_file(xnb_rel, subdir):
                ok += 1

    for subdir, files in XNB_FILES_TBIN.items():
        for xnb_rel in files:
            total += 1
            if extract_file(xnb_rel, subdir, ext=".tbin"):
                ok += 1

    print(f"\nDone: {ok}/{total} extracted successfully")
    if ok < total:
        print("Some files failed - check output above")
        sys.exit(1)


if __name__ == "__main__":
    main()
