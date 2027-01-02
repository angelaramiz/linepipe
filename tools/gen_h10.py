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



def cable_texture():
    g = [[T for _ in range(16)] for _ in range(16)]
    dark = (34, 30, 40, 255)
    base = (102, 78, 112, 255)
    light = (160, 132, 172, 255)
    glow = (255, 92, 70, 255)
    for y in range(16):
        for x in range(16):
            dx = x - 7.5
            dy = y - 7.5
            d = max(abs(dx), abs(dy))
            if d <= 7.5:
                if abs(dx) <= 1.5 or abs(dy) <= 1.5:
                    g[y][x] = glow if (abs(dx) <= 0.5 or abs(dy) <= 0.5) else base
                elif abs(dx) <= 2.5 or abs(dy) <= 2.5:
                    g[y][x] = dark
                else:
                    g[y][x] = base if (x + y) % 3 else light
    return g


def gen_f3():
    png(os.path.join(ASSETS, "textures", "block", "signal_cable.png"), cable_texture())
    tex = "linepipes:block/signal_cable"
    def cube(frm, to):
        return {"from": list(frm), "to": list(to),
                "faces": {f: {"texture": tex, "uv": [0, 0, 16, 16]}
                          for f in ("down", "up", "north", "south", "west", "east")}}
    elements = [
        cube((6, 6, 6), (10, 10, 10)),
        cube((6, 6, 0), (10, 10, 6)),
        cube((6, 6, 10), (10, 10, 16)),
        cube((0, 6, 6), (6, 10, 10)),
        cube((10, 6, 6), (16, 10, 10)),
        cube((6, 0, 6), (10, 6, 10)),
        cube((6, 10, 6), (10, 16, 10)),
    ]
    write_json(os.path.join(ASSETS, "models", "h10", "signal_cable.json"), {
        "textures": {"particle": tex, "cable": tex},
        "elements": elements,
    })
    write_json(os.path.join(ASSETS, "blockstates", "signal_cable.json"), {
        "variants": {"": {"model": "linepipes:h10/signal_cable"}}
    })
    write_json(os.path.join(ASSETS, "models", "item", "signal_cable.json"), {
        "parent": "linepipes:h10/signal_cable"
    })
    write_json(os.path.join(DATA, "recipes", "signal_cable.json"), {
        "type": "minecraft:crafting_shaped",
        "pattern": [" R ", "RNR", " R "],
        "key": {"R": {"item": "minecraft:redstone"}, "N": {"item": "minecraft:gold_nugget"}},
        "result": {"item": "linepipes:signal_cable", "count": 4},
    })
    write_json(os.path.join(DATA, "loot_tables", "blocks", "signal_cable.json"), {
        "type": "minecraft:block",
        "pools": [{"rolls": 1, "entries": [{"type": "minecraft:item", "name": "linepipes:signal_cable"}],
                   "conditions": [{"condition": "minecraft:survives_explosion"}]}],
    })
    tag_path = os.path.join(ROOT, "src", "main", "resources", "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json")
    tag = json.load(open(tag_path, encoding="utf-8"))
    if "linepipes:signal_cable" not in tag["values"]:
        tag["values"].append("linepipes:signal_cable")
        write_json(tag_path, tag)




def gen_f6():
    metal = (120, 128, 140, 255)
    metal_d = (66, 72, 84, 255)
    metal_l = (184, 194, 206, 255)
    screen = (18, 32, 44, 255)
    glow = (86, 224, 210, 255)
    def base_metal(accent=False):
        g = [[metal for _ in range(16)] for _ in range(16)]
        for i in range(16):
            g[0][i] = metal_d; g[15][i] = metal_d; g[i][0] = metal_d; g[i][15] = metal_d
            g[1][i] = metal_l if i not in (0, 15) else metal_d
            g[i][1] = metal_l if i not in (0, 15) else metal_d
        for x, y in ((3, 3), (12, 3), (3, 12), (12, 12)):
            g[y][x] = metal_l
        if accent:
            for x in range(3, 13):
                g[7][x] = glow if x % 2 else screen
                g[9][x] = glow if x % 3 else screen
        return g
    png(os.path.join(ASSETS, "textures", "block", "network_terminal_top.png"), base_metal())
    png(os.path.join(ASSETS, "textures", "block", "network_terminal_side.png"), base_metal())
    front = base_metal()
    for y in range(3, 13):
        for x in range(2, 14):
            front[y][x] = screen
    for y, x0, x1 in ((5, 4, 11), (7, 4, 13), (9, 4, 9), (11, 4, 12)):
        for x in range(x0, x1 + 1):
            front[y][x] = glow
    png(os.path.join(ASSETS, "textures", "block", "network_terminal_front.png"), front)
    write_json(os.path.join(ASSETS, "models", "h10", "network_terminal.json"), {
        "parent": "minecraft:block/orientable",
        "textures": {
            "top": "linepipes:block/network_terminal_top",
            "front": "linepipes:block/network_terminal_front",
            "side": "linepipes:block/network_terminal_side",
        },
    })
    variants = {}
    for facing, yrot in (("north", 0), ("east", 90), ("south", 180), ("west", 270)):
        v = {"model": "linepipes:h10/network_terminal"}
        if yrot:
            v["y"] = yrot
        variants[f"facing={facing}"] = v
    write_json(os.path.join(ASSETS, "blockstates", "network_terminal.json"), {"variants": variants})
    write_json(os.path.join(ASSETS, "models", "item", "network_terminal.json"),
               {"parent": "linepipes:h10/network_terminal"})
    write_json(os.path.join(DATA, "recipes", "network_terminal.json"), {
        "type": "minecraft:crafting_shaped",
        "pattern": [" I ", "GRG", " I "],
        "key": {
            "I": {"item": "minecraft:iron_ingot"},
            "G": {"item": "minecraft:glass"},
            "R": {"item": "minecraft:redstone"},
        },
        "result": {"item": "linepipes:network_terminal", "count": 1},
    })
    write_json(os.path.join(DATA, "loot_tables", "blocks", "network_terminal.json"), {
        "type": "minecraft:block",
        "pools": [{"rolls": 1, "entries": [{"type": "minecraft:item", "name": "linepipes:network_terminal"}],
                   "conditions": [{"condition": "minecraft:survives_explosion"}]}],
    })
    tag_path = os.path.join(ROOT, "src", "main", "resources", "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json")
    tag = json.load(open(tag_path, encoding="utf-8"))
    if "linepipes:network_terminal" not in tag["values"]:
        tag["values"].append("linepipes:network_terminal")
        write_json(tag_path, tag)




def gen_f7():
    metal = (138, 148, 162, 255)
    dark = (70, 78, 92, 255)
    light = (198, 208, 220, 255)
    screen = (20, 40, 46, 255)
    glow = (120, 232, 150, 255)
    def plate():
        g = [[metal for _ in range(16)] for _ in range(16)]
        for i in range(16):
            g[0][i] = dark; g[15][i] = dark; g[i][0] = dark; g[i][15] = dark
            g[1][i] = light if i not in (0, 15) else dark
            g[i][1] = light if i not in (0, 15) else dark
        for x, y in ((3, 3), (12, 3), (3, 12), (12, 12)):
            g[y][x] = light
        return g
    top = plate()
    side = plate()
    front = plate()
    for y in range(3, 13):
        for x in range(2, 14):
            front[y][x] = screen
    # 3x3 recipe grid icon + output arrow
    for gy in (4, 7, 10):
        for gx in (4, 7):
            front[gy][gx] = glow
            front[gy][gx + 1] = glow
    for y in range(5, 11):
        if y in (6, 8):
            front[y][12] = glow
    png(os.path.join(ASSETS, "textures", "block", "recipe_controller_top.png"), top)
    png(os.path.join(ASSETS, "textures", "block", "recipe_controller_side.png"), side)
    png(os.path.join(ASSETS, "textures", "block", "recipe_controller_front.png"), front)
    write_json(os.path.join(ASSETS, "models", "h10", "recipe_controller.json"), {
        "parent": "minecraft:block/cube",
        "textures": {
            "particle": "linepipes:block/recipe_controller_side",
            "down": "linepipes:block/recipe_controller_side",
            "up": "linepipes:block/recipe_controller_top",
            "north": "linepipes:block/recipe_controller_front",
            "south": "linepipes:block/recipe_controller_side",
            "east": "linepipes:block/recipe_controller_side",
            "west": "linepipes:block/recipe_controller_side",
        },
    })
    variants = {}
    variants["facing=north"] = {"model": "linepipes:h10/recipe_controller"}
    variants["facing=east"] = {"model": "linepipes:h10/recipe_controller", "y": 90}
    variants["facing=south"] = {"model": "linepipes:h10/recipe_controller", "y": 180}
    variants["facing=west"] = {"model": "linepipes:h10/recipe_controller", "y": 270}
    variants["facing=up"] = {"model": "linepipes:h10/recipe_controller", "x": 90}
    variants["facing=down"] = {"model": "linepipes:h10/recipe_controller", "x": 270}
    write_json(os.path.join(ASSETS, "blockstates", "recipe_controller.json"), {"variants": variants})
    write_json(os.path.join(ASSETS, "models", "item", "recipe_controller.json"),
               {"parent": "linepipes:h10/recipe_controller"})
    write_json(os.path.join(DATA, "recipes", "recipe_controller.json"), {
        "type": "minecraft:crafting_shaped",
        "pattern": [" C ", "GRG", " C "],
        "key": {
            "C": {"item": "minecraft:copper_ingot"},
            "G": {"item": "minecraft:glass"},
            "R": {"item": "minecraft:redstone"},
        },
        "result": {"item": "linepipes:recipe_controller", "count": 1},
    })
    write_json(os.path.join(DATA, "loot_tables", "blocks", "recipe_controller.json"), {
        "type": "minecraft:block",
        "pools": [{"rolls": 1, "entries": [{"type": "minecraft:item", "name": "linepipes:recipe_controller"}],
                   "conditions": [{"condition": "minecraft:survives_explosion"}]}],
    })
    tag_path = os.path.join(ROOT, "src", "main", "resources", "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json")
    tag = json.load(open(tag_path, encoding="utf-8"))
    if "linepipes:recipe_controller" not in tag["values"]:
        tag["values"].append("linepipes:recipe_controller")
        write_json(tag_path, tag)




def gen_f8():
    palettes = {
        "copper": ((184, 115, 64, 255), (226, 168, 108, 255), (104, 60, 34, 255)),
        "iron": ((168, 178, 190, 255), (224, 230, 236, 255), (88, 96, 110, 255)),
        "gold": ((224, 178, 62, 255), (252, 226, 124, 255), (130, 94, 24, 255)),
        "netherite": ((86, 70, 90, 255), (136, 120, 146, 255), (42, 32, 44, 255)),
    }
    # Glass core texture (cutout): transparent center with bright rim and glints.
    glass = [[T for _ in range(16)] for _ in range(16)]
    for y in range(16):
        for x in range(16):
            edge = x in (0, 15) or y in (0, 15)
            rim = x in (1, 14) or y in (1, 14)
            if edge:
                glass[y][x] = (210, 240, 245, 170)
            elif rim:
                glass[y][x] = (150, 200, 215, 110)
            elif (x, y) in ((4, 4), (5, 4), (6, 5), (4, 5)):
                glass[y][x] = (235, 250, 255, 190)
            elif x == 11 and y in (10, 11, 12):
                glass[y][x] = (190, 230, 240, 120)
    png(os.path.join(ASSETS, "textures", "block", "autocrafter_glass.png"), glass)
    for tier, (base, light, dark) in palettes.items():
        frame = [[base for _ in range(16)] for _ in range(16)]
        for i in range(16):
            frame[0][i] = dark; frame[15][i] = dark; frame[i][0] = dark; frame[i][15] = dark
            frame[1][i] = light if i not in (0, 15) else dark
            frame[i][1] = light if i not in (0, 15) else dark
        for x, y in ((3, 3), (12, 3), (3, 12), (12, 12)):
            frame[y][x] = light
        png(os.path.join(ASSETS, "textures", "block", f"autocrafter_{tier}_frame.png"), frame)
        # Front arrow (points up = out of front), transparent background.
        front = [[T for _ in range(16)] for _ in range(16)]
        for y in range(3, 13):
            front[y][7] = light
            front[y][8] = base
        for i in range(4):
            for x in range(4 + i, 12 - i):
                front[4 + i][x] = light if (x + i) % 2 else base
        front[3][7] = front[3][8] = light
        png(os.path.join(ASSETS, "textures", "block", f"autocrafter_{tier}_front.png"), front)
        # Back arrow (points down = toward back/controller).
        back = [[T for _ in range(16)] for _ in range(16)]
        for y in range(3, 13):
            back[y][7] = light
            back[y][8] = base
        for i in range(4):
            for x in range(4 + i, 12 - i):
                back[11 - i][x] = light if (x + i) % 2 else base
        back[12][7] = back[12][8] = light
        png(os.path.join(ASSETS, "textures", "block", f"autocrafter_{tier}_back.png"), back)

        frame_tex = f"linepipes:block/autocrafter_{tier}_frame"
        front_tex = f"linepipes:block/autocrafter_{tier}_front"
        back_tex = f"linepipes:block/autocrafter_{tier}_back"
        glass_tex = "linepipes:block/autocrafter_glass"
        def box(frm, to, tex):
            return {"from": list(frm), "to": list(to),
                    "faces": {f: {"texture": tex, "uv": [0, 0, 16, 16]}
                              for f in ("down", "up", "north", "south", "west", "east")}}
        elements = []
        # Glass core.
        elements.append({"from": [3, 3, 3], "to": [13, 13, 13],
                         "faces": {f: {"texture": glass_tex, "uv": [0, 0, 16, 16]}
                                   for f in ("down", "up", "north", "south", "west", "east")}})
        # 12 frame edge bars (2 px thick).
        for a in (2, 12):
            for b in (2, 12):
                elements.append(box((a, 2, b), (a + 2, 14, b + 2), frame_tex))       # vertical
        for y in (2, 12):
            for z in (2, 12):
                elements.append(box((2, y, z), (14, y + 2, z + 2), frame_tex))       # along x
            for x in (2, 12):
                elements.append(box((x, y, 2), (x + 2, y + 2, 14), frame_tex))       # along z
        # Front and back arrow overlays (cutout, transparent background).
        elements.append({"from": [3, 3, 1.6], "to": [13, 13, 2.0],
                         "faces": {"north": {"texture": front_tex, "uv": [0, 0, 16, 16]}}})
        elements.append({"from": [3, 3, 14.0], "to": [13, 13, 14.4],
                         "faces": {"south": {"texture": back_tex, "uv": [0, 0, 16, 16]}}})
        write_json(os.path.join(ASSETS, "models", "h10", f"autocrafter_{tier}.json"), {
            "parent": "block/block",
            "render_type": "minecraft:cutout",
            "textures": {
                "particle": frame_tex,
                "frame": frame_tex,
                "glass": glass_tex,
                "front": front_tex,
                "back": back_tex,
            },
            "elements": elements,
        })
        variants = {}
        for facing, yrot in (("north", 0), ("east", 90), ("south", 180), ("west", 270)):
            for active in ("false", "true"):
                v = {"model": f"linepipes:h10/autocrafter_{tier}"}
                if yrot:
                    v["y"] = yrot
                variants[f"facing={facing},active={active}"] = v
        write_json(os.path.join(ASSETS, "blockstates", f"{tier}_autocrafter_pipe.json"), {"variants": variants})
        write_json(os.path.join(ASSETS, "models", "item", f"{tier}_autocrafter_pipe.json"),
                   {"parent": f"linepipes:h10/autocrafter_{tier}"})
        ingot = {
            "copper": "minecraft:copper_ingot",
            "iron": "minecraft:iron_ingot",
            "gold": "minecraft:gold_ingot",
            "netherite": "minecraft:netherite_ingot",
        }[tier]
        write_json(os.path.join(DATA, "recipes", f"{tier}_autocrafter_pipe.json"), {
            "type": "minecraft:crafting_shaped",
            "pattern": [" G ", "RCR", " G "],
            "key": {
                "G": {"item": "minecraft:glass"},
                "R": {"item": "minecraft:redstone"},
                "C": {"item": ingot},
            },
            "result": {"item": f"linepipes:{tier}_autocrafter_pipe", "count": 1},
        })
        write_json(os.path.join(DATA, "loot_tables", "blocks", f"{tier}_autocrafter_pipe.json"), {
            "type": "minecraft:block",
            "pools": [{"rolls": 1, "entries": [{"type": "minecraft:item",
                                                "name": f"linepipes:{tier}_autocrafter_pipe"}],
                       "conditions": [{"condition": "minecraft:survives_explosion"}]}],
        })
    tag_path = os.path.join(ROOT, "src", "main", "resources", "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json")
    tag = json.load(open(tag_path, encoding="utf-8"))
    for tier in palettes:
        key = f"linepipes:{tier}_autocrafter_pipe"
        if key not in tag["values"]:
            tag["values"].append(key)
    write_json(tag_path, tag)



if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "todos"
    if part in ("f1", "todos"):
        gen_f1()
    if part in ("f3", "todos"):
        gen_f3()
    if part in ("f6", "todos"):
        gen_f6()
    if part in ("f7", "todos"):
        gen_f7()
    if part in ("f8", "todos"):
        gen_f8()
    print("gen_h10:", part, "listo")
