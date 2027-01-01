"""Genera texturas de herrumbre del Hierro (v1.2.9) y desgaste del Oro.

Hierro: iron_oxidized_pipe_* (oxidada) e iron_corroded_pipe_* (corroida),
mas collar/boca del puerto (iron_port_collar_*, port_inner_iron_*).
Oro: gold_scratched_pipe_*/gold_worn_pipe_* y collar/boca del puerto,
mas placas/bocas de liquidos de oro; conserva 3 tonos planos en las placas.

Reescribe model_bindings.json: Hierro usa palette_property "rust" (3 etapas)
y Oro "wear" (3 etapas) tanto en items como en liquidos.
"""
import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from check_models import decode_png  # noqa: E402
from gen_netherite import encode_png  # noqa: E402
import model_templates as MT  # noqa: E402

TEX = os.path.join(ASSETS, "textures", "block")
GLASS = {(207, 230, 242), (244, 251, 255), (169, 210, 230), (228, 238, 244),
         (255, 255, 255)}


def read_png(name):
    w, h, p = decode_png(os.path.join(TEX, name + ".png"))
    return w, h, bytearray(p)


def write_png(name, w, h, p):
    with open(os.path.join(TEX, name + ".png"), "wb") as fh:
        fh.write(encode_png(w, h, p))


def lerp(a, b, t):
    return tuple(int(round(a[i] * (1.0 - t) + b[i] * t)) for i in range(3))


RUST_OX = [(0.0, (42, 25, 16)), (0.35, (112, 64, 38)), (0.55, (164, 96, 54)),
           (0.80, (204, 140, 84)), (1.0, (234, 188, 132))]
RUST_COR = [(0.0, (24, 14, 10)), (0.35, (76, 40, 26)), (0.55, (116, 62, 38)),
            (0.80, (152, 90, 54)), (1.0, (190, 130, 82))]


def ramp(stops, t):
    t = max(0.0, min(1.0, t))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            return lerp(c0, c1, (t - t0) / max(1e-6, t1 - t0))
    return stops[-1][1]


def rust_texture(src, dst, stops, rough):
    w, h, p = read_png(src)
    out = bytearray(p)
    for y in range(h):
        for x in range(w):
            i = (y * w + x) * 4
            a = out[i + 3]
            if a == 0:
                continue
            rgb = (out[i], out[i + 1], out[i + 2])
            if rgb in GLASS:
                continue
            lum = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0
            col = ramp(stops, lum)
            if rough:
                # Ruido determinista de corrosion: moteado mas oscuro/rugoso.
                hsh = (x * 7 + y * 13 + x * y * 3) % 11
                if hsh in (0, 3):
                    col = tuple(max(0, c - 18) for c in col)
                elif hsh == 6:
                    col = tuple(min(255, c + 10) for c in col)
            out[i], out[i + 1], out[i + 2] = col
    write_png(dst, w, h, out)


def gold_wear_texture(src, dst, level):
    """Rayas diagonales y desaturacion creciente; conserva alpha y tonos base."""
    w, h, p = read_png(src)
    out = bytearray(p)
    # Paleta de 3 tonos para placas de liquido: se remapea por posicion y se
    # dibujan rayas con el tono claro/oscuro existente (sigue habiendo 3 tonos).
    colors = {}
    for i in range(0, len(out), 4):
        if out[i + 3] == 0:
            continue
        rgb = (out[i], out[i + 1], out[i + 2])
        colors[rgb] = colors.get(rgb, 0) + 1
    is_liquid_plate = os.path.basename(src).startswith("liquid_gold_")
    if is_liquid_plate and len(colors) == 3:
        ordered = sorted(colors, key=lambda c: 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2])
        orig_dark, orig_mid, orig_light = ordered[0], ordered[1], ordered[2]
        if level == "worn":
            dark = tuple(int(c * 0.78) for c in orig_dark)
            mid = tuple(int(c * 0.86) for c in orig_mid)
            light = tuple(int(c * 0.94) for c in orig_light)
        else:
            dark, mid, light = orig_dark, orig_mid, orig_light
        scratch = light
        for y in range(h):
            for x in range(w):
                i = (y * w + x) * 4
                if out[i + 3] == 0:
                    continue
                rgb = (out[i], out[i + 1], out[i + 2])
                if rgb == orig_dark:
                    col = dark
                elif rgb == orig_light:
                    col = light
                else:
                    col = mid
                # Rayas diagonales crecientes.
                period = 7 if level == "scratched" else 5
                if (x + y * 2) % period == 0 and col != light:
                    col = scratch
                out[i], out[i + 1], out[i + 2] = col
        write_png(dst, w, h, out)
        return
    for y in range(h):
        for x in range(w):
            i = (y * w + x) * 4
            a = out[i + 3]
            if a == 0:
                continue
            rgb = (out[i], out[i + 1], out[i + 2])
            if rgb in GLASS:
                # Vidrio: rayas claras; nunca cambia alpha.
                if ((x + y * 2) % (9 if level == "scratched" else 6) == 0 and a == 255):
                    out[i], out[i + 1], out[i + 2] = (250, 250, 250)
                continue
            gray = int(round(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]))
            mix = 0.22 if level == "scratched" else 0.42
            col = lerp(rgb, (gray, gray, gray), mix)
            if level == "worn":
                col = tuple(int(c * 0.82) for c in col)
            # Rayas diagonales y marcas; nunca se aclara el hueco oscuro central.
            lum0 = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
            in_hole = 5 <= x <= 10 and 5 <= y <= 10 and lum0 < 55
            period = 8 if level == "scratched" else 5
            if not in_hole and (x + y * 2) % period == 0:
                col = (min(255, col[0] + 45), min(255, col[1] + 45), min(255, col[2] + 40))
            elif not in_hole and level == "worn" and (x * 3 + y) % 13 == 0:
                col = tuple(int(c * 0.62) for c in col)
            out[i], out[i + 1], out[i + 2] = col
    write_png(dst, w, h, out)


def main():
    # --- Hierro: 2 etapas x 4 texturas + collar/inner del puerto ---
    for stage, stops, rough in (("oxidized", RUST_OX, False), ("corroded", RUST_COR, True)):
        for kind in ("frame", "core", "arm", "cap"):
            rust_texture(f"iron_pipe_{kind}", f"iron_{stage}_pipe_{kind}", stops, rough)
        rust_texture("iron_port_collar", f"iron_port_collar_{stage}", stops, rough)
        rust_texture("port_inner_iron", f"port_inner_iron_{stage}", stops, rough)
    # --- Oro: 2 etapas x (4 item + 2 puerto + 2 liquidos) ---
    for stage in ("scratched", "worn"):
        for kind in ("frame", "core", "arm", "cap"):
            gold_wear_texture(f"gold_pipe_{kind}", f"gold_{stage}_pipe_{kind}", stage)
        gold_wear_texture("gold_port_collar", f"gold_port_collar_{stage}", stage)
        gold_wear_texture("port_inner_gold", f"port_inner_gold_{stage}", stage)
        gold_wear_texture("liquid_gold_pipe_frame", f"liquid_gold_{stage}_pipe_frame", stage)
        gold_wear_texture("liquid_gold_pipe_mouth", f"liquid_gold_{stage}_pipe_mouth", stage)

    iron_palettes = {
        "new": MT.item_palette("iron_"),
        "oxidized": MT.item_palette("iron_oxidized_"),
        "corroded": MT.item_palette("iron_corroded_"),
    }
    gold_palettes = {
        "polished": MT.item_palette("gold_"),
        "scratched": MT.item_palette("gold_scratched_"),
        "worn": MT.item_palette("gold_worn_"),
    }
    blocks = {}
    for suffix, geom in (("", "item_1x"), ("_2x", "item_2x"), ("_4x", "item_4x"), ("_8x", "item_8x")):
        blocks[f"iron_line_pipe{suffix}"] = {
            "kind": "pipe", "geom": geom, "palette_property": "rust",
            "palettes": iron_palettes}
        blocks[f"gold_line_pipe{suffix}"] = {
            "kind": "pipe", "geom": geom, "palette_property": "wear",
            "palettes": gold_palettes}
    liquid_gold_palettes = {
        "polished": MT.liquid_palette("gold"),
        "scratched": MT.liquid_palette("gold", "scratched"),
        "worn": MT.liquid_palette("gold", "worn"),
    }
    for tag, suffix in (("1x", ""), ("2x", "_2x"), ("4x", "_4x"), ("8x", "_8x"), ("16x", "_16x")):
        blocks[f"gold_liquid_line_pipe{suffix}"] = {
            "kind": "liquid1" if tag == "1x" else "liquid_bundle",
            "geom": f"liq_{tag}", "palette_property": "wear",
            "palettes": liquid_gold_palettes}
    MT.update_bindings(blocks=blocks)
    print("LinePipes: texturas de herrumbre de Hierro y desgaste de Oro generadas; model_bindings actualizado.")


if __name__ == "__main__":
    main()
