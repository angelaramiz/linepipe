"""Genera los recursos de Netherite (H3-F1) a partir de las plantillas de Diamante.

Recolorea las texturas 16x16 (paleta de netherita: carbon oscuro con brillo
violaceo), renombra modelos, blockstate, loot table, recetas e iconos de
Diamante a Netherite y elimina los recursos antiguos de Diamante. Tambien
actualiza las recetas para usar minecraft:netherite_ingot.

Uso: python tools/gen_netherite.py
Sin dependencias externas (reutiliza el decodificador PNG de check_models.py).
"""

import json
import os
import shutil
import struct
import sys
import zlib

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
DATA = os.path.join(RES, "data", "linepipes")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from check_models import decode_png  # noqa: E402
import model_templates as MT  # noqa: E402

# Paleta Diamante -> Netherite (mismo rol visual: sombra, base, luz, brillo).
COLOR_MAP = {
    (16, 56, 66): (28, 20, 28),
    (20, 84, 96): (42, 30, 42),
    (28, 118, 128): (68, 50, 68),
    (46, 178, 184): (104, 82, 104),
    (88, 224, 222): (148, 118, 148),
    (154, 248, 244): (198, 170, 198),
    (224, 255, 255): (236, 222, 238),
    (10, 24, 32): (16, 12, 16),
    (16, 42, 52): (30, 22, 30),
    (23, 38, 52): (30, 24, 32),
    (34, 56, 74): (44, 36, 48),
    (11, 59, 69): (26, 18, 26),
    (31, 127, 143): (64, 48, 64),
    (46, 159, 174): (96, 74, 96),
    (79, 200, 212): (122, 96, 122),
    (168, 240, 245): (190, 160, 190),
    # Vidrio ahumado violaceo (mantiene alpha 0/255 en core y arm).
    (207, 230, 242): (198, 184, 212),
    (244, 251, 255): (236, 226, 244),
    (169, 210, 230): (158, 142, 178),
    (228, 238, 244): (216, 204, 228),
    (79, 116, 140): (86, 72, 94),
    (159, 198, 218): (170, 154, 184),
    (230, 246, 255): (228, 216, 232),
}


def encode_png(width, height, pixels):
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * stride:(y + 1) * stride])

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def recolor(src, dst):
    width, height, pixels = decode_png(src)
    out = bytearray(pixels)
    for index in range(0, len(out), 4):
        rgb = (out[index], out[index + 1], out[index + 2])
        alpha = out[index + 3]
        if alpha == 0:
            continue
        if rgb in COLOR_MAP:
            nr, ng, nb = COLOR_MAP[rgb]
            out[index], out[index + 1], out[index + 2] = nr, ng, nb
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as handle:
        handle.write(encode_png(width, height, out))
    return src


def convert_json_root(src, dst, replacements):
    with open(src, encoding="utf-8") as handle:
        text = handle.read()
    for old, new in replacements:
        text = text.replace(old, new)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8") as handle:
        handle.write(text)


def generate():
    changed = []
    # Texturas de bloque e item.
    tex_dir = os.path.join(ASSETS, "textures")
    for rel in (
        "block/diamond_pipe_core.png",
        "block/diamond_pipe_arm.png",
        "block/diamond_pipe_cap.png",
        "block/diamond_pipe_frame.png",
        "block/diamond_pipe_socket.png",
        "block/diamond_port_collar.png",
        "item/diamond_line_pipe.png",
        "item/diamond_port.png",
    ):
        src = os.path.join(tex_dir, rel)
        dst = os.path.join(tex_dir, rel.replace("diamond", "netherite"))
        if not os.path.exists(src) and os.path.exists(dst):
            # Las texturas curadas de Netherite (p. ej. *_pipe_frame de 0.8.0)
            # ya estan instaladas y no dependen de una fuente Diamond intermedia.
            continue
        if rel.endswith("_pipe_arm.png"):
            # Los 4 brazos comparten el triangulo neutro sobre el vidrio (regla 0.8.3).
            shutil.copyfile(os.path.join(tex_dir, "block", "pipe_arm.png"), dst)
        elif os.path.exists(src):
            recolor(src, dst)
        else:
            raise FileNotFoundError(src)
        changed.append(os.path.relpath(dst, RES))

    # Modelos de item 2D (la geometria de bloque es la plantilla 1x compartida).
    block_models = os.path.join(ASSETS, "models", "block")
    for name in ("diamond_line_pipe.json", "diamond_port.json"):
        path = os.path.join(ASSETS, "models", "item", name)
        convert_json_root(path, os.path.join(ASSETS, "models", "item", name.replace("diamond", "netherite")),
                          [("diamond", "netherite")])
        changed.append("models/item/" + name.replace("diamond", "netherite"))
    bindings = MT.load_bindings()
    blocks = bindings["blocks"]
    for block_id in [key for key in blocks if key.startswith("diamond_")]:
        new_id = block_id.replace("diamond", "netherite")
        entry = blocks.pop(block_id)
        for palette in entry.get("palettes", {}).values():
            for slot, texture in list(palette.items()):
                palette[slot] = texture.replace("diamond", "netherite")
        blocks[new_id] = entry
    MT.save_bindings(bindings)
    changed.append("model_bindings.json (diamond_line_pipe -> netherite_line_pipe)")

    # Blockstate, loot y recetas.
    convert_json_root(os.path.join(ASSETS, "blockstates", "diamond_line_pipe.json"),
                      os.path.join(ASSETS, "blockstates", "netherite_line_pipe.json"),
                      [("diamond", "netherite")])
    changed.append("blockstates/netherite_line_pipe.json")
    convert_json_root(os.path.join(DATA, "loot_tables", "blocks", "diamond_line_pipe.json"),
                      os.path.join(DATA, "loot_tables", "blocks", "netherite_line_pipe.json"),
                      [("diamond", "netherite")])
    changed.append("loot_tables/blocks/netherite_line_pipe.json")
    for name in ("diamond_line_pipe.json", "diamond_port.json"):
        convert_json_root(os.path.join(DATA, "recipes", name),
                          os.path.join(DATA, "recipes", name.replace("diamond", "netherite")),
                          [("minecraft:diamond", "minecraft:netherite_ingot"), ("diamond", "netherite")])
        changed.append("recipes/" + name.replace("diamond", "netherite"))

    # Elimina los recursos antiguos de Diamante (ya migrados a Netherite).
    for folder in (
        os.path.join(ASSETS, "textures", "block"),
        os.path.join(ASSETS, "textures", "item"),
        block_models,
        os.path.join(ASSETS, "models", "item"),
        os.path.join(ASSETS, "blockstates"),
        os.path.join(DATA, "loot_tables", "blocks"),
        os.path.join(DATA, "recipes"),
    ):
        for name in os.listdir(folder):
            if "diamond" in name:
                os.remove(os.path.join(folder, name))
    old_tex = [p for p in (
        "block/diamond_pipe_core.png", "block/diamond_pipe_arm.png", "block/diamond_pipe_cap.png",
        "block/diamond_pipe_frame.png", "block/diamond_pipe_socket.png", "block/diamond_port_collar.png",
        "item/diamond_line_pipe.png", "item/diamond_port.png")
        if os.path.exists(os.path.join(tex_dir, p))]
    for p in old_tex:
        os.remove(os.path.join(tex_dir, p))
    return changed


if __name__ == "__main__":
    files = generate()
    print(f"LinePipes: {len(files)} recursos de Netherite generados/renombrados; recursos de Diamante eliminados.")
