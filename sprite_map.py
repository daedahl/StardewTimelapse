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

    HoeDirt sheet has different connection states. We'll use a simple
    center tile (no neighbors) which is typically at a known position.
    Row 0 = dry states, row 1 = watered states (approximately).
    """
    # Use a simple isolated dirt tile - position (4, 0) for isolated tile
    # For watered, offset down by one tile row
    x = 4 * TILE
    y = TILE if is_watered else 0
    if x + TILE > hoe_dirt_sheet.width or y + TILE > hoe_dirt_sheet.height:
        return _placeholder(TILE, TILE, (139, 90, 43, 200))
    return hoe_dirt_sheet.crop((x, y, x + TILE, y + TILE))


def get_tree_sprite(tree_type: int, season: str, growth_stage: int,
                    stump: bool) -> Image.Image | None:
    """Load tree sprite for given type, season, and growth stage.

    Tree sprite sheets have growth stages arranged vertically:
    - Stage 0-3: seedling/sapling sprites (small, in lower portion)
    - Stage 4: bush stage
    - Stage 5: full tree with trunk + canopy

    Returns None if sprite sheet not found.
    """
    # Map tree type to filename prefix
    type_map = {1: "tree1", 2: "tree2", 3: "tree3", 8: "tree8"}
    prefix = type_map.get(tree_type)
    if not prefix:
        return _placeholder(TILE, TILE, (34, 120, 34, 180))

    # Build filename
    fname = f"{prefix}_{season}.png"
    path = ASSETS_DIR / "trees" / fname
    if not path.exists():
        # Fallback: try spring
        path = ASSETS_DIR / "trees" / f"{prefix}_spring.png"
        if not path.exists():
            return _placeholder(TILE * 3, TILE * 6, (34, 120, 34, 180))

    sheet = Image.open(path).convert("RGBA")

    if stump:
        # Stump sprite is typically at bottom-left area of sheet
        # Tree stump: a small portion around (0, sheet.height - 32)
        sw, sh = TILE, 32
        sx = 0
        sy = max(0, sheet.height - 64)
        return sheet.crop((sx, sy, sx + sw, min(sy + sh, sheet.height)))

    if growth_stage <= 0:
        # Seed: tiny sprite, first stage area
        # Typically a small 16x16 at the seed position
        return sheet.crop((0, 0, min(TILE, sheet.width), min(TILE, sheet.height)))
    elif growth_stage <= 2:
        # Sprout: slightly larger
        y_off = TILE * growth_stage
        return sheet.crop((0, y_off, min(TILE, sheet.width),
                          min(y_off + 32, sheet.height)))
    elif growth_stage <= 4:
        # Bush/small tree
        w = min(TILE * 2, sheet.width)
        y_off = TILE * 3
        return sheet.crop((0, y_off, w, min(y_off + 48, sheet.height)))
    else:
        # Full grown tree (stage 5) - large canopy + trunk
        # The full tree sprite is a composite:
        # - Canopy/top: large area (48x48 typically) at top of sheet
        # - Trunk: narrow 16x32 below
        # For simplicity, extract a reasonable bounding box
        # Full tree canopy is typically 48x80 in the sprite sheet
        # Located at approximately the right portion of the sheet
        tree_w = min(48, sheet.width)
        tree_h = min(80, sheet.height)
        # The tree top is at (0, sheet.height - tree_h - 16) approximately
        # Actually, let's use a simpler approach: take the bottom-right area
        # for canopy. The layout varies by tree type.

        # Common layout: canopy at column 0, rows vary
        # We'll grab a generous portion from the middle of the sheet
        cx = 0
        cy = max(0, sheet.height - tree_h)
        return sheet.crop((cx, cy, cx + tree_w, cy + tree_h))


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


def get_grass_sprite(grass_sheet: Image.Image, grass_type: int) -> Image.Image:
    """Get a grass tuft sprite."""
    # Grass sheet has tufts arranged in rows by type
    # Each tuft is approximately 16x20, we'll grab 16x16
    x = 0
    y = 0
    if x + TILE > grass_sheet.width or y + TILE > grass_sheet.height:
        return _placeholder(TILE, TILE, (34, 139, 34, 150))
    return grass_sheet.crop((x, y, min(x + TILE, grass_sheet.width),
                            min(y + 20, grass_sheet.height)))


def _placeholder(w: int, h: int, color: tuple) -> Image.Image:
    """Create a solid-color placeholder sprite."""
    img = Image.new("RGBA", (w, h), color)
    return img
