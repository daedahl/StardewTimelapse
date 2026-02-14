#!/usr/bin/env python3
"""Standard Farm base map rendering (terrain, water, cliffs).

Uses seasonal background colors with hard-coded water tile positions
for the Standard Farm layout.
"""

import random
from PIL import Image, ImageDraw

TILE = 16
FARM_W = 80  # tiles
FARM_H = 65  # tiles
CANVAS_W = FARM_W * TILE  # 1280
CANVAS_H = FARM_H * TILE  # 1040

# Seasonal ground colors (approximate Stardew Valley palette)
SEASON_COLORS = {
    "spring": (124, 178, 80),
    "summer": (80, 150, 50),
    "fall":   (180, 140, 60),
    "winter": (220, 225, 235),
}

SEASON_ACCENT = {
    "spring": (110, 165, 70),
    "summer": (65, 135, 40),
    "fall":   (165, 125, 50),
    "winter": (200, 210, 220),
}

WATER_COLOR = (60, 100, 180)
CLIFF_COLOR = (110, 85, 65)

# Standard Farm water tile regions (approximate, in tile coords)
WATER_REGIONS = [
    (0, 55, 14, 65),    # Main pond (bottom-left)
    (70, 0, 80, 65),    # River (right side)
    (42, 52, 52, 58),   # Small pond
]

CLIFF_REGIONS = [
    (0, 0, 80, 2),      # Top edge
    (0, 0, 3, 20),      # Left edge upper
    (0, 62, 70, 65),    # Bottom edge
]

_NON_FARM_TILES: set[tuple[int, int]] | None = None


def _build_non_farm_set() -> set[tuple[int, int]]:
    tiles = set()
    for x1, y1, x2, y2 in WATER_REGIONS + CLIFF_REGIONS:
        for x in range(x1, x2):
            for y in range(y1, y2):
                tiles.add((x, y))
    return tiles


def get_non_farm_tiles() -> set[tuple[int, int]]:
    global _NON_FARM_TILES
    if _NON_FARM_TILES is None:
        _NON_FARM_TILES = _build_non_farm_set()
    return _NON_FARM_TILES


def render_base(season: str) -> Image.Image:
    """Render the base farm terrain for a given season."""
    ground = SEASON_COLORS.get(season, SEASON_COLORS["spring"])
    accent = SEASON_ACCENT.get(season, SEASON_ACCENT["spring"])

    img = Image.new("RGBA", (CANVAS_W, CANVAS_H), ground + (255,))
    draw = ImageDraw.Draw(img)

    # Paint water regions
    for x1, y1, x2, y2 in WATER_REGIONS:
        draw.rectangle(
            [x1 * TILE, y1 * TILE, min(x2 * TILE, CANVAS_W) - 1, min(y2 * TILE, CANVAS_H) - 1],
            fill=WATER_COLOR + (255,)
        )

    # Paint cliff regions
    for x1, y1, x2, y2 in CLIFF_REGIONS:
        draw.rectangle(
            [x1 * TILE, y1 * TILE, min(x2 * TILE, CANVAS_W) - 1, min(y2 * TILE, CANVAS_H) - 1],
            fill=CLIFF_COLOR + (255,)
        )

    # Add subtle tile-level variation with accent color
    non_farm = get_non_farm_tiles()
    rng = random.Random(42)  # deterministic
    for tx in range(FARM_W):
        for ty in range(FARM_H):
            if (tx, ty) in non_farm:
                continue
            if rng.random() < 0.3:
                px, py = tx * TILE, ty * TILE
                draw.rectangle([px, py, px + TILE - 1, py + TILE - 1],
                               fill=accent + (255,))

    return img


# Cache rendered bases per season
_BASE_CACHE: dict[str, Image.Image] = {}


def get_base(season: str) -> Image.Image:
    """Get (cached) base farm image for a season."""
    if season not in _BASE_CACHE:
        _BASE_CACHE[season] = render_base(season)
    return _BASE_CACHE[season].copy()
