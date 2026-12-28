"""Genera texturas, modelos, blockstates, loot tables y recetas de los tiers 0.7.0.

Cobre conserva sus texturas y modelos originales (compatibilidad visual).
Hierro (plateado/acero), oro (dorado) y diamante (cian/turquesa) usan la misma
geometria de placas, tuercas y flechas que el cobre, cambiando la paleta para
que cada tier se distinga a simple vista. Tambien genera los collares de puerto
por tier, las bocas de inventario por tier y los iconos de los 3 puertos nuevos.
Sin dependencias externas.
"""

import json
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
MOD = "linepipes"

CLEAR = (0, 0, 0, 0, 0)

PALETTES = {
    "iron": {
        "edge": (0x2B, 0x2F, 0x36), "shade": (0x6E, 0x76, 0x82),
        "seam": (0x86, 0x8F, 0x9C), "base": (0xB4, 0xBD, 0xC9),
        "light": (0xD9, 0xE1, 0xEB), "outline": (0x3A, 0x40, 0x49),
        "nut": (0x93, 0x9C, 0xA9), "nutHi": (0xEE, 0xF3, 0xF9),
        "nutLo": (0x55, 0x5C, 0x67), "arrow": (0xFF, 0xFF, 0xFF),
    },
    "gold": {
        "edge": (0x4A, 0x33, 0x08), "shade": (0xA6, 0x78, 0x1F),
        "seam": (0xC2, 0x92, 0x2A), "base": (0xE0, 0xB2, 0x3E),
        "light": (0xF7, 0xD3, 0x6A), "outline": (0x5A, 0x3F, 0x0B),
        "nut": (0xC9, 0x9A, 0x30), "nutHi": (0xFF, 0xEE, 0xA8),
        "nutLo": (0x7A, 0x58, 0x14), "arrow": (0xFF, 0xF6, 0xD0),
    },
    "diamond": {
        "edge": (0x0B, 0x3B, 0x45), "shade": (0x1F, 0x7F, 0x8F),
        "seam": (0x2E, 0x9F, 0xAE), "base": (0x4F, 0xC8, 0xD4),
        "light": (0xA8, 0xF0, 0xF5), "outline": (0x0E, 0x4A, 0x55),
        "nut": (0x3A, 0xAE, 0xBC), "nutHi": (0xE0, 0xFF, 0xFF),
        "nutLo": (0x16, 0x5F, 0x6B), "arrow": (0xFF, 0xFF, 0xFF),
    },
}

SIDES = ("down", "up", "north", "south", "west", "east")
SIDE_ROTATIONS = {
    "north": {"up": 0, "down": 180, "east": 90, "west": 270},
    "south": {"up": 180, "down": 0, "east": 270, "west": 90},
    "east": {"up": 90, "down": 90, "north": 270, "south": 90},
    "west": {"up": 270, "down": 270, "north": 90, "south": 270},
    "up": {"north": 0, "south": 0, "east": 0, "west": 0},
    "down": {"north": 180, "south": 180, "east": 180, "west": 180},
}


def rgba(color):
    return color if len(color) == 4 else (*color, 255)


def blank():
    return [[CLEAR for _ in range(16)] for _ in range(16)]


def put(px, x, y, color):
    if 0 <= x < 16 and 0 <= y < 16:
        px[y][x] = rgba(color)


def fill(px, x0, y0, x1, y1, color):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            put(px, x, y, color)


def outline(px, x0, y0, x1, y1, color):
    for x in range(x0, x1 + 1):
        put(px, x, y0, color)
        put(px, x, y1, color)
    for y in range(y0, y1 + 1):
        put(px, x0, y, color)
        put(px, x1, y, color)


def plate(px, pal):
    fill(px, 0, 0, 15, 15, pal["base"])
    outline(px, 0, 0, 15, 15, pal["edge"])
    fill(px, 1, 1, 14, 1, pal["light"])
    fill(px, 1, 1, 1, 14, pal["light"])
    fill(px, 1, 14, 14, 14, pal["shade"])
    fill(px, 14, 1, 14, 14, pal["shade"])


def nut(px, x, y, pal):
    put(px, x, y, pal["nutHi"])
    put(px, x + 1, y, pal["nut"])
    put(px, x, y + 1, pal["nut"])
    put(px, x + 1, y + 1, pal["nutLo"])


def corner_nuts(px, pal):
    for x, y in ((2, 2), (12, 2), (2, 12), (12, 12)):
        nut(px, x, y, pal)


def core(pal):
    px = blank()
    plate(px, pal)
    fill(px, 7, 2, 7, 13, pal["shade"])
    fill(px, 8, 2, 8, 13, pal["light"])
    fill(px, 2, 7, 13, 7, pal["shade"])
    fill(px, 2, 8, 13, 8, pal["light"])
    corner_nuts(px, pal)
    fill(px, 6, 5, 9, 10, pal["outline"])
    fill(px, 5, 6, 10, 9, pal["outline"])
    fill(px, 6, 6, 9, 9, pal["light"])
    fill(px, 6, 6, 9, 6, pal["nutHi"])
    fill(px, 6, 6, 6, 9, pal["nutHi"])
    fill(px, 9, 7, 9, 9, pal["shade"])
    fill(px, 7, 9, 8, 9, pal["shade"])
    fill(px, 7, 7, 8, 8, pal["outline"])
    return px


def arm(pal):
    px = blank()
    plate(px, pal)
    fill(px, 4, 2, 4, 13, pal["seam"])
    fill(px, 11, 2, 11, 13, pal["seam"])
    for x0 in (2, 12):
        nut(px, x0, 3, pal)
        nut(px, x0, 11, pal)
    # Same legible arrow geometry as copper, in the tier arrow colour.
    fill(px, 7, 2, 8, 2, pal["outline"])
    put(px, 6, 3, pal["outline"])
    fill(px, 7, 3, 8, 3, pal["arrow"])
    put(px, 9, 3, pal["outline"])
    for y in (4, 5):
        put(px, 5, y, pal["outline"])
        fill(px, 6, y, 9, y, pal["arrow"])
        put(px, 10, y, pal["outline"])
    put(px, 6, 6, pal["outline"])
    fill(px, 7, 6, 8, 6, pal["arrow"])
    put(px, 9, 6, pal["outline"])
    fill(px, 6, 7, 6, 12, pal["outline"])
    fill(px, 7, 7, 8, 12, pal["arrow"])
    fill(px, 9, 7, 9, 12, pal["outline"])
    fill(px, 6, 13, 9, 13, pal["outline"])
    return px


def cap(pal):
    px = blank()
    plate(px, pal)
    corner_nuts(px, pal)
    for y in range(16):
        for x in range(16):
            dx = x - 7.5
            dy = y - 7.5
            d2 = dx * dx + dy * dy
            if d2 <= 4.5:
                put(px, x, y, pal["outline"])
            elif d2 <= 12.5:
                put(px, x, y, pal["seam"])
            elif d2 <= 20.5:
                put(px, x, y, pal["nutHi"] if dx + dy <= 0 else pal["light"])
            elif d2 <= 30.5:
                put(px, x, y, pal["outline"])
    return px


def socket(pal):
    px = blank()
    plate(px, pal)
    for x, y in ((2, 2), (12, 2), (2, 12), (12, 12)):
        nut(px, x, y, pal)
    for y in range(16):
        for x in range(16):
            dx = x - 7.5
            dy = y - 7.5
            d2 = dx * dx + dy * dy
            if d2 <= 9.0:
                put(px, x, y, (0x17, 0x1B, 0x24))
            elif d2 <= 18.0:
                put(px, x, y, (0x2A, 0x2F, 0x3A))
            elif d2 <= 28.0:
                put(px, x, y, pal["seam"])
    return px


def collar(pal):
    px = blank()
    plate(px, pal)
    for x, y in ((2, 2), (12, 2), (2, 12), (12, 12)):
        put(px, x, y, pal["nutHi"])
        put(px, x + 1, y, pal["nutHi"])
        put(px, x, y + 1, pal["nutLo"])
        put(px, x + 1, y + 1, pal["shade"])
    for y in range(16):
        for x in range(16):
            dx = x - 7.5
            dy = y - 7.5
            d2 = dx * dx + dy * dy
            if 8.0 <= d2 <= 24.0:
                put(px, x, y, pal["seam"])
            elif 4.0 <= d2 < 8.0:
                put(px, x, y, pal["shade"])
    return px


def port_icon(pal):
    import math
    px = blank()
    bolts = {(3, 3), (12, 3), (3, 12), (12, 12)}

    def in_plate(x, y):
        dx = x - 7.5
        dy = y - 7.5
        return max(abs(dx), abs(dy)) <= 6.6 and abs(dx) + abs(dy) <= 10.6

    for y in range(16):
        for x in range(16):
            if not in_plate(x, y):
                continue
            if any(not (0 <= x + ox < 16 and 0 <= y + oy < 16 and in_plate(x + ox, y + oy))
                   for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                put(px, x, y, pal["outline"])
                continue
            if (x, y) in bolts:
                put(px, x, y, pal["nutHi"])
                continue
            dx = x - 7.5
            dy = y - 7.5
            radius = math.hypot(dx, dy)
            if radius <= 1.6:
                put(px, x, y, (0x17, 0x1B, 0x24))
            elif radius <= 2.3:
                put(px, x, y, (0x2A, 0x2F, 0x3A))
            elif radius <= 3.0:
                put(px, x, y, pal["seam"])
            elif dx + dy < -3.5:
                put(px, x, y, pal["light"])
            elif dx + dy > 4.5:
                put(px, x, y, pal["shade"])
            else:
                put(px, x, y, pal["base"])
    return px


def write_png(path, grid):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    raw = b"".join(b"\x00" + b"".join(bytes(px) for px in row) for row in grid)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0)
    blob = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
    blob += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(blob)


def write_json(rel, data):
    path = os.path.join(RES, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def full_face(texture, rotation=None):
    face = {"texture": texture, "uv": [0, 0, 16, 16]}
    if rotation is not None:
        face["rotation"] = rotation
    return face


def arm_model(prefix, box_from, box_to, rotations):
    faces = {
        side: full_face("#side", rotations[side]) if side in rotations else full_face("#cap")
        for side in SIDES
    }
    return {
        "parent": "block/block",
        "textures": {
            "particle": f"{MOD}:block/{prefix}pipe_arm",
            "side": f"{MOD}:block/{prefix}pipe_arm",
            "cap": f"{MOD}:block/{prefix}pipe_cap",
        },
        "elements": [{"from": list(box_from), "to": list(box_to), "faces": faces}],
    }


def write_tier_models(prefix, pipe_id):
    core_model = {
        "parent": "block/block",
        "textures": {
            "particle": f"{MOD}:block/{prefix}pipe_core",
            "part": f"{MOD}:block/{prefix}pipe_core",
        },
        "elements": [{
            "from": [5, 5, 5],
            "to": [11, 11, 11],
            "faces": {side: full_face("#part") for side in SIDES},
        }],
    }
    write_json(f"assets/{MOD}/models/block/{prefix}line_pipe_core.json", core_model)
    write_json(f"assets/{MOD}/models/item/{pipe_id}.json",
               {"parent": f"{MOD}:block/{prefix}line_pipe_core"})

    arms = {
        "north": ((5, 5, 0), (11, 11, 5)),
        "south": ((5, 5, 11), (11, 11, 16)),
        "west": ((0, 5, 5), (5, 11, 11)),
        "east": ((11, 5, 5), (16, 11, 11)),
        "down": ((5, 0, 5), (11, 5, 11)),
        "up": ((5, 5, 16), (11, 16, 11)),
    }
    # Keep the same up arm box as copper (5,11,5)-(11,16,11).
    arms["up"] = ((5, 11, 5), (11, 16, 11))
    multipart = [{"apply": {"model": f"{MOD}:block/{prefix}line_pipe_core"}}]
    for name, (box_from, box_to) in arms.items():
        out_rot = SIDE_ROTATIONS[name]
        in_rot = {side: (deg + 180) % 360 for side, deg in out_rot.items()}
        write_json(f"assets/{MOD}/models/block/{prefix}line_pipe_arm_{name}.json",
                   arm_model(prefix, box_from, box_to, out_rot))
        write_json(f"assets/{MOD}/models/block/{prefix}line_pipe_arm_{name}_in.json",
                   arm_model(prefix, box_from, box_to, in_rot))
        for state, suffix in (("out", ""), ("in", "_in")):
            multipart.append({
                "when": {name: True, f"{name}_arrow": state},
                "apply": {"model": f"{MOD}:block/{prefix}line_pipe_arm_{name}{suffix}"},
            })
    write_json(f"assets/{MOD}/blockstates/{pipe_id}.json", {"multipart": multipart})

    write_json(f"data/{MOD}/loot_tables/blocks/{pipe_id}.json", {
        "type": "minecraft:block",
        "pools": [{
            "rolls": 1,
            "entries": [{"type": "minecraft:item", "name": f"{MOD}:{pipe_id}"}],
            "conditions": [{"condition": "minecraft:survives_explosion"}],
        }],
    })


def shaped_recipe(pattern, key, result, count):
    return {
        "type": "minecraft:crafting_shaped",
        "pattern": pattern,
        "key": {name: {"item": item} for name, item in key.items()},
        "result": {"item": result, "count": count},
    }


def generate():
    written = []
    for tier in ("iron", "gold", "diamond"):
        pal = PALETTES[tier]
        tex = os.path.join(ASSETS, "textures")
        for name, grid_fn in (
            (f"block/{tier}_pipe_core", core),
            (f"block/{tier}_pipe_arm", arm),
            (f"block/{tier}_pipe_cap", cap),
            (f"block/{tier}_pipe_socket", socket),
            (f"block/{tier}_port_collar", collar),
            (f"item/{tier}_port", port_icon),
        ):
            write_png(os.path.join(tex, name + ".png"), grid_fn(pal))
            written.append(name)

        prefix = f"{tier}_"
        pipe_id = f"{tier}_line_pipe"
        port_id = f"{tier}_port"
        write_tier_models(prefix, pipe_id)
        write_json(f"assets/{MOD}/models/item/{port_id}.json", {
            "parent": "minecraft:item/generated",
            "textures": {"layer0": f"{MOD}:item/{prefix}port"},
        })

        previous = {"iron": "line_pipe", "gold": "iron_line_pipe", "diamond": "gold_line_pipe"}[tier]
        material = {"iron": "minecraft:iron_ingot", "gold": "minecraft:gold_ingot",
                    "diamond": "minecraft:diamond"}[tier]
        key_pipe = {"iron": "I", "gold": "G", "diamond": "D"}[tier]
        write_json(f"data/{MOD}/recipes/{pipe_id}.json", shaped_recipe(
            [" M ", f"M{key_pipe}M", " M "],
            {"M": material, key_pipe: f"{MOD}:{previous}"},
            f"{MOD}:{pipe_id}", 2))
        write_json(f"data/{MOD}/recipes/{port_id}.json", shaped_recipe(
            [" M ", "MGM", " M "],
            {"M": material, "G": "minecraft:glass"},
            f"{MOD}:{port_id}", 4))
    return written


if __name__ == "__main__":
    files = generate()
    print(f"LinePipes: {len(files)} texturas de tier generadas; modelos, blockstates, loot tables y recetas de hierro/oro/diamante.")
