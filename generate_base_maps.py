#!/usr/bin/env python3
"""Generate seasonal base map PNGs from the game's Farm.tbin map data.

Parses the tBIN10 binary format, then renders the Back and Buildings layers
using the seasonal outdoor tile sheets. Outputs 4 PNGs to assets/base/.

Run once after extract_assets.py (which extracts Farm.tbin and tile sheets):
    python generate_base_maps.py
"""

import struct
import sys
from pathlib import Path
from PIL import Image

ASSETS_DIR = Path(__file__).parent / "assets"
TBIN_PATH = ASSETS_DIR / "Farm.tbin"
OUTPUT_DIR = ASSETS_DIR / "base"
TILE = 16

SEASONS = ["spring", "summer", "fall", "winter"]

# Tile sheet image name mapping: tbin references -> actual extracted file names.
# The tbin stores paths like "spring_outdoorsTileSheet" which we map to seasonal
# variants at render time.
SEASONAL_SHEET_NAMES = {
    "spring_outdoorsTileSheet",
    "summer_outdoorsTileSheet",
    "fall_outdoorsTileSheet",
    "winter_outdoorsTileSheet",
}

EXTRA_SHEET_NAMES = {
    "spring_outdoorTileSheet_extra",
    "summer_outdoorTileSheet_extra",
    "fall_outdoorTileSheet_extra",
    "winter_outdoorTileSheet_extra",
}


# ── tBIN10 parser ──────────────────────────────────────────────────────────


class TBinReader:
    """Binary reader for tBIN10 format."""

    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def read_bytes(self, n: int) -> bytes:
        result = self.data[self.pos:self.pos + n]
        self.pos += n
        return result

    def read_int32(self) -> int:
        val = struct.unpack_from("<i", self.data, self.pos)[0]
        self.pos += 4
        return val

    def read_uint8(self) -> int:
        val = self.data[self.pos]
        self.pos += 1
        return val

    def read_bool(self) -> bool:
        return self.read_uint8() != 0

    def read_float(self) -> float:
        val = struct.unpack_from("<f", self.data, self.pos)[0]
        self.pos += 4
        return val

    def read_string(self) -> str:
        length = self.read_int32()
        s = self.data[self.pos:self.pos + length].decode("utf-8")
        self.pos += length
        return s

    def read_properties(self) -> dict:
        count = self.read_int32()
        props = {}
        for _ in range(count):
            key = self.read_string()
            prop_type = self.read_uint8()
            if prop_type == 0:  # Bool
                props[key] = self.read_bool()
            elif prop_type == 1:  # Int
                props[key] = self.read_int32()
            elif prop_type == 2:  # Float
                props[key] = self.read_float()
            elif prop_type == 3:  # String
                props[key] = self.read_string()
            else:
                raise ValueError(f"Unknown property type {prop_type} for key '{key}'")
        return props


def parse_tbin(data: bytes) -> dict:
    """Parse a tBIN10 file into a dict with tilesheets and layers."""
    r = TBinReader(data)

    # Magic header
    magic = r.read_bytes(6).decode("ascii")
    if magic != "tBIN10":
        raise ValueError(f"Not a tBIN10 file (got '{magic}')")

    # Map metadata
    map_id = r.read_string()
    map_desc = r.read_string()
    map_props = r.read_properties()

    # Tile sheets
    tilesheet_count = r.read_int32()
    tilesheets = []
    for _ in range(tilesheet_count):
        ts = {
            "id": r.read_string(),
            "desc": r.read_string(),
            "image": r.read_string(),
            "sheet_w": r.read_int32(),
            "sheet_h": r.read_int32(),
            "tile_w": r.read_int32(),
            "tile_h": r.read_int32(),
            "margin_x": r.read_int32(),
            "margin_y": r.read_int32(),
            "spacing_x": r.read_int32(),
            "spacing_y": r.read_int32(),
            "props": r.read_properties(),
        }
        tilesheets.append(ts)

    # Build tilesheet name -> index mapping
    ts_by_id = {ts["id"]: i for i, ts in enumerate(tilesheets)}

    # Layers
    layer_count = r.read_int32()
    layers = []
    for _ in range(layer_count):
        layer_id = r.read_string()
        visible = r.read_bool()
        layer_desc = r.read_string()
        layer_w = r.read_int32()
        layer_h = r.read_int32()
        tile_w = r.read_int32()
        tile_h = r.read_int32()
        layer_props = r.read_properties()

        # Read tiles with run-length encoding
        tiles = []  # List of (tilesheet_index, tile_index) or None
        current_ts_idx = 0

        while len(tiles) < layer_w * layer_h:
            opcode = chr(r.read_uint8())

            if opcode == "N":
                count = r.read_int32()
                tiles.extend([None] * count)
            elif opcode == "T":
                ts_name = r.read_string()
                current_ts_idx = ts_by_id.get(ts_name, 0)
            elif opcode == "S":
                tile_index = r.read_int32()
                _blend = r.read_uint8()
                _tile_props = r.read_properties()
                tiles.append((current_ts_idx, tile_index))
            elif opcode == "A":
                _interval = r.read_int32()
                frame_count = r.read_int32()
                # Frames use T/S opcodes just like regular tiles
                anim_ts_idx = current_ts_idx
                first_frame_ts = None
                first_frame_idx = None
                frames_read = 0
                while frames_read < frame_count:
                    frame_op = chr(r.read_uint8())
                    if frame_op == "T":
                        ts_name = r.read_string()
                        anim_ts_idx = ts_by_id.get(ts_name, current_ts_idx)
                    elif frame_op == "S":
                        fidx = r.read_int32()
                        _fblend = r.read_uint8()
                        r.read_properties()
                        if frames_read == 0:
                            first_frame_ts = anim_ts_idx
                            first_frame_idx = fidx
                        frames_read += 1
                    else:
                        raise ValueError(
                            f"Unknown frame opcode '{frame_op}' in animated "
                            f"tile at pos {r.pos - 1}"
                        )
                r.read_properties()  # animated tile properties
                # Use first frame for static rendering
                tiles.append((first_frame_ts, first_frame_idx))
            else:
                raise ValueError(
                    f"Unknown tile opcode '{opcode}' (0x{ord(opcode):02x}) "
                    f"at pos {r.pos - 1} in layer '{layer_id}'"
                )

        layers.append({
            "id": layer_id,
            "visible": visible,
            "width": layer_w,
            "height": layer_h,
            "tiles": tiles,
        })

    return {
        "id": map_id,
        "tilesheets": tilesheets,
        "layers": layers,
    }


# ── Rendering ──────────────────────────────────────────────────────────────


def _get_seasonal_name(base_name: str, season: str) -> str:
    """Convert a tbin tilesheet image reference to a season-specific filename.

    The tbin stores the spring variant; we swap the season prefix for rendering.
    e.g. "spring_outdoorsTileSheet" -> "fall_outdoorsTileSheet" for fall.
    """
    for s in SEASONS:
        if base_name.startswith(s + "_"):
            return season + "_" + base_name[len(s) + 1:]
    return base_name


def _load_tilesheet_image(image_ref: str, season: str) -> Image.Image | None:
    """Load a tile sheet PNG for the given season."""
    # The tbin image field contains paths like "spring_outdoorsTileSheet"
    # Extract just the filename part (strip any path prefix)
    name = image_ref.rsplit("/", 1)[-1] if "/" in image_ref else image_ref
    name = name.rsplit("\\", 1)[-1] if "\\" in name else name

    # Apply seasonal swap
    name = _get_seasonal_name(name, season)

    path = ASSETS_DIR / "seasonal" / (name + ".png")
    if path.exists():
        return Image.open(path).convert("RGBA")

    # Try root assets dir
    path = ASSETS_DIR / (name + ".png")
    if path.exists():
        return Image.open(path).convert("RGBA")

    return None


def _tile_crop(sheet: Image.Image, tile_index: int, ts_info: dict) -> Image.Image | None:
    """Crop a single tile from a tile sheet by index."""
    tw = ts_info["tile_w"]
    th = ts_info["tile_h"]
    margin_x = ts_info["margin_x"]
    margin_y = ts_info["margin_y"]
    spacing_x = ts_info["spacing_x"]
    spacing_y = ts_info["spacing_y"]

    cols = (sheet.width - margin_x * 2 + spacing_x) // (tw + spacing_x)
    if cols <= 0:
        return None

    col = tile_index % cols
    row = tile_index // cols

    x = margin_x + col * (tw + spacing_x)
    y = margin_y + row * (th + spacing_y)

    if x + tw > sheet.width or y + th > sheet.height:
        return None

    return sheet.crop((x, y, x + tw, y + th))


def render_base_map(tbin_data: dict, season: str,
                    layers: list[str] | None = None) -> Image.Image:
    """Render specified tBIN layers for a given season.

    Args:
        layers: Layer names to render. Defaults to ["Back", "Buildings"].
    """
    tilesheets = tbin_data["tilesheets"]

    # Load tile sheet images for this season
    ts_images = []
    for ts in tilesheets:
        img = _load_tilesheet_image(ts["image"], season)
        ts_images.append(img)

    target_layers = layers if layers is not None else ["Back", "Buildings"]

    # Determine canvas size from the first layer
    first_layer = tbin_data["layers"][0]
    canvas_w = first_layer["width"] * TILE
    canvas_h = first_layer["height"] * TILE
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    for layer in tbin_data["layers"]:
        if layer["id"] not in target_layers:
            continue

        w = layer["width"]
        for i, tile in enumerate(layer["tiles"]):
            if tile is None:
                continue

            ts_idx, tile_index = tile
            if ts_idx >= len(ts_images) or ts_images[ts_idx] is None:
                continue

            sprite = _tile_crop(ts_images[ts_idx], tile_index, tilesheets[ts_idx])
            if sprite is None:
                continue

            tx = (i % w) * TILE
            ty = (i // w) * TILE
            canvas.paste(sprite, (tx, ty), sprite)

    return canvas


def main():
    if not TBIN_PATH.exists():
        print(f"Error: {TBIN_PATH} not found. Run 'python extract_assets.py' first.")
        sys.exit(1)

    print(f"Parsing {TBIN_PATH}...")
    tbin_data = parse_tbin(TBIN_PATH.read_bytes())

    print(f"Map: {tbin_data['id']}")
    print(f"Tile sheets: {len(tbin_data['tilesheets'])}")
    for ts in tbin_data["tilesheets"]:
        print(f"  - {ts['id']}: {ts['image']} ({ts['sheet_w']}x{ts['sheet_h']})")
    print(f"Layers: {[l['id'] for l in tbin_data['layers']]}")

    first_layer = tbin_data["layers"][0]
    print(f"Map size: {first_layer['width']}x{first_layer['height']} tiles "
          f"({first_layer['width'] * TILE}x{first_layer['height'] * TILE} px)")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    front_layers = ["Front", "AlwaysFront", "AlwaysFront2"]

    for season in SEASONS:
        print(f"\nRendering {season}...")
        img = render_base_map(tbin_data, season)
        out_path = OUTPUT_DIR / f"{season}.png"
        img.save(out_path)
        print(f"  -> {out_path} ({img.size[0]}x{img.size[1]})")

        front = render_base_map(tbin_data, season, layers=front_layers)
        front_path = OUTPUT_DIR / f"front_{season}.png"
        front.save(front_path)
        print(f"  -> {front_path} ({front.size[0]}x{front.size[1]})")

    print("\nDone! Base maps saved to assets/base/")


if __name__ == "__main__":
    main()
