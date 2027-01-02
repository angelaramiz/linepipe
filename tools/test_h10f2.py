"""H10-F2 (H9-F2): motor de condiciones y acciones de las compuertas.

Cubre:
- Estatico: GateEngine + GateState + PipeTransit con isGateBlocked en tick,
  isSourcePort, isSinkPort, canExitToPipe y naturalPulse; PipeBlock emite
  redstone (isSignalSource/getSignal/getDirectSignal); tier respeta limites
  (AND/OR solo Hierro+, temporizador/latch solo Oro+, NOT solo Netherita).
- Condiciones reales: inventario lleno/vacio, nivel de tanque > umbral,
  entrada de redstone, items pasando por la tuberia; AND/OR en Hierro.
- Acciones reales: emitir redstone (lampara vanilla), desactivar/activar
  tuberia (conservando items sin perder ni duplicar) y cambiar el modo del
  puerto (y restaurarlo al apagarse la condicion).
- Temporizador (retrasa la re-evaluacion), latch (memoria persistente y
  reinicio) y NOT en Netherita (con rechazo en tiers menores).
- Jade de compuerta (/linepipes jade) y persistencia al guardar/recargar.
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

from test_linepipes import Rcon, count_items, fill
from test_v050 import clean, pos

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
FAR_PIPE = (3204, 100, 3204)
FAR_CHUNK = "3200 3200"


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def gate_bool(rc, p, face, key):
    body = rc.cmd(f"data get block {pos(p)} Gates.{face}.{key}")
    tail = body.rsplit(":", 1)[-1].strip().lower()
    return tail.startswith("1b") or tail.startswith("true")


def gate_int(rc, p, face, key):
    body = rc.cmd(f"data get block {pos(p)} Gates.{face}.{key}")
    m = re.search(r"(-?\d+)\s*$", body.strip())
    return int(m.group(1)) if m else -999


def wait_gate(rc, p, face, key, expected, timeout=3.5, step=0.1):
    end = time.time() + timeout
    while time.time() < end:
        if gate_bool(rc, p, face, key) == expected:
            return True
        time.sleep(step)
    return gate_bool(rc, p, face, key) == expected


def wait_output(rc, p, face, expected, timeout=3.5):
    end = time.time() + timeout
    while time.time() < end:
        if gate_int(rc, p, face, "Output") == expected:
            return True
        time.sleep(0.1)
    return gate_int(rc, p, face, "Output") == expected


def static_checks(check):
    problems = []
    engine = read("GateEngine.java")
    for needle in ("INVENTORY_FULL", "INVENTORY_EMPTY", "TANK_PERCENT_ABOVE", "REDSTONE_IN",
                   "ITEMS_PASSING", "ITEM_ABOVE", "CABLE_SIGNAL", "DISABLE_PIPE", "ENABLE_PIPE",
                   "SET_PORT_MODE", "EMIT_REDSTONE", "latchEnabled", "timerTicks",
                   "supportsNot", "getBestNeighborSignal", "getBestNeighborSignal",
                   "inventoryFull", "tankPercent", "recomputeBlocked"):
        if needle not in engine:
            problems.append(f"GateEngine sin {needle}")
    transit = read("PipeTransit.java")
    for needle in ("pipe.isGateBlocked()", "nextBe.isGateBlocked()"):
        if needle not in transit:
            problems.append(f"PipeTransit sin {needle}")
    pipe = read("PipeBlock.java")
    for needle in ("isSignalSource", "getSignal(", "getDirectSignal(", "gateRedstonePower()"):
        if needle not in pipe:
            problems.append(f"PipeBlock sin {needle}")
    pipe_be = read("PipeBlockEntity.java")
    for needle in ("isGateBlocked()", "setGateBlocked(", "gateRedstonePower()", "GateEngine.tick("):
        if needle not in pipe_be:
            problems.append(f"PipeBlockEntity sin {needle}")
    state = read("GateState.java")
    for needle in ("supportsAndOr", "supportsTimerLatch", "supportsNot",
                   "Latched", "TimerTicks", "lastConditionResult"):
        if needle not in state:
            problems.append(f"GateState sin {needle}")
    command = read("LinePipesCommand.java")
    for needle in ("gateCondition", "gateAction", "gateTimer", "gateLatch", "gateLogic", "gateNegate"):
        if needle not in command:
            problems.append(f"Command sin {needle}")
    data = read("PipeDisplayData.java")
    for needle in ("GATE_PRESENT", "gateTooltip(", "buildGate("):
        if needle not in data:
            problems.append(f"PipeDisplayData sin {needle}")
    jade = read("PipeJadeProvider.java")
    if "gateTooltip" not in jade:
        problems.append("PipeJadeProvider sin gateTooltip")
    check("H10-F2 estatico: motor de condiciones/acciones, bloqueo de transito, redstone, NOT/timer/latch y Jade",
          not problems, "; ".join(problems[:8]))


def test_inventory_and_redstone_lamp(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 24 24")
    rc.cmd("fill 0 99 0 10 104 10 minecraft:air")
    pipe = (2, 100, 2)
    barrel = (3, 100, 2)
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(barrel)} minecraft:barrel")
    rc.cmd(f"setblock {pos((2, 101, 2))} minecraft:redstone_lamp")
    time.sleep(0.1)
    rc.cmd(f"linepipes gate {pos(pipe)} east install copper")
    rc.cmd(f"linepipes gate {pos(pipe)} east condition 0 inventory_empty 0")
    rc.cmd(f"linepipes gate {pos(pipe)} east action emit_redstone 15")
    time.sleep(0.25)
    empty_ok = (gate_bool(rc, pipe, "east", "Active") and gate_int(rc, pipe, "east", "Output") == 15)
    reply_lit = rc.cmd("execute if block 2 101 2 minecraft:redstone_lamp[lit=true]")
    lamp_lit = "passed" in reply_lit.lower() and "failed" not in reply_lit.lower()
    fill(rc, barrel, "minecraft:stone", 27 * 64, 27)
    time.sleep(0.35)
    full_ok = (not gate_bool(rc, pipe, "east", "Active")) and gate_int(rc, pipe, "east", "Output") == 0
    reply_off = rc.cmd("execute if block 2 101 2 minecraft:redstone_lamp[lit=false]")
    lamp_off = "passed" in reply_off.lower() and "failed" not in reply_off.lower()
    check("H10-F2 condicion inventario vacio/lleno + accion emitir redstone enciende lampara vanilla",
          empty_ok and lamp_lit and full_ok and lamp_off,
          f"empty={empty_ok} lit={lamp_lit} full={full_ok} off={lamp_off} reply={rc.cmd('execute if block 2 101 2 minecraft:redstone_lamp[lit=true]')[:80]}")

    # Condicion redstone_in en el mismo pipe: gate en la cara norte con palanca encima.
    rc.cmd(f"linepipes gate {pos(pipe)} north install copper")
    rc.cmd(f"linepipes gate {pos(pipe)} north condition 0 redstone_in 1")
    rc.cmd(f"linepipes gate {pos(pipe)} north action emit_redstone 12")
    rc.cmd(f"setblock {pos((2, 101, 2))} minecraft:lever[face=floor,facing=north,powered=false]")
    time.sleep(0.25)
    off_ok = not gate_bool(rc, pipe, "north", "Active")
    rc.cmd(f"setblock {pos((2, 101, 2))} minecraft:lever[face=floor,facing=north,powered=true]")
    time.sleep(0.35)
    on_ok = gate_bool(rc, pipe, "north", "Active") and gate_int(rc, pipe, "north", "Output") == 12
    check("H10-F2 condicion redstone_in responde a palanca y emite la potencia configurada (12)",
          off_ok and on_ok, f"off={off_ok} on={on_ok} out={gate_int(rc, pipe, 'north', 'Output')}")


def test_tank_level(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 24 24")
    rc.cmd("fill 0 99 0 10 104 10 minecraft:air")
    tank = (1, 100, 2)
    pipe = (2, 100, 2)
    rc.cmd(f"setblock {pos(tank)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    time.sleep(0.15)
    rc.cmd(f"linepipes gate {pos(pipe)} west install copper")
    rc.cmd(f"linepipes gate {pos(pipe)} west condition 0 tank_above 40")
    rc.cmd(f"linepipes gate {pos(pipe)} west action emit_redstone 10")
    rc.cmd(f"linepipes tank empty {pos(tank)}")
    time.sleep(0.3)
    low0 = not gate_bool(rc, pipe, "west", "Active")
    # Dos fluidos distintos llenan dos tanques (16000+16000 = 50 % del total > 40 %).
    rc.cmd(f"linepipes tank fill {pos(tank)} minecraft:water 16000")
    rc.cmd(f"linepipes tank fill {pos(tank)} minecraft:lava 16000")
    time.sleep(0.3)
    high = gate_bool(rc, pipe, "west", "Active") and gate_int(rc, pipe, "west", "Output") == 10
    rc.cmd(f"linepipes tank empty {pos(tank)}")
    rc.cmd(f"linepipes tank fill {pos(tank)} minecraft:water 16000")
    time.sleep(0.3)
    low = not gate_bool(rc, pipe, "west", "Active")
    check("H10-F2 condicion de nivel de tanque (50 % > 40 % activa; 25 % no)",
          low0 and high and low, f"empty={low0} high={high} low={low}")


def test_items_passing(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 24 24")
    rc.cmd("fill 0 99 0 10 104 10 minecraft:air")
    pipe = (2, 100, 2)
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    time.sleep(0.1)
    rc.cmd(f"linepipes gate {pos(pipe)} north install copper")
    rc.cmd(f"linepipes gate {pos(pipe)} north condition 0 items_passing 1")
    rc.cmd(f"linepipes gate {pos(pipe)} north action emit_redstone 7")
    time.sleep(0.25)
    idle = not gate_bool(rc, pipe, "north", "Active")
    # Carga HELD real dentro del transito de la tuberia (NBT de TransitCargo).
    rc.cmd(f"data merge block {pos(pipe)} {{TransitVersion:1,Transit:[{{Id:[I;1,2,3,4],Stack:{{id:\"minecraft:iron_ingot\",Count:1b}},State:\"held\",ExitKind:\"none\",Speed:0.08d,StartTick:0L,EndTick:0L,FailedMask:0,Hops:0,RetryTick:999999L,BlockedEpoch:-9223372036854775808L}}]}}")
    time.sleep(0.35)
    active = gate_bool(rc, pipe, "north", "Active") and gate_int(rc, pipe, "north", "Output") == 7
    rc.cmd(f"data merge block {pos(pipe)} {{Transit:[],Buffer:[]}}")
    time.sleep(0.35)
    clear = not gate_bool(rc, pipe, "north", "Active")
    check("H10-F2 condicion items_passing detecta carga en transito y vuelve a reposo al vaciarse",
          idle and active and clear, f"idle={idle} active={active} clear={clear}")


def test_and_or_negate_tiers(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 24 24")
    rc.cmd("fill 0 99 0 10 104 10 minecraft:air")
    pipe = (2, 100, 2)
    barrel = (3, 100, 2)
    lever = (2, 101, 2)
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(barrel)} minecraft:barrel")
    rc.cmd(f"setblock {pos(lever)} minecraft:lever[face=floor,facing=north,powered=true]")
    time.sleep(0.12)
    rc.cmd(f"linepipes gate {pos(pipe)} east install iron")
    rc.cmd(f"linepipes gate {pos(pipe)} east condition 0 redstone_in 1")
    rc.cmd(f"linepipes gate {pos(pipe)} east condition 1 inventory_empty 0")
    rc.cmd(f"linepipes gate {pos(pipe)} east action emit_redstone 15")
    # Un barril con piedra (inventory_empty=false) y redstone=true: OR=true, AND=false.
    fill(rc, barrel, "minecraft:stone", 27 * 64, 27)
    rc.cmd(f"linepipes gate {pos(pipe)} east logic or")
    time.sleep(0.3)
    or_ok = gate_bool(rc, pipe, "east", "Active")
    rc.cmd(f"linepipes gate {pos(pipe)} east logic and")
    time.sleep(0.3)
    and_ok = not gate_bool(rc, pipe, "east", "Active")
    # Negar la condicion 1 en Hierro debe rechazarse.
    reply = rc.cmd(f"linepipes gate {pos(pipe)} east negate 1 true")
    rejected = "invalid" in reply.lower() or "argumento" in reply.lower() or "argument" in reply.lower()
    check("H10-F2 Hierro con 2 condiciones AND/OR y rechazo de NOT fuera de Netherita",
          or_ok and and_ok and rejected, f"or={or_ok} and={and_ok} reply={reply[:100]}")
    # Netherita con NOT: inventory_empty negado = hay items => activo.
    rc.cmd(f"linepipes gate {pos(pipe)} east remove")
    rc.cmd(f"linepipes gate {pos(pipe)} east install netherite")
    rc.cmd(f"linepipes gate {pos(pipe)} east condition 0 inventory_empty 0")
    rc.cmd(f"linepipes gate {pos(pipe)} east negate 0 true")
    rc.cmd(f"linepipes gate {pos(pipe)} east action emit_redstone 15")
    time.sleep(0.3)
    not_with_items = gate_bool(rc, pipe, "east", "Active")
    rc.cmd(f"setblock {pos(barrel)} minecraft:air")
    rc.cmd(f"setblock {pos(barrel)} minecraft:barrel")
    time.sleep(0.35)
    not_empty = not gate_bool(rc, pipe, "east", "Active")
    check("H10-F2 Netherita con NOT invierte la condicion (vacio negado = con items)",
          not_with_items and not_empty,
          f"with_items={not_with_items} after_empty={not_empty}")


def setup_flow_line(rc):
    clean(rc)
    rc.cmd("forceload add 0 0 24 24")
    rc.cmd("fill 0 99 0 40 104 40 minecraft:air")
    src = (20, 100, 20)
    p1 = (21, 100, 20)
    p2 = (22, 100, 20)
    dst = (23, 100, 20)
    rc.cmd(f"setblock {pos(src)} minecraft:barrel")
    rc.cmd(f"setblock {pos(p1)} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos(p2)} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos(dst)} minecraft:barrel")
    time.sleep(0.1)
    rc.cmd(f"linepipes arrow {pos(p1)} west in")
    rc.cmd(f"linepipes arrow {pos(p2)} west in")
    rc.cmd(f"linepipes arrow {pos(p2)} east out")
    rc.cmd(f"linepipes port {pos(p1)} west install iron")
    rc.cmd(f"linepipes port {pos(p2)} east install iron")
    time.sleep(0.12)
    return src, p1, p2, dst


def wait_count(rc, p, item, expected, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if count_items(rc, p).get(item, 0) == expected:
            return True
        time.sleep(0.12)
    return count_items(rc, p).get(item, 0) == expected


def test_disable_enable_pipe(rc, check):
    src, p1, p2, dst = setup_flow_line(rc)
    fill(rc, src, "minecraft:iron_ingot", 16, 1)
    rc.cmd(f"linepipes gate {pos(p2)} north install iron")
    rc.cmd(f"linepipes gate {pos(p2)} north condition 0 redstone_in 1")
    rc.cmd(f"linepipes gate {pos(p2)} north action disable_pipe")
    rc.cmd(f"setblock {pos((22, 101, 20))} minecraft:lever[face=floor,facing=north,powered=true]")
    time.sleep(1.6)
    blocked_src = count_items(rc, src).get("minecraft:iron_ingot", 0)
    blocked_dst = count_items(rc, dst).get("minecraft:iron_ingot", 0)
    blocked_ok = blocked_src == 16 and blocked_dst == 0 and gate_bool(rc, p2, "north", "Active")
    rc.cmd(f"setblock {pos((22, 101, 20))} minecraft:lever[face=floor,facing=north,powered=false]")
    moved_ok = wait_count(rc, dst, "minecraft:iron_ingot", 16, 6.0)
    remain_src = count_items(rc, src).get("minecraft:iron_ingot", 0)
    check("H10-F2 accion disable_pipe detiene la tuberia sin perder items y al desactivar la condicion reanuda los 16",
          blocked_ok and moved_ok and remain_src == 0,
          f"blocked(src={blocked_src},dst={blocked_dst}) ok={blocked_ok} moved={moved_ok} src={remain_src}")

    # Activacion con enable_pipe: una compuerta siempre activa desactiva y otra la libera.
    rc.cmd(f"setblock {pos((21, 100, 21))} minecraft:barrel")  # sur de p1 (para inventory_empty)
    rc.cmd(f"setblock {pos((21, 100, 19))} minecraft:barrel")  # norte de p1
    rc.cmd(f"linepipes gate {pos(p1)} south install iron")
    rc.cmd(f"linepipes gate {pos(p1)} south condition 0 inventory_empty 0")
    rc.cmd(f"linepipes gate {pos(p1)} south action disable_pipe")
    time.sleep(0.35)
    disabled = gate_bool(rc, p1, "south", "Active")
    fill(rc, src, "minecraft:iron_ingot", 4, 1)
    time.sleep(1.2)
    blocked_count = count_items(rc, dst).get("minecraft:iron_ingot", 0)
    rc.cmd(f"linepipes gate {pos(p1)} north install copper")
    rc.cmd(f"linepipes gate {pos(p1)} north condition 0 inventory_empty 0")
    rc.cmd(f"linepipes gate {pos(p1)} north action enable_pipe")
    time.sleep(0.3)
    enabled_moves = wait_count(rc, dst, "minecraft:iron_ingot", blocked_count + 4, 5.0)
    check("H10-F2 accion enable_pipe activa la tuberia aunque otra compuerta pida desactivarla",
          disabled and blocked_count == 16 and enabled_moves,
          f"disabled={disabled} blocked={blocked_count} moved={enabled_moves} dst={count_items(rc, dst)}")


def test_set_port_mode(rc, check):
    src, p1, p2, dst = setup_flow_line(rc)
    # Gate on p1 west (same face as extraction port): redstone_in -> set_port_mode off.
    rc.cmd(f"linepipes gate {pos(p1)} west install copper")
    rc.cmd(f"linepipes gate {pos(p1)} west condition 0 redstone_in 1")
    rc.cmd(f"linepipes gate {pos(p1)} west action set_port_mode off")
    rc.cmd(f"setblock {pos((21, 101, 20))} minecraft:lever[face=floor,facing=north,powered=true]")
    time.sleep(0.3)
    modes = rc.cmd(f"data get block {pos(p1)} Modes")
    def face_mode(face_name):
        m = re.search(r"\[B;\s*([^\]]*)\]", modes)
        vals = [int(v.strip().lower().replace("b", "")) for v in m.group(1).split(",")] if m else []
        idx = ["down", "up", "north", "south", "west", "east"].index(face_name)
        return vals[idx] if idx < len(vals) else -1
    mode_off = gate_bool(rc, p1, "west", "Active") and face_mode("west") == 3
    fill(rc, src, "minecraft:iron_ingot", 4, 1)
    time.sleep(1.2)
    stopped = count_items(rc, dst).get("minecraft:iron_ingot", 0) == 0
    rc.cmd(f"setblock {pos((21, 101, 20))} minecraft:lever[face=floor,facing=north,powered=false]")
    time.sleep(0.3)
    modes2 = rc.cmd(f"data get block {pos(p1)} Modes")
    m2 = re.search(r"\[B;\s*([^\]]*)\]", modes2)
    vals2 = [int(v.strip().lower().replace("b", "")) for v in m2.group(1).split(",")] if m2 else []
    restored = (not gate_bool(rc, p1, "west", "Active")) and len(vals2) > 4 and vals2[4] == 1
    moved = wait_count(rc, dst, "minecraft:iron_ingot", 4, 5.0)
    check("H10-F2 accion set_port_mode apaga el puerto, no pierde items y restaura el modo original",
          mode_off and stopped and restored and moved,
          f"mode_off={mode_off} modes={modes} stopped={stopped} modes2={modes2} restored={restored} moved={moved}")


def test_timer_latch_not_persistence(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 24 24")
    rc.cmd("fill 0 99 0 10 104 10 minecraft:air")
    pipe = (2, 100, 2)
    lever = (2, 101, 2)
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(lever)} minecraft:lever[face=floor,facing=north,powered=false]")
    time.sleep(0.1)
    rc.cmd(f"linepipes gate {pos(pipe)} north install gold")
    rc.cmd(f"linepipes gate {pos(pipe)} north condition 0 redstone_in 1")
    rc.cmd(f"linepipes gate {pos(pipe)} north action emit_redstone 15")
    rc.cmd(f"linepipes gate {pos(pipe)} north latch on")
    rc.cmd(f"setblock {pos(lever)} minecraft:lever[face=floor,facing=north,powered=true]")
    time.sleep(0.35)
    latched_on = gate_bool(rc, pipe, "north", "Latched") and gate_bool(rc, pipe, "north", "Active")
    rc.cmd(f"setblock {pos(lever)} minecraft:lever[face=floor,facing=north,powered=false]")
    time.sleep(0.35)
    holds = gate_bool(rc, pipe, "north", "Latched") and gate_bool(rc, pipe, "north", "Active")
    rc.cmd(f"linepipes gate {pos(pipe)} north latch reset")
    time.sleep(0.25)
    reset_ok = not gate_bool(rc, pipe, "north", "Latched") and not gate_bool(rc, pipe, "north", "Active")
    check("H10-F2 latch de Oro conserva el estado al quitar la condicion y se reinicia a peticion",
          latched_on and holds and reset_ok,
          f"on={latched_on} holds={holds} reset={reset_ok}")

    # Timer: con temporizador 40 ticks el cambio de palanca no se aplica de inmediato.
    rc.cmd(f"linepipes gate {pos(pipe)} north latch off")
    rc.cmd(f"linepipes gate {pos(pipe)} north timer 40")
    time.sleep(0.15)
    rc.cmd(f"setblock {pos(lever)} minecraft:lever[face=floor,facing=north,powered=true]")
    time.sleep(0.45)
    not_yet = not gate_bool(rc, pipe, "north", "Active")
    time.sleep(2.1)
    later = gate_bool(rc, pipe, "north", "Active")
    check("H10-F2 temporizador de Oro retrasa la re-evaluacion hasta su intervalo (40 ticks)",
          not_yet and later, f"not_yet={not_yet} later={later}")

    # NOT en Netherita + persistencia de latch/timer/config en chunk lejano.
    rc.cmd("forceload add 3200 3200")
    time.sleep(0.1)
    rc.cmd(f"setblock {pos(FAR_PIPE)} linepipes:line_pipe")
    time.sleep(0.15)
    rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north install netherite")
    rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north condition 0 redstone_in 1")
    rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north negate 0 true")
    rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north action emit_redstone 6")
    rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north timer 30")
    rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north latch on")
    time.sleep(0.3)
    # Sin redstone, NOT redstone_in = true => latch se fija y persiste.
    before = rc.cmd(f"data get block {pos(FAR_PIPE)} Gates.north")
    rc.cmd("save-all flush")
    time.sleep(0.4)
    rc.cmd("forceload remove 3200 3200")
    time.sleep(2.2)
    rc.cmd("forceload add 3200 3200")
    time.sleep(0.6)
    after = rc.cmd(f"data get block {pos(FAR_PIPE)} Gates.north")
    loaded_ok = ("Latched: 1b" in after and "TimerTicks: 30" in after and "Tier: \"netherite\"" in after
                 and "Negate: 1b" in after)
    clock = rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north info")
    check("H10-F2 NOT de Netherita + latch/timer persisten al guardar y recargar el chunk",
          loaded_ok and "NOT" in clock and "netherite" in clock,
          f"after={after[:220]} info={clock[:160]}")
    rc.cmd(f"setblock {pos(FAR_PIPE)} minecraft:air")
    rc.cmd("forceload remove 3200 3200")


def test_jade_gate(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 24 24")
    rc.cmd("fill 0 99 0 10 104 10 minecraft:air")
    pipe = (2, 100, 2)
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    time.sleep(0.12)
    rc.cmd(f"linepipes gate {pos(pipe)} east install iron")
    rc.cmd(f"linepipes gate {pos(pipe)} east condition 0 redstone_in 1")
    rc.cmd(f"linepipes gate {pos(pipe)} east action emit_redstone 15")
    time.sleep(0.25)
    body = rc.cmd(f"linepipes jade {pos(pipe)} 2.95 100.5 2.5 east")
    ok = ("Iron Gate" in body and "east" in body and "Redstone output" in body)
    check("H10-F2 Jade de la compuerta apuntada muestra tier, estado y salida de redstone",
          ok, f"jade={body[:300]}")


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, bool(ok)))
        print(("[OK] " if ok else "[FALLO] ") + name + (f" :: {note}" if (note and not ok) else ""), flush=True)

    static_checks(check)
    test_inventory_and_redstone_lamp(rc, check)
    test_tank_level(rc, check)
    test_items_passing(rc, check)
    test_and_or_negate_tiers(rc, check)
    test_disable_enable_pipe(rc, check)
    test_set_port_mode(rc, check)
    test_timer_latch_not_persistence(rc, check)
    test_jade_gate(rc, check)
    ok = sum(1 for _, passed in results if passed)
    print(f"Total: {ok}/{len(results)} comprobaciones OK, {len(results) - ok} fallidas")
    rc.cmd("forceload remove 0 0 24 24")
    rc.sock.close()
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
