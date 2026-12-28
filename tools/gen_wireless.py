"""Genera los recursos de las tuberias inalambricas H5-F1 (LinePipes 1.1.0).

Cuatro metales x cinco tiers de alcance (T1..T5) = 20 bloques e items.
Cada bloque conserva el grosor 1x de las tuberias fisicas (marco metalico +
ventana de vidrio, con acento morado de Perla de Ender y una perla interior
con 1..5 puntos segun el tier de alcance). Los 91 modelos base de 1x se
replican por metal/etapa/tier (455 modelos), con blockstate multipart de 13
entradas por etapa, modelo e icono de item, receta con Perla de Ender, loot
table, tag de pico y textos en en_us, es_es y es_mx.

Uso: python tools/gen_wireless.py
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

SIDES = ("north", "south", "east", "west", "up", "down")

METALS = (
    {
        "id": "copper", "block": "wireless_line_pipe", "pipe": "line_pipe",
        "ingot": "minecraft:copper_ingot", "prefix": "",
        "en": "Copper", "es": "cobre",
        "palette": ((236, 164, 120), (184, 104, 66), (120, 62, 40)),
        "stages": (
            ("none", "", "", "wireless_{r}_"),
        ),
    },
    {
        "id": "iron", "block": "iron_wireless_line_pipe", "pipe": "iron_line_pipe",
        "ingot": "minecraft:iron_ingot", "prefix": "iron_",
        "en": "Iron", "es": "hierro",
        "palette": ((203, 213, 226), (140, 150, 164), (74, 82, 94)),
        "stages": (("none", "iron_", "iron_", "iron_wireless_{r}_"),),
    },
    {
        "id": "gold", "block": "gold_wireless_line_pipe", "pipe": "gold_line_pipe",
        "ingot": "minecraft:gold_ingot", "prefix": "gold_",
        "en": "Gold", "es": "oro",
        "palette": ((255, 224, 120), (224, 178, 62), (140, 104, 30)),
        "stages": (("none", "gold_", "gold_", "gold_wireless_{r}_"),),
    },
    {
        "id": "netherite", "block": "netherite_wireless_line_pipe", "pipe": "netherite_line_pipe",
        "ingot": "minecraft:netherite_ingot", "prefix": "netherite_",
        "en": "Netherite", "es": "netherita",
        "palette": ((168, 154, 178), (102, 88, 112), (54, 46, 62)),
        "stages": (("none", "netherite_", "netherite_", "netherite_wireless_{r}_"),),
    },
)

# id, chunk span (0 = toda la dimension), etiqueta EN, etiqueta ES,
# descripcion de alcance EN, descripcion de alcance ES.
RANGES = (
    ("t1", 1, "Same Chunk (1x1)", "mismo chunk (1x1)",
     "T1 · same chunk (1×1)", "T1 · mismo chunk (1×1)"),
    ("t2", 3, "3x3 Chunks", "3×3 chunks (fragmentos)",
     "T2 · 3×3 chunks", "T2 · 3×3 chunks (fragmentos)"),
    ("t3", 5, "5x5 Chunks", "5×5 chunks (fragmentos)",
     "T3 · 5×5 chunks", "T3 · 5×5 chunks (fragmentos)"),
    ("t4", 0, "Whole Dimension", "toda la dimensión",
     "T4 · whole dimension", "T4 · toda la dimensión"),
    ("t5", -1, "Interdimensional", "entre dimensiones",
     "T5 · interdimensional", "T5 · entre dimensiones (interdimensional)"),
)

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
    for metal in METALS:
        for _, base_prefix, _tex_prefix, _ in metal["stages"]:
            wireless_prefix = f"{base_prefix}wireless_pipe_"
            for kind in ("frame", "core", "arm", "cap"):
                src = os.path.join(block_tex, f"{base_prefix}pipe_{kind}.png")
                width, height, pixels = transform_texture(src, kind)
                write_png(os.path.join(block_tex, f"{wireless_prefix}{kind}.png"),
                          width, height, pixels)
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


def icon_for(metal, index):
    width = height = 16
    pixels = bytearray(width * height * 4)  # transparente
    light, base, dark = metal["palette"]

    def put(x, y, color):
        if 0 <= x < width and 0 <= y < height:
            set_px(pixels, width, x, y, color)

    # Marco metalico 12x10 con esquinas recortadas.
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


def wireless_texture_prefix(metal, stage_index, range_id):
    _, _, _, model_pattern = metal["stages"][stage_index]
    return model_pattern.format(r=range_id)


def generate_models_and_blocks():
    block_models = os.path.join(ASSETS, "models", "block")
    item_models = os.path.join(ASSETS, "models", "item")
    blockstates = os.path.join(ASSETS, "blockstates")
    icons = os.path.join(ASSETS, "textures", "item")
    recipes_dir = os.path.join(DATA, "recipes")
    loot_dir = os.path.join(DATA, "loot_tables", "blocks")
    total_models = 0
    for metal in METALS:
        for stage_index, (stage_name, base_prefix, tex_prefix, _) in enumerate(metal["stages"]):
            src_core = os.path.join(block_models, f"{base_prefix}line_pipe_core.json")
            src_arm_dir = block_models
            for range_id, _span, _en, _es, _en_desc, _es_desc in RANGES:
                wprefix = wireless_texture_prefix(metal, stage_index, range_id)
                wtex = f"{tex_prefix}wireless_pipe_"
                frame_tex = f"linepipes:block/{wtex}frame"
                core_tex = f"linepipes:block/{wtex}core"
                arm_tex = f"linepipes:block/{wtex}arm"
                cap_tex = f"linepipes:block/{wtex}cap"
                pearl_tex = f"linepipes:block/wireless_pearl_{range_id}"

                core = copy.deepcopy(read_json(src_core))
                core["textures"] = {
                    "particle": frame_tex,
                    "glass": core_tex,
                    "frame": frame_tex,
                    "pearl": pearl_tex,
                }
                faces = {side: {"texture": "#pearl", "uv": [0, 0, 16, 16]} for side in SIDES}
                core["elements"].append({
                    "from": [7, 7, 7],
                    "to": [9, 9, 9],
                    "faces": faces,
                })
                write_json(os.path.join(block_models, f"{wprefix}line_pipe_core.json"), core)
                total_models += 1

                for side in SIDES:
                    for suffix, arrow in (("", "out"), ("_in", "in")):
                        src = os.path.join(src_arm_dir,
                                           f"{base_prefix}line_pipe_arm_{side}{suffix}.json")
                        arm = copy.deepcopy(read_json(src))
                        arm["textures"] = {
                            "particle": frame_tex,
                            "side": arm_tex,
                            "cap": cap_tex,
                            "frame": frame_tex,
                        }
                        write_json(os.path.join(block_models,
                                                f"{wprefix}line_pipe_arm_{side}{suffix}.json"), arm)
                        total_models += 1

        # Blockstates, items, iconos, recetas y loot por metal y tier.
        for range_index, (range_id, _span, _en, _es, _en_desc, _es_desc) in enumerate(RANGES, start=1):
            block_id = f"{metal['block']}_{range_id}"
            multipart = []
            for stage_index, (stage_name, _base_prefix, _tex_prefix, _) in enumerate(metal["stages"]):
                wprefix = wireless_texture_prefix(metal, stage_index, range_id)
                stage_when = {}

                def when_with(extra):
                    result = dict(extra)
                    result.update(stage_when)
                    return result

                # Entrada base del nucleo (sin when para metales no cobre).
                core_entry = {"apply": {"model": f"linepipes:block/{wprefix}line_pipe_core"}}
                if stage_when:
                    core_entry["when"] = dict(stage_when)
                multipart.append(core_entry)
                for side in SIDES:
                    for arrow, suffix in (("out", ""), ("in", "_in")):
                        extra = {side: True, f"{side}_arrow": arrow}
                        multipart.append({
                            "when": when_with(extra),
                            "apply": {"model":
                                      f"linepipes:block/{wprefix}line_pipe_arm_{side}{suffix}"},
                        })
            write_json(os.path.join(blockstates, f"{block_id}.json"), {"multipart": multipart})

            write_json(os.path.join(item_models, f"{block_id}.json"), {
                "parent": "minecraft:item/generated",
                "textures": {"layer0": f"linepipes:item/{block_id}"},
            })
            width, height, pixels = icon_for(metal, range_index)
            write_png(os.path.join(icons, f"{block_id}.png"), width, height, pixels)

            previous = f"linepipes:{metal['pipe']}" if range_index == 1 else \
                f"linepipes:{metal['block']}_{RANGES[range_index - 2][0]}"
            if range_index == 1:
                pattern = ["GPG", "PWP", "GPG"]
                key = {
                    "G": {"item": "minecraft:glass"},
                    "P": {"item": "minecraft:ender_pearl"},
                    "W": {"item": previous},
                }
            elif range_index == 2:
                pattern = ["IPI", "PWP", "IPI"]
                key = {
                    "I": {"item": metal["ingot"]},
                    "P": {"item": "minecraft:ender_pearl"},
                    "W": {"item": previous},
                }
            elif range_index == 3:
                pattern = ["PPP", "PWP", "PPP"]
                key = {
                    "P": {"item": "minecraft:ender_pearl"},
                    "W": {"item": previous},
                }
            elif range_index == 4:
                pattern = ["EPE", "PWP", "EPE"]
                key = {
                    "E": {"item": "minecraft:ender_eye"},
                    "P": {"item": "minecraft:ender_pearl"},
                    "W": {"item": previous},
                }
            else:
                pattern = ["EEE", "EWE", "EEE"]
                key = {
                    "E": {"item": "minecraft:ender_eye"},
                    "W": {"item": previous},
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
    return total_models


def update_tag_and_lang():
    tag_path = os.path.join(RES, "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json")
    tag = read_json(tag_path)
    for metal in METALS:
        for range_id, *_rest in RANGES:
            block_id = f"linepipes:{metal['block']}_{range_id}"
            if block_id not in tag["values"]:
                tag["values"].append(block_id)
    write_json(tag_path, tag)

    wireless_en = (
        "Wireless pipe: right-click another wireless pipe of the same metal with an Ender Pearl to link them "
        "(sneak + right-click with a pearl to unlink). It only transfers while both endpoint chunks are loaded."
    )
    wireless_es = (
        "Tubería inalámbrica: haz clic derecho en otra tubería inalámbrica del mismo metal con una perla de ender "
        "para enlazarlas (agachado + clic derecho con perla para desenlazar). Solo transfiere mientras los chunks "
        "de ambos extremos están cargados."
    )
    common = {
        "linepipes.tooltip.wireless": wireless_en,
        "linepipes.tooltip.wireless_range": "Range: %s · Link with an Ender Pearl",
        "linepipes.wireless.t1": RANGES[0][4],
        "linepipes.wireless.t2": RANGES[1][4],
        "linepipes.wireless.t3": RANGES[2][4],
        "linepipes.wireless.t4": RANGES[3][4],
        "linepipes.wireless.t5": RANGES[4][4],
        "linepipes.jade.wireless_metal_range": "Metal: %s · Range tier: %s",
        "linepipes.jade.wireless_link": "Wireless link: %s",
        "linepipes.jade.wireless_status": "Link status: %s",
        "linepipes.jade.link_none": "no partner",
        "linepipes.jade.peer_at": "at %s · %s, %s, %s",
        "linepipes.wireless.status.linked": "linked",
        "linepipes.wireless.status.no_peer": "no partner",
        "linepipes.wireless.status.out_of_range": "out of range",
        "linepipes.wireless.status.chunk_unloaded": "endpoint chunk not loaded",
        "linepipes.wireless.status.broken": "broken link",
        "linepipes.wireless.status.wrong_metal": "different metal",
        "linepipes.message.wireless_selected": "Endpoint A selected. Right-click another wireless pipe with the Ender Pearl to link it.",
        "linepipes.message.wireless_selection_cleared": "Wireless selection cancelled.",
        "linepipes.message.wireless_linked": "Wireless link created: %s <-> %s.",
        "linepipes.message.wireless_unlinked": "Wireless link removed.",
        "linepipes.message.wireless_no_link": "That wireless pipe has no link to remove.",
        "linepipes.message.wireless_different_metal": "Wireless link rejected: both endpoints must use the same metal.",
        "linepipes.message.wireless_target_not_loaded": "The target endpoint chunk is not loaded; both chunks must be loaded to link.",
        "linepipes.message.wireless_not_wireless": "That block is not a wireless pipe.",
        "linepipes.message.wireless_self": "A wireless pipe cannot be linked to itself.",
        "linepipes.message.wireless_status": "Wireless %s (%s) · Link: %s · Status: %s",
    }
    common_mx = {
        "linepipes.tooltip.wireless": wireless_es,
        "linepipes.tooltip.wireless_range": "Alcance: %s · Enlaza con una perla de ender",
        "linepipes.wireless.t1": RANGES[0][5],
        "linepipes.wireless.t2": RANGES[1][5],
        "linepipes.wireless.t3": RANGES[2][5],
        "linepipes.wireless.t4": RANGES[3][5],
        "linepipes.wireless.t5": RANGES[4][5],
        "linepipes.jade.wireless_metal_range": "Metal: %s · Tier de alcance: %s",
        "linepipes.jade.wireless_link": "Enlace inalámbrico: %s",
        "linepipes.jade.wireless_status": "Estado del enlace: %s",
        "linepipes.jade.link_none": "sin pareja",
        "linepipes.jade.peer_at": "en %s · %s, %s, %s",
        "linepipes.wireless.status.linked": "enlazado",
        "linepipes.wireless.status.no_peer": "sin pareja",
        "linepipes.wireless.status.out_of_range": "fuera de alcance",
        "linepipes.wireless.status.chunk_unloaded": "chunk extremo descargado",
        "linepipes.wireless.status.broken": "enlace roto",
        "linepipes.wireless.status.wrong_metal": "metal incompatible",
        "linepipes.message.wireless_selected": "Extremo A seleccionado. Haz clic derecho en otra tubería inalámbrica con la perla de ender para enlazarla.",
        "linepipes.message.wireless_selection_cleared": "Selección inalámbrica cancelada.",
        "linepipes.message.wireless_linked": "Enlace inalámbrico creado: %s <-> %s.",
        "linepipes.message.wireless_unlinked": "Enlace inalámbrico eliminado.",
        "linepipes.message.wireless_no_link": "Esa tubería inalámbrica no tiene enlace que quitar.",
        "linepipes.message.wireless_different_metal": "Enlace rechazado: ambos extremos deben ser del mismo metal.",
        "linepipes.message.wireless_target_not_loaded": "El chunk del extremo destino no está cargado; ambos chunks deben estar cargados para enlazar.",
        "linepipes.message.wireless_not_wireless": "Ese bloque no es una tubería inalámbrica.",
        "linepipes.message.wireless_self": "Una tubería inalámbrica no puede enlazarse consigo misma.",
        "linepipes.message.wireless_status": "Inalámbrica %s (%s) · Enlace: %s · Estado: %s",
    }
    for lang in ("en_us", "es_es", "es_mx"):
        path = os.path.join(ASSETS, "lang", lang + ".json")
        data = read_json(path)
        if lang == "en_us":
            texts = dict(common)
        else:
            texts = dict(common_mx)
        data.update(texts)
        for metal in METALS:
            for range_id, _span, en_label, es_label, _en_desc, _es_desc in RANGES:
                block_id = f"{metal['block']}_{range_id}"
                key = f"block.linepipes.{block_id}"
                if lang == "en_us":
                    data[key] = f"{metal['en']} Wireless Line Pipe {range_id.upper()} ({en_label})"
                else:
                    data[key] = f"Tubería inalámbrica de {metal['es']} {range_id.upper()} ({es_label})"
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
    print(f"LinePipes: recursos inalambricos generados (20 bloques, {total} modelos, texturas, iconos, recetas, loot, tag, idiomas).")


if __name__ == "__main__":
    main()
