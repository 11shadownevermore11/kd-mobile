"""Build the offline overview from the app's existing OpenMapTiles data (requires Pillow)."""

import gzip
import json
from pathlib import Path

from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parents[1] / "app/src/main/assets/map"
ZOOM, TILE_SIZE = 12, 128
LAND = {"forest": "#c4dcc8", "wood": "#c4dcc8", "park": "#cde3d2",
        "grass": "#d5e8d2", "meadow": "#d5e8d2", "farmland": "#e6ead9",
        "residential": "#e7e4de", "industrial": "#dedfe8", "sand": "#f4e4c2"}
ROADS = {"motorway": "#d79543", "trunk": "#d79543", "primary": "#e3aa5c",
         "secondary": "#edc276", "tertiary": "#edcc8a",
         "minor": "#fbfaf6", "service": "#fbfaf6", "rail": "#9b9ca0"}


def varint(data, offset):
    number, shift = 0, 0
    while True:
        part = data[offset]
        offset += 1
        number |= (part & 127) << shift
        if part < 128:
            return number, offset
        shift += 7


def fields(data):
    offset = 0
    while offset < len(data):
        key, offset = varint(data, offset)
        wire = key & 7
        if wire == 0:
            value, offset = varint(data, offset)
        elif wire == 2:
            size, offset = varint(data, offset)
            value = data[offset:offset + size]
            offset += size
        elif wire in (1, 5):
            size = 8 if wire == 1 else 4
            value = data[offset:offset + size]
            offset += size
        else:
            raise ValueError(f"Unsupported protobuf wire type {wire}")
        yield key >> 3, value


def numbers(data):
    offset = 0
    while offset < len(data):
        value, offset = varint(data, offset)
        yield value


def geometry(data, extent):
    values = iter(numbers(data))
    x = y = 0
    points = []
    for command in values:
        kind, count = command & 7, command >> 3
        if kind == 7:
            continue
        for _ in range(count):
            dx, dy = next(values), next(values)
            x += (dx >> 1) ^ -(dx & 1)
            y += (dy >> 1) ^ -(dy & 1)
            if kind == 1 and points:
                yield points
                points = []
            points.append((round(x * TILE_SIZE / extent), round(y * TILE_SIZE / extent)))
    if points:
        yield points


def decode(data):
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    for field, payload in fields(data):
        if field != 3:
            continue
        name, extent = "", 4096
        features, keys, values = [], [], []
        for key, value in fields(payload):
            if key == 1:
                name = value.decode()
            elif key == 2:
                features.append(value)
            elif key == 3:
                keys.append(value.decode())
            elif key == 4:
                values.append(next((p.decode() for t, p in fields(value) if t == 1), ""))
            elif key == 5:
                extent = value
        if name not in {"landcover", "landuse", "park", "water", "waterway", "transportation"}:
            continue
        class_index = keys.index("class") if "class" in keys else -1
        for feature in features:
            values_by_field = dict(fields(feature))
            tags = iter(numbers(values_by_field.get(2, b"")))
            kind = next((values[v] for k, v in zip(tags, tags) if k == class_index), "")
            yield name, kind, values_by_field.get(3), list(geometry(values_by_field.get(4, b""), extent))


def draw_tile(path):
    tile = Image.new("RGB", (TILE_SIZE, TILE_SIZE), "#eef0e7")
    draw = ImageDraw.Draw(tile)
    for name, kind, geometry_type, paths in sorted(
        decode(path.read_bytes()),
        key=lambda f: ({"water": 2, "waterway": 3, "transportation": 4}.get(f[0], 1),
                       ["minor", "service", "rail", "tertiary", "secondary", "primary", "trunk", "motorway"].index(f[1])
                       if f[1] in ROADS else -1),
    ):
        if name == "water" or name == "park" or name in ("landcover", "landuse"):
            color = "#a9cfe9" if name == "water" else LAND.get(kind, LAND["park"] if name == "park" else None)
            if color and geometry_type == 3:
                for points in paths:
                    if len(points) > 2:
                        draw.polygon(points, fill=color)
        elif name == "waterway" or kind in ROADS:
            color = "#a2cde9" if name == "waterway" else ROADS[kind]
            for points in paths:
                if len(points) > 1:
                    draw.line(points, fill=color, width=2 if kind in ("primary", "trunk", "motorway") else 1)
    return tile


def main():
    paths = list((ASSETS / "tiles" / str(ZOOM)).glob("*/*.pbf"))
    coordinates = [(int(p.parent.name), int(p.stem), p) for p in paths]
    if not coordinates:
        raise RuntimeError("Missing overview vector tiles")
    x0, x1 = min(x for x, _, _ in coordinates), max(x for x, _, _ in coordinates)
    y0, y1 = min(y for _, y, _ in coordinates), max(y for _, y, _ in coordinates)
    overview = Image.new("RGB", ((x1 - x0 + 1) * TILE_SIZE, (y1 - y0 + 1) * TILE_SIZE), "#eef0e7")
    for x, y, tile in coordinates:
        overview.paste(draw_tile(tile), ((x - x0) * TILE_SIZE, (y - y0) * TILE_SIZE))
    overview.save(ASSETS / "overview.webp", quality=87, method=6)
    (ASSETS / "overview.json").write_text(json.dumps({
        "x": x0, "y": y0, "zoom": ZOOM, "tileSize": TILE_SIZE,
    }) + "\n")
    print(f"{len(paths)} tiles, {overview.width} × {overview.height} px")


if __name__ == "__main__":
    main()
