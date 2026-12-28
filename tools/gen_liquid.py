"""Genera los recursos de las tuberias de liquidos multi-canal H6-F1 (1.2.0).

Cuatro metales x cinco grosores (20 bloques e items; 16x es Tier 5, solo
liquidos) dibujados como haces de tubos individuales: 1x = 1 tubo (geometria
legada actual), 2x = 2 tubos en 2x1, 4x = 4 en 2x2, 8x = 6 en 3x2 y 16x = 9 en
3x3 ocupando ~14.6 px dentro del bloque. Cada tubo conserva su marco metalico,
sello verde de slime visible alrededor del vidrio azulado y ventana cutout; el
nucleo lleva una jaula de marco con una ventana de vidrio por tubo en cada cara
y los brazos son haces de N tubos con vidrio, tapa, 4 postes y collar por tubo.
Por cada bloque salen 13 modelos (nucleo + 6 brazos x out/in); ademas:
blockstate multipart de 13 entradas, icono de item con el haz (1, 2, 4, 6 o 9
tubos), receta (1x: tuberia fisica 1x + 4 cristales + 1 bola de slime;
2x/4x/8x/16x: 8 lingotes alrededor del grosor anterior; solo 2x rinde 2), loot
table, tag de pico y textos completos en en_us, es_es y es_mx con nombres Tier
1-5. Sin oxidacion ni encerado de cobre en liquidos.

Uso: python tools/gen_liquid.py
"""

import copy
import json
import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
DATA = os.path.join(RES, "data", "linepipes")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from check_models import decode_png  # noqa: E402
from gen_netherite import encode_png  # noqa: E402
import liquid_geometry as LG  # noqa: E402

SIDES = ("north", "south", "east", "west", "up", "down")
THICKNESSES = (
    ("1x", ""),
    ("2x", "_2x"),
    ("4x", "_4x"),
    ("8x", "_8x"),
    ("16x", "_16x"),
)
METALS = (
    {
        "id": "copper", "block": "liquid_line_pipe", "pipe": "line_pipe",
        "ingot": "minecraft:copper_ingot", "src_prefix": "",
        "en": "Copper", "es": "cobre",
        "palette": ((236, 164, 120), (184, 104, 66), (120, 62, 40)),
    },
    {
        "id": "iron", "block": "iron_liquid_line_pipe", "pipe": "iron_line_pipe",
        "ingot": "minecraft:iron_ingot", "src_prefix": "iron_",
        "en": "Iron", "es": "hierro",
        "palette": ((203, 213, 226), (140, 150, 164), (74, 82, 94)),
    },
    {
        "id": "gold", "block": "gold_liquid_line_pipe", "pipe": "gold_line_pipe",
        "ingot": "minecraft:gold_ingot", "src_prefix": "gold_",
        "en": "Gold", "es": "oro",
        "palette": ((255, 224, 120), (224, 178, 62), (140, 104, 30)),
    },
    {
        "id": "netherite", "block": "netherite_liquid_line_pipe", "pipe": "netherite_line_pipe",
        "ingot": "minecraft:netherite_ingot", "src_prefix": "netherite_",
        "en": "Netherite", "es": "netherita",
        "palette": ((168, 154, 178), (102, 88, 112), (54, 46, 62)),
    },
)

BLUE_DARK = (10, 36, 66)
BLUE = (30, 104, 184)
CYAN = (72, 196, 228)
LIGHT = (168, 236, 250)
WHITE = (232, 250, 255)
STEEL_LIGHT = (208, 218, 228)
STEEL = (132, 146, 160)
STEEL_DARK = (66, 78, 92)
# Sello verde de slime en la union marco/vidrio (core, arm, cap e iconos).
SLIME_LIGHT = (156, 232, 96)
SLIME = (92, 198, 66)
SLIME_DARK = (44, 128, 42)
# Anillos interiores visibles (indices 1 y 2) sobre el vidrio de core/arm.
SLIME_RINGS = (1, 2)
# Pixeles de la gota que nunca se pisan al pintar el anillo interior del core.
CORE_DROPLET_GUARD = frozenset(((2, 5), (2, 8), (13, 10)))

OPPOSITE = {"north": "south", "south": "north", "west": "east", "east": "west",
            "up": "down", "down": "up"}
# Rotaciones de las 4 caras laterales del vidrio de un brazo para que la flecha
# de la textura apunte hacia fuera (out); in suma 180 grados.
ROT_OUT = {
    "north": {"down": 180, "up": 0, "west": 270, "east": 90},
    "south": {"down": 0, "up": 180, "west": 90, "east": 270},
    "east": {"down": 90, "up": 90, "north": 270, "south": 90},
    "west": {"down": 270, "up": 270, "north": 90, "south": 270},
    "up": {"north": 0, "south": 0, "west": 0, "east": 0},
    "down": {"north": 180, "south": 180, "west": 180, "east": 180},
}


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def write_png(path, width, height, pixels):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(encode_png(width, height, bytes(pixels)))


def get_px(pixels, width, x, y):
    i = (y * width + x) * 4
    return tuple(pixels[i:i + 4])


def set_px(pixels, width, x, y, color):
    i = (y * width + x) * 4
    pixels[i:i + 4] = bytes(color)


def blend(color, accent, amount):
    return tuple(int(round(color[k] * (1.0 - amount) + accent[k] * amount)) for k in range(3))


def slime_seal_color(x, y, lo_x, hi_x, lo_y, hi_y):
    """Color del anillo de sello verde de slime (o None si cae fuera)."""
    if not (lo_x <= x <= hi_x and lo_y <= y <= hi_y):
        return None
    on_x = x in (lo_x, hi_x)
    on_y = y in (lo_y, hi_y)
    if not (on_x or on_y):
        return None
    if on_x and on_y:
        return SLIME_DARK
    if x == lo_x or y == lo_y:
        return SLIME_LIGHT if (x + y) % 3 == 0 else SLIME
    if x == hi_x or y == hi_y:
        return SLIME if (x + y) % 3 == 0 else SLIME_DARK
    return SLIME


def inner_slime_color(x, y):
    """Color del sello interior visible de core/arm (anillos 1 y 2)."""
    for index in SLIME_RINGS:
        lo, hi = index, 15 - index
        if x in (lo, hi) or y in (lo, hi):
            return slime_seal_color(x, y, lo, hi, lo, hi)
    return None


def droplet_color(x, y):
    """Gota de agua azulada para el centro del vidrio (o None)."""
    dx = x - 7.5
    dy = y - 8.0
    dist = (dx * dx + dy * dy) ** 0.5
    if y in (4, 5) and x in (7, 8):
        return WHITE
    if dist <= 1.5:
        return WHITE if (x <= 7 and y <= 7) else LIGHT
    if dist <= 2.6:
        return LIGHT if (x + y) % 2 == 0 else CYAN
    if dist <= 3.7:
        return CYAN if (x + y) % 2 == 0 else BLUE
    if dist <= 4.6:
        return BLUE if (x + y) % 2 == 0 else BLUE_DARK
    if (x, y) in ((4, 3), (5, 3), (4, 4), (11, 9), (10, 10), (11, 10), (11, 11), (5, 11)):
        return CYAN
    return None


def transform_texture(src_path, kind):
    width, height, pixels = decode_png(src_path)
    out = bytearray(pixels)
    for y in range(height):
        for x in range(width):
            r, g, b, a = get_px(pixels, width, x, y)
            if a == 0:
                if kind == "core":
                    drop = droplet_color(x, y)
                    if drop is not None:
                        set_px(out, width, x, y, drop + (255,))
                        continue
                if kind in ("core", "arm"):
                    keep = kind == "core" and (x, y) in CORE_DROPLET_GUARD
                    band = None if keep else inner_slime_color(x, y)
                    if band is not None:
                        set_px(out, width, x, y, band + (255,))
                continue
            color = (r, g, b)
            if kind == "frame":
                if (x + y) % 4 == 0:
                    color = blend(color, BLUE, 0.62)
                elif (x * 2 + y) % 7 == 0:
                    color = blend(color, CYAN, 0.42)
            elif kind == "arm":
                border = x in (0, 15) or y in (0, 15)
                lum = (r + g + b) / 3.0
                if not border:
                    if lum > 150:
                        color = blend(color, LIGHT, 0.78)
                    elif (x + y) % 5 == 0:
                        color = blend(color, CYAN, 0.55)
                elif (x + y) % 6 == 0:
                    color = blend(color, BLUE, 0.42)
            elif kind == "cap":
                inner = 2 <= x <= 13 and 2 <= y <= 13
                if inner:
                    ring = max(abs(x - 7.5), abs(y - 7.5))
                    if ring <= 2.4:
                        color = CYAN if (x + y) % 3 == 0 else LIGHT
                    elif ring <= 4.6:
                        color = blend(color, BLUE, 0.68)
                    else:
                        color = blend(color, BLUE, 0.34)
            elif kind == "core":
                if x in (0, 15) or y in (0, 15):
                    color = blend(color, BLUE, 0.5)
                elif (x + 2 * y) % 5 == 0:
                    color = blend(color, CYAN, 0.5)
            # Sello verde de slime justo en el borde interior marco/vidrio.
            # En core y arm el anillo exterior 0/15 queda bajo las barras 3D y
            # los anillos interiores 1 y 2 se pintan sobre pixeles
            # transparentes (arriba) para verse por dentro del marco; en cap
            # es el anillo interior 2..13 que rodea la ventana (sin gota).
            seal = None
            if kind in ("core", "arm"):
                seal = slime_seal_color(x, y, 0, 15, 0, 15)
            elif kind == "cap":
                seal = slime_seal_color(x, y, 2, 13, 2, 13)
            if seal is not None:
                color = seal
            set_px(out, width, x, y, color + (255,))
    return width, height, out


def generate_pipe_textures():
    block_tex = os.path.join(ASSETS, "textures", "block")
    for metal in METALS:
        src_prefix = f"{metal['src_prefix']}pipe_"
        dst_prefix = f"liquid_{metal['id']}_pipe_"
        for kind in ("frame", "core", "arm", "cap"):
            src = os.path.join(block_tex, f"{src_prefix}{kind}.png")
            width, height, pixels = transform_texture(src, kind)
            write_png(os.path.join(block_tex, f"{dst_prefix}{kind}.png"),
                      width, height, pixels)


def icon_for(metal, thickness_index):
    width = height = 16
    pixels = bytearray(width * height * 4)
    light, base, dark = metal["palette"]
    border = 2 if thickness_index <= 2 else 3

    def put(x, y, color):
        if 0 <= x < width and 0 <= y < height:
            set_px(pixels, width, x, y, color)

    # Marco metalico con banda azulada.
    for y in range(2, 14):
        for x in range(1, 15):
            edge = (x < 1 + border or x > 14 - border
                    or y < 2 + border or y > 13 - border)
            if edge:
                if (x, y) in ((1, 2), (14, 2), (1, 13), (14, 13)):
                    continue
                if x <= 2 or y <= 3:
                    color = light if (x + y) % 3 else blend(light, BLUE, 0.45)
                elif x >= 13 or y >= 12:
                    color = dark
                else:
                    color = base
                if (x + y) % 5 == 0:
                    color = blend(color, BLUE, 0.45)
                put(x, y, color + (255,))
            else:
                # Ventana de vidrio azulada con gota.
                drop = droplet_color(x - 1, y - 1)
                if drop is not None:
                    color = drop
                elif (x + y) % 2 == 0:
                    color = blend(BLUE_DARK, BLUE, 0.35)
                else:
                    color = BLUE_DARK
                put(x, y, color + (255,))
    # Sello verde de slime en el borde interior del marco, sin tocar la gota
    # ni los puntos de grosor de la base.
    for y in range(height):
        for x in range(width):
            seal = slime_seal_color(x, y, border, 15 - border, border + 1, 14 - border)
            if seal is not None:
                put(x, y, seal + (255,))
    # Puntos de grosor (1..5) en la base del marco; el 5 usa cinco puntos
    # centrados en el marco ancho (misma separacion de 2 px).
    if thickness_index >= 5:
        dots = (4, 6, 8, 10, 12)
    else:
        dots = tuple(5 + i * 2 for i in range(thickness_index))
    for x in dots:
        put(x, 13, LIGHT + (255,))
    return width, height, pixels


def _put_icon(pixels, width, x, y, color):
    if 0 <= x < width and 0 <= y < 16:
        set_px(pixels, width, x, y, color + (255,))


def draw_tube_cell(pixels, ox, oy, cw, ch, light, base, dark):
    """Dibuja un tubo minimo del icono: marco metal, sello slime y vidrio azul."""
    for dy in range(ch):
        for dx in range(cw):
            if cw >= 6:
                on_border = dx in (0, cw - 1) or dy in (0, ch - 1)
                inner_border = (dx in (1, cw - 2) or dy in (1, ch - 2))
                if on_border:
                    if dy == 0:
                        color = light if dx < cw - 1 else base
                    elif dx == 0:
                        color = light if dy < ch - 1 else base
                    elif dy == ch - 1:
                        color = dark
                    else:
                        color = dark if dy > ch // 2 else base
                    if (dx * 2 + dy) % 5 == 0:
                        color = blend(color, BLUE, 0.35)
                elif inner_border:
                    color = slime_seal_color(dx, dy, 1, cw - 2, 1, ch - 2)
                else:
                    color = (LIGHT if (dx, dy) == (2, 2) else
                                     CYAN if (dx, dy) in ((3, 2), (2, 3)) else
                                     BLUE if (dx, dy) == (cw - 3, ch - 3) else
                                     blend(BLUE_DARK, BLUE, 0.45 if (dx + dy) % 2 == 0 else 0.2))
                _put_icon(pixels, 16, ox + dx, oy + dy, color)
            else:
                # Celda 4x4: esquinas metal, bordes sello slime, centro vidrio.
                if dx in (0, cw - 1) and dy in (0, ch - 1):
                    color = (light if (dx, dy) == (0, 0) else
                             blend(light, BLUE, 0.4) if (dx, dy) == (cw - 1, 0) else
                             base if (dx, dy) == (0, ch - 1) else dark)
                elif dx == 0:
                    color = SLIME_LIGHT if dy == 1 else SLIME
                elif dx == cw - 1:
                    color = SLIME if dy == 1 else SLIME_DARK
                elif dy == 0:
                    color = SLIME_LIGHT if dx == 1 else SLIME
                elif dy == ch - 1:
                    color = SLIME if dx == 1 else SLIME_DARK
                elif (dx, dy) == (1, 1):
                    color = LIGHT
                elif (dx, dy) == (2, 1):
                    color = CYAN
                elif (dx, dy) == (1, 2):
                    color = CYAN
                else:
                    color = BLUE
                _put_icon(pixels, 16, ox + dx, oy + dy, color)


def bundle_icon_for(metal, tag):
    width = height = 16
    pixels = bytearray(width * height * 4)
    light, base, dark = metal["palette"]
    for ox, oy, cw, ch in LG.icon_cells(tag):
        draw_tube_cell(pixels, ox, oy, cw, ch, light, base, dark)
    return width, height, pixels


def generate_tank_assets():
    block_tex = os.path.join(ASSETS, "textures", "block")
    # Marco metalico opaco con remaches.
    frame = bytearray(16 * 16 * 4)
    for y in range(16):
        for x in range(16):
            color = STEEL
            if x in (0, 15) or y in (0, 15):
                color = STEEL_DARK
            elif x in (1, 14) or y in (1, 14):
                color = STEEL_LIGHT
            elif (x in (3, 12) and y in (3, 12)) or (x in (3, 12) and y in (12, 3)):
                color = STEEL_LIGHT
            elif (x + y) % 7 == 0:
                color = blend(STEEL, BLUE, 0.25)
            set_px(frame, 16, x, y, color + (255,))
    write_png(os.path.join(block_tex, "test_tank_frame.png"), 16, 16, frame)
    # Cristal con transparencia y reflejos azulados (alpha 0 o 255).
    glass = bytearray(16 * 16 * 4)
    for y in range(16):
        for x in range(16):
            color = None
            if x in (0, 15) or y in (0, 15):
                color = CYAN
            elif x in (1, 14) or y in (1, 14):
                color = LIGHT if (x + y) % 2 == 0 else CYAN
            elif (x, y) in ((3, 3), (4, 3), (3, 4), (11, 11), (12, 11), (11, 12)):
                color = WHITE
            elif x in (11, 12) and y in (3, 4, 5):
                color = LIGHT
            if color is not None:
                set_px(glass, 16, x, y, color + (255,))
    write_png(os.path.join(block_tex, "test_tank_glass.png"), 16, 16, glass)

    # Icono del tanque.
    icon = bytearray(16 * 16 * 4)

    def put(x, y, color):
        if 0 <= x < 16 and 0 <= y < 16:
            set_px(icon, 16, x, y, color)

    for y in range(4, 13):
        for x in range(2, 14):
            border = x in (2, 13) or y in (4, 12)
            if border:
                put(x, y, (STEEL_LIGHT if x <= 3 or y <= 5 else STEEL_DARK) + (255,))
            else:
                drop = droplet_color(x, y)
                if drop is not None:
                    put(x, y, drop + (255,))
                else:
                    put(x, y, (BLUE_DARK if (x + y) % 2 == 0 else blend(BLUE_DARK, BLUE, 0.4)) + (255,))
    for x in range(2, 14):
        put(x, 3, STEEL_LIGHT + (255,))
        put(x, 12, STEEL_DARK + (255,))
        put(x, 13, STEEL + (255,))
    write_png(os.path.join(ASSETS, "textures", "item", "test_tank.png"), 16, 16, icon)


def box(from_, to_, texture):
    faces = {}
    for side in SIDES:
        faces[side] = {"texture": texture, "uv": [0, 0, 16, 16]}
    return {"from": list(from_), "to": list(to_), "faces": faces}


def generate_tank_model():
    frame = "linepipes:block/test_tank_frame"
    glass = "linepipes:block/test_tank_glass"
    model = {
        "parent": "block/block",
        "render_type": "minecraft:cutout",
        "textures": {"particle": frame, "frame": frame, "glass": glass},
        "elements": [
            box((0, 0, 0), (16, 3, 16), "#frame"),
            box((2, 3.5, 2), (14, 13.2, 14), "#glass"),
            box((0, 13.4, 0), (16, 16, 16), "#frame"),
            box((1, 0.1, 1), (3, 13.4, 3), "#frame"),
            box((13, 0.1, 1), (15, 13.4, 3), "#frame"),
            box((1, 0.1, 13), (3, 13.4, 15), "#frame"),
            box((13, 0.1, 13), (15, 13.4, 15), "#frame"),
        ],
    }
    write_json(os.path.join(ASSETS, "models", "block", "test_tank.json"), model)
    write_json(os.path.join(ASSETS, "blockstates", "test_tank.json"),
               {"variants": {"": {"model": "linepipes:block/test_tank"}}})
    write_json(os.path.join(ASSETS, "models", "item", "test_tank.json"),
               {"parent": "minecraft:item/generated",
                "textures": {"layer0": "linepipes:item/test_tank"}})
    write_json(os.path.join(DATA, "recipes", "test_tank.json"), {
        "type": "minecraft:crafting_shaped",
        "pattern": ["IGI", "GBG", "III"],
        "key": {
            "I": {"item": "minecraft:iron_ingot"},
            "G": {"item": "minecraft:glass"},
            "B": {"item": "minecraft:bucket"},
        },
        "result": {"item": "linepipes:test_tank", "count": 1},
    })
    write_json(os.path.join(DATA, "loot_tables", "blocks", "test_tank.json"), {
        "type": "minecraft:block",
        "pools": [{
            "rolls": 1,
            "entries": [{"type": "minecraft:item", "name": "linepipes:test_tank"}],
            "conditions": [{"condition": "minecraft:survives_explosion"}],
        }],
    })


def source_model_prefix(metal, tag):
    if metal["id"] == "copper":
        return "" if tag == "1x" else f"copper_{tag}_"
    return metal["src_prefix"] if tag == "1x" else f"{metal['id']}_{tag}_"


def liquid_model_prefix(metal, tag):
    return f"liquid_{metal['id']}_{tag}_"


def _full_faces(texture):
    return {side: {"texture": texture, "uv": [0, 0, 16, 16]} for side in SIDES}


def _element(box, faces):
    lo = [round(box[i], 3) for i in range(3)]
    hi = [round(box[i + 3], 3) for i in range(3)]
    for axis in range(3):
        if lo[axis] > hi[axis]:
            lo[axis], hi[axis] = hi[axis], lo[axis]
    return {"from": lo, "to": hi, "faces": faces}


def _bundle_textures(metal, textures, with_glass):
    return {
        "particle": textures["frame"],
        "frame": textures["frame"],
        "glass": textures["glass"] if with_glass else textures["arm"],
        "side": textures["arm"],
        "cap": textures["cap"],
    }


def build_bundle_core(metal_tex, cols, rows):
    """Nucleo del haz: jaula de marco con una ventana de vidrio por tubo."""
    metrics = LG.metrics(cols, rows)
    elements = []
    for spec in LG.core_elements(cols, rows):
        box = LG.place_local(spec["face"], spec["u"], spec["v"], spec["d"], metrics)
        if spec["kind"] == "glass":
            faces = {spec["face"]: {"texture": "#glass", "uv": [0, 0, 16, 16]}}
        else:
            faces = _full_faces("#frame")
        elements.append(_element(box, faces))
    return {
        "parent": "block/block",
        "render_type": "minecraft:cutout",
        "textures": {
            "particle": metal_tex["frame"],
            "frame": metal_tex["frame"],
            "glass": metal_tex["core"],
        },
        "elements": elements,
    }


def build_bundle_arm(metal_tex, side, cols, rows, arrow):
    """Brazo del haz: N tubos con vidrio, tapa, 4 postes y collar cada uno."""
    ce = LG.arm_depth(side, cols, rows)
    elements = []
    for box in LG.arm_glass(side, cols, rows, ce):
        faces = {}
        for face in SIDES:
            if face == side:
                faces[face] = {"texture": "#cap", "uv": [0, 0, 16, 16]}
            elif face == OPPOSITE[side]:
                continue
            else:
                rotation = ROT_OUT[side][face]
                if arrow == "in":
                    rotation = (rotation + 180) % 360
                entry = {"texture": "#side", "uv": [0, 0, 16, 16]}
                if rotation:
                    entry["rotation"] = rotation
                faces[face] = entry
        elements.append(_element(box, faces))
    for box in (LG.arm_posts(side, cols, rows, ce) + LG.arm_collars(side, cols, rows, ce)):
        elements.append(_element(box, _full_faces("#frame")))
    return {
        "parent": "block/block",
        "render_type": "minecraft:cutout",
        "textures": {
            "particle": metal_tex["frame"],
            "frame": metal_tex["frame"],
            "side": metal_tex["arm"],
            "cap": metal_tex["cap"],
        },
        "elements": elements,
    }


def generate_models_and_blocks():
    block_models = os.path.join(ASSETS, "models", "block")
    item_models = os.path.join(ASSETS, "models", "item")
    blockstates = os.path.join(ASSETS, "blockstates")
    icons = os.path.join(ASSETS, "textures", "item")
    recipes_dir = os.path.join(DATA, "recipes")
    loot_dir = os.path.join(DATA, "loot_tables", "blocks")
    total_models = 0
    for metal in METALS:
        tex_prefix = f"liquid_{metal['id']}_pipe_"
        frame_tex = f"linepipes:block/{tex_prefix}frame"
        core_tex = f"linepipes:block/{tex_prefix}core"
        arm_tex = f"linepipes:block/{tex_prefix}arm"
        cap_tex = f"linepipes:block/{tex_prefix}cap"
        metal_tex = {"frame": frame_tex, "core": core_tex, "arm": arm_tex, "cap": cap_tex}
        for thickness_index, (tag, suffix) in enumerate(THICKNESSES, start=1):
            src_prefix = source_model_prefix(metal, tag)
            dst_prefix = liquid_model_prefix(metal, tag)
            bundle = LG.layout(tag)
            if bundle is None:
                # 1x: se conserva exactamente la geometria legada del tubo unico.
                core = copy.deepcopy(read_json(
                    os.path.join(block_models, f"{src_prefix}line_pipe_core.json")))
                core["textures"] = {"particle": frame_tex, "glass": core_tex, "frame": frame_tex}
            else:
                cols, rows = bundle
                core = build_bundle_core(metal_tex, cols, rows)
            write_json(os.path.join(block_models, f"{dst_prefix}line_pipe_core.json"), core)
            total_models += 1
            for side in SIDES:
                for arrow_suffix, arrow in (("", "out"), ("_in", "in")):
                    if bundle is None:
                        arm = copy.deepcopy(read_json(os.path.join(
                            block_models, f"{src_prefix}line_pipe_arm_{side}{arrow_suffix}.json")))
                        arm["textures"] = {
                            "particle": frame_tex,
                            "side": arm_tex,
                            "cap": cap_tex,
                            "frame": frame_tex,
                        }
                    else:
                        cols, rows = bundle
                        arm = build_bundle_arm(metal_tex, side, cols, rows, arrow)
                    write_json(os.path.join(
                        block_models, f"{dst_prefix}line_pipe_arm_{side}{arrow_suffix}.json"), arm)
                    total_models += 1

            block_id = f"{metal['block']}{suffix}"
            multipart = [
                {"apply": {"model": f"linepipes:block/{dst_prefix}line_pipe_core"}}
            ]
            for side in SIDES:
                for arrow, arrow_suffix in (("out", ""), ("in", "_in")):
                    multipart.append({
                        "when": {f"{side}_arm": arrow},
                        "apply": {"model":
                                  f"linepipes:block/{dst_prefix}line_pipe_arm_{side}{arrow_suffix}"},
                    })
            write_json(os.path.join(blockstates, f"{block_id}.json"), {"multipart": multipart})
            write_json(os.path.join(item_models, f"{block_id}.json"), {
                "parent": "minecraft:item/generated",
                "textures": {"layer0": f"linepipes:item/{block_id}"},
            })
            if tag == "1x":
                width, height, pixels = icon_for(metal, thickness_index)
            else:
                width, height, pixels = bundle_icon_for(metal, tag)
            write_png(os.path.join(icons, f"{block_id}.png"), width, height, pixels)

            if tag == "1x":
                write_json(os.path.join(recipes_dir, f"{block_id}.json"), {
                    "type": "minecraft:crafting_shaped",
                    "pattern": [" G ", "GPG", " B "],
                    "key": {
                        "G": {"item": "minecraft:glass"},
                        "P": {"item": f"linepipes:{metal['pipe']}"},
                        "B": {"item": "minecraft:slime_ball"},
                    },
                    "result": {"item": f"linepipes:{block_id}", "count": 1},
                })
            else:
                previous_index = [t for t, _ in THICKNESSES].index(tag) - 1
                previous = f"{metal['block']}{THICKNESSES[previous_index][1]}"
                write_json(os.path.join(recipes_dir, f"{block_id}.json"), {
                    "type": "minecraft:crafting_shaped",
                    "pattern": ["MMM", "MPM", "MMM"],
                    "key": {
                        "M": {"item": metal["ingot"]},
                        "P": {"item": f"linepipes:{previous}"},
                    },
                    "result": {"item": f"linepipes:{block_id}",
                               "count": 2 if tag == "2x" else 1},
                })
            write_json(os.path.join(loot_dir, f"{block_id}.json"), {
                "type": "minecraft:block",
                "pools": [{
                    "rolls": 1,
                    "entries": [{"type": "minecraft:item", "name": f"linepipes:{block_id}"}],
                    "conditions": [{"condition": "minecraft:survives_explosion"}],
                }],
            })
    return total_models


def update_tag_and_lang():
    tag_path = os.path.join(RES, "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json")
    tag = read_json(tag_path)
    values = tag.setdefault("values", [])
    for metal in METALS:
        for _, suffix in THICKNESSES:
            block_id = f"linepipes:{metal['block']}{suffix}"
            if block_id not in values:
                values.append(block_id)
    if "linepipes:test_tank" not in values:
        values.append("linepipes:test_tank")
    write_json(tag_path, tag)

    en_common = {
        "linepipes.tooltip.liquid": (
            "Liquid pipe with independent channels that scale with thickness (1, 2, 4, 6 or 9): several different fluids travel at once and are never mixed. "
            "Same metal only; the Adapter joins thicknesses and limits flow and effective channels to the narrowest section. "
            "Without a Liquid Port installed on a face it does not connect to tanks. "
            "The Pipe Wrench turns the arrow (in extracts, out inserts); right-click with a bucket on a face with a port "
            "adds that fluid to the extraction (arrow in) or insertion (arrow out) filter. /linepipes fluidfilter manages filters."
        ),
        "linepipes.tooltip.liquid_stats": (
            "%s liquid pipe · %s · %s channels · %s mB/cycle per channel · %s mB buffer per channel"),
        "linepipes.tooltip.pipe_wrench_liquid": (
            "On liquid pipes it turns the arrow and, with Shift, removes the port or disconnects the face."),
        "linepipes.jade.liquid_pipe": "Liquid pipe: %s · Tier %s · %s (%s)",
        "linepipes.jade.liquid_capacity": "Per channel: %s mB/cycle · %s mB/s · buffer %s mB",
        "linepipes.jade.liquid_channel": "Channel %s: %s %s/%s mB",
        "linepipes.jade.liquid_channel_empty": "Channel %s: empty (0/%s mB)",
        "linepipes.jade.liquid_empty_summary": "Empty channels: %s (0/%s mB)",
        "linepipes.jade.liquid_status": "Channels in use: %s/%s · ports: %s",
        "linepipes.message.port_needs_fluid_tank": (
            "That liquid pipe does not touch any fluid tank or container on any face."),
        "linepipes.message.port_no_fluid_tank": (
            "The port on the %s face no longer touches a fluid tank."),
        "linepipes.message.fluid_port_installed": (
            "Liquid port installed on the %s face (next to %s, %s)."),
        "linepipes.message.fluid_filter_added": "%s filter (%s face): added %s.",
        "linepipes.message.fluid_filter_exists": (
            "%s filter (%s face): %s was already in the list or the list is full."),
    }
    es_common = {
        "linepipes.tooltip.liquid": (
            "Tubería de líquidos con canales independientes según el grosor (1, 2, 4, 6 o 9): varios fluidos distintos viajan a la vez y nunca se mezclan. "
            "Solo del mismo metal; el Adaptador une grosores y limita el caudal y los canales efectivos al tramo más estrecho. "
            "Sin un Puerto de líquido instalado en una cara no se conecta a tanques. "
            "La llave gira la flecha (dentro extrae, fuera inserta); clic derecho con una cubeta sobre una cara con puerto "
            "añade ese fluido al filtro de extracción (flecha dentro) o inserción (flecha fuera). /linepipes fluidfilter gestiona los filtros."
        ),
        "linepipes.tooltip.liquid_stats": (
            "Tubería de líquidos de %s · %s · %s canales · %s mB/ciclo por canal · %s mB de buffer por canal"),
        "linepipes.tooltip.pipe_wrench_liquid": (
            "En tuberías de líquidos gira la flecha y, con Shift, quita el puerto o desconecta la cara."),
        "linepipes.jade.liquid_pipe": "Tubería de líquidos: %s · Tier %s · %s (%s)",
        "linepipes.jade.liquid_capacity": "Por canal: %s mB/ciclo · %s mB/s · buffer %s mB",
        "linepipes.jade.liquid_channel": "Canal %s: %s %s/%s mB",
        "linepipes.jade.liquid_channel_empty": "Canal %s: vacío (0/%s mB)",
        "linepipes.jade.liquid_empty_summary": "Canales vacíos: %s (0/%s mB)",
        "linepipes.jade.liquid_status": "Canales en uso: %s/%s · puertos: %s",
        "linepipes.message.port_needs_fluid_tank": (
            "Esa tubería de líquidos no toca ningún tanque ni contenedor de fluidos en ninguna cara."),
        "linepipes.message.port_no_fluid_tank": (
            "El puerto de la cara %s ya no toca ningún tanque de fluidos."),
        "linepipes.message.fluid_port_installed": (
            "Puerto de líquido instalado en la cara %s (junto a %s, %s)."),
        "linepipes.message.fluid_filter_added": "Filtro de %s (cara %s): añadido %s.",
        "linepipes.message.fluid_filter_exists": (
            "Filtro de %s (cara %s): %s ya estaba en la lista o está llena."),
    }
    labels = {
        "en_us": {"1x": "Normal", "2x": "Wide", "4x": "Huge", "8x": "Colossal",
                  "16x": "Titanic"},
        "es_es": {"1x": "Estándar", "2x": "Ancha", "4x": "Enorme", "8x": "Colosal",
                  "16x": "Titánica"},
        "es_mx": {"1x": "Estándar", "2x": "Ancha", "4x": "Enorme", "8x": "Colosal",
                  "16x": "Titánica"},
    }
    for lang in ("en_us", "es_es", "es_mx"):
        path = os.path.join(ASSETS, "lang", lang + ".json")
        data = read_json(path)
        data.update(en_common if lang == "en_us" else es_common)
        data["linepipes.thickness.16x"] = labels[lang]["16x"]
        for metal in METALS:
            for tier_number, (tag, suffix) in enumerate(THICKNESSES, start=1):
                block_id = f"{metal['block']}{suffix}"
                key = f"block.linepipes.{block_id}"
                if lang == "en_us":
                    data[key] = f"{metal['en']} Liquid Pipe — Tier {tier_number} ({tag})"
                else:
                    data[key] = (f"Tubería de líquidos de {metal['es']} "
                                 f"— Tier {tier_number} ({tag})")
        if lang == "en_us":
            data["block.linepipes.test_tank"] = "Test Tank (4 tanks · 16,000 mB each)"
        else:
            data["block.linepipes.test_tank"] = "Tanque de prueba (4 tanques · 16 000 mB cada uno)"
        write_json(path, data)

    for lang in ("es_es", "es_mx"):
        data = read_json(os.path.join(ASSETS, "lang", lang + ".json"))
        en = read_json(os.path.join(ASSETS, "lang", "en_us.json"))
        same = [key for key in es_common if data.get(key) == en.get(key)]
        if same:
            raise SystemExit(f"claves nuevas sin traducir en {lang}: {same}")


def update_generator_filters():
    path = os.path.join(TOOLS, "gen_thickness.py")
    with open(path, encoding="utf-8") as handle:
        source = handle.read()
    if 'and "liquid_" not in name' not in source:
        source = source.replace(
            'and "wireless" not in name)',
            'and "wireless" not in name\n'
            '                  and "liquid_" not in name and name != "test_tank.json")')
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(source)


def main():
    generate_pipe_textures()
    generate_tank_assets()
    generate_tank_model()
    total = generate_models_and_blocks()
    update_tag_and_lang()
    update_generator_filters()
    print(f"LinePipes: recursos de liquidos generados (20 bloques, {total} modelos, "
          "tanque de prueba, texturas, iconos, recetas, loot, tag e idiomas).")


if __name__ == "__main__":
    main()
