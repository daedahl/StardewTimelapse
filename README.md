# StardewTimelapse

## A Stardew Valley Farm Timelapse Animator

StardewTimelapse is a pipeline that turns a git-tracked Stardew Valley save directory into an animated timelapse of the farm's evolution over in-game time. Each git commit (auto-created by a systemd watcher on every save) becomes one frame, showing the farm's buildings, crops, trees, objects, and terrain as they change day by day.

Stardew Valley is created by [ConcernedApe](https://www.stardewvalley.net/). This project is a fan tool and is not affiliated with or endorsed by ConcernedApe.

![Farm timelapse example](https://github.com/user-attachments/assets/5d890e47-0bf5-45aa-97cc-762b0118270f)

## How

Stardew Valley saves are XML files. Combined with the systemd + git backup system (see [`save-system/`](save-system/)), every in-game day produces a commit. This project visualizes that history as a farm timelapse — watching the farm grow from a fresh start through multiple seasons.

## Prerequisites: Save Backup System

This project requires a git-tracked save directory with one commit per in-game day. The [`save-system/`](save-system/) directory contains everything you need: a systemd watcher, a backup script, and setup instructions. Set that up first — without it, there's no commit history to animate.

## Architecture Overview

The pipeline has four stages:

```
1. Asset Extraction     2. Save Parsing       3. Frame Rendering      4. Animation Assembly
   (XNB → PNG)            (XML → dataclass)     (sprites → composite)   (PNGs → GIF/MP4)
   extract_assets.py      parse_save.py         render_frame.py         animate.py
   extract_xnb.mjs                              sprite_map.py
                                                 farm_base.py
```

Orchestrated by `farm_timelapse.py`, which iterates git commits, checks out each save state, parses it, renders a frame, and writes sequential PNGs.

### Stage 1: XNB Asset Extraction

Stardew Valley stores its sprite sheets as `.xnb` files (Microsoft XNA Binary format with LZX compression). We extract the needed PNGs at build time.

**What failed:**
- `xnbcli` (C# tool) — wouldn't build/run on Linux without Mono hassles
- `Lekuruu/xnb` (Python) — couldn't handle LZX decompression

**What worked:**
- `xnb` npm package (xnb-js by Lybell) — pure JavaScript, handles LZX natively, no native deps. Called via `extract_xnb.mjs` (a Node.js wrapper) from `extract_assets.py` (Python orchestrator).

**Assets extracted:** 59 PNG sprite sheets across 5 categories, plus 1 tBIN map file:
- Root (10): crops, Craftables, springobjects, hoeDirt/hoeDirtDark/hoeDirtSnow, grass, Flooring, Cursors, bushes
- `trees/` (16): tree1-3, tree8 × seasonal variants, plus mushroom_tree
- `buildings/` (17): barns, coops, greenhouse, silo, houses, etc.
- `fences/` (4): Fence1 (wood), Fence2 (stone), Fence3 (iron), Fence5 (hardwood)
- `seasonal/` (12): spring/summer/fall/winter × outdoorsTileSheet, outdoorTileSheet_extra, outdoorsTileSheet2
- `Farm.tbin` — tBIN map file for game-accurate base map generation

See `ASSET_EXTRACTION.md` for the full file-by-file asset listing, sprite sheet layout reference, and XNB extraction details.

### Stage 2: Save XML Parsing

`parse_save.py` uses `lxml` to parse Stardew Valley's XML save format. It extracts the `Farm` GameLocation and produces a `FarmState` dataclass containing:

- Season, day, year
- Trees (type, growth stage, stump/tapped state)
- HoeDirt (tilled soil with optional crop data)
- Crops (sprite sheet row, growth phase, dead/alive)
- Objects (placed items, fences, sprinklers — by parentSheetIndex)
- Big Craftables (kegs, machines — separate sprite sheet)
- Buildings (type, position, tile dimensions)
- Resource Clumps (large stumps, boulders)
- Grass tufts
- Flooring/paths
- Bushes (size, season override, flipped state)
- House upgrade level (0-2)

### Stage 3: Frame Rendering

`render_frame.py` composites a full farm image using Pillow. Rendering order (back to front):

1. **Base terrain** — game-accurate seasonal maps rendered from `Farm.tbin` via `generate_base_maps.py` (with synthetic colored-rectangle fallback)
2. **Flooring/paths** — from `Flooring.png` sprite sheet (gray rectangle fallback)
3. **HoeDirt** — adjacency-connected tilled soil with seasonal variants (dry/watered)
4. **Crops** — from the crops sprite sheet, dead crops as brown rectangles
5. **Y-sorted render queue** (all above-ground items sorted by tile Y):
   - Grass tufts
   - Resource clumps (large stumps, boulders)
   - Fences (adjacency draw-sum system) and gates
   - Small objects (weeds, stones, placed items)
   - Big craftables (kegs, machines)
   - Trees (6 growth stages, seasonal, canopy+stump composite)
   - Bushes (3 sizes, seasonal variants)
   - Farmhouse (from `houses.png`, upgrade levels 0-2, fixed position)
   - Broken greenhouse fallback (when no Greenhouse building exists)
   - Buildings (with animal door open/closed sprites)
6. **Front layer overlay** — tree canopies, cliff overhangs, decorative foliage from tBIN Front/AlwaysFront layers
7. **Text bar** — "Day X of Season, Year Y" at bottom of frame

`sprite_map.py` handles all sprite sheet coordinate math — mapping game IDs to pixel regions.

Canvas: 1280×1080 pixels (80×65 tiles at 16px/tile, plus 40px text bar).

### Stage 4: Animation Assembly

`animate.py` creates both formats using the bundled `ffmpeg` binary (via `imageio-ffmpeg`, avoids snap sandbox issues):

- **GIF**: Two-pass ffmpeg — `palettegen` (global palette) + `paletteuse` (no dithering), infinite loop.
- **MP4**: Single-pass ffmpeg, H.264, CRF 18, `yuv420p` pixel format.

Frame rate: ~1.5 fps (0.667s per frame).

## Known Issues

- **Some tree sprites incorrect** — the tree sprite sheet layout varies by tree type; the current extraction logic is approximate and sometimes grabs the wrong region.
- **Dead crops are placeholder** — rendered as brown rectangles instead of game-accurate dead crop sprites.

## Dependencies

### Python (venv at `.venv/`)
- `lxml` — XML parsing
- `Pillow` — image composition and GIF output
- `imageio-ffmpeg` — bundled ffmpeg binary for MP4 encoding

### Node.js
- `xnb` (xnb-js) — XNB decompression and PNG extraction

### System
- Python 3.12+
- Node.js 18+
- Git (for commit iteration)
- systemd user service + xmllint + xmlstarlet + moreutils (for the save backup system — see [`save-system/`](save-system/))

## Setup

```bash
cd farm-timelapse/
python3 -m venv .venv
source .venv/bin/activate
pip install lxml Pillow imageio-ffmpeg

npm install  # installs xnb-js

python extract_assets.py   # one-time: extract PNGs from game XNB files
python generate_base_maps.py  # one-time: render seasonal base maps from Farm.tbin
python farm_timelapse.py   # render all frames
python animate.py          # assemble GIF + MP4
```

## File Map

| File | Purpose |
|------|---------|
| `farm_timelapse.py` | Main orchestrator — iterates git commits, renders frames |
| `parse_save.py` | XML parser — save XML → FarmState dataclass |
| `render_frame.py` | Sprite compositor — FarmState → PNG frame |
| `sprite_map.py` | Sprite sheet coordinate math |
| `farm_base.py` | Base terrain rendering (seasonal ground, water, cliffs) |
| `generate_base_maps.py` | tBIN parser — `Farm.tbin` → seasonal base map + front overlay PNGs |
| `animate.py` | Animation assembly — frames → GIF + MP4 |
| `extract_assets.py` | Python orchestrator for XNB extraction |
| `extract_xnb.mjs` | Node.js XNB → PNG extractor (uses xnb-js) |
| `render_save.sh` | Bash wrapper — `./render_save.sh [-g\|-m\|-b] [-f] <SaveDirName>` (`-f` forces re-render) |

## License

MIT — see [LICENSE](LICENSE).
