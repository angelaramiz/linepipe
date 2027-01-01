"""Pruebas nuevas H8-F8: conexion directa entre metales y red mixta.

Cubre:
  1. Estatico: reglas de conexion directa por grosor (PipeBlock/LiquidPipeBlock/
     LineNetwork/LiquidNetwork), physicallyCompatible, cuello de botella y
     effectivePerCycle/FluidPerCycle, round-robin Hierro por componente,
     PortFilters desde /linepipes filter add, oxidacion de Cobre y resistencia
     a explosiones de Netherita.
  2. Servidor Forge con RCON:
     - linea mixta Cobre->Hierro->Oro 1x: conecta directo, mueve 1 item/ciclo
       (2/s, cuello de botella Cobre 1x), info/Jade muestran red mixta y
       round-robin Hierro; con Cobre expuesto el limite baja a 1/s en ciclo 20.
     - bifurcacion con tramo Hierro: 6 items se reparten 3/3 por turnos entre
       dos salidas (RoundRobinTurn avanza; sin Hierro se llenaria una primero).
     - cambiar grosor sigue sin conectar directo; con Adaptador si conecta.
     - linea mixta de liquidos Cobre->Hierro->Oro 2x: conecta directo, caudal
       500 mB/ciclo por canal (1000 mB/s) y canales 2; grosores distintos sin
       acople no conectan.
     - /linepipes filter <pos> <cara> add <item> llena PortFilters.Extract e
       Insert ademas de Rules; tras limpiar Rules el filtro sigue bloqueando.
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
from test_v050 import clean, pos

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
README = os.path.join(ROOT, "README.md")
DISENO = os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md")


def read_java(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    reply = rc.cmd(f"execute if block {pos(p)} {block}{suffix}").lower()
    return "passed" in reply and "failed" not in reply


def item_run(rc, p):
    body = rc.cmd(f"linepipes run {pos(p)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def liquid_run(rc, p):
    body = rc.cmd(f"linepipes run {pos(p)}")
    match = re.search(r"(\d+)\s*mB", body)
    return int(match.group(1)) if match else -1


def tank_fill(rc, p, fluid, mb):
    return rc.cmd(f"linepipes tank fill {pos(p)} {fluid} {mb}")


def tank_get(rc, p, fluid):
    body = rc.cmd(f"linepipes tank get {pos(p)} {fluid}")
    match = re.search(r"Tanque:\s*(\d+)\s*mB", body)
    return int(match.group(1)) if match else -1


def info(rc, p):
    return rc.cmd(f"linepipes info {pos(p)}")


def jade(rc, p):
    return rc.cmd(f"linepipes jade {pos(p)}")


def setup_item_line(rc, blocks, oxidation_first=None):
    """Linea de 3 tubos entre barriles en 0 y 4; devuelve puertos ya puestos."""
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((4, 100, 0))} minecraft:barrel")
    first = blocks[0]
    if oxidation_first:
        first = f"{first}[oxidation={oxidation_first}]"
    rc.cmd(f"setblock {pos((1, 100, 0))} {first}")
    rc.cmd(f"setblock {pos((2, 100, 0))} {blocks[1]}")
    rc.cmd(f"setblock {pos((3, 100, 0))} {blocks[2]}")
    time.sleep(0.15)
    for x in (1, 2, 3):
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
        rc.cmd(f"linepipes arrow {x} 100 0 east out")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install netherite")
    rc.cmd(f"linepipes port {pos((3, 100, 0))} east install netherite")
    time.sleep(0.2)


def static_checks(check):
    problems = []
    pb = read_java("PipeBlock.java")
    for needle in ("connect = other.thickness() == ownThickness",
                   "|| PipeCouplings.itemCoupled(level, pos, direction)",
                   "return a.thickness() == b.thickness();"):
        if needle not in pb:
            problems.append(f"PipeBlock sin {needle}")
    lb = read_java("LiquidPipeBlock.java")
    for needle in ("connect = other.thickness() == ownThickness",
                   "|| PipeCouplings.liquidCoupled(level, pos, direction)",
                   "other.thickness() == pipe.thickness()"):
        if needle not in lb:
            problems.append(f"LiquidPipeBlock sin {needle}")
    ln = read_java("LineNetwork.java")
    for needle in ("return other.thickness() == pipeBlock.thickness();",
                   "effectivePerCycle", "belongsToTier", "mixed"):
        if needle not in ln:
            problems.append(f"LineNetwork sin {needle}")
    lnw = read_java("LiquidNetwork.java")
    for needle in ("return other.thickness() == pipeBlock.thickness();",
                   "effectiveFluidPerCycle", "distinctTiers", "mixed"):
        if needle not in lnw:
            problems.append(f"LiquidNetwork sin {needle}")
    cmd = read_java("LinePipesCommand.java")
    for needle in ("BuiltInRegistries.ITEM.containsKey(id)",
                   "be.extractFilter(direction).addEntry(entry)",
                   "be.insertFilter(direction).addEntry(entry)",
                   "be.extractFilter(direction).setWhitelist(!deny)",
                   "PortFilters extraer/insertar"):
        if needle not in cmd:
            problems.append(f"LinePipesCommand sin {needle}")
    lp = read_java("LinePipes.java")
    if ".strength(2.5F, 1200.0F)" not in lp:
        problems.append("Netherite perdio strength(2.5F, 1200.0F) (resistencia a explosiones)")
    if "CopperOxidation" not in ln or "naturalIntervalTicks" not in ln:
        problems.append("Cobre perdio oxidacion/lentitud en LineNetwork")
    if "anyIron" in ln or "component.ironRoundRobin" in ln:
        problems.append("LineNetwork conserva el anyIron por componente (H8-F8 v1.2.9: round-robin local)")
    pt = read_java("PipeTransit.java")
    if "isLocalIronCrossing" not in pt or "pipe.roundRobinTurn()" not in pt:
        problems.append("PipeTransit sin round-robin local por cruce de Hierro")
    readme = open(README, encoding="utf-8").read().lower()
    diseno = open(DISENO, encoding="utf-8").read().lower()
    docs = readme + "\n" + diseno
    for needle in ("round-robin", "red mixta", "cuello de botella", "mismo grosor"):
        if needle not in docs:
            problems.append(f"docs sin {needle!r}")
    check("H8-F8 estatico: conexion directa por grosor en items/liquidos, physicallyCompatible, cuello de botella efectivo, round-robin local solo en cruces de Hierro (sin anyIron de componente), PortFilters desde filter add, oxidacion Cobre y dureza Netherita; docs con regla de bifurcaciones",
          not problems, "; ".join(problems[:10]))


def test_item_mixed_line(rc, check):
    setup_item_line(rc, ("linepipes:line_pipe", "linepipes:iron_line_pipe",
                         "linepipes:gold_line_pipe"))
    connected = (block_is(rc, (1, 100, 0), "linepipes:line_pipe", "west=true,east=true")
                 and block_is(rc, (2, 100, 0), "linepipes:iron_line_pipe", "west=true,east=true")
                 and block_is(rc, (3, 100, 0), "linepipes:gold_line_pipe", "west=true,east=true"))
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 8, 8)
    time.sleep(0.05)
    moves = [item_run(rc, (1, 100, 0)) for _ in range(4)]
    time.sleep(0.15)
    dst = count_items(rc, (4, 100, 0)).get("minecraft:iron_ingot", 0)
    src = count_items(rc, (0, 100, 0)).get("minecraft:iron_ingot", 0)
    text = info(rc, (1, 100, 0))
    body = jade(rc, (1, 100, 0))
    text_iron = info(rc, (2, 100, 0))
    body_iron = jade(rc, (2, 100, 0))
    info_ok = ("Red de 3 tubos" in text and "tier copper" in text
               and "1 items/ciclo" in text and "2 items/s" in text
               and "red mixta (cuello de botella copper 1x)" in text
               and "Round-Robin Hierro" not in text
               and "Round-Robin Hierro" in text_iron)
    jade_ok = ("Red mixta: limite efectivo 1 items/ciclo, 2 items/s "
               "(cuello de botella copper 1x; round-robin Hierro: no)" in body
               and "round-robin Hierro: si" in body_iron)
    check("H8-F8 items linea mixta Cobre->Hierro->Oro 1x: conecta directo, velocidad 1 item/ciclo = 2 items/s, 4 ciclos mueven 4; info/Jade marcan round-robin local solo en el tubo de Hierro",
          connected and moves == [1, 1, 1, 1] and dst == 4 and src == 4 and info_ok and jade_ok,
          f"conn={connected} moves={moves} dst={dst} src={src} info={info_ok} jade={jade_ok} body={body!r}")

    # Cobre conserva oxidacion/lentitud en la red mixta: expuesto -> ciclo 20, 1/s.
    setup_item_line(rc, ("linepipes:line_pipe", "linepipes:iron_line_pipe",
                         "linepipes:gold_line_pipe"), oxidation_first="exposed")
    connected_ox = (block_is(rc, (1, 100, 0), "linepipes:line_pipe",
                             "oxidation=exposed,west=true,east=true")
                    and block_is(rc, (2, 100, 0), "linepipes:iron_line_pipe", "west=true,east=true"))
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 4, 4)
    time.sleep(0.05)
    moved_ox = item_run(rc, (1, 100, 0))
    text_ox = info(rc, (1, 100, 0))
    jade_ox = jade(rc, (1, 100, 0))
    ox_ok = (connected_ox and moved_ox == 1
             and "oxidacion exposed" in text_ox and "ciclo 20 ticks" in text_ox
             and "1 items/s efectivos" in text_ox and "red mixta" in text_ox
             and "Red mixta: limite efectivo 1 items/ciclo, 1 items/s" in jade_ox)
    check("H8-F8 Cobre oxidado en linea mixta: conserva oxidacion exposed, ciclo 20 ticks y limite efectivo 1 item/ciclo (1/s) con Hierro/Oro mas rapidos",
          ox_ok, f"conn={connected_ox} moved={moved_ox} info={text_ox.splitlines()[:2]} jade={jade_ox!r}")


def setup_branch_tail(rc, tail_block):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"setblock {pos((2, 100, 0))} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos((3, 100, 0))} {tail_block}")
    rc.cmd(f"setblock {pos((4, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((3, 100, 1))} minecraft:barrel")
    time.sleep(0.15)
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install netherite")
    rc.cmd(f"linepipes port {pos((3, 100, 0))} east install netherite")
    rc.cmd(f"linepipes port {pos((3, 100, 0))} south install netherite")
    time.sleep(0.2)
    for x in (1, 2):
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
        rc.cmd(f"linepipes arrow {x} 100 0 east out")
    rc.cmd(f"linepipes arrow 3 100 0 west in")
    rc.cmd(f"linepipes arrow 3 100 0 east out")
    rc.cmd(f"linepipes arrow 3 100 0 south out")
    rc.cmd(f"linepipes order 3 100 0 east 0")
    rc.cmd(f"linepipes order 3 100 0 south 1")
    time.sleep(0.2)


def run_branch_tail(rc, n_items=6):
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", n_items, n_items)
    time.sleep(0.05)
    seq = []
    for _ in range(n_items):
        seq.append(item_run(rc, (1, 100, 0)))
        time.sleep(0.02)
    time.sleep(0.15)
    east = count_items(rc, (4, 100, 0)).get("minecraft:iron_ingot", 0)
    south = count_items(rc, (3, 100, 1)).get("minecraft:iron_ingot", 0)
    return seq, east, south


def test_round_robin_branch(rc, check):
    # Hierro seguido de Oro: el cruce de Oro NO reparte; todo va a su mejor puerto (este, orden 0).
    setup_branch_tail(rc, "linepipes:gold_line_pipe")
    seq, east, south = run_branch_tail(rc, 6)
    text = info(rc, (2, 100, 0))
    ok_gold = all(m in (0, 1) for m in seq) and east == 6 and south == 0 \
        and "Round-Robin Hierro" in text and "Red de 3 tubos" in text
    check("H8-F8 v1.2.9 Hierro seguido de Oro con 2 puertos: el cruce de Oro no reparte; los 6 items van a su mejor destino (6/0), no 3/3",
          ok_gold, f"seq={seq} east={east} south={south} info={text.splitlines()[:2]}")

    # Espejo: Hierro seguido de Hierro: el segundo cruce reparte round-robin 3/3 con su propio turno.
    setup_branch_tail(rc, "linepipes:iron_line_pipe")
    seq2, east2, south2 = run_branch_tail(rc, 6)
    turn_body = rc.cmd(f"data get block {pos((3, 100, 0))} RoundRobinTurn")
    turn_ok = bool(re.search(r"block data:\s*6\s*$", turn_body))
    check("H8-F8 v1.2.9 espejo Hierro seguido de Hierro con 2 puertos: el segundo cruce de Hierro reparte 3/3 con su propio RoundRobinTurn=6",
          east2 == 3 and south2 == 3 and turn_ok,
          f"seq={seq2} east={east2} south={south2} turn={turn_body!r}")


def test_thickness_needs_adapter(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"setblock {pos((2, 100, 0))} linepipes:iron_line_pipe_2x")
    rc.cmd(f"setblock {pos((3, 100, 0))} minecraft:barrel")
    time.sleep(0.2)
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install netherite")
    rc.cmd(f"linepipes port {pos((2, 100, 0))} east install netherite")
    time.sleep(0.2)
    no_direct = (block_is(rc, (1, 100, 0), "linepipes:line_pipe", "east=false")
                 and block_is(rc, (2, 100, 0), "linepipes:iron_line_pipe_2x", "west=false")
                 and "Red de 1 tubos" in info(rc, (1, 100, 0))
                 and "Red de 1 tubos" in info(rc, (2, 100, 0)))
    # Mismo metal, distinto grosor con Adaptador: si conecta y conserva cuello 1x.
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"setblock {pos((2, 100, 0))} linepipes:adapter")
    rc.cmd(f"setblock {pos((3, 100, 0))} linepipes:line_pipe_2x")
    rc.cmd(f"setblock {pos((4, 100, 0))} minecraft:barrel")
    time.sleep(0.2)
    for x in (1, 3):
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
        rc.cmd(f"linepipes arrow {x} 100 0 east out")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install netherite")
    rc.cmd(f"linepipes port {pos((3, 100, 0))} east install netherite")
    time.sleep(0.2)
    adapter_connected = (block_is(rc, (1, 100, 0), "linepipes:line_pipe", "east=true")
                         and block_is(rc, (3, 100, 0), "linepipes:line_pipe_2x", "west=true"))
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 4, 4)
    time.sleep(0.05)
    moved = item_run(rc, (1, 100, 0))
    text = info(rc, (1, 100, 0))
    adapter_ok = adapter_connected and moved == 1 and "Red de 2 tubos" in text and "grosor 1x" in text
    check("H8-F8 cambiar grosor sigue requiriendo acople/Adaptador: Cobre 1x junto a Hierro 2x no conecta directo; Cobre 1x-Adaptador-Cobre 2x si conecta y manda el 1x (1 item/ciclo)",
          no_direct and adapter_ok,
          f"no_direct={no_direct} adapter={adapter_ok} moved={moved} info={text.splitlines()[:1]}")


def test_liquid_mixed_line(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} linepipes:test_tank")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos((2, 100, 0))} linepipes:iron_liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos((3, 100, 0))} linepipes:gold_liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos((4, 100, 0))} linepipes:test_tank")
    time.sleep(0.2)
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install netherite")
    rc.cmd(f"linepipes port {pos((3, 100, 0))} east install netherite")
    time.sleep(0.2)
    for x in (1, 2, 3):
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
        rc.cmd(f"linepipes arrow {x} 100 0 east out")
    rc.cmd(f"linepipes mode {pos((1, 100, 0))} west pull")
    rc.cmd(f"linepipes mode {pos((3, 100, 0))} east push")
    time.sleep(0.2)
    connected = (block_is(rc, (1, 100, 0), "linepipes:liquid_line_pipe_2x", "west_arm=in,east_arm=out")
                 and block_is(rc, (2, 100, 0), "linepipes:iron_liquid_line_pipe_2x", "west_arm=in,east_arm=out")
                 and block_is(rc, (3, 100, 0), "linepipes:gold_liquid_line_pipe_2x", "west_arm=in,east_arm=out"))
    tank_fill(rc, (0, 100, 0), "minecraft:water", 2000)
    time.sleep(0.1)
    moves = [liquid_run(rc, (1, 100, 0)) for _ in range(3)]
    time.sleep(0.15)
    dst = tank_get(rc, (4, 100, 0), "minecraft:water")
    text = info(rc, (1, 100, 0))
    body = jade(rc, (1, 100, 0))
    info_ok = ("Red de liquidos de 3 tubos" in text and "tier copper" in text
               and "500 mB/ciclo por canal" in text and "1000 mB/s" in text
               and "grosor 2x" in text and "canales 2" in text
               and "red mixta (cuello de botella copper 2x)" in text)
    jade_ok = ("Red mixta de liquidos: cuello de botella copper 2x"
               in body or "Red mixta: limite efectivo por canal 500 mB/ciclo, 1000 mB/s"
               in body)
    # Grosores distintos sin acople no conectan (2x vs 4x).
    clean(rc)
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos((2, 100, 0))} linepipes:iron_liquid_line_pipe_4x")
    time.sleep(0.2)
    no_thick = (block_is(rc, (1, 100, 0), "linepipes:liquid_line_pipe_2x", "east_arm=none")
                and block_is(rc, (2, 100, 0), "linepipes:iron_liquid_line_pipe_4x", "west_arm=none")
                and "Red de liquidos de 1 tubos" in info(rc, (1, 100, 0)))
    check("H8-F8 liquidos linea mixta Cobre->Hierro->Oro 2x: conecta directo con 2 canales, 500 mB/ciclo por canal (1000 mB/s), 3 ciclos mueven 1500; grosores 2x/4x sin acople no conectan",
          connected and moves == [500, 500, 500] and dst == 1500 and info_ok and jade_ok and no_thick,
          f"conn={connected} moves={moves} dst={dst} info={info_ok} jade={jade_ok}/{body!r} no_thick={no_thick}")


def test_filter_command_fills_portfilters(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"setblock {pos((2, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"setblock {pos((3, 100, 0))} minecraft:barrel")
    time.sleep(0.15)
    for x in (1, 2):
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
        rc.cmd(f"linepipes arrow {x} 100 0 east out")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install iron")
    rc.cmd(f"linepipes port {pos((2, 100, 0))} east install iron")
    time.sleep(0.2)
    reply = rc.cmd(f"linepipes filter {pos((2, 100, 0))} east add minecraft:iron_ingot")
    filters = rc.cmd(f"data get block {pos((2, 100, 0))} PortFilters")
    rules = rc.cmd(f"data get block {pos((2, 100, 0))} Rules")
    filled_both = filters.count('minecraft:iron_ingot') >= 2
    # Borra solo Rules por NBT: PortFilters debe seguir filtrando por si solo.
    rc.cmd(f"data merge block {pos((2, 100, 0))} {{Rules:[]}}")
    filters_after = rc.cmd(f"data get block {pos((2, 100, 0))} PortFilters")
    rules_after = rc.cmd(f"data get block {pos((2, 100, 0))} Rules")
    keep = filters_after.count('minecraft:iron_ingot') >= 2
    # clear del comando limpia tambien ambos filtros (compatibilidad de pruebas).
    probe_clear = rc.cmd(f"linepipes filter {pos((2, 100, 0))} east clear")
    cleared_filters = rc.cmd(f"data get block {pos((2, 100, 0))} PortFilters")
    clear_ok = ("Items: []" in cleared_filters)
    # Reinstala el filtro para la prueba de flujo.
    rc.cmd(f"linepipes filter {pos((2, 100, 0))} east add minecraft:iron_ingot")
    rc.cmd(f"data merge block {pos((2, 100, 0))} {{Rules:[]}}")
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 3, 1)
    fill(rc, (0, 100, 0), "minecraft:copper_ingot", 3, 1, start=1)
    time.sleep(0.05)
    for _ in range(4):
        item_run(rc, (1, 100, 0))
        time.sleep(0.02)
    time.sleep(0.15)
    dst = count_items(rc, (3, 100, 0))
    check("H8-F8 /linepipes filter add llena PortFilters.Extract e Insert ademas de Rules; tras clear de Rules el filtro de insercion sigue aceptando solo hierro y bloquea el cobre",
          filled_both and keep and clear_ok and "iron_ingot" in reply and "PortFilters" in reply
          and "iron_ingot" not in rules_after and "block data: []" in rules_after
          and dst.get("minecraft:iron_ingot", 0) == 3
          and dst.get("minecraft:copper_ingot", 0) == 0,
          f"filled={filled_both} keep={keep} reply={reply!r} dst={dst} filters={filters[:200]!r} rules_after={rules_after!r}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 10")
    try:
        test_item_mixed_line(rc, check)
        test_round_robin_branch(rc, check)
        test_thickness_needs_adapter(rc, check)
        test_liquid_mixed_line(rc, check)
        test_filter_command_fills_portfilters(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 10")
        rc.sock.close()

    print("\n=== RESUMEN H8-F8 ===")
    failed = 0
    for name, ok, note in results:
        print(f"[{'OK' if ok else 'FALLO'}] {name}")
        if not ok:
            failed += 1
            if note:
                print(f"    detalle: {note}")
    print(f"Total: {len(results) - failed} OK, {failed} fallidas")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
