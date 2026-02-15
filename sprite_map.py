#!/usr/bin/env python3
"""Maps save file IDs/names to sprite sheet coordinates."""

from PIL import Image
from pathlib import Path

ASSETS_DIR = Path(__file__).parent / "assets"
TILE = 16


def get_crop_sprite(crops_sheet: Image.Image, row_in_sprite_sheet: int,
                    current_phase: int) -> Image.Image:
    """Get a 16x32 crop sprite from the crops sprite sheet.

    Each crop row is 32px tall (16px top half + 16px bottom half).
    Each growth phase is 16px wide. Phases 0-4 are growth stages,
    phase 5+ wraps around for regrowth crops.
    """
    # Clamp phase to avoid going off-sheet
    x = min(current_phase, 7) * TILE
    y = row_in_sprite_sheet * 32
    # Bounds check
    if x + TILE > crops_sheet.width or y + 32 > crops_sheet.height:
        return _placeholder(TILE, 32, (0, 180, 0, 180))
    return crops_sheet.crop((x, y, x + TILE, y + 32))


def get_craftable_sprite(craftables_sheet: Image.Image,
                         parent_sheet_index: int) -> Image.Image:
    """Get a 16x32 big craftable sprite. Sheet is 8 items per row."""
    cols = craftables_sheet.width // TILE
    x = (parent_sheet_index % cols) * TILE
    y = (parent_sheet_index // cols) * 32
    if x + TILE > craftables_sheet.width or y + 32 > craftables_sheet.height:
        return _placeholder(TILE, 32, (128, 128, 128, 180))
    return craftables_sheet.crop((x, y, x + TILE, y + 32))


def get_object_sprite(objects_sheet: Image.Image,
                      parent_sheet_index: int) -> Image.Image:
    """Get a 16x16 object sprite. Sheet is 24 items per row."""
    cols = 24
    x = (parent_sheet_index % cols) * TILE
    y = (parent_sheet_index // cols) * TILE
    if x + TILE > objects_sheet.width or y + TILE > objects_sheet.height:
        return _placeholder(TILE, TILE, (128, 128, 128, 180))
    return objects_sheet.crop((x, y, x + TILE, y + TILE))


def get_hoe_dirt_sprite(hoe_dirt_sheet: Image.Image, is_watered: bool) -> Image.Image:
    """Get a simple tilled soil sprite.

    HoeDirt sheet is 192x64 (12 cols x 4 rows of 16x16 tiles).
    The isolated (no neighbors) tile is at column 0.
    Row 0 = dry, row 1 = watered.
    """
    x = 0
    y = TILE if is_watered else 0
    if x + TILE > hoe_dirt_sheet.width or y + TILE > hoe_dirt_sheet.height:
        return _placeholder(TILE, TILE, (139, 90, 43, 200))
    return hoe_dirt_sheet.crop((x, y, x + TILE, y + TILE))


def get_tree_sprite(tree_type: int, season: str, growth_stage: int,
                    stump: bool) -> Image.Image | None:
    """Load tree sprite for given type, season, and growth stage.

    Tree sprite sheet layout (per 48px-wide column):
      y=0-95    : Canopy (48x96)
      y=96-127  : Bush/sapling (48x32)
      y=128-143 : [sprout 16x16 | stage2 16x16 | seed 16x16]
      y=144-159 : [stump 16x16 | leaf1 | leaf2]

    For 144px-wide sheets: 3 columns of 48px (normal | shaking | mossy).
    For 48px-wide sheets (winter, mahogany, mushroom): single column.

    Returns None if sprite sheet not found.
    """
    type_map = {1: "tree1", 2: "tree2", 3: "tree3", 7: "mushroom_tree", 8: "tree8"}
    prefix = type_map.get(tree_type)
    if not prefix:
        return _placeholder(TILE, TILE, (34, 120, 34, 180))

    # Mushroom tree has no seasonal variants
    if prefix == "mushroom_tree":
        fname = f"{prefix}.png"
    else:
        fname = f"{prefix}_{season}.png"
    path = ASSETS_DIR / "trees" / fname
    if not path.exists():
        # Fallback: try spring (not applicable for mushroom_tree)
        if prefix != "mushroom_tree":
            path = ASSETS_DIR / "trees" / f"{prefix}_spring.png"
        if not path.exists():
            return _placeholder(TILE * 3, TILE * 6, (34, 120, 34, 180))

    sheet = Image.open(path).convert("RGBA")

    if stump:
        # Stump: 16x16 at (0, 144)
        sy = 144
        if sy + TILE > sheet.height:
            return _placeholder(TILE, TILE, (101, 67, 33, 200))
        return sheet.crop((0, sy, TILE, sy + TILE))

    if growth_stage <= 0:
        # Seed: 16x16 at (32, 128)
        return sheet.crop((32, 128, 48, 144))
    elif growth_stage == 1:
        # Sprout: 16x16 at (0, 128)
        return sheet.crop((0, 128, 16, 144))
    elif growth_stage == 2:
        # Stage 2: 16x16 at (16, 128)
        return sheet.crop((16, 128, 32, 144))
    elif growth_stage <= 4:
        # Bush/sapling: 48x32 at (0, 96)
        return sheet.crop((0, 96, 48, 128))
    else:
        # Full tree (stage 5+): composite canopy + stump
        # Canopy: 48x96 at (0, 0)
        canopy = sheet.crop((0, 0, 48, 96))
        # Stump: 16x16 at (0, 144)
        stump_sprite = sheet.crop((0, 144, TILE, 160))
        # Composite into 48x112: canopy on top, stump centered at bottom
        composite = Image.new("RGBA", (48, 112), (0, 0, 0, 0))
        composite.paste(canopy, (0, 0), canopy)
        composite.paste(stump_sprite, (TILE, 96), stump_sprite)
        return composite


def get_building_sprite(building_type: str) -> Image.Image | None:
    """Load a building PNG by type name."""
    path = ASSETS_DIR / "buildings" / (building_type + ".png")
    if not path.exists():
        # Try common variations
        for suffix in ["", "_PaintMask"]:
            alt = ASSETS_DIR / "buildings" / (building_type + suffix + ".png")
            if alt.exists():
                return Image.open(alt).convert("RGBA")
        return None
    return Image.open(path).convert("RGBA")


def get_resource_clump_sprite(objects_sheet: Image.Image,
                              parent_sheet_index: int,
                              width: int, height: int) -> Image.Image:
    """Get resource clump sprite (large stumps, boulders).

    Resource clumps use the springobjects sheet but span multiple tiles.
    Index 600 = large stump, 602 = hollow log, 672 = boulder
    """
    # These are 2x2 tile sprites on the objects sheet
    cols = 24
    x = (parent_sheet_index % cols) * TILE
    y = (parent_sheet_index // cols) * TILE
    w = width * TILE
    h = height * TILE
    if x + w > objects_sheet.width or y + h > objects_sheet.height:
        color = {600: (101, 67, 33, 200), 602: (101, 67, 33, 200),
                 672: (128, 128, 128, 200)}.get(parent_sheet_index, (128, 128, 128, 200))
        return _placeholder(w, h, color)
    return objects_sheet.crop((x, y, x + w, y + h))


def get_grass_sprite(grass_sheet: Image.Image, grass_source_offset: int) -> Image.Image:
    """Get a grass tuft sprite.

    The grass.png sheet is 60x240+. grassSourceOffset from save data is a Y
    pixel offset giving each tile a different tuft for visual variety.
    Each tuft is approximately 15x20 pixels.
    """
    x = 0
    y = grass_source_offset
    w = min(15, grass_sheet.width)
    h = min(y + 20, grass_sheet.height) - y
    if y >= grass_sheet.height or w <= 0 or h <= 0:
        return _placeholder(TILE, TILE, (34, 139, 34, 150))
    return grass_sheet.crop((x, y, x + w, y + h))


def get_flooring_sprite(flooring_sheet: Image.Image, which_floor: int) -> Image.Image:
    """Get a flooring/path tile sprite.

    Flooring.png is 256x256. Each flooring type occupies a 4x4 tile block
    (64x64 pixels). 4 blocks per row (256/64=4). We grab the isolated
    center tile (offset 16,16 within the block).
    """
    block_x = (which_floor % 4) * 64
    block_y = (which_floor // 4) * 64
    x = block_x + TILE
    y = block_y + TILE
    if x + TILE > flooring_sheet.width or y + TILE > flooring_sheet.height:
        return _placeholder(TILE, TILE, (160, 150, 140, 220))
    return flooring_sheet.crop((x, y, x + TILE, y + TILE))


def get_farmhouse_sprite(upgrade_level: int) -> Image.Image | None:
    """Get farmhouse sprite for given upgrade level.

    houses.png is 272x432. Each upgrade level is a 160x144 region stacked
    vertically (levels 0-2). Crop from the left 160px at the appropriate row.
    """
    path = ASSETS_DIR / "buildings" / "houses.png"
    if not path.exists():
        return None
    sheet = Image.open(path).convert("RGBA")
    level = min(upgrade_level, 2)
    top = 144 * level
    if top + 144 > sheet.height:
        return None
    return sheet.crop((0, top, 160, top + 144))


def _placeholder(w: int, h: int, color: tuple) -> Image.Image:
    """Create a solid-color placeholder sprite."""
    img = Image.new("RGBA", (w, h), color)
    return img
