"""Pruebas del parche v1.2.8, punto 1: puerto 3D en los 4 tiers y 2 modos.

Cubre:
  1. Estatico: 25 plantillas 3D (159 elements) y 41 texturas 16x16 del diseno
     aprobado (bandas con flecha clara/contorno oscuro, rim por modo e inner
     por metal); PipeGeoModels en renderizadores de puerto (tuberia/suelto) y
     acoples; sin COLLARS/BANDS ni port_indicator planos.
  2. Servidor: en los 4 tiers (Cobre, Hierro, Oro, Netherita) el puerto se
     instala, pasa de extraccion a insercion y Jade distingue ambos modos con
     titulo, modo y cara correctos.

Uso: python tools/test_v128_puerto.py
"""

import json
import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from check_models import decode_png  # noqa: E402
from test_linepipes import Rcon  # noqa: E402

ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def pixel(pix, w, x, y):
    i = (y * w + x) * 4
    return pix[i], pix[i + 1], pix[i + 2], pix[i + 3]


def lum(rgb):
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def static_checks(check):
    problems = []
    renderer = read(os.path.join(JAVA_DIR, "PipePortRenderer.java"))
    for needle in ("portTier(direction)", "portOverrides(", "port_band_",
                   "port_rim_", "port_inner_", '"port_3d_" + direction.getName()',
                   "PipeGeoModels.render(", "PipeGeoModels.scaleToThickness("):
        if needle not in renderer:
            problems.append(f"PipePortRenderer sin {needle}")
    if "COLLARS" in renderer or "BANDS" in renderer or "port_indicator_" in renderer:
        problems.append("PipePortRenderer conserva el collar/banda planos antiguos")
    loose = read(os.path.join(JAVA_DIR, "LooseAttachmentRenderer.java"))
    for needle in ('"port_3d_" + direction.getName()', "PipePortRenderer.portOverrides(",
                   "PipeGeoModels.render("):
        if needle not in loose:
            problems.append(f"LooseAttachmentRenderer sin {needle}")
    coupling = read(os.path.join(JAVA_DIR, "PipeCouplingRenderer.java"))
    for needle in ('coupling_" + family + "_reducer_t', 'coupling_" + family + "_3d_',
                   "PipeGeoModels.render(", "PipeModelBindings.couplingSlotTexture("):
        if needle not in coupling:
            problems.append(f"PipeCouplingRenderer sin {needle}")

    # 25 plantillas 3D y 41 texturas del diseno aprobado.
    geo = os.path.join(ASSETS, "models", "block", "geo")
    models = [n for n in os.listdir(geo)
              if n.startswith("port_3d_") or n.startswith("coupling_item_3d_")
              or n.startswith("coupling_liquid_3d_") or "_reducer_" in n]
    if len(models) != 25:
        problems.append(f"se esperaban 25 plantillas 3D y hay {len(models)}")
    total_elements = 0
    for name in models:
        data = json.loads(read(os.path.join(geo, name)))
        total_elements += len(data.get("elements", []))
        if data.get("render_type") != "minecraft:cutout":
            problems.append(f"{name}: render_type inesperado")
    if total_elements != 159:
        problems.append(f"se esperaban 159 elements en las plantillas 3D y hay {total_elements}")
    textures = os.path.join(ASSETS, "textures", "block")
    new_tex = [n for n in os.listdir(textures)
               if n.startswith("port_band_") or n.startswith("port_rim_")
               or n.startswith("port_inner_") or n.startswith("port_collar_")
               or n.startswith("coupling_item_t") or n.startswith("coupling_liquid_t")
               or n.startswith("coupling_liquid_inner_")]
    if len(new_tex) != 41:
        problems.append(f"se esperaban 41 texturas nuevas y hay {len(new_tex)}")
    for name in new_tex:
        w, h, pix = decode_png(os.path.join(textures, name))
        if (w, h) != (16, 16) or any(pix[i] != 255 for i in range(3, len(pix), 4)):
            problems.append(f"{name}: no es 16x16 RGBA opaca")

    # Modos con flecha en la banda lateral y color distinto por modo.
    bases = {"extract": (227, 159, 59), "insert": (63, 143, 196),
             "both": (85, 168, 99), "off": (109, 111, 114)}
    mode_hashes = set()
    for mode in bases:
        band = os.path.join(textures, f"port_band_{mode}.png")
        if not os.path.isfile(band):
            problems.append(f"falta port_band_{mode}.png")
            continue
        w, h, pix = decode_png(band)
        cols = {tuple(pix[i:i + 3]) for i in range(0, len(pix), 4)}
        if len(cols) < 4:
            problems.append(f"port_band_{mode}: sin flecha/contraste")
        if mode == "off":
            if max(max(c) - min(c) for c in cols) > 40:
                problems.append("port_band_off no es gris")
        else:
            rs, gs, bs = zip(*cols)
            mean = (sum(rs) / len(rs), sum(gs) / len(gs), sum(bs) / len(bs))
            if mode == "extract" and not (mean[0] > mean[1] > mean[2]):
                problems.append(f"port_band_extract no es ambar: {mean}")
            if mode == "insert" and not (mean[2] > mean[1] > mean[0]):
                problems.append(f"port_band_insert no es azul: {mean}")
            if mode == "both" and not (mean[1] > mean[0] and mean[1] > mean[2]):
                problems.append(f"port_band_both no es verde: {mean}")
            if not (any(max(c) > 200 for c in cols) and any(max(c) < 60 for c in cols)):
                problems.append(f"port_band_{mode}: falta flecha clara con contorno oscuro")
        with open(os.path.join(textures, f"port_rim_{mode}.png"), "rb") as handle:
            mode_hashes.add(handle.read())
    if len(mode_hashes) != 4:
        problems.append("port_rim_* no tiene 4 variantes distintas")
    for tier, metal in (("copper", "copper"), ("iron", "iron"),
                        ("gold", "gold"), ("netherite", "netherite")):
        for rel in (f"port_inner_{metal}.png",
                    (f"coupling_liquid_inner_{metal}.png" if metal != "copper"
                     else "coupling_liquid_inner_copper.png")):
            path = os.path.join(textures, rel)
            if not os.path.isfile(path):
                problems.append(f"falta {rel}")
            else:
                w, h, _ = decode_png(path)
                if (w, h) != (16, 16):
                    problems.append(f"{rel}: tamano {w}x{h}")
    for prefix in ("coupling_item_t", "coupling_liquid_t"):
        for number in range(1, 5):
            for suffix in ("band", "rim"):
                rel = f"{prefix}{number}_{suffix}.png"
                if not os.path.isfile(os.path.join(textures, rel)):
                    problems.append(f"falta {rel}")
    check("v1.2.8 puerto estatico: 25 plantillas 3D (159 elements), 41 texturas nuevas 16x16, "
          "bandas laterales con flecha clara/contorno oscuro y 4 modos distintos, rim por modo, "
          "port_inner y acoples T1-T4; renderizadores de puerto (tuberia/suelto) y acoples usan PipeGeoModels",
          not problems, "; ".join(problems[:8]))


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def jade_port(rc, p):
    return rc.cmd(f"linepipes jade {pos(p)} {p[0] + 0.02} {p[1] + 0.5} {p[2] + 0.5} west")


def server_modes(rc, check):
    rc.cmd("forceload add 0 0 48 32")
    rc.cmd("fill 0 119 0 48 122 20 minecraft:air")
    tiers = (("copper", 1, "Copper"), ("iron", 2, "Iron"),
             ("gold", 3, "Gold"), ("netherite", 4, "Netherite"))
    problems = []
    details = []
    for i, (tier, number, label) in enumerate(tiers):
        p = (4 + i * 4, 120, 10)
        chest = (p[0] - 1, p[1], p[2])
        rc.cmd(f"setblock {pos(chest)} minecraft:chest")
        rc.cmd(f"setblock {pos(p)} linepipes:line_pipe")
        install = rc.cmd(f"linepipes port {pos(p)} west install {tier}")
        rc.cmd(f"linepipes arrow {pos(p)} west in")
        time.sleep(0.12)
        ext = jade_port(rc, p)
        ext_ok = (f"{label} Port (Tier {number})" in ext
                  and "▲ Extraction" in ext and "Face: west · Block: Chest" in ext
                  and "▼ Insertion" not in ext)
        rc.cmd(f"linepipes arrow {pos(p)} west out")
        time.sleep(0.12)
        ins = jade_port(rc, p)
        ins_ok = (f"{label} Port (Tier {number})" in ins
                  and "▼ Insertion" in ins and "Face: west · Block: Chest" in ins
                  and "▲ Extraction" not in ins)
        if "Puerto instalado" not in install:
            problems.append(f"{tier}: no instalo ({install!r})")
        if not ext_ok:
            problems.append(f"{tier} extraccion: {ext!r}")
        if not ins_ok:
            problems.append(f"{tier} insercion: {ins!r}")
        details.append(f"{tier}:{ext_ok}/{ins_ok}")
    rc.cmd("fill 0 119 0 48 122 20 minecraft:air")
    check("v1.2.8 puerto servidor: los 4 tiers (Cobre, Hierro, Oro, Netherita) se instalan y Jade distingue extraccion (▲ Extraction) e insercion (▼ Insertion) con titulo de tier y cara oeste al cofre",
          not problems, "; ".join(problems[:6]) + " " + ",".join(details))


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    try:
        server_modes(rc, check)
    finally:
        rc.sock.close()

    print("\n=== RESUMEN v1.2.8 puerto ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note[:1600]}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
