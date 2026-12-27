"""Genera el icono 16x16 del Puerto de conexion (port.png).

Cobre mate como las tuberias: brida octogonal con cuatro tornillos y boca
oscura en el centro. Sin dependencias externas.
"""

import math
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes",
                   "textures", "item", "port.png")

CLEAR = (0, 0, 0, 0)
OUTLINE = (0x38, 0x24, 0x1A, 255)
SHADE = (0x7F, 0x4C, 0x34, 255)
BASE = (0xAC, 0x69, 0x43, 255)
LIGHT = (0xDA, 0xA0, 0x70, 255)
BOLT = (0xEE, 0xCB, 0x98, 255)
SOCKET_RIM = (0x4A, 0x33, 0x26, 255)
SOCKET = (0x2A, 0x2F, 0x3A, 255)
SOCKET_DEEP = (0x17, 0x1B, 0x24, 255)

BOLTS = {(3, 3), (12, 3), (3, 12), (12, 12)}


def in_plate(x, y):
    dx = x - 7.5
    dy = y - 7.5
    return max(abs(dx), abs(dy)) <= 6.6 and abs(dx) + abs(dy) <= 10.6


def build():
    grid = [[CLEAR for _ in range(16)] for _ in range(16)]
    for y in range(16):
        for x in range(16):
            if not in_plate(x, y):
                continue
            if any(not (0 <= x + ox < 16 and 0 <= y + oy < 16 and in_plate(x + ox, y + oy))
                   for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                grid[y][x] = OUTLINE
                continue
            if (x, y) in BOLTS:
                grid[y][x] = BOLT
                continue
            dx = x - 7.5
            dy = y - 7.5
            radius = math.hypot(dx, dy)
            if radius <= 1.6:
                grid[y][x] = SOCKET_DEEP
            elif radius <= 2.3:
                grid[y][x] = SOCKET
            elif radius <= 3.0:
                grid[y][x] = SOCKET_RIM
            elif dx + dy < -3.5:
                grid[y][x] = LIGHT
            elif dx + dy > 4.5:
                grid[y][x] = SHADE
            else:
                grid[y][x] = BASE
    return grid


def write_png(pixels):
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    raw = b"".join(b"\x00" + b"".join(bytes(px) for px in row) for row in pixels)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0)
    blob = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
    blob += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(OUT, "wb") as handle:
        handle.write(blob)


if __name__ == "__main__":
    grid = build()
    assert len(grid) == 16 and all(len(row) == 16 for row in grid), "debe ser 16x16"
    write_png(grid)
    print("LinePipes: icono port.png generado.")
