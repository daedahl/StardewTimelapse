# Future Work

Rendering features not yet implemented. Each section documents what exists in the save data, what's missing from the pipeline, and what would be needed.

## 1. Outdoor Farm Animals

**Save data:** `FarmAnimal` elements exist under `buildings/Building/indoors/location/Animals`. Each has:
- `Position` — pixel coordinates (X, Y)
- `type` — e.g. "Brown Chicken", "White Cow"
- `FacingDirection` — 0–3 (down, right, up, left)
- `homeLocation` — name of the location the animal belongs to
- `buildingTypeILiveIn` — "Coop", "Barn", etc.

**Current state:** No animal parsing in `parse_save.py`, no `AnimalData` dataclass, no rendering. 42 animal sprite XNBs exist in game content at `Content/Animals/` but are not extracted by `extract_assets.py`.

**What's needed:**
- Extract animal sprite sheets via `extract_assets.py`
- Add an `AnimalData` dataclass (type, position, facing direction)
- Parse `FarmAnimal` XML elements in `parse_save.py`
- Add sprite mappings in `sprite_map.py` for each animal type and facing direction
- Render animals in `render_frame.py` with y-sorted drawing order
- Determine inside vs. outside — only render animals whose position is on the farm map, not inside a building interior

## 2. Fruit Trees with Fruit

**Save data:** `FruitTree` terrain features exist alongside regular `Tree` entries. Each has:
- `treeType` — identifies the fruit tree variety
- `growthStage` — 0–4 (sapling to mature)
- `fruitsOnTree` — 0–3 fruit currently displayed
- `indexOfFruit` — sprite object index (635–637) for the fruit item
- `fruitSeason` — season the tree produces fruit
- `struckByLightningCountdown` — turns tree into coal tree temporarily

**Current state:** `FruitTree` type is silently skipped in `parse_save.py` — only `Tree` type is parsed. The `tree4_*.xnb` fruit tree sprite sheets are not extracted by `extract_assets.py`. Fruit item sprites exist in `springobjects.png` at indices 635–637 but aren't used for tree rendering.

**What's needed:**
- Extract `tree4_spring.png`, `tree4_summer.png`, `tree4_fall.png`, `tree4_winter.png` via `extract_assets.py`
- Add a `FruitTreeData` dataclass (tree type, growth stage, fruits on tree, fruit index, season, lightning state)
- Parse `FruitTree` XML elements in `parse_save.py`
- Render the tree base sprite from the `tree4` sheets in `render_frame.py`
- Composite fruit item sprites onto the tree canopy based on `fruitsOnTree` count

## 3. Weather Overlay Effects

**Save data:** Top-level booleans on the save element:
- `isRaining`, `isSnowing`, `isLightning`, `isDebrisWeather`
- `weatherForTomorrow` — numeric or string code depending on save version
- `locationWeather` — per-location weather dictionary

**Current state:** No weather parsing in `parse_save.py`, no weather fields in the `FarmState` dataclass. The rain sprite sheet at `Content/TileSheets/rain.xnb` is not extracted. No overlay compositing exists in the renderer.

**What's needed:**
- Extract `rain.xnb` and any other weather-related sprite sheets via `extract_assets.py`
- Add weather fields to `FarmState` (raining, snowing, lightning, debris)
- Parse weather booleans in `parse_save.py`
- Implement semi-transparent overlay compositing in `render_frame.py` for rain, snow, storm, and wind debris effects
- Consider tinting the frame (darker for rain/storms, bluish for snow) to match in-game atmosphere
