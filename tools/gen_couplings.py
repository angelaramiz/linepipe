"""Genera iconos y modelos de item de los acoples (H8-F1/F2) y utilidades de idioma.

No crea modelos de bloque: los acoples se dibujan por codigo en la cara de
union (PipeCouplingRenderer). Tambien puede escribir las recetas en F4.
"""
import json
import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from gen_netherite import encode_png  # noqa: E402
import liquid_geometry as LG  # noqa: E402
import model_templates as MT  # noqa: E402

TIER_COLORS = {
    1: ((236, 164, 120), (184, 104, 66), (120, 62, 40)),
    2: ((203, 213, 226), (140, 150, 164), (74, 82, 94)),
    3: ((255, 224, 120), (224, 178, 62), (140, 104, 30)),
    4: ((168, 154, 178), (102, 88, 112), (54, 46, 62)),
}
SLIME = (92, 190, 70)
SLIME_DARK = (46, 118, 42)
BLUE_GLASS = (88, 190, 214)
BLUE_LIGHT = (168, 232, 246)
GOLD_DOT = (255, 224, 130)


def write_png(path, width, height, pixels):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(encode_png(width, height, bytes(pixels)))


def set_px(pixels, x, y, color):
    width = 16
    if 0 <= x < width and 0 <= y < 16:
        i = (y * width + x) * 4
        pixels[i:i + 4] = bytes(color)


def blend(a, b, amount):
    return tuple(int(round(a[k] * (1.0 - amount) + b[k] * amount)) for k in range(3))


def icon(liquid, tier):
    width = height = 16
    px = bytearray(width * height * 4)
    light, base, dark = TIER_COLORS[tier]
    hole = tuple(int(c * 0.28) for c in dark)
    wall = tuple(int(c * 0.55) for c in dark)
    rivet = light
    if liquid:
        # H8-F9: acople de liquidos como reductor escalonado metalico (sin vidrio/slime).
        for y in range(4, 13):
            for x in range(2, 15):
                if 2 <= x <= 6:
                    inner = 5 <= y <= 10
                    edge = x in (2, 6) or y in (4, 12)
                    color = dark if edge else (base if inner else base)
                    if (x, y) in ((3, 5), (3, 10), (5, 5), (5, 10)):
                        color = rivet
                elif 7 <= x <= 8:
                    inner = 6 <= y <= 9
                    color = dark if not inner else base
                else:
                    inner = 5 <= y <= 10
                    edge = x in (9, 14) or y in (4, 12)
                    color = dark if edge else base
                    if (x, y) in ((10, 5), (13, 5), (10, 10), (13, 10)):
                        color = rivet
                    elif inner and (x == 11 or x == 12) and (y == 7 or y == 8):
                        color = wall if (y == 7) else hole
                px[(y * width + x) * 4:(y * width + x) * 4 + 4] = bytes(color + (255,))
        for i in range(tier):
            if 3 + i * 2 < 14:
                x = 3 + i * 2
                px[(14 * width + x) * 4:(14 * width + x) * 4 + 4] = bytes(rivet + (255,))
        return width, height, px
    # Item coupling: icono historico con collar y acento dorado.
    for y in range(4, 12):
        for x in range(2, 7):
            inner = 5 <= y <= 10 and x in (3, 4, 5) and x != 2
            color = (dark if (x + y) % 2 == 0 else base) if not inner else blend(base, dark, 0.25)
            px[(y * width + x) * 4:(y * width + x) * 4 + 4] = bytes(color + (255,))
        for x in range(9, 14):
            inner = y in (5, 6, 9, 10) and 10 <= x <= 12
            if inner:
                color = GOLD_DOT if (x + y) % 2 == 0 else blend(base, GOLD_DOT, 0.45)
            else:
                color = light if (x == 9 or y == 4) else (dark if (x == 13 or y == 11) else base)
            px[(y * width + x) * 4:(y * width + x) * 4 + 4] = bytes(color + (255,))
    for y in range(5, 11):
        color = light if y in (5, 6) else (dark if y in (10, 11) else base)
        for x, c in ((7, color), (8, blend(color, dark, 0.25))):
            px[(y * width + x) * 4:(y * width + x) * 4 + 4] = bytes(c + (255,))
    for x, y in ((6, 7), (9, 8)):
        px[(y * width + x) * 4:(y * width + x) * 4 + 4] = bytes(GOLD_DOT + (255,))
    for i in range(tier):
        px[(13 * width + (3 + i * 2)) * 4:(13 * width + (3 + i * 2)) * 4 + 4] = bytes(GOLD_DOT + (255,))
    return width, height, px


def generate_recipes():
    """Escribe las recetas H8-F4: una cadena de 3 para items y otra de 4 para
    liquidos (con slime ball en todos los tiers liquidos)."""
    recipes_dir = os.path.join(RES, "data", "linepipes", "recipes")
    os.makedirs(recipes_dir, exist_ok=True)
    item_chain = [
        ("item_coupling_t1", ["IRI", "RGR", "IRI"],
         {"I": {"item": "minecraft:iron_ingot"},
          "R": {"item": "minecraft:redstone"},
          "G": {"item": "minecraft:glass"}}),
        ("item_coupling_t2", ["GGG", "GWG", "GGG"],
         {"G": {"item": "minecraft:gold_ingot"},
          "W": {"item": "linepipes:item_coupling_t1"}}),
        ("item_coupling_t3", ["DDD", "DWD", "DDD"],
         {"D": {"item": "minecraft:diamond"},
          "W": {"item": "linepipes:item_coupling_t2"}}),
    ]
    liquid_chain = [
        ("liquid_coupling_t1", ["IRI", "RSR", "IRI"],
         {"I": {"item": "minecraft:iron_ingot"},
          "R": {"item": "minecraft:redstone"},
          "S": {"item": "minecraft:slime_ball"}}),
        ("liquid_coupling_t2", ["GSG", "GWG", "GSG"],
         {"G": {"item": "minecraft:gold_ingot"},
          "S": {"item": "minecraft:slime_ball"},
          "W": {"item": "linepipes:liquid_coupling_t1"}}),
        ("liquid_coupling_t3", ["DSD", "DWD", "DSD"],
         {"D": {"item": "minecraft:diamond"},
          "S": {"item": "minecraft:slime_ball"},
          "W": {"item": "linepipes:liquid_coupling_t2"}}),
        ("liquid_coupling_t4", ["NSN", "NWN", "NSN"],
         {"N": {"item": "minecraft:netherite_ingot"},
          "S": {"item": "minecraft:slime_ball"},
          "W": {"item": "linepipes:liquid_coupling_t3"}}),
    ]
    count = 0
    for name, pattern, key in item_chain + liquid_chain:
        data = {
            "type": "minecraft:crafting_shaped",
            "pattern": pattern,
            "key": key,
            "result": {"item": f"linepipes:{name}", "count": 1},
        }
        with open(os.path.join(recipes_dir, name + ".json"), "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        count += 1
    return count


def update_coupling_bindings():
    """Anade a model_bindings.json la paleta por tier y la geometria parametrizable
    de los acoples (H8-F3). Los liquidos quedan como placeholder metalico simple
    a la espera del diseno final aprobado."""
    data = MT.load_bindings()
    tier_metals = {1: "copper", 2: "iron", 3: "gold", 4: "netherite"}
    item_tiers = {}
    liquid_tiers = {}
    for tier, metal in tier_metals.items():
        prefix = "" if metal == "copper" else metal + "_"
        tex = f"linepipes:block/{prefix}port_collar"
        if tier <= 3:
            item_tiers[str(tier)] = {"metal": metal, "texture": tex}
        # H8-F9: acople de liquidos con la misma placa metalica que las tuberias.
        liquid_tiers[str(tier)] = {
            "metal": metal,
            "texture": f"linepipes:block/liquid_{metal}_pipe_frame",
        }
    liquid_layouts = {}
    for tag in ("1x", "2x", "4x", "8x", "16x"):
        cols, rows = LG.layout(tag)
        m = LG.metrics(cols, rows)
        face = LG.face_bounds("north", m)
        cells = LG.tip_face_cells("north", cols, rows, m)
        body = LG.core_box(tag) if tag == "16x" else LG.arm_body_box("south", cols, rows)
        liquid_layouts[tag] = {
            "cols": cols, "rows": rows,
            "channels": cols * rows,
            "x0": round(m["x0"], 3), "x1": round(m["x1"], 3),
            "y0": round(m["y0"], 3), "y1": round(m["y1"], 3),
            "face_u": [round(face[0][0], 3), round(face[0][1], 3)],
            "face_v": [round(face[1][0], 3), round(face[1][1], 3)],
            "cells": len(cells),
            "body_sample": [round(v, 3) for v in body],
        }
    data["couplings"] = {
        "item": {"tiers": item_tiers, "geometry": "PipeCouplingShapes.itemBoxes",
                 "max_thickness_by_tier": {"1": "2x", "2": "4x", "3": "8x"}},
        "liquid": {"tiers": liquid_tiers, "geometry": "PipeCouplingShapes.liquidBoxes",
                   "max_thickness_by_tier": {"1": "2x", "2": "4x", "3": "8x", "4": "16x"},
                   "layouts": liquid_layouts},
    }
    MT.save_bindings(data)


def generate_assets():
    item_models = os.path.join(ASSETS, "models", "item")
    icons = os.path.join(ASSETS, "textures", "item")
    made = 0
    for liquid, prefix, max_tier in ((False, "item_coupling", 3), (True, "liquid_coupling", 4)):
        for tier in range(1, max_tier + 1):
            name = f"{prefix}_t{tier}"
            write_png(os.path.join(icons, name + ".png"), *icon(liquid, tier))
            with open(os.path.join(item_models, name + ".json"), "w", encoding="utf-8") as handle:
                json.dump({"parent": "minecraft:item/generated",
                           "textures": {"layer0": f"linepipes:item/{name}"}}, handle, indent=2)
                handle.write("\n")
            made += 1
    return made


if __name__ == "__main__":
    n = generate_assets()
    r = generate_recipes()
    update_coupling_bindings()
    print(f"LinePipes: {n} iconos/modelos de item y {r} recetas de acoples generados; paletas y geometria parametrizable en model_bindings.json")
