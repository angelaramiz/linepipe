"""Genera texturas, modelos y blockstate de las etapas de oxidación del Cobre (H3-F3).

Etapas: none (texturas originales del Cobre), exposed, weathered y oxidized.
Cada etapa nueva tiene 4 texturas 16x16 (core, arm, cap, frame). La geometria
1x es una sola plantilla compartida y el cliente elige la paleta de la etapa
segun la propiedad `oxidation`; el blockstate de cobre es una unica variante
proxy (el comportamiento de estados no cambia).

La oxidación visual es una mezcla de la paleta de cobre con la pátina verde
(35% expuesto, 65% desgastado, 100% oxidado). El triángulo de los brazos se
conserva blanco/gris; solo cambia el vidrio y el metal. Alpha 0/255 intacto en
core y arm; cap/frame opacos.
"""

import copy
import json
import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from check_models import decode_png  # noqa: E402
from gen_netherite import encode_png  # noqa: E402
import model_templates as MT  # noqa: E402

STAGES = (
    ("exposed", "copper_exposed_", 0.35),
    ("weathered", "copper_weathered_", 0.65),
    ("oxidized", "copper_oxidized_", 1.0),
)

COPPER_TO_PATINA = {
    (62, 28, 18): (35, 78, 68),
    (84, 38, 24): (45, 98, 86),
    (118, 56, 36): (64, 128, 112),
    (172, 86, 56): (92, 160, 142),
    (214, 118, 82): (130, 196, 178),
    (244, 156, 116): (178, 224, 210),
    # Vidrio: se conserva claro pero con tinte verdoso de pátina.
    (207, 230, 242): (182, 214, 198),
    (244, 251, 255): (224, 242, 230),
    (169, 210, 230): (150, 190, 172),
    (228, 238, 244): (208, 228, 214),
}

MODEL_SIDES = ("down", "up", "north", "south", "west", "east")


def recolor(src, dst, blend):
    width, height, pixels = decode_png(src)
    out = bytearray(pixels)
    for i in range(0, len(out), 4):
        if out[i + 3] == 0:
            continue
        rgb = (out[i], out[i + 1], out[i + 2])
        if rgb in COPPER_TO_PATINA:
            target = COPPER_TO_PATINA[rgb]
            out[i], out[i + 1], out[i + 2] = (
                round(rgb[c] * (1.0 - blend) + target[c] * blend) for c in range(3)
            )
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as handle:
        handle.write(encode_png(width, height, out))


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def generate():
    """Recolorea las 12 texturas de patina; la geometria 1x es compartida.

    El cliente elige la paleta de la etapa segun la propiedad oxidation; el
    blockstate sigue siendo una unica variante proxy al modelo dinamico.
    """
    tex = os.path.join(ASSETS, "textures", "block")
    changed = []
    for stage, prefix, blend in STAGES:
        for kind in ("core", "arm", "cap", "frame"):
            src = os.path.join(tex, f"pipe_{kind}.png")
            dst = os.path.join(tex, f"{prefix}pipe_{kind}.png")
            recolor(src, dst, blend)
            changed.append(os.path.relpath(dst, RES))
    MT.proxy_blockstate("line_pipe")
    MT.update_bindings(blocks={"line_pipe": {
        "kind": "pipe", "geom": "item_1x",
        "palette_property": "oxidation",
        "palettes": MT.oxidation_item_palettes(),
    }})
    changed.append("blockstates/line_pipe.json (variante proxy unica)")
    changed.append("model_bindings.json (paletas de oxidacion)")
    return changed


if __name__ == "__main__":
    files = generate()
    print(f"LinePipes: {len(files)} recursos de oxidación del Cobre generados (3 etapas + blockstate de 4 etapas).")
