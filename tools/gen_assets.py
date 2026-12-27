"""Genera modelos, blockstates y loot tables del prototipo LinePipes.

Las texturas (pipe_core, pipe_arm, pipe_cap y el item pipe_wrench) las generan
tools/gen-textures.mjs y tools/gen_pipe_wrench.py.
Cada brazo tiene dos modelos: el normal (flecha hacia fuera) y el _in
(flecha girada 180 grados, hacia dentro). El blockstate elige uno u otro segun
la propiedad <cara>_arrow del bloque.
Sin dependencias externas: escribe los JSON a mano.
"""

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "src", "main", "resources")
MOD = "linepipes"

SIDES = ("down", "up", "north", "south", "west", "east")

# Rotacion de la textura del brazo (grados, sentido horario) por cara, para que
# la flecha mire hacia fuera a lo largo del brazo. Las caras que no aparecen
# (extremo y cara pegada al nucleo) usan la brida. El modelo _in suma 180.
SIDE_ROTATIONS = {
    "north": {"up": 0, "down": 180, "east": 90, "west": 270},
    "south": {"up": 180, "down": 0, "east": 270, "west": 90},
    "east": {"up": 90, "down": 90, "north": 270, "south": 90},
    "west": {"up": 270, "down": 270, "north": 90, "south": 270},
    "up": {"north": 0, "south": 0, "east": 0, "west": 0},
    "down": {"north": 180, "south": 180, "east": 180, "west": 180},
}


def write_json(rel, data):
    path = os.path.join(RES, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def full_face(texture, rotation=None):
    face = {"texture": texture, "uv": [0, 0, 16, 16]}
    if rotation is not None:
        face["rotation"] = rotation
    return face


def arm_model(box_from, box_to, rotations):
    faces = {
        side: full_face("#side", rotations[side]) if side in rotations else full_face("#cap")
        for side in SIDES
    }
    return {
        "parent": "block/block",
        "textures": {
            "particle": f"{MOD}:block/pipe_arm",
            "side": f"{MOD}:block/pipe_arm",
            "cap": f"{MOD}:block/pipe_cap",
        },
        "elements": [{"from": list(box_from), "to": list(box_to), "faces": faces}],
    }


def write_models():
    core = {
        "parent": "block/block",
        "textures": {"particle": f"{MOD}:block/pipe_core", "part": f"{MOD}:block/pipe_core"},
        "elements": [{
            "from": [5, 5, 5],
            "to": [11, 11, 11],
            "faces": {side: full_face("#part") for side in SIDES},
        }],
    }
    write_json(f"assets/{MOD}/models/block/line_pipe_core.json", core)
    write_json(f"assets/{MOD}/models/item/line_pipe.json",
               {"parent": f"{MOD}:block/line_pipe_core"})

    arms = {
        "north": ((5, 5, 0), (11, 11, 5)),
        "south": ((5, 5, 11), (11, 11, 16)),
        "west": ((0, 5, 5), (5, 11, 11)),
        "east": ((11, 5, 5), (16, 11, 11)),
        "down": ((5, 0, 5), (11, 5, 11)),
        "up": ((5, 11, 5), (11, 16, 11)),
    }
    multipart = [{"apply": {"model": f"{MOD}:block/line_pipe_core"}}]
    for name, (box_from, box_to) in arms.items():
        out_rotations = SIDE_ROTATIONS[name]
        in_rotations = {side: (degrees + 180) % 360 for side, degrees in out_rotations.items()}
        write_json(f"assets/{MOD}/models/block/line_pipe_arm_{name}.json",
                   arm_model(box_from, box_to, out_rotations))
        write_json(f"assets/{MOD}/models/block/line_pipe_arm_{name}_in.json",
                   arm_model(box_from, box_to, in_rotations))
        for state, model in (("out", f"line_pipe_arm_{name}"), ("in", f"line_pipe_arm_{name}_in")):
            multipart.append({
                "when": {name: True, f"{name}_arrow": state},
                "apply": {"model": f"{MOD}:block/{model}"},
            })
    write_json(f"assets/{MOD}/blockstates/line_pipe.json", {"multipart": multipart})

    write_json(f"data/{MOD}/loot_tables/blocks/line_pipe.json", {
        "type": "minecraft:block",
        "pools": [{
            "rolls": 1,
            "entries": [{"type": "minecraft:item", "name": f"{MOD}:line_pipe"}],
            "conditions": [{"condition": "minecraft:survives_explosion"}],
        }],
    })


if __name__ == "__main__":
    write_models()
    print("LinePipes: modelos (out e in), blockstate y loot table generados.")
