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
    # Collar escalonado: bloque izquierdo pequeno + derecho grande, con escalon central.
    for y in range(4, 12):
        for x in range(2, 7):
            inner = 5 <= y <= 10 and x in (3, 4, 5) and x != 2
            color = (dark if (x + y) % 2 == 0 else base) if not inner else blend(base, dark, 0.25)
            set_px(px, x, y, color + (255,))
        for x in range(9, 14):
            inner = y in (5, 6, 9, 10) and 10 <= x <= 12
            if inner:
                if liquid:
                    color = BLUE_LIGHT if (x + y) % 2 == 0 else BLUE_GLASS
                    if (x, y) in ((10, 5), (11, 5)):
                        color = SLIME if liquid else GOLD_DOT
                else:
                    color = GOLD_DOT if (x + y) % 2 == 0 else blend(base, GOLD_DOT, 0.45)
            else:
                color = light if (x == 9 or y == 4) else (dark if (x == 13 or y == 11) else base)
            set_px(px, x, y, color + (255,))
    # Escalon central que une los dos calibres.
    for y in range(5, 11):
        color = light if y in (5, 6) else (dark if y in (10, 11) else base)
        set_px(px, 7, y, color + (255,))
        set_px(px, 8, y, blend(color, dark, 0.25) + (255,))
    if liquid:
        for y in range(6, 10):
            set_px(px, 6, y, SLIME_DARK + (255,))
            set_px(px, 9, y, SLIME_DARK + (255,))
        set_px(px, 6, 6, SLIME + (255,))
        set_px(px, 9, 6, SLIME + (255,))
    else:
        set_px(px, 6, 7, GOLD_DOT + (255,))
        set_px(px, 9, 8, GOLD_DOT + (255,))
    # Puntos de tier.
    for i in range(tier):
        set_px(px, 3 + i * 2, 13, GOLD_DOT + (255,))
    return width, height, px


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
    print(f"LinePipes: {n} iconos/modelos de item de acoples generados")
