# Asset Extraction Guide

How game sprite sheets are located, extracted, and used in this project.

## Where Game Assets Live

Stardew Valley stores its sprite sheets as `.xnb` files (Microsoft XNA Binary format with LZX compression) inside the game's `Content/` directory.

**Steam installation path on this system:**

```
/home/USERNAME/.steam/debian-installation/steamapps/common/Stardew Valley/Content/
```

This is a standard Steam-on-Linux (Debian/Ubuntu) path. The `.steam/debian-installation` symlink points to the actual Steam library root. On other systems the path may differ — check `~/.steam/steam/steamapps/common/` or your configured Steam library folders.

The `Content/` directory contains subdirectories organized by asset type:

```
Content/
├── Buildings/        # Building sprites (Barn.xnb, Coop.xnb, ...)
├── TerrainFeatures/  # Trees, hoeDirt, grass, flooring
├── TileSheets/       # Crop and craftable sprite sheets
├── Maps/             # Tile sheets for ground/terrain, plus springobjects
├── LooseSprites/     # Miscellaneous sprites (Cursors.xnb)
├── Characters/       # NPC sprites (not used by this project)
├── Portraits/        # NPC portraits (not used by this project)
└── ...
```

## XNB Format

XNB is Microsoft's XNA Binary format. The files contain LZX-compressed textures (typically `Texture2D` objects) that need to be decompressed and converted to PNG.

### Tools We Tried

| Tool | Language | Result |
|------|----------|--------|
| `xnbcli` | C# | Wouldn't build/run on Linux without Mono hassles |
| `Lekuruu/xnb` | Python | Couldn't handle LZX decompression |
| **`xnb` (xnb-js by Lybell)** | **JavaScript** | **Works.** Pure JS, handles LZX natively, no native deps |

The winning solution is the `xnb` npm package (version `1.3.0-a`), invoked via our `extract_xnb.mjs` Node.js wrapper.

## How Extraction Works

Two scripts handle extraction:

1. **`extract_assets.py`** (Python orchestrator) — knows which XNB files we need and where to put them. Hardcodes the Steam `Content/` path and the `XNB_FILES` mapping.

2. **`extract_xnb.mjs`** (Node.js worker) — receives a single XNB path and output path, uses the `xnb` npm package to decompress and write the PNG.

### Flow

```
Steam Content directory (read-only source)
    │
    ▼
extract_assets.py
    │  For each entry in XNB_FILES:
    │    1. Construct full path: CONTENT_DIR / "relative/path.xnb"
    │    2. Skip if output PNG already exists
    │    3. Run: node extract_xnb.mjs <xnb_path> <output.png>
    │
    ▼
assets/                          (59 PNGs + 1 tBIN, gitignored)
├── crops.png                    ← TileSheets/crops.xnb
├── Craftables.png               ← TileSheets/Craftables.xnb
├── springobjects.png            ← Maps/springobjects.xnb
├── hoeDirt.png                  ← TerrainFeatures/hoeDirt.xnb
├── hoeDirtDark.png              ← TerrainFeatures/hoeDirtDark.xnb
├── hoeDirtSnow.png              ← TerrainFeatures/hoeDirtSnow.xnb
├── grass.png                    ← TerrainFeatures/grass.xnb
├── Flooring.png                 ← TerrainFeatures/Flooring.xnb
├── Cursors.png                  ← LooseSprites/Cursors.xnb
├── bushes.png                   ← TileSheets/bushes.xnb
├── Farm.tbin                    ← Maps/Farm.xnb
├── trees/
│   ├── tree1_spring.png         ← TerrainFeatures/tree1_spring.xnb
│   ├── tree1_summer.png         ← ...
│   ├── tree1_fall.png
│   ├── tree1_winter.png
│   ├── tree2_spring.png
│   ├── tree2_summer.png
│   ├── tree2_fall.png
│   ├── tree2_winter.png
│   ├── tree3_spring.png
│   ├── tree3_fall.png
│   ├── tree3_winter.png
│   ├── tree8_spring.png
│   ├── tree8_summer.png
│   ├── tree8_fall.png
│   ├── tree8_winter.png
│   └── mushroom_tree.png       ← TerrainFeatures/mushroom_tree.xnb
├── buildings/
│   ├── Barn.png                 ← Buildings/Barn.xnb
│   ├── Big Barn.png             ← Buildings/Big Barn.xnb
│   ├── Deluxe Barn.png
│   ├── Coop.png
│   ├── Big Coop.png
│   ├── Deluxe Coop.png
│   ├── Greenhouse.png
│   ├── Silo.png
│   ├── Shipping Bin.png
│   ├── Stable.png
│   ├── Shed.png
│   ├── Big Shed.png
│   ├── Well.png
│   ├── Mill.png
│   ├── Slime Hutch.png
│   ├── Fish Pond.png
│   └── houses.png
├── fences/
│   ├── Fence1.png               ← LooseSprites/Fence1.xnb (wood)
│   ├── Fence2.png               ← LooseSprites/Fence2.xnb (stone)
│   ├── Fence3.png               ← LooseSprites/Fence3.xnb (iron)
│   └── Fence5.png               ← LooseSprites/Fence5.xnb (hardwood)
└── seasonal/
    ├── spring_outdoorsTileSheet.png       ← Maps/spring_outdoorsTileSheet.xnb
    ├── summer_outdoorsTileSheet.png
    ├── fall_outdoorsTileSheet.png
    ├── winter_outdoorsTileSheet.png
    ├── spring_outdoorTileSheet_extra.png  ← Maps/spring_outdoorTileSheet_extra.xnb
    ├── summer_outdoorTileSheet_extra.png
    ├── fall_outdoorTileSheet_extra.png
    ├── winter_outdoorTileSheet_extra.png
    ├── spring_outdoorsTileSheet2.png      ← Maps/spring_outdoorsTileSheet2.xnb
    ├── summer_outdoorsTileSheet2.png
    ├── fall_outdoorsTileSheet2.png
    └── winter_outdoorsTileSheet2.png
```

## Running Extraction

```bash
# One-time setup
npm install          # installs xnb-js

# Extract all needed assets
source .venv/bin/activate
python extract_assets.py
```

The script skips files that already exist in `assets/`, so it's safe to re-run. To force re-extraction, delete the relevant PNG first.

## Sprite Sheet Layout Reference

These are the sprite sheet conventions used by the game and referenced by `sprite_map.py`:

| Sheet | Tile Size | Grid Layout | Notes |
|-------|-----------|-------------|-------|
| `crops.png` | 16×32 | Each row = one crop type, each column = growth phase | `rowInSpriteSheet` from save XML |
| `springobjects.png` | 16×16 | 24 items per row | `parentSheetIndex` from save XML |
| `Craftables.png` | 16×32 | 8 items per row | `parentSheetIndex` for big craftables |
| `hoeDirt.png` | 16×16 | Fixed positions for dry/watered | Seasonal variants in hoeDirtDark/Snow |
| `grass.png` | 16×16 | By grass type ID | Simple offset lookup |
| `tree*.png` | Variable | Growth stage regions within sheet | Seed/sprout/bush/full tree |
| `buildings/*.png` | Variable | One PNG per building type | Full building sprite, no grid |
| `Flooring.png` | 16×16 | 4 columns × many rows | `whichFloor` from save XML |
| `Fence*.png` | 16×32 | Fixed positions by draw-sum | Adjacency-based fence sprites |
| `bushes.png` | Variable | Regions by size (small/medium/large) | Seasonal variants |
| `houses.png` | Variable | Stacked vertically by upgrade level | Farmhouse upgrade levels 0-2 |
| `seasonal/*TileSheet.png` | 16×16 | Large tile map | Used by `generate_base_maps.py` for base terrain |

## Additional Assets Available (Not Yet Extracted)

The `Content/` directory has many more assets we could extract in the future:

- `TerrainFeatures/mystic_tree.xnb` — special tree type
- `TerrainFeatures/tree4_*.xnb` — fruit tree sprite sheets
- `Buildings/` — obelisks, Gold Clock, Junimo Hut, cabins, Pet Bowl, Mailbox
- `Characters/` — NPC and animal sprites
- `Portraits/` — NPC portrait art
- `Animals/` — farm animal sprites

## Relationship to Save Backup System

The git-tracked save directories that this project reads from are created by a separate systemd watcher service. See `../StardewValley_Saves.md` for that setup. The saves and the game content are two independent data sources — saves provide the farm state (what's placed where), while the Content directory provides the visual sprites (what things look like).
