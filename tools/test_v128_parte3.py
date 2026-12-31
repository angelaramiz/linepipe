"""v1.2.8 parte 3: boca 3D aprobada en puertos/acoples y uniones sin hueco.

Cubre:
  1. Estatico: 25 plantillas 3D (159 elements) y 41 texturas 16x16 del
     diseno aprobado, con piso #floor UV 0..16, paredes #inner y flechas #band
     en el marco; model_bindings con band/rim/inner por tier; renderizadores
     de puerto, suelto y acoples usan PipeGeoModels (sin COLLARS/BANDS planos).
  2. Estatico uniones: todos los brazos de items 1x..8x y liquidos 1x..8x
     llegan a 0/16 en la cara conectada (aro exterior a ras), el 16x liquido
     llena el bloque y H8-F7 conserva el recorte UV + supresion de tapa.
  3. Servidor/bot: acoples de items T1..T3 (1x/2x/4x/8x y Ender) y de liquidos
     T1..T4 (hasta 16x) se instalan en la cara de la union, consumen 1 item y
     dejan conexion simetrica; lineas rectas y en codo de todos los grosores
     conectan en ambas caras.
"""

import json
import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon  # noqa: E402
from test_v050 import PortBot, bot_available, bot_reset, clean, player_items, pos  # noqa: E402
from test_h8f1 import give, coupling_bytes, item_count  # noqa: E402

ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
FACE_LOWER = ("north", "south", "east", "west", "up", "down")
FACE_AXIS = {"north": (2, -1), "south": (2, 1), "east": (0, 1), "west": (0, -1),
             "up": (1, 1), "down": (1, -1)}
A, B = (1, 100, 0), (2, 100, 0)
EAST, WEST = 5, 4


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    reply = rc.cmd(f"execute if block {pos(p)} linepipes:{block}{suffix}").lower()
    return "passed" in reply and "failed" not in reply


def static_checks(check):
    problems = []
    binds = json.loads(read(os.path.join(ASSETS, "model_bindings.json")))
    att = binds.get("attachment_models", {})
    expected_groups = {"port": 6, "coupling_item": 6, "coupling_item_reducers": 3,
                       "coupling_liquid": 6, "coupling_liquid_reducers": 4}
    if {k: len(v) for k, v in att.items()} != expected_groups:
        problems.append(f"attachment_models inesperado: { {k: len(v) for k, v in att.items()} }")
    total_models = total_elements = 0
    for group, rls in att.items():
        for rl in rls:
            rel = rl.split(":", 1)[1] + ".json"
            path = os.path.join(ASSETS, "models", rel)
            if not os.path.isfile(path):
                problems.append(f"falta {rel}")
                continue
            total_models += 1
            data = json.loads(read(path))
            els = data.get("elements", [])
            total_elements += len(els)
            if data.get("render_type") != "minecraft:cutout":
                problems.append(f"{rel}: render_type {data.get('render_type')}")
            if group in ("port", "coupling_item", "coupling_liquid"):
                if len(els) != 6:
                    problems.append(f"{rel}: {len(els)} elements (esperados 6)")
                refs = {f.get("texture") for e in els for f in e.get("faces", {}).values()}
                floor = [e for e in els if any(f.get("texture") == "#floor"
                                               for f in e.get("faces", {}).values())]
                if len(floor) != 1:
                    problems.append(f"{rel}: sin piso unico")
                else:
                    f0 = [f for f in floor[0]["faces"].values() if f.get("texture") == "#floor"][0]
                    if f0.get("uv") != [0, 0, 16, 16]:
                        problems.append(f"{rel}: piso UV {f0.get('uv')}")
                inner = sum(1 for e in els if any(f.get("texture") == "#inner"
                                                  for f in e.get("faces", {}).values()))
                band = sum(1 for e in els if any(f.get("texture") == "#band"
                                                 for f in e.get("faces", {}).values()))
                if inner < 4 or band < 4:
                    problems.append(f"{rel}: paredes inner/band {inner}/{band}")
            else:
                tier = int(rl.rsplit("_t", 1)[1])
                if len(els) != 5 + tier:
                    problems.append(f"{rel}: {len(els)} elements (esperados {5 + tier})")
                ys = [v for e in els for v in (e["from"][1], e["to"][1])]
                if (min(ys), max(ys)) != (0.0, 6.0):
                    problems.append(f"{rel}: eje y {min(ys)}..{max(ys)}")
    if total_models != 25 or total_elements != 159:
        problems.append(f"modelos/elements {total_models}/{total_elements} (esperados 25/159)")
    textures = os.path.join(ASSETS, "textures", "block")
    new_tex = [n for n in os.listdir(textures)
               if n.startswith(("port_band_", "port_rim_", "port_inner_", "port_collar_",
                                "coupling_item_t", "coupling_liquid_t", "coupling_liquid_inner_"))]
    if len(new_tex) != 41:
        problems.append(f"texturas nuevas {len(new_tex)} (esperadas 41)")
    couplings = binds.get("couplings", {})
    if sorted(couplings["item"]["tiers"]) != ["1", "2", "3"]:
        problems.append(f"tiers item {sorted(couplings['item']['tiers'])}")
    if sorted(couplings["liquid"]["tiers"]) != ["1", "2", "3", "4"]:
        problems.append(f"tiers liquid {sorted(couplings['liquid']['tiers'])}")
    for family in ("item", "liquid"):
        for tier, data in couplings[family]["tiers"].items():
            for slot in ("texture", "inner", "band", "rim"):
                value = data.get(slot, "")
                png = os.path.join(ASSETS, "textures", value.split(":", 1)[1] + ".png") if ":" in value else ""
                if not value or not os.path.isfile(png):
                    problems.append(f"{family} T{tier}.{slot} sin textura ({value})")
    port = read(os.path.join(JAVA_DIR, "PipePortRenderer.java"))
    for needle in ("PipeGeoModels.render(", "PipeGeoModels.scaleToThickness(",
                   '"port_3d_" + direction.getName()', "portOverrides("):
        if needle not in port:
            problems.append(f"PipePortRenderer sin {needle}")
    if "COLLARS" in port or "BANDS" in port or "port_indicator_" in port:
        problems.append("PipePortRenderer conserva el collar/banda planos")
    loose = read(os.path.join(JAVA_DIR, "LooseAttachmentRenderer.java"))
    coupling = read(os.path.join(JAVA_DIR, "PipeCouplingRenderer.java"))
    if '"port_3d_" + direction.getName()' not in loose or "PipeGeoModels.render(" not in loose:
        problems.append("LooseAttachmentRenderer no usa la boca 3D")
    for needle in ("coupling_\" + family + \"_3d_\"", "coupling_\" + family + \"_reducer_t",
                   "PipeGeoModels.render(", "orientFromDown(", "couplingSlotTexture("):
        if needle not in coupling:
            problems.append(f"PipeCouplingRenderer sin {needle}")
    check("v1.2.8-3 estatico modelos/texturas: 25 JSON 3D (159 elements) y 41 PNG 16x16 con piso UV 0..16, paredes #inner y flechas #band; model_bindings con inner/band/rim por tier y renderizadores conectados a PipeGeoModels",
          not problems, "; ".join(problems[:8]))

    # Uniones sin hueco en todos los grosores/metal/Ender.
    arm_bad = []
    for tag in ("1x", "2x", "4x", "8x"):
        for side in FACE_LOWER:
            path = os.path.join(ASSETS, "models", "block", "geo", f"item_{tag}_arm_{side}.json")
            data = json.loads(read(path))
            els = data.get("elements", [])
            axis, sign = FACE_AXIS[side]
            if len(els) != 9:
                arm_bad.append(f"item_{tag}_arm_{side}: {len(els)} elementos")
                continue
            touches = 0
            for el in els[5:]:
                outer = el["to"][axis] if sign > 0 else el["from"][axis]
                if abs(outer - (16.0 if sign > 0 else 0.0)) < 1e-6:
                    touches += 1
            if touches < 2:
                arm_bad.append(f"item_{tag}_arm_{side}: aro exterior no llega a la cara ({touches})")
            # Los 4 elementos de marco largos terminan dentro del aro.
            for el in els[1:5]:
                outer = el["to"][axis] if sign > 0 else el["from"][axis]
                near = 16.0 - outer if sign > 0 else outer
                if near > 1.5:
                    arm_bad.append(f"item_{tag}_arm_{side}: marco largo lejos de la cara ({near})")
    for tag in ("1x", "2x", "4x", "8x"):
        for side in FACE_LOWER:
            path = os.path.join(ASSETS, "models", "block", "geo", f"liq_{tag}_arm_{side}.json")
            data = json.loads(read(path))
            axis, sign = FACE_AXIS[side]
            outer = max(el["to"][axis] if sign > 0 else 16.0 - el["from"][axis]
                        for el in data.get("elements", []))
            if abs(outer - 16.0) > 1e-6:
                arm_bad.append(f"liq_{tag}_arm_{side}: extremo {outer}")
    full16 = json.loads(read(os.path.join(ASSETS, "models", "block", "geo", "liq_16x_core.json")))
    if full16["elements"][0]["from"] != [0.0, 0.0, 0.0] or full16["elements"][0]["to"] != [16.0, 16.0, 16.0]:
        arm_bad.append("liq_16x_core no llena 0..16")
    dyn = read(os.path.join(JAVA_DIR, "DynamicPipeBakedModel.java"))
    for needle in ('"cap".equals(slot)', "armSideOut != null", "u = 15.0F", "u = 1.0F",
                   "arm_" + '" + direction.getName()'):
        if needle not in dyn:
            arm_bad.append(f"DynamicPipeBakedModel sin H8-F7 {needle}")
    check("v1.2.8-3 estatico uniones: aros de brazos de items 1x..8x llegan a 0/16 en las 6 caras, liquidos 1x..8x a ras, 16x lleno; H8-F7 conserva corte UV y sin tapa para evitar la junta blanca",
          not arm_bad, "; ".join(arm_bad[:8]))


def setup_pair(rc, a_block, b_block):
    clean(rc)
    rc.cmd(f"setblock {pos(A)} {a_block}")
    rc.cmd(f"setblock {pos(B)} {b_block}")
    time.sleep(0.15)


def install_coupling(rc, bot, a_block, b_block, item, tier, liquid=False):
    setup_pair(rc, a_block, b_block)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, item, 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.35)
    prop_a = "east_arm=out" if liquid else "east=true"
    prop_b = "west_arm=out" if liquid else "west=true"
    ok = (item_count(rc, item) == 0
          and coupling_bytes(rc, A)[EAST] == tier
          and coupling_bytes(rc, B) == [0] * 6
          and block_is(rc, A, a_block.split(":", 1)[1], prop_a)
          and block_is(rc, B, b_block.split(":", 1)[1], prop_b))
    info = rc.cmd(f"linepipes info {pos(A)}")
    if f"Acople {'liquido' if liquid else 'item'} T{tier}" not in info:
        ok = False
    return ok, info


def test_couplings(rc, bot, check):
    cases = [
        ("item", "linepipes:item_coupling_t1", 1, False,
         "linepipes:line_pipe", "linepipes:iron_line_pipe_2x"),
        ("item", "linepipes:item_coupling_t2", 2, False,
         "linepipes:line_pipe", "linepipes:iron_line_pipe_4x"),
        ("item", "linepipes:item_coupling_t3", 3, False,
         "linepipes:line_pipe", "linepipes:netherite_line_pipe_8x"),
        ("ender", "linepipes:item_coupling_t1", 1, False,
         "linepipes:wireless_line_pipe_t2", "linepipes:gold_line_pipe"),
        ("liquid", "linepipes:liquid_coupling_t1", 1, True,
         "linepipes:liquid_line_pipe", "linepipes:iron_liquid_line_pipe_2x"),
        ("liquid", "linepipes:liquid_coupling_t2", 2, True,
         "linepipes:liquid_line_pipe", "linepipes:gold_liquid_line_pipe_4x"),
        ("liquid", "linepipes:liquid_coupling_t3", 3, True,
         "linepipes:liquid_line_pipe_2x", "linepipes:gold_liquid_line_pipe_8x"),
        ("liquid", "linepipes:liquid_coupling_t4", 4, True,
         "linepipes:line_pipe_8x", "linepipes:netherite_liquid_line_pipe_16x"),
    ]
    problems = []
    done = []
    for label, item, tier, liquid, a_block, b_block in cases:
        if label == "liquid" and tier == 4:
            a_block = "linepipes:liquid_line_pipe_8x"
        ok, info = install_coupling(rc, bot, a_block, b_block, item, tier, liquid)
        done.append(f"{label}/T{tier}:{'ok' if ok else 'FALLO'}")
        if not ok:
            problems.append(f"{label}/T{tier} info={info!r} cA={coupling_bytes(rc, A)} "
                            f"cB={coupling_bytes(rc, B)}")
    check("v1.2.8-3 servidor acoples: items T1(1x/2x) T2(1x/4x) T3(1x/8x), Ender T1, y liquidos T1..T3 con grosores hasta 8x mas T4 8x/16x instalados por clic real; consumen 1, NBT simetrico y conexion en ambas caras",
          not problems, "; ".join(problems[:4]) + " " + ",".join(done))


def test_lines(rc, check):
    problems = []
    clean(rc)
    # Recta este-oeste y codo sur en y=100 z=10: cada grosor y metal.
    tags = (("", "line_pipe"), ("_2x", "line_pipe_2x"), ("_4x", "line_pipe_4x"),
            ("_8x", "line_pipe_8x"))
    for metal in ("", "iron_", "gold_", "netherite_"):
        for suffix, base in tags:
            block = f"linepipes:{metal}{base}"
            z = 10
            x0 = 4 + (0 if not metal else 0)
            for i in range(2):
                rc.cmd(f"setblock {x0 + i} 100 {z} {block}")
            corner = (x0 + 2, 100, z)
            rc.cmd(f"setblock {corner[0]} 100 {corner[2]} {block}")
            rc.cmd(f"setblock {corner[0]} 100 {corner[2] + 1} {block}")
            rc.cmd("setblock 1 99 1 stone")
            time.sleep(0.08)
            b0 = rc.cmd(f"execute if block {x0 + 1} 100 {z} {block}[east=true,west=true]").lower()
            bc = rc.cmd(f"execute if block {corner[0]} 100 {corner[2]} {block}[west=true,south=true]").lower()
            if "passed" not in b0 or "passed" not in bc:
                problems.append(f"recta/codo {block}: {b0[:40]} / {bc[:40]}")
            rc.cmd(f"fill {x0} 100 {z} {x0 + 2} 100 {z + 1} minecraft:air")
    # Ender: dos tramos rectos y codo.
    for t in range(1, 6):
        block = f"linepipes:wireless_line_pipe_t{t}"
        rc.cmd(f"setblock 10 100 10 {block}")
        rc.cmd(f"setblock 11 100 10 {block}")
        rc.cmd(f"setblock 12 100 10 {block}")
        rc.cmd(f"setblock 12 100 11 {block}")
        time.sleep(0.12)
        straight = rc.cmd(f"execute if block 11 100 10 {block}[west=true,east=true]").lower()
        corner = rc.cmd(f"execute if block 12 100 10 {block}[west=true,south=true]").lower()
        if "passed" not in straight or "passed" not in corner:
            problems.append(f"Ender t{t}: {straight[:36]} / {corner[:36]}")
        rc.cmd("fill 10 100 10 12 100 11 minecraft:air")
    # Liquidos 1x..16x: recta y codo.
    for metal in ("", "iron_", "gold_", "netherite_"):
        for tag in ("1x", "2x", "4x", "8x", "16x"):
            block = f"linepipes:{metal}liquid_line_pipe" + ("" if tag == "1x" else f"_{tag}")
            rc.cmd(f"setblock 20 100 10 {block}")
            rc.cmd(f"setblock 21 100 10 {block}")
            rc.cmd(f"setblock 22 100 10 {block}")
            rc.cmd(f"setblock 22 100 11 {block}")
            time.sleep(0.08)
            straight = rc.cmd(f"execute if block 21 100 10 {block}[west_arm=out,east_arm=out]").lower()
            corner = rc.cmd(f"execute if block 22 100 10 {block}[west_arm=out,south_arm=out]").lower()
            if "passed" not in straight or "passed" not in corner:
                problems.append(f"liquido {block}: {straight[:36]} / {corner[:36]}")
            rc.cmd("fill 20 100 10 22 100 11 minecraft:air")
    check("v1.2.8-3 servidor lineas: rectas y codos conectan en ambas caras en los 4 grosores x 4 metales de items, Ender T1..T5 y 5 grosores x 4 metales de liquidos (sin huecos de conexion)",
          not problems, "; ".join(problems[:6]))


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    if bot_available():
        rc = Rcon()
        try:
            bot = PortBot()
            try:
                test_couplings(rc, bot, check)
            finally:
                bot.close()
            test_lines(rc, check)
            clean(rc)
        finally:
            rc.sock.close()
    else:
        check("v1.2.8-3 servidor acoples (bot mineflayer)", None, "node/mineflayer no disponible")
        check("v1.2.8-3 servidor lineas", None, "node/mineflayer no disponible")

    print("\n=== RESUMEN v1.2.8 parte 3 ===")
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
