"""Pruebas del parche v1.2.8, punto 1: boca negra del puerto en los 4 tiers.

Cubre:
  1. Estatico: las 4 texturas port_indicator_* tienen fondo negro 6x6,
     paredes interiores en escalon cada vez mas oscuras y marco del color del
     modo (ambar extraccion, azul insercion, verde ambos, gris apagado), sin
     flecha central; los 4 collares de tier siguen existiendo y el renderizador
     (tuberia y bloque suelto) elige el collar por tier y la banda por modo.
  2. Servidor: en los 4 tiers (Cobre, Hierro, Oro, Netherita) el puerto se
     instala, pasa de extraccion a insercion con la flecha y Jade sigue
     distinguiendo ambos modos con el titulo, modo y cara correctos.

Uso: python tools/test_v128_puerto.py
"""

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
    gen = read(os.path.join(TOOLS, "gen_port_visual_textures.py"))
    for needle in ('pal["hole"]', 'pal["rim"]', 'pal["mid"]', "for y in range(5, 11)"):
        if needle not in gen:
            problems.append(f"generador sin {needle}")
    if "Flecha simple" in gen or "Aspa de apagado" in gen:
        problems.append("generador conserva el dibujo de flecha/aspa anterior")
    renderer = read(os.path.join(JAVA_DIR, "PipePortRenderer.java"))
    for needle in ("pipe.portTier(direction).collarTexture()", '"block/port_indicator_"'):
        if needle not in renderer:
            problems.append(f"PipePortRenderer sin {needle}")
    loose = read(os.path.join(JAVA_DIR, "LooseAttachmentRenderer.java"))
    for needle in ("loose.portTier(direction).collarTexture()", '"block/port_indicator_"'):
        if needle not in loose:
            problems.append(f"LooseAttachmentRenderer sin {needle}")

    expected = {
        "extract": (227, 159, 59),
        "insert": (63, 143, 196),
        "both": (85, 168, 99),
        "off": (109, 111, 114),
    }
    frames = {}
    for mode, base in expected.items():
        rel = f"textures/block/port_indicator_{mode}.png"
        path = os.path.join(ASSETS, rel)
        if not os.path.isfile(path):
            problems.append(f"falta {rel}")
            continue
        w, h, pix = decode_png(path)
        if w != 16 or h != 16:
            problems.append(f"{rel}: tamano {w}x{h}")
            continue
        if any(pixel(pix, w, x, y)[3] != 255 for y in range(h) for x in range(w)):
            problems.append(f"{rel}: no es opaca")
        core = [pixel(pix, w, x, y) for y in range(5, 11) for x in range(5, 11)]
        if any(max(p[:3]) > 8 for p in core):
            problems.append(f"{rel}: centro 6x6 no es negro")
        rim = [lum(pixel(pix, w, x, y)[:3]) for y in range(3, 13) for x in range(3, 13)
               if x in (3, 12) or y in (3, 12)]
        mid = [lum(pixel(pix, w, x, y)[:3]) for y in range(4, 12) for x in range(4, 12)
               if x in (4, 11) or y in (4, 11)]
        frame = lum(pixel(pix, w, 2, 7)[:3])
        core_avg = sum(lum(p[:3]) for p in core) / len(core)
        rim_avg = sum(rim) / len(rim)
        mid_avg = sum(mid) / len(mid)
        if not (frame > rim_avg > mid_avg > core_avg and core_avg <= 8):
            problems.append(f"{rel}: escalon de profundidad incorrecto "
                            f"{frame:.1f}/{rim_avg:.1f}/{mid_avg:.1f}/{core_avg:.1f}")
        got = pixel(pix, w, 2, 7)[:3]
        if any(abs(got[i] - base[i]) > 2 for i in range(3)):
            problems.append(f"{rel}: marco {got} no conserva {base}")
        frames[mode] = got
    if len(frames) == 4:
        if len(set(frames.values())) != 4:
            problems.append(f"los 4 modos no se distinguen por color de marco: {frames}")
        er, eg, eb = frames["extract"]
        ir, ig, ib = frames["insert"]
        if not (er > eg > eb):
            problems.append(f"extraccion no es ambar: {frames['extract']}")
        if not (ib > ig > ir):
            problems.append(f"insercion no es azul: {frames['insert']}")
    for tier, collar in (("copper", "port_collar"), ("iron", "iron_port_collar"),
                         ("gold", "gold_port_collar"), ("netherite", "netherite_port_collar")):
        path = os.path.join(ASSETS, "textures", "block", collar + ".png")
        if not os.path.isfile(path):
            problems.append(f"falta collar {tier}: {collar}.png")
        else:
            w, h, _ = decode_png(path)
            if (w, h) != (16, 16):
                problems.append(f"collar {tier}: tamano {w}x{h}")
    check("v1.2.8 puerto estatico: 4 indicadores con boca negra 6x6 y paredes en escalon, marcos de modo ambar/azul/verde/gris distintos, sin flecha; 4 collares de tier intactos y renderizador de tuberia/suelto elige collar por tier y banda por modo",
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
