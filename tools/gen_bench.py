#!/usr/bin/env python3
"""Genera el arte 16x16 y los assets basicos de la Banca automatica (H9-F1).

Una sola banca, sin tiers. Pixel art propio: marco cobrizo, cuerpo de madera
oscura, cuadricula 3x3 en la tapa y boca de salida al frente; la variante
activa ilumina celulas y boca.
"""
import json
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
DATA = os.path.join(RES, "data", "linepipes")


def png(path, pixels):
    assert len(pixels) == 16 and all(len(row) == 16 for row in pixels)
    raw = b"".join(b"\x00" + b"".join(struct.pack("BBBB", *px) for px in row) for row in pixels)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    data = b"\x89PNG\r\n\x1a\n"
    data += chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress(raw, 9))
    data += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(data)


def rgba(hex_value, alpha=255):
    hex_value = hex_value.lstrip("#")
    return (int(hex_value[0:2], 16), int(hex_value[2:4], 16), int(hex_value[4:6], 16), alpha)


def side_pixels():
    wood = rgba("#5a4632")
    wood_dark = rgba("#3f3022")
    wood_light = rgba("#6e563c")
    copper = rgba("#b87333")
    copper_light = rgba("#d9954a")
    copper_dark = rgba("#7a4a1f")
    rivet = rgba("#f0d9a8")
    px = [[wood for _ in range(16)] for _ in range(16)]
    # tablones horizontales
    for y in range(16):
        for x in range(16):
            if y in (0, 1, 14, 15):
                px[y][x] = copper if y in (0, 15) else copper_light
            elif y in (5, 10):
                px[y][x] = wood_dark
            elif (x + y * 3) % 7 == 0:
                px[y][x] = wood_light
            elif (x * 5 + y) % 11 == 0:
                px[y][x] = wood_dark
    for x in (0, 15):
        for y in range(16):
            px[y][x] = copper_dark if y not in (0, 15) else copper_light
    for (x, y) in ((2, 2), (13, 2), (2, 13), (13, 13)):
        px[y][x] = rivet
        px[y][x - 1] = copper_dark
        px[y][x + 1 if x < 15 else x] = copper_dark
    return px


def front_pixels(active=False):
    px = [row[:] for row in side_pixels()]
    # marco metalico de la boca de salida
    for y in range(4, 12):
        for x in range(4, 12):
            px[y][x] = rgba("#7a4a1f")
    for y in range(5, 11):
        for x in range(5, 11):
            if active:
                glow = rgba("#ffd27a") if 6 <= x <= 9 and 6 <= y <= 9 else rgba("#ff9f43")
            else:
                glow = rgba("#1b1714") if 6 <= x <= 9 and 6 <= y <= 9 else rgba("#2b2621")
            px[y][x] = glow
    if active:
        for (x, y) in ((2, 3), (13, 3), (2, 12), (13, 12)):
            px[y][x] = rgba("#ffe6a8")
    return px


def top_pixels(active=False):
    wood_dark = rgba("#3a2a1a")
    copper = rgba("#ffcf6b") if active else rgba("#b87333")
    copper_light = rgba("#fff0b0") if active else rgba("#d9954a")
    copper_dark = rgba("#9a6a2a") if active else rgba("#7a4a1f")
    cell_a = rgba("#ffe08a") if active else rgba("#d9b77a")
    cell_b = rgba("#ffd166") if active else rgba("#c9a66b")
    line = rgba("#b06f1f") if active else rgba("#4a3020")
    px = [[wood_dark for _ in range(16)] for _ in range(16)]
    for y in range(16):
        for x in range(16):
            if x in (0, 15) or y in (0, 15):
                px[y][x] = copper
            elif x in (1, 14) or y in (1, 14):
                px[y][x] = copper_light if (x + y) % 2 == 0 else copper_dark
    for gy in range(3):
        for gx in range(3):
            x0 = 2 + gx * 4
            y0 = 2 + gy * 4
            for y in range(y0, y0 + 4):
                for x in range(x0, x0 + 4):
                    if y == y0 + 3 or x == x0 + 3:
                        px[y][x] = line
                    else:
                        px[y][x] = cell_a if (gx + gy) % 2 == 0 else cell_b
    if active:
        for (x, y) in ((2, 2), (13, 2), (2, 13), (13, 13)):
            px[y][x] = rgba("#7fe7d4")
    return px


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def main():
    tex = os.path.join(ASSETS, "textures", "block")
    png(os.path.join(tex, "auto_crafting_bench_side.png"), side_pixels())
    png(os.path.join(tex, "auto_crafting_bench_front.png"), front_pixels(False))
    png(os.path.join(tex, "auto_crafting_bench_front_active.png"), front_pixels(True))
    png(os.path.join(tex, "auto_crafting_bench_top.png"), top_pixels(False))
    png(os.path.join(tex, "auto_crafting_bench_top_active.png"), top_pixels(True))

    model_dir = os.path.join(ASSETS, "models", "block")
    write_json(os.path.join(model_dir, "auto_crafting_bench.json"), {
        "parent": "minecraft:block/cube",
        "textures": {
            "particle": "linepipes:block/auto_crafting_bench_side",
            "down": "linepipes:block/auto_crafting_bench_side",
            "up": "linepipes:block/auto_crafting_bench_top",
            "north": "linepipes:block/auto_crafting_bench_front",
            "south": "linepipes:block/auto_crafting_bench_side",
            "east": "linepipes:block/auto_crafting_bench_side",
            "west": "linepipes:block/auto_crafting_bench_side",
        },
    })
    write_json(os.path.join(model_dir, "auto_crafting_bench_active.json"), {
        "parent": "minecraft:block/cube",
        "textures": {
            "particle": "linepipes:block/auto_crafting_bench_side",
            "down": "linepipes:block/auto_crafting_bench_side",
            "up": "linepipes:block/auto_crafting_bench_top_active",
            "north": "linepipes:block/auto_crafting_bench_front_active",
            "south": "linepipes:block/auto_crafting_bench_side",
            "east": "linepipes:block/auto_crafting_bench_side",
            "west": "linepipes:block/auto_crafting_bench_side",
        },
    })
    write_json(os.path.join(ASSETS, "models", "item", "auto_crafting_bench.json"),
               {"parent": "linepipes:block/auto_crafting_bench"})

    variants = {}
    for facing, yrot in (("north", 0), ("east", 90), ("south", 180), ("west", 270)):
        for active in ("false", "true"):
            entry = {"model": "linepipes:block/auto_crafting_bench"
                               + ("_active" if active == "true" else "")}
            if yrot:
                entry["y"] = yrot
            variants[f"facing={facing},active={active}"] = entry
    write_json(os.path.join(ASSETS, "blockstates", "auto_crafting_bench.json"),
               {"variants": variants})

    write_json(os.path.join(DATA, "recipes", "auto_crafting_bench.json"), {
        "type": "minecraft:crafting_shaped",
        "pattern": [" I ", "ICI", " I "],
        "key": {
            "I": {"item": "minecraft:iron_ingot"},
            "C": {"item": "minecraft:crafting_table"},
        },
        "result": {"item": "linepipes:auto_crafting_bench", "count": 1},
    })
    write_json(os.path.join(DATA, "loot_tables", "blocks", "auto_crafting_bench.json"), {
        "type": "minecraft:block",
        "pools": [{
            "rolls": 1,
            "entries": [{"type": "minecraft:item", "name": "linepipes:auto_crafting_bench"}],
            "conditions": [{"condition": "minecraft:survives_explosion"}],
        }],
    })
    print("assets banca H9 generados")


if __name__ == "__main__":
    main()
