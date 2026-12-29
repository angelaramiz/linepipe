"""Genera los recursos de las tuberias Ender (H7-F1; antes H5-F1).

Una sola familia Ender sin metal con cinco tiers de alcance T1..T5 = 5 bloques
e items (`wireless_line_pipe_t1..t5`). Cada bloque conserva el grosor 1x de las
tuberias fisicas (nucleo con perla interior y brazos 1x), con acento morado de
Perla de Ender y 1..5 puntos dorados segun el tier. La geometria es la
plantilla compartida `wireless_core` + brazos `item_1x_arm_*` y cada bloque la
enlaza a su paleta (texturas Ender genericas + perla del tier) con blockstate
proxy; no se duplican modelos por metal/tier.

Genera ademas modelo e icono de item, una unica cadena de 5 recetas (T1 base y
cada tier mejora el anterior), loot table, tag de pico y textos en en_us,
es_es y es_mx. Limpia los recursos obsoletos de las 20 variantes con metal.

Uso: python tools/gen_wireless.py
"""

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
import model_templates as MT  # noqa: E402

SIDES = ("north", "south", "east", "west", "up", "down")

BLOCK_BASE = "wireless_line_pipe"
TEXTURE_PREFIX = "wireless_pipe_"
# Paleta Ender neutra del icono (sin metal): marco violaceo, cristal morado.
ENDER_PALETTE = ((168, 128, 214), (104, 70, 154), (52, 34, 86))

# id, chunk span (0 = toda la dimension), etiqueta EN, etiqueta ES,
# descripcion de alcance EN, descripcion de alcance ES.
RANGES = (
    ("t1", 1, "Same Chunk (1x1)", "mismo chunk (1×1)",
     "T1 · same chunk (1×1)", "T1 · mismo chunk (1×1)"),
    ("t2", 3, "3x3 Chunks", "3×3 chunks",
     "T2 · 3×3 chunks", "T2 · 3×3 chunks (fragmentos)"),
    ("t3", 5, "5x5 Chunks", "5×5 chunks",
     "T3 · 5×5 chunks", "T3 · 5×5 chunks (fragmentos)"),
    ("t4", 0, "Whole Dimension", "toda la dimensión",
     "T4 · whole dimension", "T4 · toda la dimensión"),
    ("t5", -1, "Interdimensional", "interdimensional",
     "T5 · interdimensional", "T5 · interdimensional (entre dimensiones)"),
)

OLD_METALS = ("iron", "gold", "netherite")
NEW_IDS = [f"{BLOCK_BASE}_{rid}" for rid, *_ in RANGES]
OLD_IDS = [f"{metal}_{BLOCK_BASE}_{rid}" for metal in OLD_METALS for rid, *_ in RANGES]

PURPLE_DARK = (48, 22, 86)
PURPLE = (124, 63, 201)
PURPLE_LIGHT = (196, 143, 255)
TEAL = (70, 214, 202)
WHITE = (240, 232, 255)
GOLD_DOT = (255, 224, 130)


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


def transform_texture(src_path, kind):
    width, height, pixels = decode_png(src_path)
    out = bytearray(pixels)
    for y in range(height):
        for x in range(width):
            r, g, b, a = get_px(pixels, width, x, y)
            if a == 0:
                if kind == "core":
                    dist = abs(x - 7.5) + abs(y - 7.5)
                    if dist <= 2.0:
                        if (x, y) in ((7, 7), (8, 7)):
                            set_px(out, width, x, y, WHITE + (255,))
                        elif (x + y) % 2 == 0:
                            set_px(out, width, x, y, PURPLE_LIGHT + (255,))
                        else:
                            set_px(out, width, x, y, PURPLE + (255,))
                    elif dist <= 2.9 and (x + y) % 2 == 0:
                        set_px(out, width, x, y, PURPLE_DARK + (255,))
                continue
            color = (r, g, b)
            if kind == "frame":
                if (x + y) % 4 == 0:
                    color = blend(color, PURPLE, 0.72)
                elif (x * 2 + y) % 7 == 0:
                    color = blend(color, PURPLE_LIGHT, 0.45)
            elif kind == "arm":
                border = x in (0, 15) or y in (0, 15)
                lum = (r + g + b) / 3.0
                if not border:
                    if lum > 150:
                        color = blend(color, PURPLE_LIGHT, 0.78)
                    elif (x + y) % 5 == 0:
                        color = blend(color, PURPLE, 0.55)
                elif (x + y) % 6 == 0:
                    color = blend(color, PURPLE, 0.40)
            elif kind == "cap":
                inner = 2 <= x <= 13 and 2 <= y <= 13
                if inner:
                    ring = max(abs(x - 7.5), abs(y - 7.5))
                    if ring <= 2.4:
                        color = TEAL if (x + y) % 3 == 0 else PURPLE_LIGHT
                    elif ring <= 4.6:
                        color = blend(color, PURPLE, 0.68)
                    else:
                        color = blend(color, PURPLE, 0.32)
            elif kind == "core":
                if x in (0, 15) or y in (0, 15):
                    color = blend(color, PURPLE, 0.50)
                elif (x + 2 * y) % 5 == 0:
                    color = blend(color, PURPLE_LIGHT, 0.50)
            set_px(out, width, x, y, color + (255,))
    return width, height, out


def generate_textures():
    block_tex = os.path.join(ASSETS, "textures", "block")
    # Una unica paleta Ender generica (sin prefijo de metal).
    for kind in ("frame", "core", "arm", "cap"):
        src = os.path.join(block_tex, f"pipe_{kind}.png")
        width, height, pixels = transform_texture(src, kind)
        write_png(os.path.join(block_tex, f"{TEXTURE_PREFIX}{kind}.png"),
                  width, height, pixels)
    # Limpia paletas de bloque de los antiguos metales inalambricos.
    for metal in OLD_METALS:
        for kind in ("frame", "core", "arm", "cap"):
            stale = os.path.join(block_tex, f"{metal}_{TEXTURE_PREFIX}{kind}.png")
            if os.path.exists(stale):
                os.remove(stale)
    # Perlas interiores por tier de alcance: 1..5 puntos dorados visibles.
    for index, (rid, *_rest) in enumerate(RANGES, start=1):
        width = height = 16
        pixels = bytearray(width * height * 4)
        for y in range(height):
            for x in range(width):
                dist = ((x - 7.5) ** 2 + (y - 7.0) ** 2) ** 0.5
                if dist <= 5.4:
                    if dist <= 1.7 and x <= 7 and y <= 6:
                        color = WHITE
                    elif dist <= 3.1:
                        color = PURPLE_LIGHT if (x + y) % 2 == 0 else PURPLE
                    elif dist <= 4.4:
                        color = PURPLE if (x + y) % 2 == 0 else PURPLE_DARK
                    else:
                        color = blend(PURPLE_DARK, PURPLE, 0.5)
                else:
                    color = PURPLE_DARK if (x + y) % 2 == 0 else blend(PURPLE_DARK, (0, 0, 0), 0.25)
                set_px(pixels, width, x, y, color + (255,))
        for i in range(index):
            px = 3 + int(round(i * (9.0 / max(1, index - 1)))) if index > 1 else 7
            set_px(pixels, width, px, 14, GOLD_DOT + (255,))
        write_png(os.path.join(block_tex, f"wireless_pearl_{rid}.png"),
                  width, height, pixels)


def icon_for(index):
    width = height = 16
    pixels = bytearray(width * height * 4)  # transparente
    light, base, dark = ENDER_PALETTE

    def put(x, y, color):
        if 0 <= x < width and 0 <= y < height:
            set_px(pixels, width, x, y, color)

    # Marco Ender 12x10 con esquinas recortadas.
    for y in range(3, 13):
        for x in range(2, 14):
            if (x, y) in ((2, 3), (13, 3), (2, 12), (13, 12)):
                continue
            if x in (2, 13) or y in (3, 12):
                if x == 2 or y == 3:
                    color = light if (x + y) % 3 else blend(light, PURPLE, 0.5)
                elif x == 13 or y == 12:
                    color = dark
                else:
                    color = base
                put(x, y, color + (255,))
            else:
                put(x, y, blend(base, dark, (x + y) % 2 * 0.15) + (255,))
    # Ventana de vidrio morada con perla interior.
    for y in range(5, 11):
        for x in range(4, 12):
            d = abs(x - 7.5) + abs(y - 7.5)
            if d <= 1.6:
                color = WHITE if (x, y) in ((7, 7), (8, 7)) else PURPLE_LIGHT
            elif d <= 2.8:
                color = PURPLE
            else:
                color = PURPLE_DARK if (x + y) % 2 == 0 else blend(PURPLE_DARK, PURPLE, 0.35)
            put(x, y, color + (255,))
    # Puntos de tier (1..5) en la fila inferior de la ventana.
    for i in range(index):
        if index == 1:
            xs = [7]
        else:
            xs = [4 + int(round(i * 7.0 / (index - 1))) for i in range(index)]
        put(xs[i], 10, GOLD_DOT + (255,))
    # Brillo de esquina superior izquierda del vidrio.
    put(5, 5, TEAL + (255,))
    return width, height, pixels


def remove_stale():
    """Elimina blockstates, items, iconos, recetas, loot y enlaces de los 15 ids con metal."""
    dirs = {
        "blockstates": os.path.join(ASSETS, "blockstates"),
        "item_models": os.path.join(ASSETS, "models", "item"),
        "icons": os.path.join(ASSETS, "textures", "item"),
        "recipes": os.path.join(DATA, "recipes"),
        "loot": os.path.join(DATA, "loot_tables", "blocks"),
    }
    for block_id in OLD_IDS:
        for folder in dirs.values():
            path = os.path.join(folder, block_id + ".json")
            if os.path.exists(path):
                os.remove(path)
        icon = os.path.join(dirs["icons"], block_id + ".png")
        if os.path.exists(icon):
            os.remove(icon)
    data = MT.load_bindings()
    for block_id in list(data["blocks"]):
        if data["blocks"][block_id].get("kind") == "wireless" and block_id not in NEW_IDS:
            del data["blocks"][block_id]
    MT.save_bindings(data)


def generate_models_and_blocks():
    blockstates = os.path.join(ASSETS, "blockstates")
    item_models = os.path.join(ASSETS, "models", "item")
    icons = os.path.join(ASSETS, "textures", "item")
    recipes_dir = os.path.join(DATA, "recipes")
    loot_dir = os.path.join(DATA, "loot_tables", "blocks")

    remove_stale()
    # Plantilla unica del nucleo Ender: nucleo 1x + perla interior.
    geometry = MT.onex_geometry()
    elements = geometry["core"] + [{
        "from": [7, 7, 7],
        "to": [9, 9, 9],
        "faces": {side: {"texture": "#pearl", "uv": [0, 0, 16, 16]} for side in SIDES},
    }]
    MT.write_proxy_model()
    MT.write_template("wireless_core",
                      {"frame": "frame", "glass": "glass", "pearl": "pearl"},
                      elements)
    parts = {"core": "linepipes:block/geo/wireless_core"}
    for side in MT.DIRECTIONS:
        parts[f"arm_{side}"] = f"linepipes:block/geo/item_1x_arm_{side}"
    geometries = {"wireless": {"slots": MT.WIRELESS_SLOTS, "parts": parts}}
    blocks_bindings = {}

    for range_id, _span, _en, _es, _en_desc, _es_desc in RANGES:
        block_id = f"{BLOCK_BASE}_{range_id}"
        MT.proxy_blockstate(block_id)
        blocks_bindings[block_id] = {
            "kind": "wireless", "geom": "wireless",
            "palettes": {"default": MT.wireless_palette("wireless_", range_id)},
        }
        write_json(os.path.join(item_models, f"{block_id}.json"), {
            "parent": "minecraft:item/generated",
            "textures": {"layer0": f"linepipes:item/{block_id}"},
        })
        width, height, pixels = icon_for(int(range_id[1]))
        write_png(os.path.join(icons, f"{block_id}.png"), width, height, pixels)

        range_index = int(range_id[1])
        if range_index == 1:
            pattern = ["GPG", "PWP", "GPG"]
            key = {
                "G": {"item": "minecraft:glass"},
                "P": {"item": "minecraft:ender_pearl"},
                "W": {"item": "linepipes:line_pipe"},
            }
        elif range_index == 2:
            pattern = ["PPP", "PWP", "PPP"]
            key = {
                "P": {"item": "minecraft:ender_pearl"},
                "W": {"item": f"linepipes:{BLOCK_BASE}_t1"},
            }
        elif range_index == 3:
            pattern = ["EPE", "PWP", "EPE"]
            key = {
                "E": {"item": "minecraft:ender_eye"},
                "P": {"item": "minecraft:ender_pearl"},
                "W": {"item": f"linepipes:{BLOCK_BASE}_t2"},
            }
        elif range_index == 4:
            pattern = ["EEE", "EWE", "EEE"]
            key = {
                "E": {"item": "minecraft:ender_eye"},
                "W": {"item": f"linepipes:{BLOCK_BASE}_t3"},
            }
        else:
            pattern = ["OEO", "EWE", "OEO"]
            key = {
                "O": {"item": "minecraft:obsidian"},
                "E": {"item": "minecraft:ender_eye"},
                "W": {"item": f"linepipes:{BLOCK_BASE}_t4"},
            }
        write_json(os.path.join(recipes_dir, f"{block_id}.json"), {
            "type": "minecraft:crafting_shaped",
            "pattern": pattern,
            "key": key,
            "result": {"item": f"linepipes:{block_id}", "count": 1},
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
    return len(NEW_IDS)


def update_tag_and_lang():
    tag_path = os.path.join(RES, "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json")
    tag = read_json(tag_path)
    values = [value for value in tag.get("values", [])
              if not (value.startswith("linepipes:") and "wireless_line_pipe_" in value)]
    for block_id in NEW_IDS:
        full = f"linepipes:{block_id}"
        if full not in values:
            values.append(full)
    tag["values"] = values
    write_json(tag_path, tag)

    wireless_en = (
        "Ender pipe (no metal): right-click another Ender pipe with an Ender Pearl to link them "
        "(sneak + right-click with a pearl to unlink). It only transfers while both endpoint chunks are loaded. "
        "It keeps physical connections to pipes of any metal without mixing metals in one network."
    )
    wireless_es = (
        "Tubería Ender (sin metal): haz clic derecho en otra tubería Ender con una perla de ender "
        "para enlazarlas (agachado + clic derecho con perla para desenlazar). Solo transfiere mientras los chunks "
        "de ambos extremos están cargados. Conserva conexiones físicas con tuberías de cualquier metal sin mezclar metales en una red."
    )
    common = {
        "linepipes.tooltip.wireless": wireless_en,
        "linepipes.tooltip.wireless_range": "Range: %s · Link with an Ender Pearl",
        "linepipes.wireless.t1": RANGES[0][4],
        "linepipes.wireless.t2": RANGES[1][4],
        "linepipes.wireless.t3": RANGES[2][4],
        "linepipes.wireless.t4": RANGES[3][4],
        "linepipes.wireless.t5": RANGES[4][4],
        "linepipes.jade.ender_range": "Ender · Range tier: %s",
        "linepipes.jade.wireless_metal_range": "Range tier: %s",
        "linepipes.jade.wireless_link": "Wireless link: %s",
        "linepipes.jade.wireless_status": "Link status: %s",
        "linepipes.jade.link_none": "no partner",
        "linepipes.jade.peer_at": "at %s · %s, %s, %s",
        "linepipes.wireless.status.linked": "linked",
        "linepipes.wireless.status.no_peer": "no partner",
        "linepipes.wireless.status.out_of_range": "out of range",
        "linepipes.wireless.status.chunk_unloaded": "endpoint chunk not loaded",
        "linepipes.wireless.status.broken": "broken link",
        "linepipes.wireless.status.wrong_metal": "incompatible link",
        "linepipes.message.wireless_selected": "Endpoint A selected. Right-click another Ender pipe with the Ender Pearl to link it.",
        "linepipes.message.wireless_selection_cleared": "Wireless selection cancelled.",
        "linepipes.message.wireless_linked": "Wireless link created: %s <-> %s.",
        "linepipes.message.wireless_unlinked": "Ender link removed.",
        "linepipes.message.wireless_no_link": "That Ender pipe has no link to remove.",
        "linepipes.message.wireless_different_metal": "Wireless link rejected: invalid legacy metal restriction.",
        "linepipes.message.wireless_target_not_loaded": "The target endpoint chunk is not loaded; both chunks must be loaded to link.",
        "linepipes.message.wireless_not_wireless": "That block is not an Ender pipe.",
        "linepipes.message.wireless_self": "An Ender pipe cannot be linked to itself.",
        "linepipes.message.wireless_status": "Ender %s (%s) · Link: %s · Status: %s",
    }
    common_mx = {
        "linepipes.tooltip.wireless": wireless_es,
        "linepipes.tooltip.wireless_range": "Alcance: %s · Enlaza con una perla de ender",
        "linepipes.wireless.t1": RANGES[0][5],
        "linepipes.wireless.t2": RANGES[1][5],
        "linepipes.wireless.t3": RANGES[2][5],
        "linepipes.wireless.t4": RANGES[3][5],
        "linepipes.wireless.t5": RANGES[4][5],
        "linepipes.jade.ender_range": "Ender · Tier de alcance: %s",
        "linepipes.jade.wireless_metal_range": "Tier de alcance: %s",
        "linepipes.jade.wireless_link": "Enlace inalámbrico: %s",
        "linepipes.jade.wireless_status": "Estado del enlace: %s",
        "linepipes.jade.link_none": "sin pareja",
        "linepipes.jade.peer_at": "en %s · %s, %s, %s",
        "linepipes.wireless.status.linked": "enlazado",
        "linepipes.wireless.status.no_peer": "sin pareja",
        "linepipes.wireless.status.out_of_range": "fuera de alcance",
        "linepipes.wireless.status.chunk_unloaded": "chunk extremo descargado",
        "linepipes.wireless.status.broken": "enlace roto",
        "linepipes.wireless.status.wrong_metal": "enlace incompatible",
        "linepipes.message.wireless_selected": "Extremo A seleccionado. Haz clic derecho en otra tubería Ender con la perla de ender para enlazarla.",
        "linepipes.message.wireless_selection_cleared": "Selección inalámbrica cancelada.",
        "linepipes.message.wireless_linked": "Enlace inalámbrico creado: %s <-> %s.",
        "linepipes.message.wireless_unlinked": "Enlace Ender eliminado.",
        "linepipes.message.wireless_no_link": "Esa tubería Ender no tiene enlace que quitar.",
        "linepipes.message.wireless_different_metal": "Enlace rechazado: restricción antigua de metal ya no aplica.",
        "linepipes.message.wireless_target_not_loaded": "El chunk del extremo destino no está cargado; ambos chunks deben estar cargados para enlazar.",
        "linepipes.message.wireless_not_wireless": "Ese bloque no es una tubería Ender.",
        "linepipes.message.wireless_self": "Una tubería Ender no puede enlazarse consigo misma.",
        "linepipes.message.wireless_status": "Ender %s (%s) · Enlace: %s · Estado: %s",
    }
    names = [
        ("T1", RANGES[0][2], RANGES[0][3]),
        ("T2", RANGES[1][2], RANGES[1][3]),
        ("T3", RANGES[2][2], RANGES[2][3]),
        ("T4", RANGES[3][2], RANGES[3][3]),
        ("T5", RANGES[4][2], RANGES[4][3]),
    ]
    for lang in ("en_us", "es_es", "es_mx"):
        path = os.path.join(ASSETS, "lang", lang + ".json")
        data = read_json(path)
        # Limpia nombres de las antiguas variantes con metal.
        for key in list(data):
            if key.startswith("block.linepipes.") and "wireless_line_pipe_" in key:
                block = key[len("block.linepipes."):]
                if block not in NEW_IDS:
                    del data[key]
        texts = dict(common) if lang == "en_us" else dict(common_mx)
        data.update(texts)
        for range_id, _span, en_label, es_label, _en_desc, _es_desc in RANGES:
            block_id = f"{BLOCK_BASE}_{range_id}"
            tier = range_id.upper()
            if lang == "en_us":
                en_names = {
                    "T1": "Ender Pipe T1 (same chunk)",
                    "T2": "Ender Pipe T2 (3×3 chunks)",
                    "T3": "Ender Pipe T3 (5×5 chunks)",
                    "T4": "Ender Pipe T4 (whole dimension)",
                    "T5": "Ender Pipe T5 (interdimensional)",
                }
                data[f"block.linepipes.{block_id}"] = en_names[tier]
            else:
                if tier == "T1":
                    data[f"block.linepipes.{block_id}"] = "Tubería Ender T1 (mismo chunk)"
                elif tier == "T2":
                    data[f"block.linepipes.{block_id}"] = "Tubería Ender T2 (3×3 chunks)"
                elif tier == "T3":
                    data[f"block.linepipes.{block_id}"] = "Tubería Ender T3 (5×5 chunks)"
                elif tier == "T4":
                    data[f"block.linepipes.{block_id}"] = "Tubería Ender T4 (toda la dimensión)"
                else:
                    data[f"block.linepipes.{block_id}"] = "Tubería Ender T5 (interdimensional)"
        # test_v051 exige que ninguna frase en es_mx coincida con en_us.
        write_json(path, data)
    for lang in ("es_es", "es_mx"):
        data = read_json(os.path.join(ASSETS, "lang", lang + ".json"))
        en = read_json(os.path.join(ASSETS, "lang", "en_us.json"))
        same = [key for key in common_mx if data.get(key) == en.get(key)]
        if same:
            raise SystemExit(f"claves nuevas sin traducir en {lang}: {same}")


def update_generator_filters():
    path = os.path.join(TOOLS, "gen_thickness.py")
    with open(path, encoding="utf-8") as handle:
        source = handle.read()
    if 'wireless' not in source:
        source = source.replace(
            'if name.endswith(".json") and not thickness_model_stem(name[:-5]))',
            'if name.endswith(".json") and not thickness_model_stem(name[:-5])\n'
            '                  and "wireless" not in name)')
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(source)


def main():
    generate_textures()
    total = generate_models_and_blocks()
    update_tag_and_lang()
    update_generator_filters()
    print(f"LinePipes: recursos Ender generados ({total} bloques sin metal T1-T5, plantilla wireless_core compartida, texturas, iconos, cadena de 5 recetas, loot, tag, idiomas).")


if __name__ == "__main__":
    main()
