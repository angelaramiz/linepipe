"""Plantillas de geometria compartidas y enlaces de bloque (parche menor 1.2.0).

Las tuberias ya no guardan un JSON por bloque, metal, direccion y sentido. En
su lugar hay 98 plantillas de geometria bajo models/block/geo/ con texturas
centinela (98 JSON y 1,214 elements en total) y un archivo de enlaces
assets/linepipes/model_bindings.json que dice, para cada bloque, su tipo de
comportamiento, la geometria compartida, las ranuras de textura y las paletas.

El cliente (DynamicPipeBakedModel) hornea una vez cada plantilla, la retexturiza
y compone los quads segun el BlockState. Los blockstates de los bloques
dinamicos usan una unica variante por defecto que apunta a geo/proxy.json.
"""

import copy
import json
import os

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
MODELS_BLOCK = os.path.join(ASSETS, "models", "block")
GEO_DIR = os.path.join(MODELS_BLOCK, "geo")
BINDINGS_PATH = os.path.join(ASSETS, "model_bindings.json")
MOD = "linepipes"

DIRECTIONS = ("north", "south", "east", "west", "up", "down")
OPPOSITE = {"north": "south", "south": "north", "west": "east", "east": "west",
            "up": "down", "down": "up"}

# 1.3.1: esquinas reales de render (bits 0=from, 1=to), identicas a
# PipeGeoModels.VERTICES. Oeste/este invierten Z respecto de FaceInfo; usarlas
# evita que los generadores reintroduzcan las flechas invertidas de 1.3.0.
MODEL_VERTICES = {
    "down": [(0, 0, 1), (0, 0, 0), (1, 0, 0), (1, 0, 1)],
    "up": [(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)],
    "north": [(1, 1, 0), (1, 0, 0), (0, 0, 0), (0, 1, 0)],
    "south": [(0, 1, 1), (0, 0, 1), (1, 0, 1), (1, 1, 1)],
    "west": [(0, 1, 1), (0, 0, 1), (0, 0, 0), (0, 1, 0)],
    "east": [(1, 1, 0), (1, 0, 0), (1, 0, 1), (1, 1, 1)],
}
ARM_OUTWARD = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0),
               "west": (-1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}


def texture_up(face, lo, hi, rotation):
    """Vector 3D de la flecha (punta en v=0) de una textura en una cara."""
    top, bottom = [], []
    for index in range(4):
        j = (index + (rotation // 90)) % 4
        bits = MODEL_VERTICES[face][index]
        point = tuple((hi[k] if bits[k] else lo[k]) for k in range(3))
        (top if j in (0, 3) else bottom).append(point)
    vector = [sum(p[k] for p in top) / 2.0 - sum(p[k] for p in bottom) / 2.0
              for k in range(3)]
    return tuple((value > 1e-6) - (value < -1e-6) for value in vector)


def enforce_arm_arrows(model, arm_side):
    """Corrige a 180 los giros de las caras #side que no apunten hacia fuera.

    Se usa al generar los brazos 1x y al escalar 2x/4x/8x desde 1x; si una
    plantilla base vuelve a traer una rotacion invertida, el generador la
    arregla en lugar de propagar el error.
    """
    if arm_side is None:
        return model
    target = ARM_OUTWARD[arm_side]
    for element in model.get("elements", []):
        lo, hi = element.get("from"), element.get("to")
        for face, data in element.get("faces", {}).items():
            if data.get("texture") != "#side":
                continue
            rotation = int(data.get("rotation", 0)) % 360
            if texture_up(face, lo, hi, rotation) != target:
                data["rotation"] = (rotation + 180) % 360
    return model

# Texturas reales del mod usadas como centinelas dentro de las plantillas.
# Cada geometria declara su mapa ranura -> centinela; el cliente identifica el
# quad por el nombre del sprite horneado y lo sustituye por la textura de la
# paleta del bloque.
SENTINEL = {
    "frame": "linepipes:block/pipe_frame",
    "glass": "linepipes:block/pipe_core",
    "side": "linepipes:block/pipe_arm",
    "cap": "linepipes:block/pipe_cap",
    "window": "linepipes:block/pipe_core",
    "channel": "linepipes:block/liquid_copper_pipe_channel",
    "mouth": "linepipes:block/liquid_copper_pipe_mouth",
    "pearl": "linepipes:block/wireless_pearl_t1",
    "all": "linepipes:block/adapter",
}


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write_json_compact(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, separators=(",", ":"), ensure_ascii=False)
        handle.write("\n")


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def onex_geometry():
    """Elementos canonicos aprobados de las tuberias 1x (13 nucleo + 6x9 brazos)."""
    return copy.deepcopy(read_json(os.path.join(TOOLS, "onex_geometry.json")))


def template_model(slot_values, elements, sentinel=True):
    """Modelo plantilla: block/block + cutout + texturas centinela + elements."""
    textures = {}
    for key, value in slot_values.items():
        textures[key] = SENTINEL[value] if sentinel and value in SENTINEL else value
    particle_key = "frame" if "frame" in textures else next(iter(textures))
    result = {"particle": textures[particle_key]}
    result.update(textures)
    return {
        "parent": "block/block",
        "render_type": "minecraft:cutout",
        "textures": result,
        "elements": elements,
    }


def write_template(name, slot_values, elements, sentinel=True):
    """Escribe models/block/geo/<name>.json en JSON compacto."""
    write_json_compact(os.path.join(GEO_DIR, name + ".json"),
                       template_model(slot_values, elements, sentinel=sentinel))


def write_proxy_model():
    """Modelo vacio compartido por todos los blockstates dinamicos."""
    write_json_compact(os.path.join(GEO_DIR, "proxy.json"), {
        "parent": "block/block",
        "render_type": "minecraft:cutout",
        "textures": {"particle": SENTINEL["frame"]},
    })


def proxy_blockstate(blockstate):
    """Blockstate de variante unica: el cliente decide los quads por estado."""
    write_json_compact(
        os.path.join(ASSETS, "blockstates", blockstate + ".json"),
        {"variants": {"": {"model": f"{MOD}:block/geo/proxy"}}})


def load_bindings():
    if os.path.exists(BINDINGS_PATH):
        data = read_json(BINDINGS_PATH)
    else:
        data = {}
    data.setdefault("geometries", {})
    data.setdefault("blocks", {})
    return data


def save_bindings(data):
    ordered = {
        "geometries": {k: data["geometries"][k] for k in sorted(data["geometries"])},
        "blocks": {k: data["blocks"][k] for k in sorted(data["blocks"])},
    }
    for key in sorted(data):
        if key not in ordered:
            ordered[key] = data[key]
    write_json(BINDINGS_PATH, ordered)


def update_bindings(geometries=None, blocks=None):
    data = load_bindings()
    for name, spec in (geometries or {}).items():
        data["geometries"][name] = {
            "slots": dict(sorted(spec["slots"].items())),
            "parts": dict(sorted(spec["parts"].items())),
        }
    for block_id, spec in (blocks or {}).items():
        entry = {"kind": spec["kind"], "geom": spec["geom"],
                 "palettes": {key: dict(sorted(value.items()))
                              for key, value in sorted(spec["palettes"].items())}}
        if spec.get("palette_property"):
            entry["palette_property"] = spec["palette_property"]
        data["blocks"][block_id] = entry
    save_bindings(data)


# --- Geometrias compartidas --------------------------------------------------

ITEM_SLOTS = {key: SENTINEL[key] for key in ("frame", "glass", "side", "cap")}
WIRELESS_SLOTS = {key: SENTINEL[key] for key in ("frame", "glass", "side", "cap", "pearl")}
# H8-F9: placas metalicas cerradas; solo placa (#frame) y boca (#mouth).
FLOW_SLOTS = {key: SENTINEL[key] for key in ("frame", "mouth")}
ADAPTER_SLOTS = {"all": SENTINEL["all"]}


def item_geometry_parts(tag):
    parts = {"core": f"{MOD}:block/geo/item_{tag}_core"}
    for side in DIRECTIONS:
        parts[f"arm_{side}"] = f"{MOD}:block/geo/item_{tag}_arm_{side}"
    return parts


def liquid_geometry_parts(tag):
    parts = {"core": f"{MOD}:block/geo/liq_{tag}_core",
             "tip": f"{MOD}:block/geo/liq_{tag}_tip"}
    if tag != "16x":
        for side in DIRECTIONS:
            parts[f"arm_{side}"] = f"{MOD}:block/geo/liq_{tag}_arm_{side}"
    return parts


def register_item_geometry(tag):
    return {"item_" + tag: {"slots": ITEM_SLOTS, "parts": item_geometry_parts(tag)}}


def register_liquid_geometry(tag):
    return {"liq_" + tag: {"slots": FLOW_SLOTS, "parts": liquid_geometry_parts(tag)}}


# --- Paletas ------------------------------------------------------------------

def item_palette(prefix):
    return {
        "frame": f"{MOD}:block/{prefix}pipe_frame",
        "glass": f"{MOD}:block/{prefix}pipe_core",
        "side": f"{MOD}:block/{prefix}pipe_arm",
        "cap": f"{MOD}:block/{prefix}pipe_cap",
    }


def oxidation_item_palettes():
    return {
        "none": item_palette(""),
        "exposed": item_palette("copper_exposed_"),
        "weathered": item_palette("copper_weathered_"),
        "oxidized": item_palette("copper_oxidized_"),
    }


def liquid_palette(metal_id, stage=None):
    mid = f"{metal_id}{'' if stage in (None, '', 'none') else '_' + stage}"
    prefix = f"liquid_{mid}_pipe_"
    return {
        "frame": f"{MOD}:block/{prefix}frame",
        "mouth": f"{MOD}:block/{prefix}mouth",
    }


def liquid_bundle_palette(metal_id, stage=None):
    return liquid_palette(metal_id, stage)



def iron_oxidation_palettes():
    return {
        "new": item_palette("iron_"),
        "oxidized": item_palette("iron_oxidized_"),
        "corroded": item_palette("iron_corroded_"),
    }


def gold_wear_palettes():
    return {
        "polished": item_palette("gold_"),
        "scratched": item_palette("gold_scratched_"),
        "worn": item_palette("gold_worn_"),
    }


def liquid_gold_wear_palettes():
    return {
        "polished": liquid_palette("gold"),
        "scratched": liquid_palette("gold", "scratched"),
        "worn": liquid_palette("gold", "worn"),
    }

def liquid_oxidation_palettes(metal_id):
    return {stage: liquid_palette(metal_id, stage)
            for stage in ("none", "exposed", "weathered", "oxidized")}


def wireless_palette(wtex_prefix, range_id):
    return {
        "frame": f"{MOD}:block/{wtex_prefix}pipe_frame",
        "glass": f"{MOD}:block/{wtex_prefix}pipe_core",
        "side": f"{MOD}:block/{wtex_prefix}pipe_arm",
        "cap": f"{MOD}:block/{wtex_prefix}pipe_cap",
        "pearl": f"{MOD}:block/wireless_pearl_{range_id}",
    }
