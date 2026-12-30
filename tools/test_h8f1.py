"""Pruebas nuevas H8-F1: modulos de acople de items.

Cubre:
  1. Estatico: registro de item_coupling_t1..t3 y creativo, CouplingItem con
     validaciones sin consumir (familia/tier/duplicado/puerto), NBT Couplings
     en PipeBlockEntity, sincronizacion, formas/colision con PipePortShapes y
     PipeHitTest.Part.COUPLING, llave Shift que quita y devuelve el mismo tier,
     suelta al romper, conexion simetrica/desconexion manual, LineNetwork con
     cache acoplada, limites por lado menor en unidades reales por segundo
     (Cobre con oxidacion, Oro 5 ticks) y round-robin de Hierro.
  2. Servidor con bot mineflayer:
     - instalar acople T1 entre Cobre 1x e Hierro 2x, conexiones simetricas,
       NBT, consumo unico y flujo real limitado por el lado menor;
     - quitar con Shift+llave desde el otro lado de la union y recuperar el
       mismo tier;
     - instalar apuntando desde el otro lado, rechazos por tier insuficiente,
       duplicado en la misma union y cara con puerto / viceversa, siempre sin
       consumir;
     - al romper la tuberia suelta el acople;
     - persistencia NBT al descargar/recargar chunk;
     - formas seleccion==colision con el reductor/collar e hit-test COUPLING
       en ambas caras;
     - velocidades reales limite: Cobre 1x <-> Oro 8x (1/ciclo), Hierro 1x <->
       Oro 1x (4/ciclo = 8/s), Cobre oxidado expuesto <-> Oro 1x (1/ciclo en
       ciclo de 20 ticks = 1/s), Oro 1x <-> Netherita 1x (32/ciclo = 64/s),
       Oro 1x <-> Oro 2x (16/ciclo en 5 ticks = 64/s).

Uso: python tools/test_h8f1.py
Requiere servidor Forge con RCON 127.0.0.1:25575 y node + mineflayer.
"""

import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items, fill
from test_v050 import (
    PortBot, bot_available, bot_reset, clean, moved_in_run, player_items,
    port_bytes, pos, BOT_NAME,
)
from test_h7f2 import contains, parse_shape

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


def coupling_bytes(rc, p):
    body = rc.cmd(f"data get block {pos(p)} Couplings")
    match = re.search(r"\[B;\s*([^\]]*)\]", body)
    if not match:
        return [0] * 6
    return [int(v) for v in re.findall(r"(-?\d+)[bB]", match.group(1))]


def item_count(rc, item):
    return player_items(rc).get(item, 0)


def give(rc, bot, item, count=1, slot=8):
    bot.cmd("CLOSE")
    rc.cmd(f"item replace entity {BOT_NAME} container.{slot} with {item} {count}")
    time.sleep(0.2)
    bot.cmd(f"HAND {slot}")


def run_force(rc, p):
    body = rc.cmd(f"linepipes run {pos(p)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def setup_pair(rc, block_a="linepipes:line_pipe", block_b="linepipes:iron_line_pipe_2x",
               ports=True, arrows=True, port_tier="netherite"):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(A)} {block_a}")
    rc.cmd(f"setblock {pos(B)} {block_b}")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    if arrows:
        for p in (A, B):
            rc.cmd(f"linepipes arrow {pos(p)} west in")
            rc.cmd(f"linepipes arrow {pos(p)} east out")
    if ports:
        rc.cmd(f"linepipes port {pos(A)} west install {port_tier}")
        rc.cmd(f"linepipes port {pos(B)} east install {port_tier}")
    time.sleep(0.2)


def static_checks(check):
    lp = read("LinePipes.java")
    problems = []
    for needle in ('"item_coupling_t1"', '"item_coupling_t2"', '"item_coupling_t3"',
                   "new CouplingItem(", "itemCouplingFor(int tier)",
                   "output.accept(ITEM_COUPLING_T1.get())", "output.accept(ITEM_COUPLING_T3.get())"):
        if needle not in lp:
            problems.append(f"LinePipes sin {needle}")
    ci = read("CouplingItem.java")
    for needle in ("PipeCouplings.activeItemTier", "pipe.installCoupling(face, tier)",
                   "coupling_duplicate", "coupling_face_has_port", "coupling_needs_neighbor",
                   "coupling_tier_too_small", "getItemInHand().shrink(1)",
                   "SoundEvents.ITEM_FRAME_ADD_ITEM"):
        if needle not in ci:
            problems.append(f"CouplingItem sin {needle}")
    be = read("PipeBlockEntity.java")
    for needle in ('tag.putByteArray("Couplings"', 'tag.getByteArray("Couplings")',
                   "public boolean installCoupling", "public boolean removeCoupling",
                   "public boolean uninstallCoupling", "PipeBlock.refreshCouplingAt",
                   "couplingTier(direction) > 0"):
        if needle not in be:
            problems.append(f"PipeBlockEntity sin {needle}")
    pb = read("PipeBlock.java")
    for needle in ("PipeCouplings.itemCoupled(level, pos, direction)",
                   "PipeCouplings.activeItemTier(level, pos, direction)",
                   "refreshCouplingAt(ServerLevel server", "LineNetwork.invalidate(server)",
                   "LooseAdoption.onPipeRemoved(server"):
        if needle not in pb:
            problems.append(f"PipeBlock sin {needle}")
    loose = read("LooseAdoption.java")
    for needle in ("itemCouplingFor(loose.couplingTier(face))", "couplingStackFromLoose"):
        if needle not in loose:
            problems.append(f"LooseAdoption sin {needle}")
    hit = read("PipeHitTest.java")
    for needle in ("COUPLING", "isCoupling()", "PipeCouplingShapes.itemBoxes"):
        if needle not in hit:
            problems.append(f"PipeHitTest sin {needle}")
    wrench = read("PipeWrenchItem.java")
    for needle in ("pointed.isCoupling()", "removeItemCoupling", "owner.uninstallCoupling"):
        if needle not in wrench:
            problems.append(f"PipeWrenchItem sin {needle}")
    port = read("PortItem.java")
    for needle in ("port_face_has_coupling", "hasCouplingAtUnion"):
        if needle not in port:
            problems.append(f"PortItem sin {needle}")
    ln = read("LineNetwork.java")
    for needle in ("COUPLED_CACHE", "edgeAllowed(", "itemCoupled(", "effectivePerCycle",
                   "ironRoundRobin", "naturalIntervalTicks", "PipeCouplings.itemPipePerSecond",
                   "component.effectivePerCycle", "belongsToTier"):
        if needle not in ln:
            problems.append(f"LineNetwork sin {needle}")
    check("H8-F1 estatico: items item_coupling_t1..t3 registrados/creativo, validaciones sin consumir, NBT Couplings y sincronizacion, formas/hit COUPLING, llave Shift devuelve el mismo tier, suelta al romper y LineNetwork con cache acoplada y limite por unidades reales por segundo",
          not problems, "; ".join(problems[:8]))


def test_install_flow_and_remove_bot(rc, bot, check):
    setup_pair(rc)
    base_connected = (block_is(rc, A, "line_pipe", "east=false")
                      and block_is(rc, B, "iron_line_pipe_2x", "west=false"))
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:item_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    installed = (coupling_bytes(rc, A) == [0, 0, 0, 0, 0, 1]
                 and coupling_bytes(rc, B) == [0, 0, 0, 0, 0, 0]
                 and block_is(rc, A, "line_pipe", "east=true")
                 and block_is(rc, B, "iron_line_pipe_2x", "west=true")
                 and item_count(rc, "linepipes:item_coupling_t1") == 0)
    info = rc.cmd(f"linepipes info {pos(A)}")
    info_ok = ("Red de 2 tubos" in info and "Acople item T1" in info
               and "copper 1x <-> iron 2x" in info)
    # Flujo real: Cobre 1x manda (1 item/ciclo = 2/s) aunque el Hierro sea 2x.
    fill(rc, SRC, "minecraft:iron_ingot", 8, 1)
    time.sleep(0.05)
    forced = run_force(rc, A)
    for _ in range(8):
        if count_items(rc, SRC):
            run_force(rc, A)
        time.sleep(0.02)
    dst = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    src = count_items(rc, SRC).get("minecraft:iron_ingot", 0)
    flow_ok = 0 <= forced <= 1 and dst == 8 and src == 0
    # Quitar con Shift+llave apuntando al acople desde el OTRO lado (B oeste):
    # recupera el mismo tier 1 y deja la union sin conexion.
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:pipe_wrench", 1)
    bot.cmd(f"REMOVE {pos(B)} {WEST}")
    time.sleep(0.3)
    removed = (coupling_bytes(rc, A) == [0] * 6 and coupling_bytes(rc, B) == [0] * 6
               and block_is(rc, A, "line_pipe", "east=false")
               and block_is(rc, B, "iron_line_pipe_2x", "west=false")
               and item_count(rc, "linepipes:item_coupling_t1") == 1
               and item_count(rc, "linepipes:pipe_wrench") == 1)
    check("H8-F1 bot instala/retira/transfiere: acople T1 Cobre 1x <-> Hierro 2x con un modulo en A, NBT Couplings, conexion simetrica, consumo 1, info con 2 lados y flujo 8 items limitado por Cobre 1x; Shift+llave desde el lado B oeste quita el acople y devuelve item_coupling_t1",
          base_connected and installed and info_ok and flow_ok and removed,
          f"base={base_connected} inst={installed}/{coupling_bytes(rc, A)}/{coupling_bytes(rc, B)} info={info_ok} flow={flow_ok}/{forced}/{dst}/{src} removed={removed}")


def test_rejects_and_reverse_install(rc, bot, check):
    # A Cobre 1x, B Hierro 4x: T1 insuficiente sin consumir; T2 instala.
    setup_pair(rc, "linepipes:line_pipe", "linepipes:iron_line_pipe_4x", ports=False)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:item_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    tier1_rejected = (item_count(rc, "linepipes:item_coupling_t1") == 1
                      and coupling_bytes(rc, A) == [0] * 6
                      and block_is(rc, A, "line_pipe", "east=false"))
    give(rc, bot, "linepipes:item_coupling_t2", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    tier2_ok = (item_count(rc, "linepipes:item_coupling_t2") == 0
                and coupling_bytes(rc, A) == [0, 0, 0, 0, 0, 2]
                and block_is(rc, A, "line_pipe", "east=true")
                and block_is(rc, B, "iron_line_pipe_4x", "west=true"))
    # Quitar con llave desde A este (acople en A) y reinstalar apuntando desde B oeste.
    give(rc, bot, "linepipes:pipe_wrench", 1)
    bot.cmd(f"REMOVE {pos(A)} {EAST}")
    time.sleep(0.3)
    removed = (coupling_bytes(rc, A) == [0] * 6
               and item_count(rc, "linepipes:item_coupling_t2") == 1)
    rc.cmd(f"clear {BOT_NAME}")
    give(rc, bot, "linepipes:item_coupling_t2", 1)
    bot.cmd(f"USE {pos(B)} {WEST}")
    time.sleep(0.3)
    reverse_ok = (item_count(rc, "linepipes:item_coupling_t2") == 0
                  and coupling_bytes(rc, B) == [0, 0, 0, 0, 2, 0]
                  and coupling_bytes(rc, A) == [0] * 6
                  and block_is(rc, A, "line_pipe", "east=true")
                  and block_is(rc, B, "iron_line_pipe_4x", "west=true"))
    # Duplicado en la misma union (desde B o desde A) no consume.
    rc.cmd(f"clear {BOT_NAME}")
    give(rc, bot, "linepipes:item_coupling_t2", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.25)
    dup_from_a = (item_count(rc, "linepipes:item_coupling_t2") == 1
                  and coupling_bytes(rc, B) == [0, 0, 0, 0, 2, 0])
    bot.cmd(f"USE {pos(B)} {WEST}")
    time.sleep(0.25)
    dup_from_b = (item_count(rc, "linepipes:item_coupling_t2") == 1
                  and coupling_bytes(rc, B) == [0, 0, 0, 0, 2, 0])
    # Familia equivocada (item coupling sobre tuberia de liquidos) no consume.
    clean(rc)
    rc.cmd(f"setblock {pos(A)} linepipes:liquid_line_pipe")
    rc.cmd(f"setblock {pos(B)} linepipes:gold_liquid_line_pipe_4x")
    time.sleep(0.15)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:item_coupling_t2", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.25)
    wrong_family = (item_count(rc, "linepipes:item_coupling_t2") == 1
                    and block_is(rc, A, "liquid_line_pipe", "east_arm=none"))
    check("H8-F1 rechazos y lado inverso: T1 rechazado sin consumir en Hierro 4x, T2 instala; quitar devuelve T2; instalar apuntando desde B oeste crea el modulo en B; duplicado desde A o B no consume; item coupling sobre liquido no consume",
          tier1_rejected and tier2_ok and removed and reverse_ok and dup_from_a and dup_from_b and wrong_family,
          f"t1={tier1_rejected} t2={tier2_ok} removed={removed} rev={reverse_ok} dupA={dup_from_a} dupB={dup_from_b} family={wrong_family}")


def test_port_conflicts(rc, bot, check):
    # 1) Cara con puerto (tras reemplazar el cofre por tuberia) rechaza acople.
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(A)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(B)} minecraft:barrel")
    rc.cmd(f"linepipes port {pos(A)} east install")
    rc.cmd(f"setblock {pos(B)} linepipes:iron_line_pipe_2x")
    time.sleep(0.2)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:item_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    port_blocks_coupling = (item_count(rc, "linepipes:item_coupling_t1") == 1
                            and coupling_bytes(rc, A) == [0] * 6
                            and port_bytes(rc, A)[EAST] == "1b")
    # 2) Acople instalado y luego cofre en vez de tuberia: el puerto se rechaza sin consumir.
    rc.cmd(f"linepipes port {pos(A)} east remove")
    rc.cmd(f"linepipes port {pos(A)} west install")
    rc.cmd(f"linepipes arrow {pos(A)} west in")
    rc.cmd(f"linepipes arrow {pos(A)} east out")
    time.sleep(0.2)
    give(rc, bot, "linepipes:item_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    coupled = coupling_bytes(rc, A) == [0, 0, 0, 0, 0, 1]
    rc.cmd(f"setblock {pos(B)} minecraft:barrel")
    time.sleep(0.2)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:port", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    coupling_blocks_port = (item_count(rc, "linepipes:port") == 1
                            and port_bytes(rc, A)[EAST] == "0b"
                            and coupling_bytes(rc, A) == [0, 0, 0, 0, 0, 1])
    # El acople aun se puede quitar con Shift+llave aunque la vecina sea cofre.
    give(rc, bot, "linepipes:pipe_wrench", 1)
    bot.cmd(f"REMOVE {pos(A)} {EAST}")
    time.sleep(0.3)
    cleaned = (coupling_bytes(rc, A) == [0] * 6
               and item_count(rc, "linepipes:item_coupling_t1") == 1)
    check("H8-F1 puerto vs acople: una cara con puerto rechaza el acople sin consumir; al reves, una cara con acople rechaza el puerto sin consumir; Shift+llave quita el acople aunque la vecina ya no sea tuberia",
          port_blocks_coupling and coupled and coupling_blocks_port and cleaned,
          f"portBlocks={port_blocks_coupling} coupled={coupled} couplingBlocksPort={coupling_blocks_port} cleaned={cleaned}")


def test_break_shapes_and_reload(rc, bot, check):
    # Formas/hit-test con acople Cobre 1x -> Hierro 2x.
    setup_pair(rc, "linepipes:line_pipe", "linepipes:iron_line_pipe_2x", ports=False)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:item_coupling_t2", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    shape_a = parse_shape(rc.cmd(f"linepipes shape {pos(A)}"))
    shape_b = parse_shape(rc.cmd(f"linepipes shape {pos(B)}"))
    sample_a = (0.94, 0.5, 0.5)
    sample_b = (0.06, 0.5, 0.5)
    shapes_ok = (shape_a[0] == shape_a[1] and shape_b[0] == shape_b[1]
                 and contains(shape_a[0], *sample_a) and contains(shape_b[0], *sample_b)
                 and "Acoples: 32" in rc.cmd(f"linepipes shape {pos(A)}")
                 and "Acoples: 0" in rc.cmd(f"linepipes shape {pos(B)}"))
    hit_a = rc.cmd(f"linepipes hit {A[0]} {A[1]} {A[2]} {A[0] + 0.94} 100.5 0.5 east")
    hit_b = rc.cmd(f"linepipes hit {B[0]} {B[1]} {B[2]} {B[0] + 0.06} 100.5 0.5 west")
    hits_ok = "Hit: COUPLING east" in hit_a and "Hit: COUPLING west" in hit_b
    # H8-F6: romper A no suelta el acople; se conserva en la tuberia vecina B
    # (el puerto oeste de A queda en el bloque suelto).
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..5]")
    rc.cmd(f"setblock {pos(A)} minecraft:air")
    time.sleep(0.3)
    drop = rc.cmd("data get entity @e[type=minecraft:item,x=1,y=100,z=0,distance=..4,limit=1] Item")
    break_ok = (coupling_bytes(rc, B)[WEST] == 2
                and "linepipes:item_coupling_t2" not in drop
                and not block_is(rc, A, "loose_attachment")
                and not block_is(rc, A, "line_pipe"))
    # Persistencia NBT al descargar/recargar chunk lejano.
    rc.cmd("forceload add 1600 1600")
    time.sleep(0.3)
    rc.cmd("fill 1604 119 1604 1606 122 1606 minecraft:air")
    rc.cmd("setblock 1604 120 1604 linepipes:line_pipe")
    rc.cmd("setblock 1605 120 1604 linepipes:iron_line_pipe_2x")
    time.sleep(0.2)
    rc.cmd(f"tp {BOT_NAME} 1606.5 120 1604.5 90 0")
    time.sleep(0.4)
    give(rc, bot, "linepipes:item_coupling_t1", 1)
    bot.cmd(f"USE 1604 120 1604 {EAST}")
    time.sleep(0.3)
    saved_ok = (coupling_bytes(rc, (1604, 120, 1604)) == [0, 0, 0, 0, 0, 1]
                and block_is(rc, (1604, 120, 1604), "line_pipe", "east=true"))
    rc.cmd("save-all flush")
    time.sleep(0.4)
    rc.cmd(f"tp {BOT_NAME} 2.5 100 0.5 90 0")
    time.sleep(0.2)
    rc.cmd("forceload remove 1600 1600")
    time.sleep(2.3)
    rc.cmd("forceload add 1600 1600")
    time.sleep(0.9)
    reloaded = (coupling_bytes(rc, (1604, 120, 1604)) == [0, 0, 0, 0, 0, 1]
                and block_is(rc, (1604, 120, 1604), "line_pipe", "east=true")
                and block_is(rc, (1605, 120, 1604), "iron_line_pipe_2x", "west=true"))
    rc.cmd("fill 1604 119 1604 1606 122 1606 minecraft:air")
    rc.cmd("forceload remove 1600 1600")
    check("H8-F1 formas/hit/rotura/NBT: seleccion==colision con reductor/collar en ambas caras, hit-test devuelve COUPLING east/west, romper conserva el acople en la vecina (H8-F6) y Couplings persiste tras descargar/recargar chunk",
          shapes_ok and hits_ok and break_ok and saved_ok and reloaded,
          f"shapes={shapes_ok} hits={hit_a!r}/{hit_b!r} drop={break_ok}/{drop[:120]!r} save={saved_ok} reload={reloaded}")


def speed_case(rc, bot, block_a, block_b, coupling, expected_cycle, fill_amount, expected_moved,
               info_bits):
    setup_pair(rc, block_a, block_b, ports=True, arrows=True, port_tier="netherite")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, coupling, 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    coupled = (coupling_bytes(rc, A)[EAST] > 0
               and block_is(rc, A, block_a.split(':')[1], "east=true")
               and block_is(rc, B, block_b.split(':')[1], "west=true"))
    fill(rc, SRC, "minecraft:iron_ingot", fill_amount, 1)
    time.sleep(0.03)
    moved = run_force(rc, A)
    info = rc.cmd(f"linepipes info {pos(A)}")
    bits = all(bit in info for bit in info_bits)
    total = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    return coupled and moved == expected_moved and bits and total >= expected_moved, (
        f"coupled={coupled} moved={moved} exp={expected_moved} total={total} "
        f"info={info.splitlines()[0] if info else info!r}")


def test_speed_limits(rc, bot, check):
    problems = []
    cases = [
        ("linepipes:line_pipe", "linepipes:gold_line_pipe_8x", "linepipes:item_coupling_t3",
         1, 64, 1, ("1 items/ciclo", "2 items/s", "tier copper")),
        ("linepipes:iron_line_pipe", "linepipes:gold_line_pipe", "linepipes:item_coupling_t1",
         4, 64, 4, ("4 items/ciclo", "8 items/s", "tier iron")),
        ("linepipes:line_pipe", "linepipes:gold_line_pipe", "linepipes:item_coupling_t1",
         1, 64, 1, ("1 items/ciclo", "2 items/s", "tier copper")),
        ("linepipes:gold_line_pipe", "linepipes:netherite_line_pipe", "linepipes:item_coupling_t1",
         32, 64, 32, ("32 items/ciclo", "64 items/s")),
        ("linepipes:gold_line_pipe", "linepipes:gold_line_pipe_2x", "linepipes:item_coupling_t1",
         16, 64, 16, ("16 items/ciclo", "64 items/s")),
    ]
    for block_a, block_b, coupling, exp_cycle, fill_amount, exp_move, bits in cases:
        ok, detail = speed_case(rc, bot, block_a, block_b, coupling, exp_cycle,
                                fill_amount, exp_move, bits)
        if not ok:
            problems.append(f"{block_a}/{block_b}: {detail}")
    # Cobre expuesto (ciclo 20 ticks, 1/s) acoplado a Oro 1x.
    setup_pair(rc, "linepipes:line_pipe[oxidation=exposed]", "linepipes:gold_line_pipe")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:item_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.3)
    fill(rc, SRC, "minecraft:iron_ingot", 8, 1)
    time.sleep(0.03)
    moved = run_force(rc, A)
    info = rc.cmd(f"linepipes info {pos(A)}")
    ox_ok = (moved == 1 and "ciclo 20 ticks" in info and "1 items/s efectivos" in info
             and "Acople item T1" in info)
    if not ox_ok:
        problems.append(f"copper exposed: moved={moved} info={info.splitlines()[0] if info else info!r}")
    check("H8-F1 velocidades reales por lado menor: Cobre1x<->Oro8x 1/ciclo (2/s), Hierro1x<->Oro1x 4/ciclo (8/s), Cobre expuesto<->Oro1x 1/ciclo en 20 ticks (1/s), Oro1x<->Netherita1x 32/ciclo (64/s), Oro1x<->Oro2x 16/ciclo cada 5 ticks (64/s), con info coherente",
          not problems, "; ".join(problems[:4]))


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
                test_install_flow_and_remove_bot(rc, bot, check)
                test_rejects_and_reverse_install(rc, bot, check)
                test_port_conflicts(rc, bot, check)
                test_break_shapes_and_reload(rc, bot, check)
                test_speed_limits(rc, bot, check)
            finally:
                bot.close()
        else:
            for name in ("H8-F1 instalar/retirar/transferir", "H8-F1 rechazos y lado inverso",
                         "H8-F1 puerto vs acople", "H8-F1 formas/rotura/NBT",
                         "H8-F1 velocidades reales"):
                check(name, None, "OMITIDA: falta node o mineflayer")
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")
        rc.sock.close()

    print("\n=== RESUMEN H8-F1 ===")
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
