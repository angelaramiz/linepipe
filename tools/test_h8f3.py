"""Pruebas nuevas H8-F3: modelo 3D escalonado por codigo y presupuesto de modelos.

Cubre:
  1. Estatico de recursos: models/block sigue en 98 JSON / 1214 elements /
     329.9 KB (sin modelos nuevos por combinacion); item models 56 (49+7
     acoples); iconos de ambos families; model_bindings.json conserva bloques 42
     y anade couplings con paleta por tier (items 3, liquidos 4 con placa
     metalica H8-F9) y layouts de liquid_geometry (layout/metrics/
     face_bounds/tip_face_cells/arm_body_box).
  2. Estatico de renderer: ClientSetup registra PIPE_ENTITY (PipePortRenderer,
     que llama a PipeCouplingRenderer.renderItem) y LIQUID_PIPE_ENTITY
     (PipeCouplingRenderer.Liquid); PipeCouplingRenderer dibuja las cajas de
     PipeCouplingShapes itemBoxes/liquidBoxes con textura de paleta por tier y
     placa metalica y reductor escalonado para liquidos; sin nuevos modelos JSON.
  3. Servidor: con acople de items Cobre 1x <-> Oro 4x (T2) y acople de
     liquidos Cobre 2x <-> Netherita 8x (T3), /linepipes shape en ambas caras
     incluye las cajas del reductor/collar (seleccion==colision) y
     /linepipes hit en los extremos devuelve COUPLING en las dos caras; las
     cajas son las mismas que usa el renderer (PipeCouplingShapes).

Uso: python tools/test_h8f3.py
"""

import json
import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon
from test_v050 import PortBot, bot_available, bot_reset, clean, port_bytes, pos
from test_h7f2 import contains, parse_shape
from test_h8f1 import give

ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def test_static_assets(check):
    problems = []
    block_models = []
    for folder, _, files in os.walk(os.path.join(ASSETS, "models", "block")):
        for name in files:
            if name.endswith(".json"):
                block_models.append(os.path.join(folder, name))
    elements = 0
    for path in block_models:
        elements += len(json.loads(open(path, encoding="utf-8").read()).get("elements", []))
    if len(block_models) > 98 or len(block_models) < 1:
        problems.append(f"models/block={len(block_models)} (max 98)")
    if elements > 1214:
        problems.append(f"elements={elements} (max 1214)")
    item_models = [n for n in os.listdir(os.path.join(ASSETS, "models", "item"))
                   if n.endswith(".json")]
    if len(item_models) < 56:
        problems.append(f"models/item={len(item_models)} (esperados >=56: 49 + 7 acoples)")
    for name in ("item_coupling_t1", "item_coupling_t2", "item_coupling_t3",
                 "liquid_coupling_t1", "liquid_coupling_t2", "liquid_coupling_t3",
                 "liquid_coupling_t4"):
        if not os.path.isfile(os.path.join(ASSETS, "models", "item", name + ".json")):
            problems.append(f"falta modelo item {name}")
        if not os.path.isfile(os.path.join(ASSETS, "textures", "item", name + ".png")):
            problems.append(f"falta icono {name}")
    bindings = json.loads(open(os.path.join(ASSETS, "model_bindings.json"), encoding="utf-8").read())
    if len(bindings.get("blocks", {})) != 42:
        problems.append(f"blocks enlazados={len(bindings.get('blocks', {}))} (42)")
    couplings = bindings.get("couplings", {})
    item_tiers = couplings.get("item", {}).get("tiers", {})
    liquid_tiers = couplings.get("liquid", {}).get("tiers", {})
    if sorted(item_tiers) != ["1", "2", "3"]:
        problems.append(f"couplings.item.tiers={sorted(item_tiers)}")
    if sorted(liquid_tiers) != ["1", "2", "3", "4"]:
        problems.append(f"couplings.liquid.tiers={sorted(liquid_tiers)}")
    seen = set()
    for tiers in (item_tiers, liquid_tiers):
        for tier, data in tiers.items():
            tex = data.get("texture", "")
            if not tex:
                problems.append(f"tier {tier} sin textura")
            seen.add(tex)
            rel = tex.split(":", 1)[1] + ".png"
            if not os.path.isfile(os.path.join(ASSETS, "textures", rel)):
                problems.append(f"textura de acople ausente {tex}")
    if len(seen) < 4:
        problems.append(f"paleta de acoples no distingue tiers: {sorted(seen)}")
    if couplings.get("liquid", {}).get("placeholder_metal"):
        problems.append("couplings.liquid conserva placeholder_metal=true")
    if not all(t.get("texture") and "liquid_" in t.get("texture", "")
               and t.get("texture", "").endswith("_pipe_frame")
               for t in liquid_tiers.values()):
        problems.append("couplings.liquid sin texturas de placa metalica H8-F9")
    layouts = couplings.get("liquid", {}).get("layouts", {})
    if sorted(layouts) != ["16x", "1x", "2x", "4x", "8x"]:
        problems.append(f"layouts liquidos={sorted(layouts)}")
    else:
        for tag, lay in layouts.items():
            for key in ("cols", "rows", "channels", "x0", "x1", "y0", "y1",
                        "face_u", "face_v", "cells", "body_sample"):
                if key not in lay:
                    problems.append(f"layout {tag} sin {key}")
    gen = open(os.path.join(TOOLS, "gen_couplings.py"), encoding="utf-8").read()
    for needle in ("import liquid_geometry as LG", "LG.layout", "LG.metrics",
                   "LG.face_bounds", "LG.tip_face_cells", "LG.arm_body_box",
                   "import model_templates as MT", "MT.save_bindings"):
        if needle not in gen:
            problems.append(f"gen_couplings sin {needle}")
    if 'for key in sorted(data):' not in open(os.path.join(TOOLS, "model_templates.py"), encoding="utf-8").read():
        problems.append("model_templates.save_bindings no conserva couplings")
    shapes_src = open(os.path.join(JAVA_DIR, "PipeCouplingShapes.java"), encoding="utf-8").read()
    for needle in ("LIQUID_INSET = 0.01F", "d0 + LIQUID_INSET", "d0 - LIQUID_INSET",
                   "SLEEVE_DEPTH - LIQUID_INSET", "lowU - LIQUID_INSET"):
        if needle not in shapes_src:
            problems.append(f"PipeCouplingShapes sin inset antiz-fighting {needle}")
    check("H8-F3/H8-F9 estatico recursos: models/block dentro de 98 JSON/1214 elements (sin JSON por combinacion), 7 modelos/iconos de acople en models/item, model_bindings.json con couplings por tier (4 texturas distintas de placa metalica, sin placeholder) y layouts parametrizables de liquid_geometry",
          not problems, "; ".join(problems[:8]))


def test_static_renderer(check):
    problems = []
    setup = read("ClientSetup.java")
    for needle in ("LinePipes.LIQUID_PIPE_ENTITY.get()", "PipeCouplingRenderer.Liquid::new",
                   "LinePipes.PIPE_ENTITY.get(), PipePortRenderer::new"):
        if needle not in setup:
            problems.append(f"ClientSetup sin {needle}")
    port = read("PipePortRenderer.java")
    if "PipeCouplingRenderer.renderItem(pipe, pose, buffer, light, packedOverlay)" not in port:
        problems.append("PipePortRenderer no llama a renderItem")
    rend = read("PipeCouplingRenderer.java")
    for needle in ("PipeCouplingShapes.itemBoxes", "PipeCouplingShapes.liquidBoxes",
                   "PipeModelBindings.couplingTexture(\"item\", tier)",
                   "PipeModelBindings.couplingTexture(\"liquid\", tier)",
                   "RenderType.entityCutoutNoCull(InventoryMenu.BLOCK_ATLAS)",
                   "placa metalica", "class Liquid implements BlockEntityRenderer"):
        if needle not in rend:
            problems.append(f"PipeCouplingRenderer sin {needle}")
    models = read("PipeModelBindings.java")
    for needle in ('"couplings"', "couplingTexture(String family, int tier)",
                   "couplingTextures", '"tiers"'):
        if needle not in models:
            problems.append(f"PipeModelBindings sin {needle}")
    check("H8-F3/H8-F9 estatico renderer: ClientSetup registra PipePortRenderer (que dibuja acoples de items/Ender con renderItem) y PipeCouplingRenderer.Liquid para liquidos; ambos usan las cajas de PipeCouplingShapes y texturas de placa de tier de model_bindings.json, sin modelos nuevos",
          not problems, "; ".join(problems[:8]))


def test_server_shapes_both_families(rc, bot, check):
    clean(rc)
    A = (1, 100, 0)
    B = (2, 100, 0)
    rc.cmd(f"setblock {pos(A)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(B)} linepipes:gold_line_pipe_4x")
    time.sleep(0.15)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:item_coupling_t2", 1)
    bot.cmd(f"USE {pos(A)} 5")
    time.sleep(0.3)
    sa = parse_shape(rc.cmd(f"linepipes shape {pos(A)}"))
    sb = parse_shape(rc.cmd(f"linepipes shape {pos(B)}"))
    ha = rc.cmd(f"linepipes hit {A[0]} {A[1]} {A[2]} {A[0] + 0.94} 100.5 0.5 east")
    hb = rc.cmd(f"linepipes hit {B[0]} {B[1]} {B[2]} {B[0] + 0.06} 100.5 0.5 west")
    item_ok = (sa[0] == sa[1] and sb[0] == sb[1]
               and contains(sa[0], 0.94, 0.5, 0.5) and contains(sb[0], 0.06, 0.5, 0.5)
               and "Hit: COUPLING east" in ha and "Hit: COUPLING west" in hb
               and "Acoples: 32" in rc.cmd(f"linepipes shape {pos(A)}"))
    # Liquidos: Cobre 2x <-> Netherita 8x con T3.
    clean(rc)
    rc.cmd(f"setblock {pos(A)} linepipes:liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos(B)} linepipes:netherite_liquid_line_pipe_8x")
    time.sleep(0.15)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:liquid_coupling_t3", 1)
    bot.cmd(f"USE {pos(A)} 5")
    time.sleep(0.3)
    la = parse_shape(rc.cmd(f"linepipes shape {pos(A)}"))
    lb = parse_shape(rc.cmd(f"linepipes shape {pos(B)}"))
    lha = rc.cmd(f"linepipes hit {A[0]} {A[1]} {A[2]} {A[0] + 0.94} 100.5 0.5 east")
    lhb = rc.cmd(f"linepipes hit {B[0]} {B[1]} {B[2]} {B[0] + 0.06} 100.5 0.5 west")
    liquid_ok = (la[0] == la[1] and lb[0] == lb[1]
                 and contains(la[0], 0.94, 0.5, 0.5) and contains(lb[0], 0.06, 0.5, 0.5)
                 and "Hit: COUPLING east" in lha and "Hit: COUPLING west" in lhb)
    check("H8-F3 servidor formas: acople items T2 Cobre1x<->Oro4x y acople liquidos T3 Cobre2x<->Netherita8x generan cajas de reductor/collar en seleccion y colision en ambas caras (las mismas que dibuja PipeCouplingRenderer) y hit-test COUPLING en ambas direcciones",
          item_ok and liquid_ok, f"item={item_ok} liquid={liquid_ok}")
    # H8-F9 QA: extremos 1x <-> 16x con T4; la geometria sigue contenida/hit y
    # el inset evita coplanaridad en las caras de bloque (shape estable).
    clean(rc)
    rc.cmd(f"setblock {pos(A)} linepipes:liquid_line_pipe")
    rc.cmd(f"setblock {pos(B)} linepipes:netherite_liquid_line_pipe_16x")
    time.sleep(0.15)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:liquid_coupling_t4", 1)
    bot.cmd(f"USE {pos(A)} 5")
    time.sleep(0.3)
    la4 = parse_shape(rc.cmd(f"linepipes shape {pos(A)}"))
    lb4 = parse_shape(rc.cmd(f"linepipes shape {pos(B)}"))
    h4a = rc.cmd(f"linepipes hit {A[0]} {A[1]} {A[2]} {A[0] + 0.94} 100.5 0.5 east")
    h4b = rc.cmd(f"linepipes hit {B[0]} {B[1]} {B[2]} {B[0] + 0.06} 100.5 0.5 west")
    inset_box = any(abs(b[3] - (16.0 - 0.01) / 16.0) < 1e-4 and b[1] == 0.0 and b[4] == 1.0
                    for b in la4[0])
    liquid16_ok = (la4[0] == la4[1] and lb4[0] == lb4[1]
                   and contains(la4[0], 0.94, 0.5, 0.5)
                   and contains(lb4[0], 0.06, 0.5, 0.5)
                   and "Hit: COUPLING east" in h4a and "Hit: COUPLING west" in h4b
                   and inset_box)
    check("H8-F9 QA acople liquido extremo T4 Cobre1x<->Netherita16x: seleccion==colision, caja exterior del reductor con inset 0.01 px (x max 15.99/16, no en la cara 16x), hit-test COUPLING en ambas caras",
          liquid16_ok, f"liquid16={liquid16_ok} inset_box={inset_box} la={la4[:2]} lb={lb4[:2]} h4a={h4a!r} h4b={h4b!r}")
    clean(rc)


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_assets(check)
    test_static_renderer(check)
    rc = Rcon()
    try:
        if bot_available():
            bot = PortBot()
            try:
                test_server_shapes_both_families(rc, bot, check)
            finally:
                bot.close()
        else:
            check("H8-F3 servidor formas", None, "OMITIDA: falta node o mineflayer")
    finally:
        rc.sock.close()

    print("\n=== RESUMEN H8-F3 ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
