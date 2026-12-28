"""Genera los recursos del Adaptador universal (H4-F3).

Crea textura de bloque e icono 16x16, los 7 modelos de bloque (cuerpo central
+ 6 tetones por cara), el blockstate multipart por caras conectadas, el modelo
de item, la receta (4 lingotes de hierro + 1 vidrio -> 2 adaptadores), la loot
table, el tag de pico y los nombres en en_us/es_es/es_mx.

Uso: python tools/gen_adapter.py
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
from gen_netherite import encode_png  # noqa: E402


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def pixels_metal(icon=False):
    w = h = 16
    out = bytearray(w * h * 4)
    edge = (43, 47, 54, 255)
    dark = (74, 82, 94, 255)
    base = (140, 150, 164, 255)
    light = (203, 213, 226, 255)
    copper = (184, 104, 66, 255)
    copper_hi = (236, 164, 120, 255)
    glass = (164, 202, 212, 255)

    def put(x, y, color):
        if 0 <= x < w and 0 <= y < h:
            out[(y * w + x) * 4:(y * w + x) * 4 + 4] = bytes(color)

    if not icon:
        for y in range(h):
            for x in range(w):
                border = x in (0, 15) or y in (0, 15)
                if border:
                    put(x, y, edge)
                elif x in (1, 14) or y in (1, 14):
                    put(x, y, light)
                elif x in (2, 13) or y in (2, 13):
                    put(x, y, dark)
                else:
                    # placa con remache central y anillo de vidrio
                    put(x, y, base)
        for cx, cy in ((4, 4), (11, 4), (4, 11), (11, 11)):
            put(cx, cy, copper_hi)
            put(cx + 1, cy, copper)
            put(cx, cy + 1, copper)
            put(cx + 1, cy + 1, dark)
        for y in range(4, 12):
            for x in range(4, 12):
                dx, dy = abs(x - 7.5), abs(y - 7.5)
                if dx <= 2.5 and dy <= 2.5:
                    put(x, y, glass if dx < 1.5 or dy < 1.5 else copper)
    else:
        # Icono de item: caja adaptadora con anillo y remaches.
        for y in range(2, 14):
            for x in range(2, 14):
                corner = (x in (2, 13)) and (y in (2, 13))
                if corner:
                    continue
                if x in (2, 13) or y in (2, 13):
                    put(x, y, edge)
                elif x in (3, 12) or y in (3, 12):
                    put(x, y, light)
                else:
                    put(x, y, base)
        for cx, cy in ((4, 4), (11, 4), (4, 11), (11, 11)):
            put(cx, cy, copper_hi)
        for y in range(6, 10):
            for x in range(6, 10):
                put(x, y, glass if x in (6, 9) or y in (6, 9) else copper)
        for x in range(5, 11):
            put(x, 5, dark)
            put(x, 10, dark)
    return w, h, out


def main():
    tex_dir = os.path.join(ASSETS, "textures")
    with open(os.path.join(tex_dir, "block", "adapter.png"), "wb") as handle:
        w, h, pixels = pixels_metal(False)
        handle.write(encode_png(w, h, pixels))
    with open(os.path.join(tex_dir, "item", "adapter.png"), "wb") as handle:
        w, h, pixels = pixels_metal(True)
        handle.write(encode_png(w, h, pixels))

    sides = ("north", "south", "west", "east", "up", "down")
    # Tetones: empiezan 0.06 px dentro del bloque (no coplanares con las tapas
    # de los haces en la cara compartida) y penetran 0.06 px en el cuerpo
    # central (2.56 > 2.5) para que la union no tenga caras coincidentes.
    faces = {
        "north": ((4.5, 4.5, 0.06), (11.5, 11.5, 2.56)),
        "south": ((4.5, 4.5, 13.44), (11.5, 11.5, 15.94)),
        "west": ((0.06, 4.5, 4.5), (2.56, 11.5, 11.5)),
        "east": ((13.44, 4.5, 4.5), (15.94, 11.5, 11.5)),
        "down": ((4.5, 0.06, 4.5), (11.5, 2.56, 11.5)),
        "up": ((4.5, 13.44, 4.5), (11.5, 15.94, 11.5)),
    }
    all_faces = {side: {"texture": "#all", "uv": [0, 0, 16, 16]} for side in sides}
    models = os.path.join(ASSETS, "models", "block")
    write_json(os.path.join(models, "adapter_core.json"), {
        "parent": "block/block",
        "render_type": "minecraft:cutout",
        "textures": {"particle": "linepipes:block/adapter", "all": "linepipes:block/adapter"},
        "elements": [{"from": [2.5, 2.5, 2.5], "to": [13.5, 13.5, 13.5], "faces": all_faces}],
    })
    for side in sides:
        start, end = faces[side]
        write_json(os.path.join(models, f"adapter_arm_{side}.json"), {
            "parent": "block/block",
            "render_type": "minecraft:cutout",
            "textures": {"particle": "linepipes:block/adapter", "all": "linepipes:block/adapter"},
            "elements": [{"from": list(start), "to": list(end), "faces": all_faces}],
        })
    multipart = [{"apply": {"model": "linepipes:block/adapter_core"}}]
    for side in sides:
        multipart.append({
            "when": {side: True},
            "apply": {"model": f"linepipes:block/adapter_arm_{side}"},
        })
    write_json(os.path.join(ASSETS, "blockstates", "adapter.json"), {"multipart": multipart})

    write_json(os.path.join(ASSETS, "models", "item", "adapter.json"), {
        "parent": "minecraft:item/generated",
        "textures": {"layer0": "linepipes:item/adapter"},
    })
    write_json(os.path.join(DATA, "recipes", "adapter.json"), {
        "type": "minecraft:crafting_shaped",
        "pattern": [" I ", "IGI", " I "],
        "key": {
            "I": {"item": "minecraft:iron_ingot"},
            "G": {"item": "minecraft:glass"},
        },
        "result": {"item": "linepipes:adapter", "count": 2},
    })
    write_json(os.path.join(DATA, "loot_tables", "blocks", "adapter.json"), {
        "type": "minecraft:block",
        "pools": [{
            "rolls": 1,
            "entries": [{"type": "minecraft:item", "name": "linepipes:adapter"}],
            "conditions": [{"condition": "minecraft:survives_explosion"}],
        }],
    })

    tag_path = os.path.join(RES, "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json")
    with open(tag_path, encoding="utf-8") as handle:
        tag = json.load(handle)
    if "linepipes:adapter" not in tag["values"]:
        tag["values"].append("linepipes:adapter")
    write_json(tag_path, tag)

    names = {
        "en_us": "Pipe Adapter",
        "es_es": "Adaptador de tubería",
        "es_mx": "Adaptador de tubería",
    }
    for lang, name in names.items():
        path = os.path.join(ASSETS, "lang", lang + ".json")
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        data["block.linepipes.adapter"] = name
        data["linepipes.tooltip.adapter"] = (
            "Connects pipes of different thickness of the same metal. The flow is limited by the slowest section. "
            "It does not mix metals and does not connect to inventories without a port." if lang == "en_us" else
            "Conecta tuberías de distinto grosor del mismo metal. El caudal lo limita el tramo más lento. "
            "No mezcla metales ni conecta a inventarios sin puerto."
        )
        write_json(path, data)
    print("LinePipes: recursos del Adaptador universal generados (texturas, 7 modelos, blockstate, item, receta, loot, tag, idiomas).")


if __name__ == "__main__":
    main()
