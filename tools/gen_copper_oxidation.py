"""Genera texturas, modelos y blockstate de las etapas de oxidación del Cobre (H3-F3).

Etapas: none (modelos originales del Cobre), exposed, weathered y oxidized.
Cada etapa nueva tiene 4 texturas 16x16 (core, arm, cap, frame), 13 modelos
(core + 6 brazos x out/in) y el blockstate de cobre pasa a 52 entradas
multipart (4 etapas x 13) seleccionadas por la propiedad `oxidation`.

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
    tex = os.path.join(ASSETS, "textures", "block")
    models = os.path.join(ASSETS, "models", "block")
    changed = []
    for stage, prefix, blend in STAGES:
        for kind in ("core", "arm", "cap", "frame"):
            src = os.path.join(tex, f"pipe_{kind}.png")
            dst = os.path.join(tex, f"{prefix}pipe_{kind}.png")
            recolor(src, dst, blend)
            changed.append(os.path.relpath(dst, RES))

        # Modelo del nucleo.
        with open(os.path.join(models, "line_pipe_core.json"), encoding="utf-8") as handle:
            core = json.load(handle)
        for key in ("particle", "glass", "frame"):
            tex_name = core["textures"].get(key, "")
            if tex_name.endswith("pipe_core"):
                core["textures"][key] = f"linepipes:block/{prefix}pipe_core"
            elif tex_name.endswith("pipe_frame"):
                core["textures"][key] = f"linepipes:block/{prefix}pipe_frame"
        write_json(os.path.join(models, f"{prefix}line_pipe_core.json"), core)
        changed.append(f"models/block/{prefix}line_pipe_core.json")

        for side in MODEL_SIDES:
            for suffix in ("", "_in"):
                name = f"line_pipe_arm_{side}{suffix}.json"
                with open(os.path.join(models, name), encoding="utf-8") as handle:
                    arm = json.load(handle)
                for key, value in list(arm["textures"].items()):
                    if value.endswith("pipe_arm"):
                        arm["textures"][key] = f"linepipes:block/{prefix}pipe_arm"
                    elif value.endswith("pipe_cap"):
                        arm["textures"][key] = f"linepipes:block/{prefix}pipe_cap"
                    elif value.endswith("pipe_frame"):
                        arm["textures"][key] = f"linepipes:block/{prefix}pipe_frame"
                write_json(os.path.join(models, f"{prefix}line_pipe_arm_{side}{suffix}.json"), arm)
                changed.append(f"models/block/{prefix}line_pipe_arm_{side}{suffix}.json")

    # Blockstate de Cobre: 52 entradas (4 etapas x 13) con condicion oxidation.
    with open(os.path.join(models, "line_pipe_core.json"), encoding="utf-8") as handle:
        pass
    with open(os.path.join(ASSETS, "blockstates", "line_pipe.json"), encoding="utf-8") as handle:
        original = json.load(handle)["multipart"]
    # Solo las 13 entradas sin oxidation (idempotente si se ejecuta dos veces).
    base_entries = [entry for entry in original
                    if "oxidation" not in entry.get("when", {})]
    assert len(base_entries) == 13, len(base_entries)
    stages_all = [("none", "")] + [(stage, prefix) for stage, prefix, _ in STAGES]
    multipart = []
    for stage, prefix in stages_all:
        for entry in base_entries:
            new_entry = copy.deepcopy(entry)
            when = dict(new_entry.get("when", {}))
            when["oxidation"] = stage
            new_entry["when"] = when
            model = new_entry["apply"]["model"]
            model = model.replace("linepipes:block/", f"linepipes:block/{prefix}")
            new_entry["apply"]["model"] = model
            multipart.append(new_entry)
    write_json(os.path.join(ASSETS, "blockstates", "line_pipe.json"), {"multipart": multipart})
    changed.append("blockstates/line_pipe.json (52 entradas)")
    return changed


if __name__ == "__main__":
    files = generate()
    print(f"LinePipes: {len(files)} recursos de oxidación del Cobre generados (3 etapas + blockstate de 4 etapas).")
