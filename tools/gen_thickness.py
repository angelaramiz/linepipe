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


def base_models():
    models_dir = os.path.join(ASSETS, "models", "block")
    return sorted(name[:-5] for name in os.listdir(models_dir)
                  if name.endswith(".json") and not thickness_model_stem(name[:-5])
                  and "wireless" not in name
                  and "liquid_" not in name and name != "test_tank.json")


def thickness_model_stem(stem):
    """True si el nombre de modelo ya pertenece a un grosor 2x/4x/8x."""
    return bool(re.search(r"_(2x|4x|8x)_line_pipe_", stem))


def model_stem_for(stem, thickness):
    tag = thickness[0]
    match = re.match(r"^copper_(exposed|weathered|oxidized)_(line_pipe_.*)$", stem)
    if match:
        return f"copper_{match.group(1)}_{tag}_{match.group(2)}"
    match = re.match(r"^(iron|gold|netherite)_(line_pipe_.*)$", stem)
    if match:
        return f"{match.group(1)}_{tag}_{match.group(2)}"
    match = re.match(r"^(line_pipe_.*)$", stem)
    if match:
        return f"copper_{tag}_{match.group(1)}"
    raise ValueError(f"modelo base no reconocido: {stem}")


ARM_NEGATIVE = {"north", "west", "down"}


def scaled_model(stem, factor):
    model = read_json(os.path.join(ASSETS, "models", "block", stem + ".json"))
    arm = re.search(r"_arm_(north|south|east|west|up|down)(?:_in)?$", stem)
    if arm:
        side = arm.group(1)
        axis = ARM_AXIS[side]
        negative = side in ARM_NEGATIVE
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
                    # El brazo nace en el borde 0/16 y se recorta hasta la cara
                    # del nucleo escalado: 0..6 -> 0..inner o 10..16 -> inner..16.
                    if negative:
                        scaled = value * inner / 6.0
                    else:
                        scaled = inner + (value - 10.0) * (16.0 - inner) / 6.0
                else:
                    scaled = 8.0 + (value - 8.0) * factor_perp
                coords[index] = round(scaled, 3)
    return model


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
    models_dir = os.path.join(ASSETS, "models", "block")
    blockstates_dir = os.path.join(ASSETS, "blockstates")
    items_dir = os.path.join(ASSETS, "models", "item")
    textures_dir = os.path.join(ASSETS, "textures", "item")
    recipes_dir = os.path.join(DATA, "recipes")
    loot_dir = os.path.join(DATA, "loot_tables", "blocks")
    changed = []
    base_stems = base_models()

    # 1) Modelos de bloque escalados para cada grosor.
    mappings = {}
    for tag, factor, _, _, _ in THICKNESSES:
        mapping = {}
        for stem in base_stems:
            new_stem = model_stem_for(stem, (tag,))
            mapping[stem] = new_stem
            write_json(os.path.join(models_dir, new_stem + ".json"), scaled_model(stem, factor))
            changed.append(f"models/block/{new_stem}.json")
        mappings[tag] = mapping

    # 2) Blockstates: se reemplazan las referencias de modelo base por las del grosor.
    for _, pipe_id, _, _ in TIERS:
        base_state = read_json(os.path.join(blockstates_dir, pipe_id + ".json"))
        for tag, _, _, _, _ in THICKNESSES:
            new_pipe = f"{pipe_id}_{tag}"
            text = json.dumps(base_state, ensure_ascii=False)
            for base_stem, new_stem in sorted(mappings[tag].items(), key=lambda kv: -len(kv[0])):
                text = text.replace(f"linepipes:block/{base_stem}\"", f"linepipes:block/{new_stem}\"")
            state = json.loads(text)
            # Validación: ningún modelo debe quedar con nombre base.
            for entry in state.get("multipart", []):
                ref = entry.get("apply", {}).get("model", "")
                stem = ref.split("/", 1)[-1]
                if os.path.basename(stem) in base_stems:
                    raise ValueError(f"blockstate {new_pipe} conserva modelo base {ref}")
            write_json(os.path.join(blockstates_dir, new_pipe + ".json"), state)
            changed.append(f"blockstates/{new_pipe}.json")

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
