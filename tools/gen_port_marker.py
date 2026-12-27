"""Genera el icono 16x16 del Marcador de puerto (port_marker.png)."""

import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "textures", "item", "port_marker.png")

T = (0, 0, 0, 0)
COPPER = (184, 115, 64, 255)
COPPER_DARK = (107, 62, 36, 255)
COPPER_LIGHT = (224, 168, 110, 255)
RIVET = (240, 200, 140, 255)
SLATE = (42, 47, 58, 255)
GREEN = (127, 224, 138, 255)
AMBER = (242, 180, 92, 255)


def build():
    grid = [[T for _ in range(16)] for _ in range(16)]

    # Plate body: rounded 14x12 tag.
    for y in range(2, 14):
        for x in range(1, 15):
            if (x in (1, 14) and y in (2, 13)):
                continue
            edge = x in (1, 14) or y in (2, 13)
            inner = x in (2, 13) or y in (3, 12)
            if edge:
                grid[y][x] = COPPER_DARK
            elif inner:
                grid[y][x] = COPPER
            else:
                grid[y][x] = SLATE

    # Light top-left and rivets.
    grid[2][2] = COPPER_LIGHT
    grid[3][2] = COPPER_LIGHT
    grid[2][3] = COPPER_LIGHT
    for x, y in ((3, 4), (12, 4), (3, 11), (12, 11)):
        grid[y][x] = RIVET

    # Top arrow pointing right (input direction out of the block).
    for x in range(4, 10):
        grid[6][x] = GREEN
    grid[5][9] = GREEN
    grid[7][9] = GREEN
    grid[6][10] = GREEN

    # Bottom arrow pointing left (output direction into the block).
    for x in range(6, 11):
        grid[9][x] = AMBER
    grid[8][6] = AMBER
    grid[10][6] = AMBER
    grid[9][5] = AMBER

    return grid


def png(rel, pixels):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    raw = b"".join(b"\x00" + b"".join(bytes(px) for px in row) for row in pixels)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    height = len(pixels)
    width = len(pixels[0])
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    blob = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
    blob += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(blob)
    print("png   ", rel)


if __name__ == "__main__":
    grid = build()
    assert len(grid) == 16 and all(len(row) == 16 for row in grid), "debe ser 16x16"
    png("src/main/resources/assets/linepipes/textures/item/port_marker.png", grid)
