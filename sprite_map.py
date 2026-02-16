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
        return None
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


# From decompiled HoeDirt.cs — neighbor bitmask: N=1, E=2, S=4, W=8
HOE_DIRT_DRAW_GUIDE = {
    0: 0, 1: 12, 2: 13, 3: 9, 4: 4, 5: 8,
    6: 1, 7: 5, 8: 15, 9: 11, 10: 14, 11: 10,
    12: 3, 13: 7, 14: 2, 15: 6,
}


def get_hoe_dirt_sprite(hoe_dirt_sheet: Image.Image, is_watered: bool,
                        neighbor_mask: int = 0) -> Image.Image:
    """Get an adjacency-connected tilled soil sprite.

    HoeDirt sheet has a 4x4 grid of 16x16 dry tiles (cols 0-3, rows 0-3)
    and a matching 4x4 grid of watered tiles offset +64px in X (cols 4-7).
    The drawGuide maps neighbor bitmask to a grid index (0-15).
    """
    idx = HOE_DIRT_DRAW_GUIDE.get(neighbor_mask & 0xF, 0)
    x = (idx % 4) * TILE
    y = (idx // 4) * TILE
    if x + TILE > hoe_dirt_sheet.width or y + TILE > hoe_dirt_sheet.height:
        return _placeholder(TILE, TILE, (139, 90, 43, 200))
    dirt = hoe_dirt_sheet.crop((x, y, x + TILE, y + TILE))
    if is_watered:
        wx = x + 64
        if wx + TILE <= hoe_dirt_sheet.width:
            watered = hoe_dirt_sheet.crop((wx, y, wx + TILE, y + TILE))
            dirt = dirt.copy()
            dirt.paste(watered, (0, 0), watered)
    return dirt


# ── Fence sprites ──────────────────────────────────────────────────────────

# From decompiled Fence.cs — draw sum: E=+100, W=+10, S=+500, N=+1000
FENCE_DRAW_GUIDE = {
    0: 5, 10: 9, 100: 10, 110: 7, 500: 5, 510: 2,
    600: 0, 610: 4, 1000: 3, 1010: 8, 1100: 6, 1110: 7,
    1500: 3, 1510: 2, 1600: 0, 1610: 4,
}


def compute_fence_draw_sum(x: int, y: int, fence_positions: set) -> int:
    """Compute the adjacency draw sum for a fence at (x, y)."""
    draw_sum = 0
    if (x + 1, y) in fence_positions:
        draw_sum += 100   # East
    if (x - 1, y) in fence_positions:
        draw_sum += 10    # West
    if (x, y + 1) in fence_positions:
        draw_sum += 500   # South
    if (x, y - 1) in fence_positions:
        draw_sum += 1000  # North
    return draw_sum


def get_fence_sprite(fence_sheet: Image.Image, draw_sum: int) -> Image.Image:
    """Get a 16x32 fence sprite from the fence sheet.

    Fence sheets are 48px wide (3 columns of 16px). Each piece is 16x32.
    The fenceDrawGuide maps draw_sum to a sprite index.
    """
    num = FENCE_DRAW_GUIDE.get(draw_sum, 5)  # 5 = isolated post fallback
    sheet_w = fence_sheet.width
    x = (num * 16) % sheet_w
    y = (num * 16) // sheet_w * 32
    if x + 16 > sheet_w or y + 32 > fence_sheet.height:
        return _placeholder(16, 32, (139, 119, 101, 200))
    return fence_sheet.crop((x, y, x + 16, y + 32))


def get_gate_sprite(fence_sheet: Image.Image, draw_sum: int) -> Image.Image:
    """Get a gate sprite from the fence sheet.

    Gates use hardcoded rects. We render the closed position.
    """
    if draw_sum == 110:
        # Horizontal gate (E+W neighbors)
        x, y, w, h = 0, 128, 24, 32
    elif draw_sum == 10:
        # West-facing gate
        x, y, w, h = 0, 192, 24, 48
    elif draw_sum == 100:
        # East-facing gate
        x, y, w, h = 0, 240, 24, 48
    else:
        # Fallback to regular fence piece
        return get_fence_sprite(fence_sheet, draw_sum)
    if x + w > fence_sheet.width or y + h > fence_sheet.height:
        return _placeholder(w, h, (139, 119, 101, 200))
    return fence_sheet.crop((x, y, x + w, y + h))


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


BUILDING_SOURCE_RECTS = {
    "Barn":         (0, 0, 112, 112),
    "Big Barn":     (0, 0, 112, 112),
    "Deluxe Barn":  (0, 0, 112, 112),
    "Coop":         (0, 0, 96, 112),
    "Big Coop":     (0, 0, 96, 112),
    "Deluxe Coop":  (0, 0, 96, 112),
}


def get_building_sprite(building_type: str, tiles_wide: int = 0) -> Image.Image | None:
    """Load a building PNG by type name.

    SDV building textures use this layout:
      - Left half: building visual (width = tilesWide * 16)
      - Right half: paint mask
      - Top half: primary state (or broken for Greenhouse)
      - Bottom half: secondary state (or repaired for Greenhouse)

    For most buildings we crop to (0, 0, tilesWide*16, height/2).
    The Greenhouse is special: the repaired sprite is in the bottom-left.
    Barns and Coops use known source rects to exclude animal door sprites.
    """
    path = ASSETS_DIR / "buildings" / (building_type + ".png")
    if not path.exists():
        for suffix in ["", "_PaintMask"]:
            alt = ASSETS_DIR / "buildings" / (building_type + suffix + ".png")
            if alt.exists():
                path = alt
                break
        else:
            return None
    img = Image.open(path).convert("RGBA")

    # Greenhouse: repaired sprite is in the bottom-left quadrant
    if building_type == "Greenhouse":
        half_h = img.height // 2
        return img.crop((0, half_h, 112, img.height))

    # Known building source rects (excludes animal door sprites at bottom)
    if building_type in BUILDING_SOURCE_RECTS:
        rect = BUILDING_SOURCE_RECTS[building_type]
        return img.crop(rect)

    # Other buildings: crop to left tilesWide*16, top half
    crop_w = tiles_wide * TILE if tiles_wide > 0 else img.width
    crop_h = img.height // 2 if img.height > 160 else img.height
    if crop_w < img.width or crop_h < img.height:
        img = img.crop((0, 0, min(crop_w, img.width), min(crop_h, img.height)))
    return img


BUILDING_DOOR_INFO = {
    "Barn":         "barn",
    "Big Barn":     "barn",
    "Deluxe Barn":  "barn",
    "Coop":         "coop",
    "Big Coop":     "coop",
    "Deluxe Coop":  "coop",
}


def get_animal_door_sprites(building_type: str, animal_door_x: int, animal_door_y: int,
                            door_open: bool, bld_tile_x: int, bld_tile_y: int
                            ) -> list[tuple[Image.Image, int, int]]:
    """Get animal door sprite pieces for a barn or coop.

    Returns a list of (sprite, pixel_x, pixel_y) tuples to paste onto the canvas.
    The door sprites come from the bottom 16px row of the building PNG (y=112),
    which is excluded from BUILDING_SOURCE_RECTS.

    Barn doors (bottom row has three 32x16 sprites):
      (0, 112)  — door panel (sliding planks)
      (32, 112) — top frame (dark interior with arch top)
      (64, 112) — bottom frame (dark interior with threshold)
      Open: frame sprites only. Closed: frame sprites then panel on top.
    Coop doors (bottom row has two 16x16 sprites):
      (0, 112)  — door panel (sliding planks)
      (16, 112) — door frame (surround with dark opening)
      Frame always drawn; panel drawn 4px right of frame when closed.
    """
    door_kind = BUILDING_DOOR_INFO.get(building_type)
    if door_kind is None or animal_door_x < 0:
        return []

    path = ASSETS_DIR / "buildings" / (building_type + ".png")
    if not path.exists():
        return []
    img = Image.open(path).convert("RGBA")
    if img.height < 128:
        return []

    # Absolute pixel position of the animal door tile
    door_px = (bld_tile_x + animal_door_x) * TILE
    door_py = (bld_tile_y + animal_door_y) * TILE

    results = []
    if door_kind == "barn":
        # Frame sprites (dark interior arch and threshold) — always drawn
        top_frame = img.crop((32, 112, 64, 128))
        bot_frame = img.crop((64, 112, 96, 128))
        results.append((top_frame, door_px, door_py - TILE))
        results.append((bot_frame, door_px, door_py))
        if not door_open:
            # Closed: panel drawn on top of frame sprites
            panel = img.crop((0, 112, 32, 128))
            results.append((panel, door_px, door_py))
            results.append((panel, door_px, door_py - TILE))
    elif door_kind == "coop":
        # Door frame always drawn at door tile
        front = img.crop((16, 112, 32, 128))
        results.append((front, door_px, door_py))
        if not door_open:
            # Closed: panel 4px right (16 game-px / 4x scale = 4 sprite-px)
            panel = img.crop((0, 112, 16, 128))
            results.append((panel, door_px + 4, door_py))

    return results


def get_broken_greenhouse_sprite() -> Image.Image | None:
    """Load the broken greenhouse sprite from the top-left of Greenhouse.png.

    Greenhouse.png layout (240x320):
      Top-left  (0,  0, 112, 160): Broken greenhouse
      Top-right (112, 0, 240, 160): Broken paint mask
      Bot-left  (0, 160, 112, 320): Repaired greenhouse
      Bot-right (112, 160, 240, 320): Repaired paint mask
    """
    path = ASSETS_DIR / "buildings" / "Greenhouse.png"
    if not path.exists():
        return None
    sheet = Image.open(path).convert("RGBA")
    half_h = sheet.height // 2
    return sheet.crop((0, 0, 112, half_h))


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


SEASON_INDEX = {"spring": 0, "summer": 1, "fall": 2, "winter": 3}


def get_bush_sprite(bushes_sheet: Image.Image, size: int, season: str,
                    tile_sheet_offset: int = 0) -> Image.Image | None:
    """Get a bush sprite from the bushes.png sprite sheet.

    Bush sprite sheet layout (from decompiled Bush.cs sourceRect):
      Season Y base = seasonIndex * 48  (3 rows of 16px per season)
      - Size 0 (small):  16x32 at (tileSheetOffset*64, seasonY)
      - Size 1 (medium): 32x32 at (tileSheetOffset*64, seasonY + 32)
      - Size 2 (large):  48x48 at (0, seasonY + 64)
    """
    season_idx = SEASON_INDEX.get(season, 0)
    season_y = season_idx * 48

    if size == 0 or size == 3:
        x = tile_sheet_offset * 64
        y = season_y
        w, h = 16, 32
    elif size == 1:
        x = tile_sheet_offset * 64
        y = season_y + 32
        w, h = 32, 32
    elif size == 2:
        x = 0
        y = season_y + 64
        w, h = 48, 48
    else:
        return None

    if x + w > bushes_sheet.width or y + h > bushes_sheet.height:
        return None

    return bushes_sheet.crop((x, y, x + w, y + h))


def _placeholder(w: int, h: int, color: tuple) -> Image.Image:
    """Create a solid-color placeholder sprite."""
    img = Image.new("RGBA", (w, h), color)
    return img
