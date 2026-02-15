#!/usr/bin/env python3
"""XML parser -- extracts farm state from Stardew Valley save XML."""

from dataclasses import dataclass, field
from lxml import etree


@dataclass
class TreeData:
    x: int
    y: int
    tree_type: int
    growth_stage: int
    stump: bool
    tapped: bool
    flipped: bool


@dataclass
class CropData:
    x: int
    y: int
    is_watered: bool
    row_in_sprite_sheet: int
    current_phase: int
    dead: bool
    full_grown: bool
    raised_seeds: bool
    flip: bool


@dataclass
class HoeDirtData:
    x: int
    y: int
    is_watered: bool
    crop: CropData | None


@dataclass
class ObjectData:
    x: int
    y: int
    name: str
    parent_sheet_index: int
    big_craftable: bool
    flipped: bool


@dataclass
class FenceData:
    x: int
    y: int
    which_type: int  # 1=wood, 2=stone, 3=iron, 5=hardwood
    is_gate: bool


@dataclass
class BuildingData:
    x: int
    y: int
    width: int
    height: int
    building_type: str
    animal_door_x: int = -1
    animal_door_y: int = -1
    animal_door_open: bool = False


@dataclass
class ResourceClumpData:
    x: int
    y: int
    width: int
    height: int
    parent_sheet_index: int


@dataclass
class GrassData:
    x: int
    y: int
    grass_type: int
    num_weeds: int
    grass_source_offset: int = 0


@dataclass
class FlooringData:
    x: int
    y: int
    which_floor: int


@dataclass
class BushData:
    x: int
    y: int
    size: int               # 0=small, 1=medium, 2=large
    tile_sheet_offset: int  # 0 or 1 (sprite variant)
    flipped: bool
    override_season: int    # -1 = use current season, 0-3 = spring/summer/fall/winter


@dataclass
class FarmState:
    season: str
    day: int
    year: int
    trees: list[TreeData] = field(default_factory=list)
    hoe_dirt: list[HoeDirtData] = field(default_factory=list)
    objects: list[ObjectData] = field(default_factory=list)
    fences: list[FenceData] = field(default_factory=list)
    big_craftables: list[ObjectData] = field(default_factory=list)
    buildings: list[BuildingData] = field(default_factory=list)
    resource_clumps: list[ResourceClumpData] = field(default_factory=list)
    grass: list[GrassData] = field(default_factory=list)
    flooring: list[FlooringData] = field(default_factory=list)
    bushes: list[BushData] = field(default_factory=list)
    house_upgrade_level: int = 0


NS = {"xsi": "http://www.w3.org/2001/XMLSchema-instance"}


def _int(el, tag, default=0):
    node = el.find(tag)
    if node is not None and node.text:
        return int(node.text)
    return default


def _bool(el, tag, default=False):
    node = el.find(tag)
    if node is not None and node.text:
        return node.text.lower() == "true"
    return default


def _text(el, tag, default=""):
    node = el.find(tag)
    if node is not None and node.text:
        return node.text
    return default


def parse_save(xml_bytes: bytes) -> FarmState:
    tree = etree.fromstring(xml_bytes)

    # Season, day, year
    season = _text(tree, "currentSeason", "spring")
    day = _int(tree, "dayOfMonth", 1)
    year = _int(tree, "year", 1)

    # If these fail, try the saveGame-level fields
    if day == 0:
        day = _int(tree, "dayOfMonthForSaveGame", 1)
    if year == 0:
        year = _int(tree, "yearForSaveGame", 1)

    # Find the Farm location
    farms = tree.xpath('.//GameLocation[@xsi:type="Farm"]', namespaces=NS)
    if not farms:
        return FarmState(season=season, day=day, year=year)
    farm = farms[0]

    house_upgrade_level = _int(tree, "houseUpgradeLevel", 0)

    state = FarmState(season=season, day=day, year=year,
                      house_upgrade_level=house_upgrade_level)

    # Parse objects (small objects + big craftables + fences)
    for item in farm.findall("./objects/item"):
        key = item.find("key/Vector2")
        obj = item.find("value/Object")
        if key is None or obj is None:
            continue

        x = int(float(key.findtext("X", "0")))
        y = int(float(key.findtext("Y", "0")))

        # Fences have xsi:type="Fence" on the Object element
        xsi_type = obj.get("{http://www.w3.org/2001/XMLSchema-instance}type", "")
        if xsi_type == "Fence":
            state.fences.append(FenceData(
                x=x, y=y,
                which_type=_int(obj, "whichType", 1),
                is_gate=_bool(obj, "isGate"),
            ))
            continue

        name = _text(obj, "name", "")
        psi = _int(obj, "parentSheetIndex")
        big = _bool(obj, "bigCraftable")
        flipped = _bool(obj, "flipped")

        od = ObjectData(x=x, y=y, name=name, parent_sheet_index=psi,
                        big_craftable=big, flipped=flipped)
        if big:
            state.big_craftables.append(od)
        else:
            state.objects.append(od)

    # Parse terrain features
    for item in farm.findall("./terrainFeatures/item"):
        key = item.find("key/Vector2")
        tf = item.find("value/TerrainFeature")
        if key is None or tf is None:
            continue

        x = int(float(key.findtext("X", "0")))
        y = int(float(key.findtext("Y", "0")))
        tf_type = tf.get("{http://www.w3.org/2001/XMLSchema-instance}type", "")

        if tf_type == "Tree":
            state.trees.append(TreeData(
                x=x, y=y,
                tree_type=_int(tf, "treeType", 1),
                growth_stage=_int(tf, "growthStage"),
                stump=_bool(tf, "stump"),
                tapped=_bool(tf, "tapped"),
                flipped=_bool(tf, "flipped"),
            ))
        elif tf_type == "HoeDirt":
            is_watered = _int(tf, "state") == 1
            crop_el = tf.find("crop")
            crop = None
            if crop_el is not None and crop_el.findtext("rowInSpriteSheet") is not None:
                crop = CropData(
                    x=x, y=y,
                    is_watered=is_watered,
                    row_in_sprite_sheet=_int(crop_el, "rowInSpriteSheet"),
                    current_phase=_int(crop_el, "currentPhase"),
                    dead=_bool(crop_el, "dead"),
                    full_grown=_bool(crop_el, "fullGrown"),
                    raised_seeds=_bool(crop_el, "raisedSeeds"),
                    flip=_bool(crop_el, "flip"),
                )
            state.hoe_dirt.append(HoeDirtData(
                x=x, y=y, is_watered=is_watered, crop=crop
            ))
        elif tf_type == "Grass":
            state.grass.append(GrassData(
                x=x, y=y,
                grass_type=_int(tf, "grassType", 1),
                num_weeds=_int(tf, "numberOfWeeds", 4),
                grass_source_offset=_int(tf, "grassSourceOffset", 0),
            ))
        elif tf_type == "Flooring":
            state.flooring.append(FlooringData(
                x=x, y=y,
                which_floor=_int(tf, "whichFloor"),
            ))

    # Parse buildings
    for bld in farm.findall("./buildings/Building"):
        animal_door = bld.find("animalDoor")
        state.buildings.append(BuildingData(
            x=_int(bld, "tileX"),
            y=_int(bld, "tileY"),
            width=_int(bld, "tilesWide"),
            height=_int(bld, "tilesHigh"),
            building_type=_text(bld, "buildingType", ""),
            animal_door_x=int(float(animal_door.findtext("X", "-1"))) if animal_door is not None else -1,
            animal_door_y=int(float(animal_door.findtext("Y", "-1"))) if animal_door is not None else -1,
            animal_door_open=_bool(bld, "animalDoorOpen"),
        ))

    # Parse resource clumps
    for rc in farm.findall("./resourceClumps/ResourceClump"):
        tile = rc.find("tile")
        if tile is None:
            continue
        state.resource_clumps.append(ResourceClumpData(
            x=int(float(tile.findtext("X", "0"))),
            y=int(float(tile.findtext("Y", "0"))),
            width=_int(rc, "width", 2),
            height=_int(rc, "height", 2),
            parent_sheet_index=_int(rc, "parentSheetIndex"),
        ))

    # Parse large terrain features (bushes)
    for ltf in farm.findall("./largeTerrainFeatures/LargeTerrainFeature"):
        pos = ltf.find("tilePosition")
        if pos is None:
            continue
        state.bushes.append(BushData(
            x=int(float(pos.findtext("X", "0"))),
            y=int(float(pos.findtext("Y", "0"))),
            size=_int(ltf, "size", 0),
            tile_sheet_offset=_int(ltf, "tileSheetOffset", 0),
            flipped=_bool(ltf, "flipped"),
            override_season=_int(ltf, "overrideSeason", -1),
        ))

    return state
