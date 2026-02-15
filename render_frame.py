#!/usr/bin/env python3
"""Sprite compositor -- renders a FarmState into a PNG frame."""

import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from parse_save import FarmState
from sprite_map import (
    get_crop_sprite, get_craftable_sprite, get_object_sprite,
    get_hoe_dirt_sprite, get_tree_sprite, get_building_sprite,
    get_resource_clump_sprite, get_grass_sprite, get_flooring_sprite,
    get_farmhouse_sprite, compute_fence_draw_sum, get_fence_sprite,
    get_gate_sprite, get_broken_greenhouse_sprite,
)
from farm_base import get_base, TILE, CANVAS_W, CANVAS_H

ASSETS_DIR = Path(__file__).parent / "assets"
TEXT_BAR_H = 40
FRAME_W = CANVAS_W
FRAME_H = CANVAS_H + TEXT_BAR_H


class SpriteSheetCache:
    """Lazily loads and caches sprite sheets."""

    def __init__(self):
        self._cache: dict[str, Image.Image] = {}

    def get(self, name: str) -> Image.Image | None:
        if name in self._cache:
            return self._cache[name]
        path = ASSETS_DIR / (name + ".png")
        if not path.exists():
            self._cache[name] = None
            return None
        img = Image.open(path).convert("RGBA")
        self._cache[name] = img
        return img


_sheets = SpriteSheetCache()


def _paste_alpha(canvas: Image.Image, sprite: Image.Image, x: int, y: int):
    """Paste sprite onto canvas using alpha compositing."""
    if sprite is None:
        return
    # Adjust for sprites taller than one tile (offset upward)
    paste_y = y - (sprite.height - TILE)
    # Clamp to canvas bounds
    if paste_y < 0:
        sprite = sprite.crop((0, -paste_y, sprite.width, sprite.height))
        paste_y = 0
    if x < 0:
        sprite = sprite.crop((-x, 0, sprite.width, sprite.height))
        x = 0
    if x + sprite.width > canvas.width:
        sprite = sprite.crop((0, 0, canvas.width - x, sprite.height))
    if paste_y + sprite.height > canvas.height:
        sprite = sprite.crop((0, 0, sprite.width, canvas.height - paste_y))
    if sprite.width <= 0 or sprite.height <= 0:
        return
    canvas.paste(sprite, (x, paste_y), sprite)


def render_frame(state: FarmState, frame_num: int) -> Image.Image:
    """Render a complete farm frame from a FarmState."""
    canvas = Image.new("RGBA", (FRAME_W, FRAME_H), (0, 0, 0, 255))

    # 1. Base terrain
    base = get_base(state.season)
    canvas.paste(base, (0, 0))

    # Get sprite sheets
    crops_sheet = _sheets.get("crops")
    craftables_sheet = _sheets.get("Craftables")
    objects_sheet = _sheets.get("springobjects")
    grass_sheet = _sheets.get("grass")

    hoe_dirt_name = {
        "spring": "hoeDirt", "summer": "hoeDirtDark",
        "fall": "hoeDirt", "winter": "hoeDirtSnow",
    }.get(state.season, "hoeDirt")
    hoe_dirt_sheet = _sheets.get(hoe_dirt_name)

    # 2. Flooring/paths
    flooring_sheet = _sheets.get("Flooring")
    for fl in state.flooring:
        px, py = fl.x * TILE, fl.y * TILE
        if flooring_sheet:
            sprite = get_flooring_sprite(flooring_sheet, fl.which_floor)
            canvas.paste(sprite, (px, py), sprite)
        else:
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([px, py, px + TILE - 1, py + TILE - 1],
                           fill=(160, 150, 140, 220))

    # 3. HoeDirt tiles (tilled soil) with adjacency tiling
    hoe_dirt_positions = {(hd.x, hd.y) for hd in state.hoe_dirt}
    for hd in state.hoe_dirt:
        px, py = hd.x * TILE, hd.y * TILE
        if hoe_dirt_sheet:
            mask = 0
            if (hd.x, hd.y - 1) in hoe_dirt_positions:
                mask |= 1  # North
            if (hd.x + 1, hd.y) in hoe_dirt_positions:
                mask |= 2  # East
            if (hd.x, hd.y + 1) in hoe_dirt_positions:
                mask |= 4  # South
            if (hd.x - 1, hd.y) in hoe_dirt_positions:
                mask |= 8  # West
            dirt = get_hoe_dirt_sprite(hoe_dirt_sheet, hd.is_watered, mask)
            canvas.paste(dirt, (px, py), dirt)
        else:
            color = (80, 50, 30, 200) if not hd.is_watered else (50, 30, 20, 200)
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([px, py, px + TILE - 1, py + TILE - 1], fill=color)

    # 4. Crops
    for hd in state.hoe_dirt:
        if hd.crop is None:
            continue
        c = hd.crop
        px, py = c.x * TILE, c.y * TILE
        if c.dead:
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([px, py, px + TILE - 1, py + TILE - 1],
                           fill=(80, 60, 40, 180))
            continue
        if crops_sheet:
            sprite = get_crop_sprite(crops_sheet, c.row_in_sprite_sheet, c.current_phase)
            _paste_alpha(canvas, sprite, px, py)

    # 5–10. Above-ground items, y-sorted so lower items draw on top of higher ones
    render_queue: list[tuple[int, callable]] = []  # (tile_y, render_fn)

    # Grass tufts
    for g in state.grass:
        if grass_sheet:
            sprite = get_grass_sprite(grass_sheet, g.grass_source_offset)
            if sprite:
                px, py = g.x * TILE, g.y * TILE
                render_queue.append((g.y, lambda s=sprite, x=px, y=py: _paste_alpha(canvas, s, x, y)))

    # Resource clumps
    for rc in state.resource_clumps:
        px, py = rc.x * TILE, rc.y * TILE
        if objects_sheet:
            sprite = get_resource_clump_sprite(
                objects_sheet, rc.parent_sheet_index, rc.width, rc.height
            )
            # Sort by bottom edge of clump
            sort_y = rc.y + rc.height - 1
            render_queue.append((sort_y, lambda s=sprite, x=px, y=py: canvas.paste(s, (x, y), s)))
        else:
            color = (101, 67, 33, 200) if rc.parent_sheet_index in (600, 602) else (128, 128, 128, 200)
            w, h = rc.width * TILE, rc.height * TILE
            sort_y = rc.y + rc.height - 1
            render_queue.append((sort_y, lambda c=color, x=px, y=py, ww=w, hh=h:
                ImageDraw.Draw(canvas).rectangle([x, y, x + ww - 1, y + hh - 1], fill=c)))

    # Fences
    fence_positions = {(f.x, f.y) for f in state.fences}
    fence_by_pos = {(f.x, f.y): f for f in state.fences}
    for f in state.fences:
        sheet = _sheets.get(f"fences/Fence{f.which_type}")
        if not sheet and f.is_gate:
            for nx, ny in [(f.x-1, f.y), (f.x+1, f.y), (f.x, f.y-1), (f.x, f.y+1)]:
                nb = fence_by_pos.get((nx, ny))
                if nb and not nb.is_gate:
                    sheet = _sheets.get(f"fences/Fence{nb.which_type}")
                    if sheet:
                        break
        if not sheet:
            continue
        draw_sum = compute_fence_draw_sum(f.x, f.y, fence_positions)
        if f.is_gate:
            sprite = get_gate_sprite(sheet, draw_sum)
        else:
            sprite = get_fence_sprite(sheet, draw_sum)
        if sprite:
            fx, fy = f.x * TILE, f.y * TILE
            render_queue.append((f.y, lambda s=sprite, x=fx, y=fy: _paste_alpha(canvas, s, x, y)))

    # Small objects (weeds, stones, placed items)
    for obj in state.objects:
        if objects_sheet:
            sprite = get_object_sprite(objects_sheet, obj.parent_sheet_index)
            if obj.flipped:
                sprite = sprite.transpose(Image.FLIP_LEFT_RIGHT)
            px, py = obj.x * TILE, obj.y * TILE
            render_queue.append((obj.y, lambda s=sprite, x=px, y=py: _paste_alpha(canvas, s, x, y)))

    # Big craftables (kegs, sprinklers, machines)
    for obj in state.big_craftables:
        if craftables_sheet:
            sprite = get_craftable_sprite(craftables_sheet, obj.parent_sheet_index)
            if obj.flipped:
                sprite = sprite.transpose(Image.FLIP_LEFT_RIGHT)
            px, py = obj.x * TILE, obj.y * TILE
            render_queue.append((obj.y, lambda s=sprite, x=px, y=py: _paste_alpha(canvas, s, x, y)))

    # Trees
    for t in state.trees:
        sprite = get_tree_sprite(t.tree_type, state.season, t.growth_stage, t.stump)
        if sprite:
            if t.flipped:
                sprite = sprite.transpose(Image.FLIP_LEFT_RIGHT)
            px = t.x * TILE - (sprite.width - TILE) // 2
            py = t.y * TILE
            render_queue.append((t.y, lambda s=sprite, x=px, y=py: _paste_alpha(canvas, s, x, y)))

    # Render all above-ground items sorted by y (lower y draws first, higher y draws on top)
    render_queue.sort(key=lambda item: item[0])
    for _, draw_fn in render_queue:
        draw_fn()

    # 11. Farmhouse (fixed map feature, not in save XML building list)
    farmhouse = get_farmhouse_sprite(state.house_upgrade_level)
    if farmhouse:
        canvas.paste(farmhouse, (930, 130), farmhouse)

    # 12. Buildings (+ broken greenhouse if not yet repaired)
    has_greenhouse = any(b.building_type == "Greenhouse" for b in state.buildings)
    if not has_greenhouse:
        # Render broken greenhouse at the standard farm position
        broken_gh = get_broken_greenhouse_sprite()
        if broken_gh:
            # Standard greenhouse: tile (25, 10), 7 wide x 6 tall
            # Bottom-align sprite to footprint bottom, same as other buildings
            gh_px = 25 * TILE
            gh_py = (10 + 6) * TILE - broken_gh.height
            canvas.paste(broken_gh, (gh_px, gh_py), broken_gh)

    for bld in state.buildings:
        sprite = get_building_sprite(bld.building_type, bld.width)
        if sprite:
            px = bld.x * TILE
            # Buildings are placed at their top-left tile, but the sprite
            # may be taller than the tile footprint (e.g. barn roof extends up).
            # Place so the bottom of the sprite aligns with bottom of footprint.
            py = (bld.y + bld.height) * TILE - sprite.height
            if py < 0:
                sprite = sprite.crop((0, -py, sprite.width, sprite.height))
                py = 0
            if px + sprite.width > CANVAS_W:
                sprite = sprite.crop((0, 0, CANVAS_W - px, sprite.height))
            if py + sprite.height > CANVAS_H:
                sprite = sprite.crop((0, 0, sprite.width, CANVAS_H - py))
            if sprite.width > 0 and sprite.height > 0:
                canvas.paste(sprite, (px, py), sprite)
        else:
            # Fallback colored rectangle
            px, py = bld.x * TILE, bld.y * TILE
            w, h = bld.width * TILE, bld.height * TILE
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([px, py, px + w - 1, py + h - 1],
                           fill=(180, 120, 80, 200),
                           outline=(100, 60, 30, 255))

    # 13. Text overlay
    _draw_text_bar(canvas, state, frame_num)

    return canvas


def _draw_text_bar(canvas: Image.Image, state: FarmState, frame_num: int):
    """Draw the day/season/year text bar at the bottom."""
    draw = ImageDraw.Draw(canvas)
    bar_y = CANVAS_H
    draw.rectangle([0, bar_y, FRAME_W - 1, FRAME_H - 1], fill=(20, 20, 20, 230))

    text = f"Day {state.day} of {state.season.capitalize()}, Year {state.year}"

    # Try to use a reasonable font
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    except (IOError, OSError):
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 22)
        except (IOError, OSError):
            font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = (FRAME_W - tw) // 2
    ty = bar_y + (TEXT_BAR_H - th) // 2
    draw.text((tx, ty), text, fill=(255, 255, 255, 255), font=font)
