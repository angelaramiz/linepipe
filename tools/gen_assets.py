"""Genera las plantillas 1x, blockstate, loot table y modelo de item del Cobre.

Las texturas (pipe_core, pipe_arm, pipe_cap, pipe_frame) las generan
tools/gen-textures.mjs y los generadores de tiers. La geometria 1x aprobada
(13 elementos de nucleo + 6 brazos de 9 elementos) se guarda una sola vez como
plantillas geo/item_1x_*.json con texturas centinela; el cliente compone los
quads y aplica las texturas de cada metal, etapa de oxidacion o variante.
El blockstate de los bloques dinamicos es una unica variante proxy.

Uso: python tools/gen_assets.py
"""

import copy
import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
RES = os.path.join(ROOT, "src", "main", "resources")
MOD = "linepipes"
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import model_templates as MT  # noqa: E402


def write_models():
    geometry = MT.onex_geometry()
    MT.write_proxy_model()
    MT.write_template("item_1x_core", {"frame": "frame", "glass": "glass"},
                      geometry["core"])
    for side in MT.DIRECTIONS:
        arm = MT.enforce_arm_arrows({"elements": copy.deepcopy(geometry["arm"][side])},
                                    side)["elements"]
        MT.write_template(
            f"item_1x_arm_{side}",
            {"frame": "frame", "side": "side", "cap": "cap"},
            arm)

    MT.proxy_blockstate("line_pipe")
    MT.update_bindings(
        geometries=MT.register_item_geometry("1x"),
        blocks={"line_pipe": {
            "kind": "pipe", "geom": "item_1x",
            "palette_property": "oxidation",
            "palettes": MT.oxidation_item_palettes(),
        }})

    MT.write_json(os.path.join(MT.ASSETS, "models", "item", "line_pipe.json"), {
        "parent": "minecraft:item/generated",
        "textures": {"layer0": f"{MOD}:item/line_pipe"},
    })
    MT.write_json(os.path.join(RES, "data", MOD, "loot_tables", "blocks", "line_pipe.json"), {
        "type": "minecraft:block",
        "pools": [{
            "rolls": 1,
            "entries": [{"type": "minecraft:item", "name": f"{MOD}:line_pipe"}],
            "conditions": [{"condition": "minecraft:survives_explosion"}],
        }],
    })


if __name__ == "__main__":
    write_models()
    print("LinePipes: plantillas 1x (7), blockstate proxy, modelo de item y loot del Cobre generados.")
