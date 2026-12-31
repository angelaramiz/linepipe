"""Pruebas nuevas H8-F2: modulos de acople de liquidos.

Cubre:
  1. Estatico: liquid_coupling_t1..t4 registrados/creativo, NBT Couplings en
     LiquidPipeBlockEntity, sincronizacion, formas/colision e hit-test COUPLING
     en liquidos, LiquidPipeBlock.computeConnections/toggleManualConnection por
     acople, LiquidNetwork con aristas acopladas y limite por lado menor,
     LiquidTransit.force local por secciones, canales limitados al minimo y llave que
     quita/devuelve el mismo tier.
  2. Servidor con bot mineflayer:
     - instalar acople T1 entre Cobre liquido 2x e Hierro liquido 1x, conexion
       simetrica, NBT, consumo y flujo real agua 500 mB/ciclo (lado menor 1x);
       quitar con Shift+llave desde el otro lado devuelve liquid_coupling_t1;
     - rechazos sin consumir: tier insuficiente (T1 en 4x), duplicado, familia
       equivocada, cara con puerto/acople;
     - retencion de canales sobrantes: 4x con agua en canal 0 y lava en canal 1
       acoplado a 1x mueve solo agua (canal 0) y conserva lava en canal 1;
     - formas/hit/rotura/NBT y persistencia tras recargar chunk.

Uso: python tools/test_h8f2.py
"""

import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon
from test_v050 import (
    PortBot, bot_available, bot_reset, clean, moved_in_run, player_items,
    port_bytes, pos, BOT_NAME,
)
from test_h7f2 import contains, parse_shape
from test_h8f1 import coupling_bytes, give, item_count

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)
SRC = (0, 100, 0)
A = (1, 100, 0)
B = (2, 100, 0)
DST = (3, 100, 0)


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    return command_ok(rc, f"execute if block {pos(p)} linepipes:{block}{suffix}")


def tank_fill(rc, p, fluid, mb):
    return rc.cmd(f"linepipes tank fill {pos(p)} {fluid} {mb}")


def tank_empty(rc, p):
    return rc.cmd(f"linepipes tank empty {pos(p)}")


def tank_count(rc, p, fluid="minecraft:water"):
    body = rc.cmd(f"linepipes tank get {pos(p)} {fluid}")
    match = re.search(r"Tanque:\s*(\d+)\s*mB", body)
    return int(match.group(1)) if match else 0


def run_force(rc, p):
    body = rc.cmd(f"linepipes run {pos(p)}")
    match = re.search(r"(-?\d+)\s*mB", body)
    return int(match.group(1)) if match else -1


def setup_pair(rc, block_a="linepipes:liquid_line_pipe_2x",
               block_b="linepipes:iron_liquid_line_pipe", ports=True, arrows=True,
               port_tier="netherite"):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(A)} {block_a}")
    rc.cmd(f"setblock {pos(B)} {block_b}")
    rc.cmd(f"setblock {pos(DST)} linepipes:test_tank")
    if ports:
        rc.cmd(f"linepipes port {pos(A)} west install {port_tier}")
        rc.cmd(f"linepipes port {pos(B)} east install {port_tier}")
    if arrows:
        for p in (A, B):
            rc.cmd(f"linepipes arrow {pos(p)} west in")
            rc.cmd(f"linepipes arrow {pos(p)} east out")
    time.sleep(0.2)


def static_checks(check):
    lp = read("LinePipes.java")
    problems = []
    for needle in ('"liquid_coupling_t1"', '"liquid_coupling_t2"', '"liquid_coupling_t3"',
                   '"liquid_coupling_t4"', "new CouplingItem(", "liquidCouplingFor(int tier)",
                   "output.accept(LIQUID_COUPLING_T1.get())", "output.accept(LIQUID_COUPLING_T4.get())"):
        if needle not in lp:
            problems.append(f"LinePipes sin {needle}")
    be = read("LiquidPipeBlockEntity.java")
    for needle in ('tag.putByteArray("Couplings"', 'tag.getByteArray("Couplings")',
                   "public boolean installCoupling", "public boolean removeCoupling",
                   "public boolean uninstallCoupling", "LiquidPipeBlock.refreshCouplingAt",
                   "public int roomForFluid(FluidStack fluid, int maxChannels)",
                   "public int insertFluid(FluidStack input, boolean simulate, int maxChannels)",
                   "channelSlotForFluid"):
        if needle not in be:
            problems.append(f"LiquidPipeBlockEntity sin {needle}")
    blk = read("LiquidPipeBlock.java")
    for needle in ("PipeCouplings.liquidCoupled(level, pos, direction)",
                   "PipeCouplings.activeLiquidTier(level, pos, direction)",
                   "refreshCouplingAt(ServerLevel server", "LiquidNetwork.invalidate(server)",
                   "LooseAdoption.onPipeRemoved(server", "PipePortShapes.withPorts("):
        if needle not in blk:
            problems.append(f"LiquidPipeBlock sin {needle}")
    loose = read("LooseAdoption.java")
    if "liquidCouplingFor(loose.couplingTier(face))" not in loose:
        problems.append("LooseAdoption sin liquidCouplingFor")
    net = read("LiquidNetwork.java")
    for needle in ("liquidEdgeAllowed(", "liquidCoupled(", "effectiveFluidPerCycle",
                   "component.effectiveFluidPerCycle", "forceContext(",
                   "ForceContext", "component.thickness.liquidChannels()",
                   "LiquidTransit.force"):
        if needle not in net:
            problems.append(f"LiquidNetwork sin {needle}")
    if "runCycle" in net:
        problems.append("LiquidNetwork conserva runCycle")
    lt = read("LiquidTransit.java")
    for needle in ("force(ServerLevel level, BlockPos origin)", "maxChannels",
                   "budgetAllowed", "sectionAdd", "channelSlotForFluid"):
        if needle not in lt:
            problems.append(f"LiquidTransit sin {needle}")
    shapes = read("PipeCouplingShapes.java")
    for needle in ("computeLiquidBoxes", "liquidFootprint", "liquidMaskShape", "liquidBoxes("):
        if needle not in shapes:
            problems.append(f"PipeCouplingShapes sin {needle}")
    wrench = read("PipeWrenchItem.java")
    for needle in ("removeLiquidCoupling", "rotateLiquidArm", "LiquidPipeBlockEntity other"):
        if needle not in wrench:
            problems.append(f"PipeWrenchItem sin {needle}")
    check("H8-F2 estatico: liquid_coupling_t1..t4 registrados/creativo, Couplings NBT/sync, formas e hit COUPLING en liquidos, conexion/manual por acople, LiquidNetwork con aristas acopladas, limite por lado menor y LiquidTransit.force local por secciones",
          not problems, "; ".join(problems[:8]))


def test_install_flow_remove_bot(rc, bot, check):
    setup_pair(rc)
    base_off = (block_is(rc, A, "liquid_line_pipe_2x", "east_arm=none")
                and block_is(rc, B, "iron_liquid_line_pipe", "west_arm=none"))
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:liquid_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    # Las flechas de caras que aun no tenian brazo se fijan ahora que el acople conecta.
    for p in (A, B):
        rc.cmd(f"linepipes arrow {pos(p)} west in")
        rc.cmd(f"linepipes arrow {pos(p)} east out")
    time.sleep(0.1)
    installed = (coupling_bytes(rc, A) == [0, 0, 0, 0, 0, 1]
                 and coupling_bytes(rc, B) == [0, 0, 0, 0, 0, 0]
                 and block_is(rc, A, "liquid_line_pipe_2x", "east_arm=out")
                 and block_is(rc, B, "iron_liquid_line_pipe", "west_arm=in")
                 and item_count(rc, "linepipes:liquid_coupling_t1") == 0)
    info = rc.cmd(f"linepipes info {pos(A)}")
    info_ok = ("Red de liquidos de 2 tubos" in info and "Acople liquido T1" in info
               and "copper 2x <-> iron 1x" in info and "canales abiertos 1/2" in info)
    # Flujo real: bloque 1x hierro es el lado menor -> 500 mB/ciclo (1000 mB/s).
    tank_fill(rc, SRC, "minecraft:water", 2000)
    time.sleep(0.03)
    moved = run_force(rc, A)
    dst = tank_count(rc, DST, "minecraft:water")
    src = tank_count(rc, SRC, "minecraft:water")
    for _ in range(6):
        if tank_count(rc, SRC, "minecraft:water") > 0:
            run_force(rc, A)
        time.sleep(0.02)
    dst_end = tank_count(rc, DST, "minecraft:water")
    src_end = tank_count(rc, SRC, "minecraft:water")
    flow_ok = moved == 500 and dst >= 500 and src + dst == 2000 and dst_end == 2000 and src_end == 0
    # Quitar con Shift+llave desde B oeste (otro lado de la union).
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:pipe_wrench", 1)
    bot.cmd(f"REMOVE {pos(B)} {WEST}")
    time.sleep(0.3)
    removed = (coupling_bytes(rc, A) == [0] * 6 and coupling_bytes(rc, B) == [0] * 6
               and block_is(rc, A, "liquid_line_pipe_2x", "east_arm=none")
               and block_is(rc, B, "iron_liquid_line_pipe", "west_arm=none")
               and item_count(rc, "linepipes:liquid_coupling_t1") == 1
               and item_count(rc, "linepipes:pipe_wrench") == 1)
    check("H8-F2 bot instala/retira/transfiere: acople liquido T1 Cobre 2x <-> Hierro 1x en A, NBT Couplings, conexion simetrica, info con lados y canales abiertos 1/2, flujo de agua 500 mB/ciclo (lado 1x) y 2000 mB totales; Shift+llave desde B oeste lo quita y devuelve liquid_coupling_t1",
          base_off and installed and info_ok and flow_ok and removed,
          f"base={base_off} inst={installed} info={info_ok} flow={flow_ok}/{moved}/{dst}/{src}->{dst_end}/{src_end} removed={removed}")


def test_rejects_liquid(rc, bot, check):
    # T1 insuficiente para 4x -> sin consumir; T2 instala.
    setup_pair(rc, "linepipes:liquid_line_pipe", "linepipes:iron_liquid_line_pipe_4x", ports=False)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:liquid_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    t1_reject = (item_count(rc, "linepipes:liquid_coupling_t1") == 1
                 and coupling_bytes(rc, A) == [0] * 6)
    rc.cmd(f"clear {BOT_NAME}")
    give(rc, bot, "linepipes:liquid_coupling_t2", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    t2_ok = (item_count(rc, "linepipes:liquid_coupling_t2") == 0
             and coupling_bytes(rc, A) == [0, 0, 0, 0, 0, 2]
             and block_is(rc, A, "liquid_line_pipe", "east_arm=out"))
    rc.cmd(f"clear {BOT_NAME}")
    give(rc, bot, "linepipes:liquid_coupling_t2", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.25)
    dup = (item_count(rc, "linepipes:liquid_coupling_t2") == 1
           and coupling_bytes(rc, A) == [0, 0, 0, 0, 0, 2])
    # Familia equivocada: acople liquido en tuberia de items no consume.
    clean(rc)
    rc.cmd(f"setblock {pos(A)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(B)} linepipes:iron_line_pipe_2x")
    time.sleep(0.15)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:liquid_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.25)
    wrong = (item_count(rc, "linepipes:liquid_coupling_t1") == 1
             and block_is(rc, A, "line_pipe", "east=false"))
    # Cara con puerto (reemplazando tanque por tuberia) rechaza acople.
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(A)} linepipes:liquid_line_pipe")
    rc.cmd(f"setblock {pos(B)} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(A)} east install")
    rc.cmd(f"setblock {pos(B)} linepipes:iron_liquid_line_pipe")
    time.sleep(0.2)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:liquid_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    port_blocks = (item_count(rc, "linepipes:liquid_coupling_t1") == 1
                   and coupling_bytes(rc, A) == [0] * 6
                   and port_bytes(rc, A)[EAST] == "1b")
    check("H8-F2 rechazos: T1 insuficiente en 4x sin consumir, T2 instala, duplicado no consume, acople liquido sobre tuberia de items no consume y cara con puerto rechaza el acople",
          t1_reject and t2_ok and dup and wrong and port_blocks,
          f"t1={t1_reject} t2={t2_ok} dup={dup} wrong={wrong} port={port_blocks}")


def test_channels_retention(rc, bot, check):
    # 4x (4 canales) acoplado a 1x (1 canal) por T2; agua canal 0 y lava canal 1 en A.
    setup_pair(rc, "linepipes:liquid_line_pipe_4x", "linepipes:iron_liquid_line_pipe",
               ports=False, arrows=False)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:liquid_coupling_t2", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    rc.cmd(f"linepipes arrow {pos(A)} east out")
    rc.cmd(f"linepipes arrow {pos(B)} west in")
    rc.cmd(f"linepipes arrow {pos(B)} east out")
    rc.cmd(f"linepipes port {pos(B)} east install")
    time.sleep(0.2)
    rc.cmd(f"linepipes arrow {pos(A)} east out")
    rc.cmd(f"linepipes arrow {pos(B)} west in")
    rc.cmd(f"linepipes arrow {pos(B)} east out")
    coupled = (coupling_bytes(rc, A) == [0, 0, 0, 0, 0, 2]
               and block_is(rc, A, "liquid_line_pipe_4x", "east_arm=out"))
    # Fija lastNaturalDispatchTick ya (red acoplada) para que un tick natural
    # no se cuele antes del ciclo forzado que mide el limite exacto.
    run_force(rc, A)
    # Carga NBT directa: 1000 mB agua en canal 0, 1000 mB lava en canal 1.
    rc.cmd(f'data merge block {pos(A)} {{Channels:[{{Channel:0,Fluid:"minecraft:water",Amount:1000}},{{Channel:1,Fluid:"minecraft:lava",Amount:1000}}]}}')
    time.sleep(0.05)
    before = rc.cmd(f"data get block {pos(A)} Channels")
    tank_empty(rc, DST)
    moved = run_force(rc, A)
    time.sleep(0.1)
    after = rc.cmd(f"data get block {pos(A)} Channels")
    dst_water = tank_count(rc, DST, "minecraft:water")
    dst_lava = tank_count(rc, DST, "minecraft:lava")
    # Solo el canal 0 (500 mB por ciclo, lado 1x) se mueve; el canal 1 (lava)
    # esta cerrado en la union a 1x y conserva sus 1000 mB.
    water_ok = "water" in before and "lava" in before
    retained = "minecraft:lava" in after and re.search(r'Fluid:"minecraft:lava"[^}]*Amount:1000', after) is not None
    water_remaining = re.search(r'Channel:0[^}]*Amount:(\d+)', after)
    # El formato NBT puede ordenar campos; comprobar por compound individual.
    blocks = re.findall(r'\{[^{}]*\}', after)
    lava_amt = None
    water_amt = None
    for b in blocks:
        if '"minecraft:lava"' in b:
            m = re.search(r'Amount:\s*(\d+)', b)
            lava_amt = int(m.group(1)) if m else None
        if '"minecraft:water"' in b:
            m = re.search(r'Amount:\s*(\d+)', b)
            water_amt = int(m.group(1)) if m else None
    ok = (coupled and water_ok and moved == 500 and dst_water == 500 and dst_lava == 0
          and lava_amt == 1000 and water_amt == 500)
    check("H8-F2 canales y retencion: acople T2 4x <-> 1x mapea canal 0 del 4x al 0 del 1x y mueve solo agua (500 mB por ciclo limitado por el lado 1x); lava del canal 1 sobrante queda cerrada en la union y conserva sus 1000 mB sin mezclarse",
          ok, f"coupled={coupled} moved={moved} dstWater={dst_water} dstLava={dst_lava} water={water_amt} lava={lava_amt} after={after[:260]!r}")


def test_liquid_shapes_break_reload(rc, bot, check):
    setup_pair(rc, "linepipes:liquid_line_pipe_2x", "linepipes:iron_liquid_line_pipe", ports=False)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:liquid_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    shape_a = parse_shape(rc.cmd(f"linepipes shape {pos(A)}"))
    shape_b = parse_shape(rc.cmd(f"linepipes shape {pos(B)}"))
    sample_a = (0.94, 0.5, 0.5)
    sample_b = (0.06, 0.5, 0.5)
    shapes_ok = (shape_a[0] == shape_a[1] and shape_b[0] == shape_b[1]
                 and contains(shape_a[0], *sample_a) and contains(shape_b[0], *sample_b))
    hit_a = rc.cmd(f"linepipes hit {A[0]} {A[1]} {A[2]} {A[0] + 0.94} 100.5 0.5 east")
    hit_b = rc.cmd(f"linepipes hit {B[0]} {B[1]} {B[2]} {B[0] + 0.06} 100.5 0.5 west")
    hits = "Hit: COUPLING east" in hit_a and "Hit: COUPLING west" in hit_b
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..5]")
    rc.cmd(f"setblock {pos(A)} minecraft:air")
    time.sleep(0.3)
    drop = rc.cmd("data get entity @e[type=minecraft:item,x=1,y=100,z=0,distance=..4,limit=1] Item")
    # H8-F6: el acople queda en la tuberia vecina B, sin soltar item.
    break_ok = (coupling_bytes(rc, B)[WEST] == 1
                and "linepipes:liquid_coupling_t1" not in drop)
    # NBT persistente en chunk lejano.
    rc.cmd("forceload add 1600 1600")
    time.sleep(0.3)
    rc.cmd("fill 1604 119 1604 1606 122 1606 minecraft:air")
    rc.cmd("setblock 1604 120 1604 linepipes:liquid_line_pipe_2x")
    rc.cmd("setblock 1605 120 1604 linepipes:iron_liquid_line_pipe")
    time.sleep(0.2)
    rc.cmd(f"tp {BOT_NAME} 1606.5 120 1604.5 90 0")
    time.sleep(0.4)
    give(rc, bot, "linepipes:liquid_coupling_t1", 1)
    bot.cmd(f"USE 1604 120 1604 {EAST}")
    time.sleep(0.3)
    saved = coupling_bytes(rc, (1604, 120, 1604)) == [0, 0, 0, 0, 0, 1]
    rc.cmd("save-all flush")
    time.sleep(0.4)
    rc.cmd(f"tp {BOT_NAME} 2.5 100 0.5 90 0")
    time.sleep(0.2)
    rc.cmd("forceload remove 1600 1600")
    time.sleep(2.3)
    rc.cmd("forceload add 1600 1600")
    time.sleep(0.9)
    reloaded = (coupling_bytes(rc, (1604, 120, 1604)) == [0, 0, 0, 0, 0, 1]
                and block_is(rc, (1604, 120, 1604), "liquid_line_pipe_2x", "east_arm=out"))
    rc.cmd("fill 1604 119 1604 1606 122 1606 minecraft:air")
    rc.cmd("forceload remove 1600 1600")
    check("H8-F2 formas/hit/rotura/NBT liquidos: seleccion==colision con reductor/collar en ambas caras, hit COUPLING east/west, romper conserva el acople en la vecina (H8-F6) y Couplings persiste tras recargar chunk",
          shapes_ok and hits and break_ok and saved and reloaded,
          f"shapes={shapes_ok} hits={hit_a!r}/{hit_b!r} drop={break_ok}/{drop[:120]!r} save={saved} reload={reloaded}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        if bot_available():
            bot = PortBot()
            try:
                test_install_flow_remove_bot(rc, bot, check)
                test_rejects_liquid(rc, bot, check)
                test_channels_retention(rc, bot, check)
                test_liquid_shapes_break_reload(rc, bot, check)
            finally:
                bot.close()
        else:
            for name in ("H8-F2 instalar/retirar/transferir",
                         "H8-F2 rechazos",
                         "H8-F2 canales y retencion",
                         "H8-F2 formas/hit/rotura/NBT"):
                check(name, None, "OMITIDA: falta node o mineflayer")
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")
        rc.sock.close()

    print("\n=== RESUMEN H8-F2 ===")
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
