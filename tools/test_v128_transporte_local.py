"""Pruebas v1.2.8 refactor de transporte local (pasos 5-13).

Cubre:
  1. Estatico: tabla FaceLink por cara, PipeTransit/LiquidTransit con NBT
     versionado y migracion, render sincronizado/interpolado de cargas,
     LiquidPipeBlockEntity con 7 secciones por canal, sin despacho viejo
     automatico en serverTick.
  2. Servidor: /linepipes links coincide con las conexiones locales (tuberia,
     puerto, acople); migracion unica Buffer -> Transit y Channels -> LiquidFlow;
     romper una tuberia con carga en transito suelta exactamente los items una
     vez; migracion liquida conserva mB y permite vaciado al tanque.
"""

import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items  # noqa: E402
from test_v050 import clean, drops, pos  # noqa: E402
from test_h8f2 import tank_count, tank_fill, run_force as liquid_force  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def static_checks(check):
    problems = []
    pbe = read("PipeBlockEntity.java")
    for needle in ("public enum FaceLink", "faceLink(Direction direction)",
                   "TRANSIT_NBT_VERSION", "migrateLegacyBuffer", "TransitVersion",
                   "syncTransit", "sendBlockUpdated"):
        if needle not in pbe:
            problems.append(f"PipeBlockEntity sin {needle}")
    if "LineNetwork.serve(" in pbe:
        problems.append("PipeBlockEntity sigue llamando LineNetwork.serve")
    transit = read("PipeTransit.java")
    for needle in ("TO_CENTER", "TO_EXIT", "HELD", "MAX_TRANSIT_HOPS", "RETRY_TICKS",
                   "retryHeldAll", "hasReachableSink", "bestDownstreamSink",
                   "arriveAdapter", "arriveEnder", "componentHasBranch",
                   "extractFromPort", "naturalPulse"):
        if needle not in transit:
            problems.append(f"PipeTransit sin {needle}")
    lbe = read("LiquidPipeBlockEntity.java")
    for needle in ("LiquidFlowVersion", "LiquidFlow", "centerSection", "armSections",
                   "sectionFluid", "rebuildSectionMirror", "clearAllSections"):
        if needle not in lbe:
            problems.append(f"LiquidPipeBlockEntity sin {needle}")
    if "LiquidNetwork.serve(" in lbe:
        problems.append("LiquidPipeBlockEntity sigue llamando LiquidNetwork.serve")
    lt = read("LiquidTransit.java")
    for needle in ("sectionAdd", "ARM_LOCK_TICKS", "naturalPulse", "channelTotal",
                   "SECTION_DELAY"):
        if needle not in lt:
            problems.append(f"LiquidTransit sin {needle}")
    renderer = read("TransitItemRenderer.java")
    for needle in ("transitSnapshot", "partialTick", "renderStatic",
                   "ItemDisplayContext.FIXED", "TO_CENTER", "TO_EXIT"):
        if needle not in renderer:
            problems.append(f"TransitItemRenderer sin {needle}")
    if "0.50F * Math.max" not in renderer:
        problems.append("TransitItemRenderer con escala demasiado pequena para verse en el vidrio")
    port = read("PipePortRenderer.java")
    if "TransitItemRenderer.render(" not in port:
        problems.append("PipePortRenderer no llama TransitItemRenderer.render")
    pipe_block = read("PipeBlock.java")
    if "pipe.dropBuffer(level, pos);" not in pipe_block or "wasSuppressed" in pipe_block:
        problems.append("PipeBlock.onRemove no suelta siempre las cargas reales (tambien en creativo)")
    check("v1.2.8 refactor estatico: FaceLink por cara, transito local versionado, "
          "secciones liquidas por canal, render interpolado y sin despacho viejo automatico",
          not problems, "; ".join(problems[:8]))


def test_links_table(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"setblock {pos((2, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install iron")
    time.sleep(0.2)
    # El puerto oeste se conecta al cofre y la cara este a la otra tuberia.
    out1 = rc.cmd(f"linepipes links {pos((1, 100, 0))}")
    out2 = rc.cmd(f"linepipes links {pos((2, 100, 0))}")
    ok1 = ("west=port" in out1 and "east=pipe" in out1)
    ok2 = ("west=pipe" in out2)
    check("Paso 5 servidor: /linepipes links coincide con la tabla local (puerto west y tuberia east en la primera, tuberia west en la segunda)",
          ok1 and ok2, f"o1={out1!r} o2={out2!r}")


def test_legacy_buffer_migration(rc, check):
    clean(rc)
    pipe = (1, 100, 0)
    dst = (2, 100, 0)
    rc.cmd(f"setblock {pos(pipe)} linepipes:gold_line_pipe_2x")
    time.sleep(0.15)
    # NBT legado: sin TransitVersion valida (0) y con Buffer clasico de 5 items.
    rc.cmd(f'data merge block {pos(pipe)} {{TransitVersion:0,Buffer:[{{Slot:0b,id:"minecraft:iron_ingot",Count:5b}}]}}')
    time.sleep(0.1)
    mig = rc.cmd(f"data get block {pos(pipe)} Transit")
    ver = rc.cmd(f"data get block {pos(pipe)} TransitVersion")
    migrated_ok = ("State: \"held\"" in mig and "Count: 5b" in mig and "1" in ver)
    # Ahora se conecta el destino: la carga retenida sale sin perder items.
    rc.cmd(f"setblock {pos(dst)} minecraft:barrel")
    rc.cmd(f"linepipes port {pos(pipe)} east install netherite")
    time.sleep(0.15)
    rc.cmd(f"linepipes run {pos(pipe)}")
    time.sleep(0.15)
    got = count_items(rc, dst).get("minecraft:iron_ingot", 0)
    check("Paso 6 servidor: mundo viejo con Buffer clasico migra una vez a carga HELD en Transit (version 1) y se entrega sin perder items",
          migrated_ok and got == 5, f"mig={mig[:220]!r} ver={ver!r} got={got}")


def test_break_with_transit(rc, check):
    clean(rc)
    pipe = (1, 100, 0)
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(pipe)} west install iron")
    time.sleep(0.15)
    now = int(time.time() * 20)
    rc.cmd(f'data merge block {pos(pipe)} {{TransitVersion:1,Transit:[{{Id:[I;7,8,9,10],'
           f'Stack:{{id:"minecraft:iron_ingot",Count:7b}},State:"to_center",Face:"west",'
           f'Speed:0.25d,StartTick:1L,EndTick:999999999999L,FailedMask:0,Hops:0}}]}}')
    time.sleep(0.1)
    before = rc.cmd(f"data get block {pos(pipe)} Transit")
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..8]")
    rc.cmd(f"setblock {pos(pipe)} minecraft:air")
    time.sleep(0.35)
    dropped = drops(rc, pipe, radius=6)
    fresh = rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    fresh_t = rc.cmd(f"data get block {pos(pipe)} Transit")
    check("Paso 11/13 rotura: romper una tuberia con una carga real en transito suelta exactamente sus 7 items una vez; la tuberia nueva arranca sin cargas",
          "to_center" in before and dropped.get("minecraft:iron_ingot", 0) == 7
          and "[]" in fresh_t,
          f"before={before[:160]!r} drops={dropped} fresh={fresh_t[:120]!r}")


def test_liquid_section_migration(rc, check):
    clean(rc)
    pipe = (1, 100, 0)
    dst = (2, 100, 0)
    rc.cmd(f"setblock {pos(pipe)} linepipes:gold_liquid_line_pipe")
    time.sleep(0.15)
    rc.cmd(f'data merge block {pos(pipe)} {{LiquidFlowVersion:0,Channels:[{{Channel:0,Fluid:"minecraft:water",Amount:400}}]}}')
    time.sleep(0.1)
    flow = rc.cmd(f"data get block {pos(pipe)} LiquidFlow")
    ver = rc.cmd(f"data get block {pos(pipe)} LiquidFlowVersion")
    flow_ok = ('Section: 0' in flow and '"minecraft:water"' in flow
               and 'Amount: 400' in flow and "1" in ver)
    rc.cmd(f"setblock {pos(dst)} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(pipe)} east install netherite")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    time.sleep(0.9)
    got = tank_count(rc, dst, "minecraft:water")
    check("Paso 12 servidor: LiquidPipeBlockEntity migra Channels clasico a secciones LiquidFlow (centro, version 1), conserva 400 mB y el flujo local los entrega al tanque",
          flow_ok and got == 400, f"flow={flow[:200]!r} ver={ver!r} got={got}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    try:
        test_links_table(rc, check)
        test_legacy_buffer_migration(rc, check)
        test_break_with_transit(rc, check)
        test_liquid_section_migration(rc, check)
    finally:
        clean(rc)
        rc.sock.close()

    print("\n=== RESUMEN v1.2.8 transporte local ===")
    failed = 0
    for name, ok, note in results:
        tag = "OK" if ok else "FALLO"
        failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note[:1400]}")
    print(f"Total: {len(results) - failed} OK, {failed} fallidas, 0 omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
