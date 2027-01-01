"""Pruebas nuevas H8-F9: liquidos con placas metalicas industriales cerradas.

Cubre:
  1. Estatico: presupuesto <=100 JSON / <=1214 elements (34 plantillas de
     liquido: core+tip por grosor y 6 brazos en 1x..8x, 16x cubo completo),
     plantillas frame/mouth sin #window/#glass/#channel/#side/#cap, texturas
     16x16 opacas de placa (2-3 tonos, borde oscuro, centro liso, remaches) y
     boca (marco grueso, hueco profundo) por metal y por etapa de oxidacion del
     Cobre, sin slime/ventana/cristal; model_bindings con palettes de oxidacion
     para el Cobre, acople liquido con placa metalica (sin placeholder) y
     reductor escalonado; contrato Java (LiquidPipeBlock OXIDATION/WAXED,
     LiquidPipeBlockEntity tickOxidation, DynamicPipeBakedModel addLiquid/
     tipRotation/proyeccion UV, PipeThickness 16x 0..16, PipeCouplingShapes
     huella cuadrada).
  2. Servidor: forma cuadrada proporcional en 1x..16x (16x cubo completo 0..16,
     select==colision), conexion continua 2x sin tramos delgados; oxidacion del
     Cobre avanza por tick y el encerado la detiene; transferencia de agua 2x
     sigue funcionando.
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

from test_linepipes import Rcon
from test_v050 import PortBot, bot_available, bot_reset, clean, pos
from test_h7f2 import parse_shape, contains
from test_h8f1 import give
import check_models as CM
import liquid_geometry as LG
import model_templates as MT

ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
README = os.path.join(ROOT, "README.md")
DISENO = os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md")


def read_java(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def block_has(rc, p, expr):
    reply = rc.cmd(f"execute if block {pos(p)} {expr}").lower()
    return "passed" in reply and "failed" not in reply


def static_checks(check):
    problems = []
    # Presupuesto y plantillas.
    models_root = os.path.join(ASSETS, "models", "block")
    files = []
    elements = 0
    for folder, _, names in os.walk(models_root):
        for name in names:
            if name.endswith(".json"):
                path = os.path.join(folder, name)
                files.append(path)
                elements += len(json.loads(open(path, encoding="utf-8").read()).get("elements", []))
    if not (0 < len(files) <= 100):
        problems.append(f"models/block={len(files)} (presupuesto <=100)")
    if not (0 < elements <= 1214):
        problems.append(f"elements={elements} (presupuesto <=1214)")
    geo_dir = os.path.join(models_root, "geo")
    liq_templates = [n for n in os.listdir(geo_dir) if n.startswith("liq_") and n.endswith(".json")]
    if len(liq_templates) != 34:
        problems.append(f"plantillas liq_={len(liq_templates)} (esperadas 34: 4x8 + 2)")
    for name in liq_templates:
        if "_flow_" in name or "_window" in name:
            problems.append(f"plantilla obsoleta de flujo/ventana {name}")
        data = json.loads(open(os.path.join(geo_dir, name), encoding="utf-8").read())
        if data.get("textures", {}).get("frame") != MT.SENTINEL["frame"] or \
                data.get("textures", {}).get("mouth") != MT.SENTINEL["mouth"]:
            problems.append(f"{name} sin las dos ranuras frame/mouth esperadas")
        for el in data.get("elements", []):
            for fd in el.get("faces", {}).values():
                if fd.get("texture") not in ("#frame", "#mouth"):
                    problems.append(f"{name} con textura inesperada {fd.get('texture')}")
    # 16x full cube; 2x straight same cross-section in core and arms.
    if tuple(LG.core_box("16x")) != (0.0, 0.0, 0.0, 16.0, 16.0, 16.0):
        problems.append(f"core 16x no es cubo completo: {LG.core_box('16x')}")
    for side in LG.SIDES:
        if LG.arm_box("2x", side) == LG.core_box("2x"):
            problems.append(f"brazo 2x {side} degenerado")
    for tag in LG.THICKNESSES:
        if LG.core_box(tag) != (LG.SHELL[tag][0],) * 3 + (LG.SHELL[tag][1],) * 3:
            problems.append(f"core {tag} no coincide con la seccion cuadrada")
    # Texturas: placas y bocas opacas, sin slime/ventana/cristal.
    block_tex = os.path.join(ASSETS, "textures", "block")
    for name in os.listdir(block_tex):
        if name.startswith("liquid_") and name.endswith(".png"):
            if not (name.endswith("_pipe_frame.png") or name.endswith("_pipe_mouth.png")):
                problems.append(f"textura obsoleta de liquido {name}")
    for metal in ("copper", "iron", "gold", "netherite"):
        stages = ("none", "exposed", "weathered", "oxidized") if metal == "copper" else ("none",)
        for stage in stages:
            suffix = "" if stage == "none" else "_" + stage
            prefix = f"liquid_{metal}{suffix}_pipe_"
            for kind in ("frame", "mouth"):
                path = os.path.join(block_tex, f"{prefix}{kind}.png")
                if not os.path.isfile(path):
                    problems.append(f"falta textura {prefix}{kind}.png")
                    continue
                w, h, px = CM.decode_png(path)
                if (w, h) != (16, 16):
                    problems.append(f"{prefix}{kind}.png no es 16x16")
                colors = set()
                for i in range(0, len(px), 4):
                    r, g, b, a = px[i:i + 4]
                    if a != 255:
                        problems.append(f"{prefix}{kind}.png no es opaca")
                        break
                    if g >= 150 and g - r >= 60 and g - b >= 45:
                        problems.append(f"{prefix}{kind}.png conserva slime")
                        break
                    colors.add((r, g, b))
                if kind == "frame" and not (2 <= len(colors) <= 3):
                    problems.append(f"{prefix}frame.png usa {len(colors)} tonos (esperado 2-3)")
                if kind == "mouth":
                    dark = sum(1 for y in range(5, 11) for x in range(5, 11)
                               if 0.299 * px[(y * 16 + x) * 4] + 0.587 * px[(y * 16 + x) * 4 + 1]
                               + 0.114 * px[(y * 16 + x) * 4 + 2] < 55)
                    if dark < 30:
                        problems.append(f"{prefix}mouth.png sin hueco profundo ({dark}/36)")
    # Bindings: oxidacion Cobre, 16x full cube; acople liquido con placa, sin placeholder.
    bindings = json.loads(open(os.path.join(ASSETS, "model_bindings.json"), encoding="utf-8").read())
    for metal_block in ("liquid_line_pipe", "liquid_line_pipe_2x", "liquid_line_pipe_4x",
                        "liquid_line_pipe_8x", "liquid_line_pipe_16x"):
        b = bindings["blocks"][metal_block]
        if b.get("palette_property") != "oxidation" or set(b.get("palettes", {})) != {
                "none", "exposed", "weathered", "oxidized"}:
            problems.append(f"{metal_block} sin paletas de oxidacion")
        if b.get("geom") != "liq_" + metal_block.rsplit("_", 1)[-1] and not (
                metal_block.endswith("_pipe") and b.get("geom") == "liq_1x"):
            problems.append(f"{metal_block} geometria inesperada {b.get('geom')}")
    for metal_block in ("gold_liquid_line_pipe", "gold_liquid_line_pipe_4x",
                        "gold_liquid_line_pipe_16x"):
        b = bindings["blocks"][metal_block]
        if b.get("palette_property") != "wear" or set(b.get("palettes", {})) != {
                "polished", "scratched", "worn"}:
            problems.append(f"{metal_block} sin paletas de desgaste del Oro")
    for metal_block in ("iron_liquid_line_pipe", "netherite_liquid_line_pipe_16x"):
        b = bindings["blocks"][metal_block]
        if b.get("palette_property") is not None or set(b.get("palettes", {})) != {"default"}:
            problems.append(f"{metal_block} no debe tener degradacion")
    couplings = bindings.get("couplings", {}).get("liquid", {})
    if couplings.get("placeholder_metal"):
        problems.append("couplings.liquid conserva placeholder_metal")
    for tier, data in couplings.get("tiers", {}).items():
        tex = data.get("texture", "")
        if not tex.startswith("linepipes:block/liquid_") or not tex.endswith("_pipe_frame"):
            problems.append(f"acople liquido tier {tier} sin textura de placa: {tex}")
    # Contrato Java.
    lb = read_java("LiquidPipeBlock.java")
    for needle in ("OXIDATION = PipeBlock.OXIDATION", "WAXED = PipeBlock.WAXED",
                   "Items.HONEYCOMB", "private static InteractionResult waxCopper",
                   "PipeThickness.TITANIC", "VoxelShape core = Block.box(low, low, low, high, high, high)"):
        if needle not in lb:
            problems.append(f"LiquidPipeBlock sin {needle}")
    lbe = read_java("LiquidPipeBlockEntity.java")
    for needle in ("private int oxidationTicks", "tickOxidation(ServerLevel server, BlockPos pos)",
                   "LiquidPipeBlock.OXIDATION", "tag.putInt(\"OxidationTicks\"", "stage.next()"):
        if needle not in lbe:
            problems.append(f"LiquidPipeBlockEntity sin {needle}")
    model = read_java("DynamicPipeBakedModel.java")
    for needle in ("addLiquid(", "tipRotation(", "projectPlate", "RECORD" if False else "LiquidUv",
                   "ROT_UP", "skipMask", "arm.connected()"):
        if needle not in model:
            problems.append(f"DynamicPipeBakedModel sin {needle}")
    for forbidden in ("flowSign", "window", "SLIME"):
        if forbidden in model:
            problems.append(f"DynamicPipeBakedModel conserva {forbidden}")
    th = read_java("PipeThickness.java")
    if 'TITANIC("16x", 16, 64, 0.00F, 16.00F, 9)' not in th:
        problems.append("PipeThickness 16x no es cubo completo 0..16")
    cs = read_java("PipeCouplingShapes.java")
    if "float low = thickness.low();" not in cs or "float high = thickness.high();" not in cs:
        problems.append("PipeCouplingShapes liquidFootprint no usa la seccion cuadrada")
    docs = (open(README, encoding="utf-8").read() + "\n" +
            open(DISENO, encoding="utf-8").read()).lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u")):
        docs = docs.replace(a, b)
    for needle in ("h8-f9", "placas metalicas", "remaches"):
        if needle not in docs:
            problems.append(f"docs sin {needle}")
    check("H8-F9 estatico: presupuesto <=100 JSON/<=1214 elements, 34 plantillas liquidas cerradas frame/mouth sin vidrio/ventana/slime, texturas 16x16 placas 2-3 tonos y bocas profundas por etapa de Cobre, 16x cubo completo 0..16, binding de oxidacion y acople metalico con reductor; contrato Java y docs",
          not problems, "; ".join(problems[:10]))


def test_shapes(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos((2, 100, 0))} linepipes:liquid_line_pipe_16x")
    rc.cmd(f"setblock {pos((4, 100, 0))} linepipes:gold_liquid_line_pipe_16x")
    for p in ((2, 100, 0), (4, 100, 0)):
        shape, col, ports, dynamic = parse_shape(rc.cmd(f"linepipes shape {pos(p)}"))
        xs = [b[0] for b in shape] + [b[3] for b in shape]
        ys = [b[1] for b in shape] + [b[4] for b in shape]
        zs = [b[2] for b in shape] + [b[5] for b in shape]
        ok = (shape == col and dynamic and ports == 0
              and min(xs) == 0.0 and max(xs) == 1.0
              and min(ys) == 0.0 and max(ys) == 1.0
              and min(zs) == 0.0 and max(zs) == 1.0)
        check(f"H8-F9 forma 16x cubo completo en {p}: seleccion==colision y caja 0..16 en los 3 ejes (0..1 bloque)",
              ok, f"shape={shape} col={col} ports={ports} dynamic={dynamic}")
    # 2x conectada: misma seccion 4.40..11.60 en nucleo y brazos, sin escalon.
    clean(rc)
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos((2, 100, 0))} linepipes:iron_liquid_line_pipe_2x")
    time.sleep(0.2)
    left = parse_shape(rc.cmd(f"linepipes shape {pos((1, 100, 0))}"))[0]
    right = parse_shape(rc.cmd(f"linepipes shape {pos((2, 100, 0))}"))[0]
    # En x=1 el brazo este llega a 1.0 y el oeste queda en low; en x=2 el oeste a 0.
    low, high = LG.SHELL["2x"][0] / 16.0, LG.SHELL["2x"][1] / 16.0
    left_max = max(b[3] for b in left)
    right_min = min(b[0] for b in right)
    y_ok = all(abs(b[1] - low) < 1e-4 and abs(b[4] - high) < 1e-4 for b in left + right)
    check("H8-F9 forma 2x recta continua: nucleo y brazos comparten seccion 4.40..11.60 y las cajas se tocan borde contra borde (sin escalon tapa/tramo delgado)",
          abs(left_max - 1.0) < 1e-4 and abs(right_min) < 1e-4 and y_ok
          and block_has(rc, (1, 100, 0), "linepipes:liquid_line_pipe_2x[east_arm=out]")
          and block_has(rc, (2, 100, 0), "linepipes:iron_liquid_line_pipe_2x[west_arm=out]"),
          f"left={left} right={right} y_ok={y_ok}")


def test_oxidation_and_wax(rc, bot, check):
    clean(rc)
    p = (2, 100, 0)
    rc.cmd(f"setblock {pos(p)} linepipes:liquid_line_pipe_2x")
    rc.cmd(f"data merge block {pos(p)} {{OxidationTicks:11999}}")
    time.sleep(0.35)
    advanced = block_has(rc, p, "linepipes:liquid_line_pipe_2x[oxidation=exposed]")
    # Encerado: detiene la oxidacion en la etapa actual.
    rc.cmd(f"setblock {pos(p)} linepipes:liquid_line_pipe_2x[oxidation=exposed,waxed=true]")
    rc.cmd(f"data merge block {pos(p)} {{OxidationTicks:11999}}")
    time.sleep(0.35)
    stopped = block_has(rc, p, "linepipes:liquid_line_pipe_2x[oxidation=exposed,waxed=true]")
    check("H8-F9 oxidacion/encerado: el Cobre liquido avanza de none a exposed al llegar a 12000 ticks y encerado (waxed=true) detiene la oxidacion en exposed",
          advanced and stopped, f"advanced={advanced} stopped={stopped}")
    if bot is not None:
        clean(rc)
        bot_reset(rc, bot, x=3.5, z=0.5)
        rc.cmd(f"setblock {pos(p)} linepipes:liquid_line_pipe_2x")
        give(rc, bot, "minecraft:honeycomb", 1)
        bot.cmd(f"USE {pos(p)} {5}")
        time.sleep(0.3)
        waxed = block_has(rc, p, "linepipes:liquid_line_pipe_2x[waxed=true]")
        check("H8-F9 bot: clic derecho con panal enciende waxed=true en la tuberia de liquidos de Cobre",
              waxed, f"block={rc.cmd(f'execute if block {pos(p)} linepipes:liquid_line_pipe_2x[waxed=true]')!r}")
    else:
        check("H8-F9 bot panal (OMITIDA: falta mineflayer)", None, "")


def test_transfer(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} linepipes:test_tank")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos((2, 100, 0))} linepipes:test_tank")
    time.sleep(0.2)
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install netherite")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} east install netherite")
    time.sleep(0.2)
    rc.cmd(f"linepipes arrow {pos((1, 100, 0))} west in")
    rc.cmd(f"linepipes arrow {pos((1, 100, 0))} east out")
    rc.cmd(f"linepipes mode {pos((1, 100, 0))} west pull")
    rc.cmd(f"linepipes mode {pos((1, 100, 0))} east push")
    time.sleep(0.2)
    rc.cmd(f"linepipes tank fill {pos((0, 100, 0))} minecraft:water 2000")
    time.sleep(0.1)
    body = rc.cmd(f"linepipes run {pos((1, 100, 0))}")
    m = re.search(r"(\d+)\s*mB", body)
    moved = int(m.group(1)) if m else -1
    time.sleep(0.15)
    got = rc.cmd(f"linepipes tank get {pos((2, 100, 0))} minecraft:water")
    check("H8-F9 transferencia: la tuberia 2x de placas sigue moviendo 500 mB/ciclo de agua por su primer canal al tanque destino",
          moved == 500 and re.search(r"Tanque:\s*500\s*mB", got) is not None,
          f"moved={moved} dst={got!r}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    bot = None
    try:
        test_shapes(rc, check)
        if bot_available():
            bot = PortBot()
        try:
            test_oxidation_and_wax(rc, bot, check)
        finally:
            if bot is not None:
                bot.close()
        test_transfer(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")
        rc.sock.close()

    print("\n=== RESUMEN H8-F9 ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if ok is False and note:
            print(f"    detalle: {note}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
