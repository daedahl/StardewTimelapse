# Stardew Valley Farm Timelapse Project

Renders animated timelapses of Stardew Valley farms from git-tracked save directories.

## User Policy

Check allowed permissions before asking user to run a command.

## Architecture

Pipeline: **XNB extraction → save XML parsing → frame rendering → animation assembly**

See `README.md` for full details.

## File Roles

| File | Role |
|------|------|
| `farm_timelapse.py` | Main orchestrator — iterates git commits, renders frames |
| `parse_save.py` | XML → `FarmState` dataclass (lxml) |
| `render_frame.py` | Composites sprites onto canvas (Pillow) |
| `sprite_map.py` | Maps game IDs to sprite sheet pixel regions |
| `farm_base.py` | Renders seasonal base terrain |
| `animate.py` | Frames → GIF + MP4 (two-pass/single-pass ffmpeg via imageio-ffmpeg) |
| `extract_assets.py` | Orchestrates XNB → PNG extraction |
| `extract_xnb.mjs` | Node.js XNB extractor (xnb-js package) |
| `render_save.sh` | Bash wrapper — `./render_save.sh [-g|-m|-b] <SaveDirName>` |
| `generate_base_maps.py` | tBIN parser — `Farm.tbin` → seasonal base map + front overlay PNGs |
| `ASSET_EXTRACTION.md` | Detailed asset extraction guide — sprite sheet layouts, XNB source paths, full file tree |
| `FUTURE_WORK.md` | Planned rendering features not yet implemented |

## Running

```bash
source .venv/bin/activate

# Render a specific save:
./render_save.sh -b YourFarm_123456789

# Or run individual stages:
python farm_timelapse.py --save-repo ../YourFarm_123456789 --save-file YourFarm_123456789
python animate.py --frames-dir frames --output-dir output/YourFarm_123456789
```

## Virtual Environment

The venv lives at `.venv/`. Always activate it before running Python scripts:
```bash
source .venv/bin/activate
```

Key packages: `lxml`, `Pillow`, `imageio-ffmpeg`.

## Generated Artifacts — Do Not Commit

- `assets/` — Extracted game sprite sheets (PNG). Regenerate with `python extract_assets.py`.
- `frames/` — Rendered frame PNGs. Regenerate with `python farm_timelapse.py`.
- `output/` — Final GIF and MP4 files. Regenerate with `python animate.py`.
- `node_modules/` — npm dependencies.
- `.venv/` — Python virtual environment.

These are all in `.gitignore`.

## Save Directories

Save repos live as siblings in `../` (e.g., `../YourFarm_123456789/`). Each is a git repo with one commit per in-game day. The save file inside has the same name as the directory.

## External Files Are Read-Only

**All files outside this project directory must be treated as read-only.** This includes:

- **Save directories** (`../YourFarm_123456789/`, `../YourFarm_123456789/`, etc.) — managed by the systemd backup service, never modify.
- **Steam game files** (`~/.steam/.../Stardew Valley/Content/`) — only read during asset extraction, never modify.
- **Systemd config and backup scripts** (`../StardewValley_Saves.md`, `../sdv-backup.sh`, etc.) — reference documentation only.

Do not write, edit, move, or delete any file outside of `/home/USERNAME/.config/StardewValley/Saves/StardewTimelapse/`.

## Reference Projects

These open-source projects are useful references for game-accurate rendering:

- **[stardew-rocks](https://github.com/nictuku/stardew-rocks)** — Go farm renderer. `view/draw_house.go` has farmhouse position (pixel 930,130) and sprite crop logic. `view/draw_tile.go` has tile-by-tile terrain rendering from tbin map data.
- **[SDV-Summary / upload.farm](https://github.com/Sketchy502/SDV-Summary)** — Python+PIL farm renderer. `sdv/imagegeneration/farm.py` uses pre-rendered seasonal base map PNGs. `sdv/imagegeneration/assets.py` loads `houses.png` cropped as `(0, 0, 160, 144*3)`.
- **[stardew.info planner](https://stardew.info/planner/)** — Interactive farm planner with game-accurate rendering. Source at `github.com/hpeinar/stardewplanner`.
- **[Stardew Valley Wiki — Modding:Maps](https://stardewvalleywiki.com/Modding:Maps)** — tBIN format documentation, tile sheet layouts, layer definitions.
