#!/usr/bin/env python3
"""Copy obstacle walls from a Gazebo world file into a scenario TOML file.

Every model in the world whose name starts with "wall" or "obstacle" is a
z-rotated box. Its outline in the x/y plane is written to the scenario as four
wall segments `[x1, y1, x2, y2]` under `[objects.walls] wall_vertices`.

Existing walls in the scenario are replaced. All other entries of the scenario
file are left untouched. The world file is only read.
"""

import math
import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

# File names, change these to use other files.
WORLD_FILE_NAME = 'frontier_test_scene_01.sdf'
SCENARIO_FILE_NAME = 'frontier_test_scene_01.toml'

WORLD_DIR = Path(__file__).resolve().parent.parent / 'models' / 'world'
SCENARIO_DIR = Path(__file__).resolve().parent / 'data'

MODEL_NAME_PREFIXES = ('wall', 'obstacle')
DECIMALS = 6


def _parse_floats(text: str, count: int) -> list[float]:
    values = [float(v) for v in text.split()]
    if len(values) != count:
        raise ValueError(f'Expected {count} numbers, got {text!r}.')
    return values


def _box_size(model: ET.Element) -> tuple[float, float]:
    """Return (size_x, size_y) of the first box geometry in the model."""
    size = model.find('.//box/size')
    if size is None or size.text is None:
        raise ValueError(f"Model '{model.get('name')}' has no box size.")
    size_x, size_y, _ = _parse_floats(size.text, 3)
    return size_x, size_y


def _box_outline(
    x: float, y: float, yaw: float, size_x: float, size_y: float
) -> list[list[float]]:
    """Four wall segments [x1, y1, x2, y2] outlining a rotated box."""
    half_x = size_x / 2.0
    half_y = size_y / 2.0
    cos_yaw = math.cos(yaw)
    sin_yaw = math.sin(yaw)

    corners = []
    for cx, cy in (
        (-half_x, -half_y),
        (half_x, -half_y),
        (half_x, half_y),
        (-half_x, half_y),
    ):
        corners.append(
            (
                x + cx * cos_yaw - cy * sin_yaw,
                y + cx * sin_yaw + cy * cos_yaw,
            )
        )

    walls = []
    for i, (x1, y1) in enumerate(corners):
        x2, y2 = corners[(i + 1) % 4]
        walls.append([x1, y1, x2, y2])
    return walls


def read_walls(world_path: Path) -> list[list[float]]:
    """Read all wall/obstacle boxes from the world and return their segments."""
    root = ET.parse(world_path).getroot()
    world = root.find('world')
    if world is None:
        raise ValueError(f'No <world> element found in {world_path}.')

    walls: list[list[float]] = []
    for model in world.findall('model'):
        name = model.get('name', '')
        if not name.startswith(MODEL_NAME_PREFIXES):
            continue

        pose = model.find('pose')
        if pose is None or pose.text is None:
            raise ValueError(f"Model '{name}' has no pose.")
        x, y, _, _, _, yaw = _parse_floats(pose.text, 6)
        size_x, size_y = _box_size(model)
        walls.extend(_box_outline(x, y, yaw, size_x, size_y))
    return walls


def _format_number(value: float) -> str:
    rounded = round(value, DECIMALS)
    if rounded == 0.0:
        rounded = 0.0  # avoid "-0.0"
    return repr(rounded)


def _format_walls_section(walls: list[list[float]]) -> str:
    rows = ', '.join(
        '[' + ', '.join(_format_number(v) for v in wall) + ']'
        for wall in walls
    )
    return f'[objects.walls]\nwall_vertices = [{rows}]\n'


def write_walls(scenario_path: Path, walls: list[list[float]]) -> None:
    """Replace the [objects.walls] section of the scenario with new walls."""
    text = scenario_path.read_text()

    # The section runs from its header up to the next table header or EOF.
    section = re.compile(
        r'^\[objects\.walls\][^\n]*\n(?:(?!\[)[^\n]*\n?)*', re.MULTILINE
    )
    text = section.sub('', text).rstrip('\n')
    if text:
        text += '\n\n'
    text += _format_walls_section(walls)

    # Make sure the old walls are really gone and nothing else changed, before
    # touching the file.
    try:
        old = tomllib.loads(scenario_path.read_text())
        new = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(
            f'Could not replace walls in {scenario_path}. Walls must be '
            f'defined in a [objects.walls] section: {exc}'
        ) from exc
    expected_walls = [[round(v, DECIMALS) for v in wall] for wall in walls]
    if new.get('objects', {}).get('walls') != {'wall_vertices': expected_walls}:
        raise ValueError(f'Unexpected wall entries left in {scenario_path}.')
    old.get('objects', {}).pop('walls', None)
    new['objects'].pop('walls')
    if not new['objects']:
        del new['objects']
    if not old.get('objects', True):
        del old['objects']
    if old != new:
        raise ValueError(f'Other entries would change in {scenario_path}.')

    scenario_path.write_text(text)


def main() -> None:
    world_path = WORLD_DIR / WORLD_FILE_NAME
    scenario_path = SCENARIO_DIR / SCENARIO_FILE_NAME

    walls = read_walls(world_path)
    write_walls(scenario_path, walls)
    print(
        f'Wrote {len(walls)} walls from {world_path.name} '
        f'to {scenario_path}.'
    )


if __name__ == '__main__':
    main()
