# Stardew Valley Farm Timelapse Project

Renders animated timelapses of Stardew Valley farms from git-tracked save directories.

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
| `animate.py` | Frames → GIF (Pillow) + MP4 (imageio-ffmpeg pipe) |
| `extract_assets.py` | Orchestrates XNB → PNG extraction |
| `extract_xnb.mjs` | Node.js XNB extractor (xnb-js package) |
| `render_save.sh` | Bash wrapper — `./render_save.sh [-g|-m|-b] <SaveDirName>` |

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
