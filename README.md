# StardewTimelapse

## A Stardew Valley Farm Timelapse Animator

StarTime is a pipeline that turns a git-tracked Stardew Valley save directory into an animated timelapse of the farm's evolution over in-game time. Each git commit (auto-created by a systemd watcher on every save) becomes one frame, showing the farm's buildings, crops, trees, objects, and terrain as they change day by day.

## How

Stardew Valley saves are XML files. Combined with the existing systemd + git backup system (see `../StardewValley_Saves.md`), every in-game day produces a commit. This project visualizes that history as a farm timelapse — watching the farm grow from a fresh start through multiple seasons.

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

**Assets extracted:** 45 PNG sprite sheets across 4 categories:
- Root: crops, craftables, springobjects, hoeDirt variants, grass, flooring, cursors
- `trees/`: 15 seasonal tree sprite sheets (tree1-3, tree8 × spring/summer/fall/winter)
- `buildings/`: 17 building sprites (barns, coops, greenhouse, silo, etc.)
- `seasonal/`: 4 outdoor tile sheets (not yet used for base map)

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

### Stage 3: Frame Rendering

`render_frame.py` composites a full farm image using Pillow. Rendering order (back to front):

1. **Base terrain** (`farm_base.py`) — seasonal ground colors with water/cliff regions for the Standard Farm layout. Uses hard-coded tile regions with randomized accent variation (deterministic seed).
2. **Flooring/paths** — gray placeholder rectangles
3. **HoeDirt** — tilled soil tiles from hoeDirt sprite sheets (dry/watered variants, seasonal)
4. **Crops** — from the crops sprite sheet, indexed by `rowInSpriteSheet` × `currentPhase`
5. **Grass tufts** — from grass sprite sheet
6. **Resource clumps** — large stumps/boulders from springobjects sheet
7. **Small objects** — weeds, stones, fences, placed items from springobjects
8. **Big craftables** — kegs, machines from Craftables sheet
9. **Trees** — seasonal sprites with growth-stage logic (seed → sprout → bush → full tree)
10. **Buildings** — full PNG sprites aligned to tile footprint bottom
11. **Text bar** — "Day X of Season, Year Y" at bottom of frame

`sprite_map.py` handles all sprite sheet coordinate math — mapping game IDs to pixel regions.

Canvas: 1280×1080 pixels (80×65 tiles at 16px/tile, plus 40px text bar).

### Stage 4: Animation Assembly

`animate.py` creates both formats:

- **GIF**: Pillow `save_all` with per-frame duration control. Season title cards inserted every 28 frames.
- **MP4**: Raw RGB frames piped to `ffmpeg` via stdin (bundled via `imageio-ffmpeg`, avoids snap sandbox issues). H.264, CRF 18, 5 fps.

Title cards show "SPRING - YEAR 1", etc., displayed for ~1.5s between seasons.

## Known Issues

- **Farmhouse missing** — the farmhouse is part of the base map tile layer, not a "building" in the save XML. Would need to composite the seasonal outdoor tile sheets onto the base map to include it.
- **Some tree sprites incorrect** — the tree sprite sheet layout varies by tree type; the current extraction logic is approximate and sometimes grabs the wrong region.
- **Flooring is placeholder** — rendered as flat gray rectangles instead of using the Flooring sprite sheet.
- **No fence/gate rendering** — fences are in the objects list but use a different sprite indexing scheme.
- **Base map is synthetic** — uses colored rectangles instead of the actual game tile sheets. The seasonal outdoor tile sheets are extracted but not yet composited.

## Dependencies

### Python (venv at `.venv/`)
- `lxml` — XML parsing
- `Pillow` — image composition and GIF output
- `imageio-ffmpeg` — bundled ffmpeg binary for MP4 encoding
- `numpy` — pulled in by imageio-ffmpeg

### Node.js
- `xnb` (xnb-js) — XNB decompression and PNG extraction

### System
- Python 3.12+
- Node.js 18+
- Git (for commit iteration)
- systemd user service + xmllint + xmlstarlet + moreutils (for the save backup system — see `../StardewValley_Saves.md`)

## Setup

```bash
cd farm-timelapse/
python3 -m venv .venv
source .venv/bin/activate
pip install lxml Pillow imageio-ffmpeg

npm install  # installs xnb-js

python extract_assets.py   # one-time: extract PNGs from game XNB files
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
| `animate.py` | Animation assembly — frames → GIF + MP4 |
| `extract_assets.py` | Python orchestrator for XNB extraction |
| `extract_xnb.mjs` | Node.js XNB → PNG extractor (uses xnb-js) |
| `render_save.sh` | Bash wrapper — render any save with one command |
