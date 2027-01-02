#!/usr/bin/env python3
"""Genera los recursos de LinePipes H10 (compuertas, cables, terminal, controlador y autocrafter).

Uso: python3 tools/gen_h10.py [todos|f1|f3|f6|f7|f8]
Sin dependencias externas: PNG con zlib/struct y JSON con la libreria estandar.
"""
import json
import os
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
DATA = os.path.join(ROOT, "src", "main", "resources", "data", "linepipes")
LANG = os.path.join(ASSETS, "lang")

T = (0, 0, 0, 0)


def png(path, grid):
    raw = b""
    for row in grid:
        raw += b"\x00" + b"".join(bytes(px) for px in row)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    out = b"\x89PNG\r\n\x1a\n"
    out += chunk(b"IHDR", struct.pack(">IIBBBBB", len(grid[0]), len(grid), 8, 6, 0, 0, 0))
    out += chunk(b"IDAT", zlib.compress(raw, 9))
    out += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(out)


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def gate_icon(base, light, dark, accent):
    g = [[T for _ in range(16)] for _ in range(16)]
    for y in range(2, 14):
        for x in range(2, 14):
            edge = x in (2, 13) or y in (2, 13)
            inner = x in (3, 12) or y in (3, 12)
            if edge:
                g[y][x] = dark
            elif inner:
                g[y][x] = light if (x + y) % 7 == 0 else base
            else:
                g[y][x] = (48, 56, 70, 255)
    for x, y in ((4, 4), (11, 4), (4, 11), (11, 11)):
        g[y][x] = light
    # Gate symbol: two input dots, converging lines and a NOT bubble/output dot.
    for x in (5, 6, 7):
        g[6][x] = accent
        g[9][x] = accent
    for x in (8, 9):
        g[7][x] = accent
        g[8][x] = accent
    g[8][4] = accent
    g[8][5] = accent
    g[7][10] = accent
    g[8][11] = accent
    g[9][10] = accent
    g[6][11] = accent
    g[9][11] = accent
    return g


def gen_f1():
    tiers = {
        "copper": ((184, 115, 64, 255), (226, 168, 108, 255), (104, 60, 34, 255), (240, 90, 70, 255)),
        "iron": ((176, 184, 196, 255), (226, 232, 238, 255), (96, 104, 118, 255), (240, 90, 70, 255)),
        "gold": ((224, 178, 62, 255), (252, 224, 120, 255), (132, 96, 26, 255), (250, 80, 60, 255)),
        "netherite": ((90, 74, 92, 255), (140, 124, 148, 255), (44, 34, 46, 255), (255, 80, 70, 255)),
    }
    for tier, colors in tiers.items():
        png(os.path.join(ASSETS, "textures", "item", tier + "_gate.png"),
            gate_icon(*colors))
        write_json(os.path.join(ASSETS, "models", "item", tier + "_gate.json"), {
            "parent": "minecraft:item/generated",
            "textures": {"layer0": f"linepipes:item/{tier}_gate"},
        })
        ingot = {
            "copper": "minecraft:copper_ingot",
            "iron": "minecraft:iron_ingot",
            "gold": "minecraft:gold_ingot",
            "netherite": "minecraft:netherite_ingot",
        }[tier]
        write_json(os.path.join(DATA, "recipes", tier + "_gate.json"), {
            "type": "minecraft:crafting_shaped",
            "pattern": [" R ", "RGR", " I "],
            "key": {
                "R": {"item": "minecraft:redstone"},
                "G": {"item": "minecraft:glass"},
                "I": {"item": ingot},
            },
            "result": {"item": f"linepipes:{tier}_gate", "count": 1},
        })


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "todos"
    if part in ("f1", "todos"):
        gen_f1()
    print("gen_h10:", part, "listo")
