"""Genera los recursos de los grosores 2x, 4x y 8x de LinePipes (H4-F1).

Los 91 modelos base de 1x (4 tiers, 4 etapas de oxidación del Cobre) se
replican escalando el ancho 3D alrededor del centro (8,8,8): en el núcleo se
escalan los 3 ejes y en los brazos solo los 2 ejes perpendiculares al brazo
(la longitud 0..16 no cambia). Cada tier/grosor tiene su blockstate, modelo de
ítem, icono, receta con más material y loot table. Los ids 1x originales no
cambian, así que los mundos de v0.9.0 cargan como 1x.

Uso: python tools/gen_thickness.py
"""

import copy
import json
import os
import re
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

THICKNESSES = (
    ("2x", 1.4118, 1.18, "Wide", "Ancha"),
    ("4x", 1.8824, 1.38, "Huge", "Enorme"),
    ("8x", 2.4706, 1.58, "Colossal", "Colosal"),
)

TIERS = (
    ("copper", "line_pipe", "minecraft:copper_ingot", "Cobre"),
    ("iron", "iron_line_pipe", "minecraft:iron_ingot", "Hierro"),
    ("gold", "gold_line_pipe", "minecraft:gold_ingot", "Oro"),
    ("netherite", "netherite_line_pipe", "minecraft:netherite_ingot", "Netherita"),
)

ARM_AXIS = {
    "north": 2, "south": 2,
    "east": 0, "west": 0,
    "up": 1, "down": 1,
}


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


ARM_NEGATIVE = {"north", "west", "down"}


def scaled_template(template, arm_side, factor):
    """Escala la plantilla 1x (nucleo o brazo) alrededor del centro (8,8,8)."""
    model = copy.deepcopy(template)
    if arm_side is not None:
        axis = ARM_AXIS[arm_side]
        negative = arm_side in ARM_NEGATIVE
        inner = 8.0 - 2.0 * factor if negative else 8.0 + 2.0 * factor
    else:
        axis = None
        negative = False
        inner = 0.0
    for element in model.get("elements", []):
        refs = {data.get("texture") for data in element.get("faces", {}).values()}
        is_arm_frame = axis is not None and "#frame" in refs
        factor_perp = factor * 1.012 if is_arm_frame else factor
        for key in ("from", "to"):
            coords = element[key]
            for index in range(3):
                value = coords[index]
                if axis is not None and index == axis:
                    if negative:
                        scaled = value * inner / 6.0
                    else:
                        scaled = inner + (value - 10.0) * (16.0 - inner) / 6.0
                else:
                    scaled = 8.0 + (value - 8.0) * factor_perp
                coords[index] = round(scaled, 3)
    # 1.3.1: garantiza que las flechas #side de los brazos generados apunten
    # hacia fuera (oeste/este incluidos) aunque la plantilla 1x de origen venga
    # con una rotacion invertida.
    return MT.enforce_arm_arrows(model, arm_side)


def stretch_icon(src, dst, factor):
    width, height, pixels = decode_png(src)
    out = bytearray(width * height * 4)
    for y in range(height):
        src_y = int(round(7.5 + (y - 7.5) / factor))
        src_y = max(0, min(height - 1, src_y))
        for x in range(width):
            si = (src_y * width + x) * 4
            di = (y * width + x) * 4
            out[di:di + 4] = pixels[si:si + 4]
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as handle:
        handle.write(encode_png(width, height, out))


def shaped_recipe(pattern, key, result, count):
    return {
        "type": "minecraft:crafting_shaped",
        "pattern": pattern,
        "key": {name: {"item": item} for name, item in key.items()},
        "result": {"item": result, "count": count},
    }


def update_lang():
    names_en = {"copper": "Copper", "iron": "Iron", "gold": "Gold", "netherite": "Netherite"}
    names_es = {"copper": "cobre", "iron": "hierro", "gold": "oro", "netherite": "netherita"}
    en_labels = {tag: label for tag, _, _, label, _ in THICKNESSES}
    es_labels = {tag: label for tag, _, _, _, label in THICKNESSES}
    en_labels["1x"], es_labels["1x"] = "Normal", "Estándar"
    thickness_names = {
        "en_us": {
            "linepipes.thickness.1x": "Normal", "linepipes.thickness.2x": "Wide",
            "linepipes.thickness.4x": "Huge", "linepipes.thickness.8x": "Colossal",
        },
        "es_es": {
            "linepipes.thickness.1x": "Estándar", "linepipes.thickness.2x": "Ancha",
            "linepipes.thickness.4x": "Enorme", "linepipes.thickness.8x": "Colosal",
        },
        "es_mx": {
            "linepipes.thickness.1x": "Estándar", "linepipes.thickness.2x": "Ancha",
            "linepipes.thickness.4x": "Enorme", "linepipes.thickness.8x": "Colosal",
        },
    }
    for lang in ("en_us", "es_es", "es_mx"):
        path = os.path.join(ASSETS, "lang", lang + ".json")
        data = read_json(path)
        data.update(thickness_names[lang])
        for tier_key, pipe_id, _, _ in TIERS:
            for tag in ("1x", "2x", "4x", "8x"):
                block_id = pipe_id if tag == "1x" else f"{pipe_id}_{tag}"
                if lang == "en_us":
                    value = f"{names_en[tier_key]} Line Pipe ({tag} {en_labels[tag]})"
                else:
                    value = f"Tubería de {names_es[tier_key]} ({tag} {es_labels[tag]})"
                data[f"block.linepipes.{block_id}"] = value
        write_json(path, data)


def update_tags():
    path = os.path.join(RES, "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json")
    data = read_json(path)
    values = list(data.get("values", []))
    for _, pipe_id, _, _ in TIERS:
        for tag in ("2x", "4x", "8x"):
            entry = f"linepipes:{pipe_id}_{tag}"
            if entry not in values:
                values.append(entry)
    data["values"] = values
    write_json(path, data)


def generate():
    items_dir = os.path.join(ASSETS, "models", "item")
    textures_dir = os.path.join(ASSETS, "textures", "item")
    recipes_dir = os.path.join(DATA, "recipes")
    loot_dir = os.path.join(DATA, "loot_tables", "blocks")
    changed = []

    # 1) Plantillas escaladas para 2x/4x/8x (7 por grosor: nucleo + 6 brazos).
    base_core = read_json(os.path.join(MT.GEO_DIR, "item_1x_core.json"))
    base_arms = {side: read_json(os.path.join(MT.GEO_DIR, f"item_1x_arm_{side}.json"))
                 for side in MT.DIRECTIONS}
    geometries = {}
    for tag, factor, _, _, _ in THICKNESSES:
        MT.write_json_compact(
            os.path.join(MT.GEO_DIR, f"item_{tag}_core.json"),
            scaled_template(base_core, None, factor))
        for side in MT.DIRECTIONS:
            MT.write_json_compact(
                os.path.join(MT.GEO_DIR, f"item_{tag}_arm_{side}.json"),
                scaled_template(base_arms[side], side, factor))
        geometries.update(MT.register_item_geometry(tag))
        changed.append(f"plantillas geo/item_{tag}_* (7)")

    # 2) Blockstates proxy y enlaces de bloque para cada tier/grosor.
    blocks_bindings = {}
    for tier_key, pipe_id, _, _ in TIERS:
        prefix = "" if tier_key == "copper" else tier_key + "_"
        for tag, _, _, _, _ in THICKNESSES:
            new_pipe = f"{pipe_id}_{tag}"
            MT.proxy_blockstate(new_pipe)
            entry = {"kind": "pipe", "geom": f"item_{tag}"}
            if tier_key == "copper":
                entry["palette_property"] = "oxidation"
                entry["palettes"] = MT.oxidation_item_palettes()
            else:
                entry["palettes"] = {"default": MT.item_palette(prefix)}
            blocks_bindings[new_pipe] = entry
            changed.append(f"blockstates/{new_pipe}.json")
    geometries.update(MT.register_item_geometry("1x"))
    MT.update_bindings(geometries=geometries, blocks=blocks_bindings)

    # 3) Modelos de ítem, iconos, recetas y loot para cada tier/grosor nuevo.
    for tier_key, pipe_id, material, _ in TIERS:
        base_icon = os.path.join(textures_dir, pipe_id + ".png")
        for tag, _, icon_factor, _, _ in THICKNESSES:
            new_pipe = f"{pipe_id}_{tag}"
            write_json(os.path.join(items_dir, new_pipe + ".json"), {
                "parent": "minecraft:item/generated",
                "textures": {"layer0": f"linepipes:item/{new_pipe}"},
            })
            stretch_icon(base_icon, os.path.join(textures_dir, new_pipe + ".png"), icon_factor)
            previous = pipe_id if tag == "2x" else f"{pipe_id}_{'2x' if tag == '4x' else '4x'}"
            count = 2 if tag == "2x" else 1
            write_json(os.path.join(recipes_dir, new_pipe + ".json"), shaped_recipe(
                ["MMM", "MPM", "MMM"],
                {"M": material, "P": f"linepipes:{previous}"},
                f"linepipes:{new_pipe}", count))
            write_json(os.path.join(loot_dir, new_pipe + ".json"), {
                "type": "minecraft:block",
                "pools": [{
                    "rolls": 1,
                    "entries": [{"type": "minecraft:item", "name": f"linepipes:{new_pipe}"}],
                    "conditions": [{"condition": "minecraft:survives_explosion"}],
                }],
            })
            changed.append(f"item/receta/loot {new_pipe}")

    update_lang()
    update_tags()
    return changed


if __name__ == "__main__":
    files = generate()
    print(f"LinePipes: {len(files)} recursos de grosores 2x/4x/8x generados (modelos, blockstates, iconos, recetas, loot, idiomas y tag).")
