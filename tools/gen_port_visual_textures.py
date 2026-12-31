"""Genera las texturas 16x16 del puerto instalado y sus indicadores.

- port_collar.png: brida de cobre mate con cuatro tornillos.
- pipe_socket.png: extremo de cobre con boca oscura (inventario sin puerto).
- port_indicator_extract/insert/both/off.png: marco de color por modo con
  boca cuadrada negra hundida (borde interior en escalon y fondo negro), sin
  flechas; el modo se distingue por el color del marco (ambar=extraccion,
  azul=insercion, verde=ambos, gris=apagado) y por Jade.
Sin dependencias externas: escribe PNG RGBA con struct y zlib.
"""

import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "textures", "block")

CLEAR = (0, 0, 0, 0)
EDGE = (0x38, 0x24, 0x1A, 255)
SHADE = (0x7F, 0x4C, 0x34, 255)
SEAM = (0x8E, 0x57, 0x3A, 255)
BASE = (0xAC, 0x69, 0x43, 255)
LIGHT = (0xC0, 0x7D, 0x55, 255)
BOLT_HI = (0xEE, 0xCB, 0x98, 255)
BOLT_LO = (0x5A, 0x37, 0x25, 255)
SOCKET_RIM = (0x4A, 0x33, 0x26, 255)
SOCKET = (0x2A, 0x2F, 0x3A, 255)
DEEP = (0x17, 0x1B, 0x24, 255)

BAND_PALETTES = {
    "extract": {
        "edge": (0x3A, 0x25, 0x12, 255), "base": (0xE3, 0x9F, 0x3B, 255),
        "light": (0xFF, 0xCE, 0x7A, 255), "shade": (0x9A, 0x62, 0x1F, 255),
        "rim": (0x5C, 0x38, 0x14, 255), "mid": (0x2C, 0x1B, 0x09, 255),
        "hole": (0x04, 0x04, 0x05, 255),
    },
    "insert": {
        "edge": (0x12, 0x2C, 0x44, 255), "base": (0x3F, 0x8F, 0xC4, 255),
        "light": (0x8C, 0xD2, 0xF5, 255), "shade": (0x25, 0x5C, 0x88, 255),
        "rim": (0x1F, 0x4E, 0x73, 255), "mid": (0x0C, 0x24, 0x3A, 255),
        "hole": (0x03, 0x04, 0x06, 255),
    },
    "both": {
        "edge": (0x15, 0x34, 0x1D, 255), "base": (0x55, 0xA8, 0x63, 255),
        "light": (0x9B, 0xE0, 0xA3, 255), "shade": (0x31, 0x6B, 0x3C, 255),
        "rim": (0x2A, 0x5A, 0x33, 255), "mid": (0x12, 0x2E, 0x18, 255),
        "hole": (0x03, 0x05, 0x03, 255),
    },
    "off": {
        "edge": (0x22, 0x23, 0x25, 255), "base": (0x6D, 0x6F, 0x72, 255),
        "light": (0xA7, 0xAA, 0xAD, 255), "shade": (0x44, 0x46, 0x49, 255),
        "rim": (0x3A, 0x3C, 0x3F, 255), "mid": (0x1A, 0x1B, 0x1D, 255),
        "hole": (0x04, 0x04, 0x05, 255),
    },
}


def blank():
    return [[CLEAR for _ in range(16)] for _ in range(16)]


def plate(grid, base=BASE, light=LIGHT, shade=SHADE, edge=EDGE):
    for y in range(16):
        for x in range(16):
            color = base
            if x in (0, 15) or y in (0, 15):
                color = edge
            elif x == 1 or y == 1:
                color = light
            elif x == 14 or y == 14:
                color = shade
            grid[y][x] = color


def bolt(grid, x, y):
    grid[y][x] = BOLT_HI
    grid[y][x + 1] = BOLT_HI
    grid[y + 1][x] = BOLT_LO
    grid[y + 1][x + 1] = SHADE


def collar():
    grid = blank()
    plate(grid)
    for x, y in ((2, 2), (12, 2), (2, 12), (12, 12)):
        bolt(grid, x, y)
    # Anillo central de la brida, en cobre mas oscuro.
    for y in range(16):
        for x in range(16):
            dx = x - 7.5
            dy = y - 7.5
            d = dx * dx + dy * dy
            if 8.0 <= d <= 24.0:
                grid[y][x] = SEAM
            elif 4.0 <= d < 8.0:
                grid[y][x] = SHADE
    return grid


def socket():
    grid = blank()
    plate(grid)
    for x, y in ((2, 2), (12, 2), (2, 12), (12, 12)):
        bolt(grid, x, y)
    for y in range(16):
        for x in range(16):
            dx = x - 7.5
            dy = y - 7.5
            d = dx * dx + dy * dy
            if d <= 9.0:
                grid[y][x] = DEEP
            elif d <= 18.0:
                grid[y][x] = SOCKET
            elif d <= 28.0:
                grid[y][x] = SOCKET_RIM
    return grid


def indicator(mode):
    """Marco del color del modo y boca cuadrada negra hundida en el centro.

    La placa conserva el borde y el marco de color del modo (ambar para
    extraccion, azul para insercion, verde para ambos, gris para apagado).
    La flecha desaparece: en su lugar queda una boca de 10x10 px con esquinas
    en escalon, pared interior en dos tonos cada vez mas oscuros y fondo negro.
    """
    pal = BAND_PALETTES[mode]
    grid = blank()
    plate(grid, pal["base"], pal["light"], pal["shade"], pal["edge"])
    for y in range(3, 13):
        for x in range(3, 13):
            corner = x in (3, 12) and y in (3, 12)
            grid[y][x] = pal["shade"] if corner else pal["rim"]
    for y in range(4, 12):
        for x in range(4, 12):
            grid[y][x] = pal["mid"]
    for y in range(5, 11):
        for x in range(5, 11):
            grid[y][x] = pal["hole"]
    return grid


def write_png(name, grid):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name)
    raw = b"".join(b"\x00" + b"".join(bytes(px) for px in row) for row in grid)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0)
    blob = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
    blob += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(blob)


if __name__ == "__main__":
    textures = {
        "port_collar.png": collar(),
        "pipe_socket.png": socket(),
    }
    for mode in ("extract", "insert", "both", "off"):
        textures[f"port_indicator_{mode}.png"] = indicator(mode)
    for name, grid in textures.items():
        assert len(grid) == 16 and all(len(row) == 16 for row in grid), name
        write_png(name, grid)
    print("LinePipes: texturas del puerto instalado y sus indicadores generadas.")
