"""Genera los recursos de las tuberias de liquidos H8-F9 (placas metalicas).

Cuatro metales x cinco grosores (20 bloques e items; 16x Tier 5, cubo completo
0..16 y menores proporcionales 5.45..10.55, 4.40..11.60, 3.20..12.80 y
1.70..14.30). TODOS los grosores usan placas metalicas cerradas: sin cristal,
sin ventana, sin canales visibles y sin franjas de slime. Cada plantilla de
nucleo/brazo es una caja con caras #frame (placa 16x16 plana de 2-3 tonos,
borde perimetral oscuro, centro liso y 4 remaches claros) proyectada en UV
sobre la cara completa del bloque para que las uniones sean borde contra borde
continuas; la tapa de punta (una plantilla por grosor, rotada en el cliente a
las 6 caras) lleva placa + una caja de boca #mouth por canal (1/2/4/6/9) con
marco grueso y hueco oscuro profundo. El Cobre tiene 4 etapas de oxidacion
(none/exposed/weathered/oxidized) y encerado con panal que detiene la
oxidacion. El acople de liquidos usa la misma placa y el reductor escalonado.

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
import model_templates as MT  # noqa: E402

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


# Paletas de placas metalicas H8-F9: 2-3 tonos planos por metal/etapa.
def _c(hex_value):
    return (int(hex_value[0:2], 16), int(hex_value[2:4], 16), int(hex_value[4:6], 16))


STAGE_PALETTES = {
    "copper": {
        "none": {"base": _c("c57550"), "dark": _c("a45438"), "rivet": _c("efae89")},
        "exposed": {"base": _c("b08a6c"), "dark": _c("8a6a54"), "rivet": _c("d8b89a")},
        "weathered": {"base": _c("8eaa96"), "dark": _c("6c8878"), "rivet": _c("b8d2c0")},
        "oxidized": {"base": _c("6fa18a"), "dark": _c("4f7f6c"), "rivet": _c("a6d0bd")},
    },
    "iron": {
        "none": {"base": _c("b8bec5"), "dark": _c("929aa3"), "rivet": _c("e6e9ed")},
    },
    "gold": {
        "none": {"base": _c("f2a000"), "dark": _c("ce8500"), "rivet": _c("ffca45")},
    },
    "netherite": {
        "none": {"base": _c("705972"), "dark": _c("544157"), "rivet": _c("a68ca8")},
    },
}
STAGE_SUFFIX = {"none": "", "exposed": "exposed", "weathered": "weathered",
                "oxidized": "oxidized"}


def texture_prefix(metal_id, stage="none"):
    suffix = STAGE_SUFFIX.get(stage, stage)
    return f"liquid_{metal_id}{'_' + suffix if suffix else ''}_pipe_"


def _dark_stage(pal):
    base, dark, rivet = pal["base"], pal["dark"], pal["rivet"]
    hole = tuple(int(c * 0.28) for c in dark)
    wall = tuple(int(c * 0.55) for c in dark)
    return base, dark, rivet, hole, wall


def plate_pixels(pal):
    """Placa 16x16 plana: borde perimetral oscuro, centro liso y 4 remaches claros."""
    base, dark, rivet, _, _ = _dark_stage(pal)
    pixels = bytearray(16 * 16 * 4)
    rivets = {(3, 3): rivet, (4, 3): rivet, (3, 4): rivet, (4, 4): rivet,
              (11, 3): rivet, (12, 3): rivet, (11, 4): rivet, (12, 4): rivet,
              (3, 11): rivet, (4, 11): rivet, (3, 12): rivet, (4, 12): rivet,
              (11, 11): rivet, (12, 11): rivet, (11, 12): rivet, (12, 12): rivet}
    for y in range(16):
        for x in range(16):
            d = min(x, y, 15 - x, 15 - y)
            if d <= 1:
                color = dark
            else:
                color = rivets.get((x, y), base)
            set_px(pixels, 16, x, y, color + (255,))
    return pixels


def mouth_pixels_for(pal):
    """Boca 16x16: marco grueso metalico, pared y hueco profundo oscuro."""
    base, dark, rivet, hole, wall = _dark_stage(pal)
    pixels = bytearray(16 * 16 * 4)
    for y in range(16):
        for x in range(16):
            d = min(x, y, 15 - x, 15 - y)
            if d == 0:
                color = dark
            elif d <= 2:
                color = base
                if (x, y) in ((1, 1), (14, 1), (1, 14), (14, 14)):
                    color = rivet
            elif d == 3:
                color = dark
            elif d == 4:
                color = wall
            else:
                color = hole
                # un leve bisel mas oscuro en el borde superior izquierdo del hueco
                if (x <= 6 and y == 5) or (y <= 6 and x == 5):
                    color = tuple(max(0, c - 6) for c in hole)
            set_px(pixels, 16, x, y, color + (255,))
    return pixels


def generate_pipe_textures():
    """Genera placas y bocas metalicas por metal y etapa de oxidacion del Cobre."""
    block_tex = os.path.join(ASSETS, "textures", "block")
    # Retira texturas obsoletas de cristal/ventana/canal/flechas de liquidos.
    for name in list(os.listdir(block_tex)):
        if name.startswith("liquid_") and name.endswith(".png"):
            if not (name.endswith("_pipe_frame.png") or name.endswith("_pipe_mouth.png")):
                os.remove(os.path.join(block_tex, name))
    for metal_id, stages in STAGE_PALETTES.items():
        for stage, pal in stages.items():
            prefix = texture_prefix(metal_id, stage)
            write_png(os.path.join(block_tex, f"{prefix}frame.png"), 16, 16,
                      plate_pixels(pal))
            write_png(os.path.join(block_tex, f"{prefix}mouth.png"), 16, 16,
                      mouth_pixels_for(pal))


def generate_casing_textures():
    # H8-F9: una sola familia de placas/bocas para todos los grosores.
    return


def _metal_shades(metal):
    # Compatibilidad con utilidades antiguas: paleta base del metal.
    pal = STAGE_PALETTES[metal["id"]]["none"]
    base, dark, rivet, hole, wall = _dark_stage(pal)
    return {"light": rivet, "base": base, "dark": dark,
            "hole": hole, "hole_deep": hole, "hole_edge": wall}


def _put_icon(pixels, width, x, y, color):
    if 0 <= x < width and 0 <= y < 16:
        set_px(pixels, width, x, y, tuple(color) + (255,))


def _draw_icon_mouth(pixels, ox, oy, cell, pal):
    base, dark, rivet, hole, wall = _dark_stage(pal)
    for dy in range(cell):
        for dx in range(cell):
            x, y = ox + dx, oy + dy
            if dx in (0, cell - 1) or dy in (0, cell - 1):
                color = dark
            else:
                color = wall if (dx == 1 and dy == 1 and cell >= 4) else hole
            _put_icon(pixels, 16, x, y, color)


def icon_for(metal, thickness_index):
    """Icono 16x16 de 1x: placa metalica con borde oscuro, remaches y boca central."""
    pal = STAGE_PALETTES[metal["id"]]["none"]
    base, dark, rivet, hole, wall = _dark_stage(pal)
    pixels = bytearray(16 * 16 * 4)
    rivets = {(3, 3), (4, 3), (3, 4), (4, 4), (11, 3), (12, 3), (11, 4), (12, 4),
              (3, 11), (4, 11), (3, 12), (4, 12), (11, 11), (12, 11), (11, 12), (12, 12)}
    for y in range(2, 14):
        for x in range(1, 15):
            d = min(x - 1, 14 - x, y - 2, 13 - y)
            if d <= 1:
                color = dark
            elif 4 <= x <= 11 and 5 <= y <= 10:
                ed = min(x - 4, 11 - x, y - 5, 10 - y)
                color = dark if ed == 0 else (wall if ed == 1 else hole)
            else:
                color = rivet if (x, y) in rivets else base
            _put_icon(pixels, 16, x, y, color)
    return 16, 16, pixels


def bundle_icon_for(metal, tag):
    """Icono 16x16: placa metalica cerrada con bocas al frente y remaches."""
    pal = STAGE_PALETTES[metal["id"]]["none"]
    base, dark, rivet, hole, wall = _dark_stage(pal)
    lay = LG.icon_layout(tag)
    pixels = bytearray(16 * 16 * 4)
    x0, y0, fw, fh = lay["front"]
    depth = lay["depth"]
    light_face = tuple(min(255, int(c * 1.10)) for c in base)
    right_face = tuple(int(c * 0.82) for c in base)
    # Cara derecha: placa metalica mas oscura con borde y un remache.
    for k in range(1, depth + 1):
        xx = x0 + fw - 1 + k
        lo_y, hi_y = y0 - k, y0 + fh - 1 - k
        for yy in range(lo_y, hi_y + 1):
            if k == depth or yy in (lo_y, hi_y):
                color = dark
            else:
                color = right_face
                if yy in (lo_y + 2, hi_y - 2) and k in (2, max(2, depth - 1)):
                    color = rivet
            _put_icon(pixels, 16, xx, yy, color)
    # Cara superior: placa mas clara con borde y remaches.
    for k in range(1, depth + 1):
        yy = y0 - k
        lo_x, hi_x = x0 + k, x0 + fw - 1 + k
        for xx in range(lo_x, hi_x + 1):
            if k == depth or xx in (lo_x, hi_x):
                color = dark
            else:
                color = light_face
                if xx in (lo_x + 2, hi_x - 2) and k in (2, max(2, depth - 1)):
                    color = rivet
            _put_icon(pixels, 16, xx, yy, color)
    # Cara frontal: placa con marco oscuro y rejilla de bocas metalicas.
    for yy in range(y0, y0 + fh):
        for xx in range(x0, x0 + fw):
            if xx in (x0, x0 + fw - 1) or yy in (y0, y0 + fh - 1):
                color = dark
            else:
                color = base
            _put_icon(pixels, 16, xx, yy, color)
    for cx, cy, cell in lay["cells"]:
        _draw_icon_mouth(pixels, cx, cy, cell, pal)
    return 16, 16, pixels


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
    elements = [
        box((0, 0, 0), (16, 3, 16), "#frame"),
        box((2, 3.5, 2), (14, 13.2, 14), "#glass"),
        box((0, 13.4, 0), (16, 16, 16), "#frame"),
        box((1, 0.1, 1), (3, 13.4, 3), "#frame"),
        box((13, 0.1, 1), (15, 13.4, 3), "#frame"),
        box((1, 0.1, 13), (3, 13.4, 15), "#frame"),
        box((13, 0.1, 13), (15, 13.4, 15), "#frame"),
    ]
    MT.write_template("test_tank", {"frame": frame, "glass": glass}, elements,
                      sentinel=False)
    MT.write_json_compact(
        os.path.join(ASSETS, "blockstates", "test_tank.json"),
        {"variants": {"": {"model": "linepipes:block/geo/test_tank"}}})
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
    lo = [round(min(box[i], box[i + 3]), 3) for i in range(3)]
    hi = [round(max(box[i], box[i + 3]), 3) for i in range(3)]
    return {"from": lo, "to": hi, "faces": faces}


def _model(textures, elements):
    return {
        "parent": "block/block",
        "render_type": "minecraft:cutout",
        "textures": textures,
        "elements": elements,
    }


LIQ_TEMPLATE_SLOTS = {"frame": "frame", "mouth": "mouth"}


def _liq_face(texture):
    return {"texture": texture, "uv": [0, 0, 16, 16]}


def build_core_elements(tag):
    """Nucleo: un cubo metalico cerrado con placa en las 6 caras."""
    return [_element(LG.core_box(tag),
                     {side: _liq_face("#frame") for side in SIDES})]


def build_arm_elements(tag, side):
    """Brazo: prolongacion de la misma seccion hasta la cara, sin tapas internas."""
    return [_element(LG.arm_box(tag, side),
                     {face: _liq_face("#frame") for face in LG.arm_faces(side)})]


def build_tip_elements(tag):
    """Tapa de punta (base sur): placa + una caja/trama de boca por canal."""
    plate, mouths = LG.tip_geometry(tag)
    elements = [_element(plate, {"south": _liq_face("#frame")})]
    for box in mouths:
        elements.append(_element(box, {"south": _liq_face("#mouth")}))
    return elements


def write_liquid_templates():
    """Plantillas de liquidos H8-F9: core+tipo por grosor y 6 brazos (salvo 16x)."""
    geo_dir = os.path.join(ASSETS, "models", "block", "geo")
    if os.path.isdir(geo_dir):
        for name in os.listdir(geo_dir):
            if name.startswith("liq_") and name.endswith(".json"):
                os.remove(os.path.join(geo_dir, name))
    geometries = {}
    for tag in LG.THICKNESSES:
        MT.write_template(f"liq_{tag}_core", LIQ_TEMPLATE_SLOTS,
                          build_core_elements(tag))
        MT.write_template(f"liq_{tag}_tip", LIQ_TEMPLATE_SLOTS,
                          build_tip_elements(tag))
        if tag != "16x":
            for side in SIDES:
                MT.write_template(f"liq_{tag}_arm_{side}", LIQ_TEMPLATE_SLOTS,
                                  build_arm_elements(tag, side))
        geometries.update(MT.register_liquid_geometry(tag))
    return geometries


def generate_models_and_blocks():
    blockstates = os.path.join(ASSETS, "blockstates")
    item_models = os.path.join(ASSETS, "models", "item")
    icons = os.path.join(ASSETS, "textures", "item")
    recipes_dir = os.path.join(DATA, "recipes")
    loot_dir = os.path.join(DATA, "loot_tables", "blocks")
    MT.write_proxy_model()
    geometries = write_liquid_templates()
    blocks_bindings = {}
    for metal in METALS:
        for thickness_index, (tag, suffix) in enumerate(THICKNESSES, start=1):
            block_id = f"{metal['block']}{suffix}"
            MT.proxy_blockstate(block_id)
            if metal["id"] == "copper":
                palettes = MT.liquid_oxidation_palettes("copper")
                palette_property = "oxidation"
            else:
                palettes = {"default": MT.liquid_palette(metal["id"])}
                palette_property = None
            binding = {
                "kind": "liquid1" if tag == "1x" else "liquid_bundle",
                "geom": f"liq_{tag}",
                "palettes": palettes,
            }
            if palette_property is not None:
                binding["palette_property"] = palette_property
            blocks_bindings[block_id] = binding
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
    MT.update_bindings(geometries=geometries, blocks=blocks_bindings)
    return len(geometries)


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
    generate_casing_textures()
    generate_tank_assets()
    generate_tank_model()
    total = generate_models_and_blocks()
    update_tag_and_lang()
    update_generator_filters()
    print(f"LinePipes: recursos de liquidos generados (20 bloques, {total} plantillas de geometria, "
          "tanque de prueba, texturas, iconos, recetas, loot, tag e idiomas).")


if __name__ == "__main__":
    main()
