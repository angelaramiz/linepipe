"""Genera el icono 16x16 de la Llave de tuberia (pipe_wrench.png).

Cobre mate, como las tuberias: cabeza abierta arriba a la derecha y mango
en diagonal hacia abajo a la izquierda. Sin dependencias externas.
"""

import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes",
                   "textures", "item", "pipe_wrench.png")

# Silueta de la llave (16x16). '#' = cuerpo, '.' = transparente.
SILHOUETTE = [
    "................",
    ".........####...",
    "........####....",
    ".......###......",
    ".......##.....#.",
    ".......##....##.",
    ".......###...##.",
    ".......########.",
    "......########..",
    ".....####.##....",
    "....####........",
    "...####.........",
    "..####..........",
    ".####...........",
    ".####...........",
    "................",
]

# Misma paleta de cobre mate que las tuberias.
OUTLINE = (0x38, 0x24, 0x1A, 255)
SHADE = (0x7F, 0x4C, 0x34, 255)
BASE = (0xAC, 0x69, 0x43, 255)
LIGHT = (0xDA, 0xA0, 0x70, 255)
CLEAR = (0, 0, 0, 0)


def solid(x, y):
    return 0 <= x < 16 and 0 <= y < 16 and SILHOUETTE[y][x] == "#"


def build():
    grid = [[CLEAR for _ in range(16)] for _ in range(16)]
    for y in range(16):
        for x in range(16):
            if solid(x, y):
                if not solid(x, y - 1) or not solid(x - 1, y):
                    color = LIGHT
                elif not solid(x, y + 1) or not solid(x + 1, y):
                    color = SHADE
                else:
                    color = BASE
                grid[y][x] = color
            elif any(solid(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                grid[y][x] = OUTLINE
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
    write_png(build())
    print("LinePipes: icono pipe_wrench.png generado.")
