"""Pruebas nuevas H7-F4: la llave decide por la parte apuntada (PipeHitTest).

Cubre:
  1. Estatico: PipeWrenchItem usa PipeHitTest.test; en puerto alterna modo
     efectivo Extraccion<->Insercion con setArrow, limpiando antes PortMarks
     (que tiene prioridad en effectiveMode); Shift en puerto lo quita; en brazo
     conserva flecha/desconexion; en nucleo reconecta la cara desconectada y
     conserva el respaldo de brazo mas cercano; liquidos usan las mismas reglas.
  2. Servidor con bot mineflayer real:
     - clic derecho con llave sobre puerto (items/Ender): west_arrow in<->out y
       modo efectivo pull<->push, sin tocar CONNECTIONS;
     - marcador de puerto con prioridad: con marca INPUT/OUTPUT el clic de llave
       limpia la marca y deja el modo efectivo opuesto;
     - Shift + llave sobre puerto lo quita y devuelve el item;
     - Shift + llave sobre brazo desconecta/reconecta la union;
     - Shift + llave sobre la cara del nucleo de una cara sin brazo reconecta
       esa direccion;
     - clic normal sobre brazo gira su flecha; sobre el nucleo conserva el
       comportamiento de elegir el brazo mas cercano;
     - liquidos: puerto alterna Extraccion<->Insercion, Shift lo quita, brazo
       desconecta/reconecta y cara de nucleo reconecta.

Uso: python tools/test_h7f4.py
Requiere el servidor Forge encendido con RCON en 127.0.0.1:25575 y password
prueba123, y node + tools/bot/node_modules/mineflayer.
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

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    return command_ok(rc, f"execute if block {pos(p)} linepipes:{block}{suffix}")


def disconnected_bytes(rc, p):
    body = rc.cmd(f"data get block {pos(p)} Disconnected")
    match = re.search(r"\[B;\s*([^\]]*)\]", body)
    if not match:
        return []
    return [int(v) for v in re.findall(r"(-?\d+)[bB]", match.group(1))]


def give_wrench(rc, bot, slot=8):
    bot.cmd("CLOSE")
    rc.cmd(f"item replace entity {BOT_NAME} container.{slot} with linepipes:pipe_wrench 1")
    time.sleep(0.2)
    bot.cmd(f"HAND {slot}")


def run_cycles(rc, origin, times):
    total = 0
    for _ in range(times):
        body = rc.cmd(f"linepipes run {pos(origin)}")
        match = re.search(r"(\d+) items", body)
        if match:
            total += int(match.group(1))
    return total


def test_static(check):
    w = read("PipeWrenchItem.java")
    problems = []
    for needle in ("PipeHitTest.test(state, level, pos, hit, clickedFace)",
                   "pointed.isPort()", "pointed.isArm()", "pointed.isCore()",
                   "toggleItemPort", "toggleLiquidPort",
                   "pipe.effectiveMode(server, port)", "pipe.mode(port)",
                   "PortMarks.get(server).setRole(pos.relative(port), null)",
                   "PipeBlock.setArrow(level, pos, port, next)",
                   "LiquidPipeBlock.setArrow(level, pos, port, next)",
                   "pipe.uninstallPort(level, port, player)",
                   "pipe.isDisconnected(pointed.direction())",
                   "PipeBlock.toggleManualConnection(level, pos, arm)",
                   "LiquidPipeBlock.toggleManualConnection(level, pos, arm)",
                   "pipe.isPaused(port)", "pipe.mode(port) == PortMode.OFF",
                   "targetArm", "portTarget", "PipeBlock.openPortScreen" if False else "SPYGLASS_USE"):
        if needle not in w:
            problems.append(f"PipeWrenchItem sin {needle}")
    # El reparador de llave debe limpiar la marca ANTES de setArrow.
    toggle = w[w.index("private static InteractionResult toggleItemPort"):w.index("private static Component arrowMessage(PipeBlockEntity")]
    if toggle.index("PortMarks.get(server).setRole") > toggle.index("PipeBlock.setArrow"):
        problems.append("toggleItemPort no limpia PortMarks antes de setArrow")
    check("H7-F4 estatico: PipeWrenchItem decide por PipeHitTest (puerto/brazo/nucleo), alterna modo efectivo con setArrow y effectiveMode limpiando PortMarks, Shift quita puerto/desconecta, nucleo reconecta cara sin brazo y liquidos replican las reglas",
          not problems, "; ".join(problems[:8]))


def setup_pipe_with_port(rc, p=(1, 100, 0), src=(0, 100, 0), block="linepipes:line_pipe", port="copper"):
    clean(rc)
    rc.cmd(f"setblock {pos(src)} minecraft:barrel")
    rc.cmd(f"setblock {pos(p)} {block}")
    rc.cmd(f"linepipes port {pos(p)} west install {port}")
    time.sleep(0.2)


def test_item_port_toggle_and_markers(rc, bot, check):
    p = (1, 100, 0)
    src = (0, 100, 0)
    # 1) Flecha out (insercion) -> clic llave sobre puerto -> in (extraccion) -> out.
    setup_pipe_with_port(rc, p, src)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_wrench(rc, bot)
    initial = block_is(rc, p, "line_pipe", "west_arrow=out")
    info0 = rc.cmd(f"linepipes info {pos(p)}")
    bot.cmd(f"USE {pos(p)} {WEST}")
    time.sleep(0.25)
    after1 = (block_is(rc, p, "line_pipe", "west_arrow=in")
              and block_is(rc, p, "line_pipe", "west=true")
              and port_bytes(rc, p)[WEST] == "1b")
    info1 = rc.cmd(f"linepipes info {pos(p)}")
    bot.cmd(f"USE {pos(p)} {WEST}")
    time.sleep(0.25)
    after2 = block_is(rc, p, "line_pipe", "west_arrow=out")
    info2 = rc.cmd(f"linepipes info {pos(p)}")
    toggle_ok = (initial and "modo push" in info0 and after1 and "modo pull" in info1
                 and after2 and "modo push" in info2)
    # 2) Marca INPUT con flecha out: effectiveMode es pull por la marca; el clic
    #    de llave limpia la marca y deja el modo efectivo opuesto (push/out).
    setup_pipe_with_port(rc, p, src)
    rc.cmd(f"linepipes mark {pos(src)} input")
    time.sleep(0.15)
    before_mark = rc.cmd(f"linepipes info {pos(p)}")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_wrench(rc, bot)
    bot.cmd(f"USE {pos(p)} {WEST}")
    time.sleep(0.25)
    after_mark = rc.cmd(f"linepipes info {pos(p)}")
    mark_ok = ("marca input" in before_mark and "modo pull" in before_mark
               and "marca input" not in after_mark and "modo push" in after_mark
               and block_is(rc, p, "line_pipe", "west_arrow=out"))
    # 3) Marca OUTPUT con flecha in: efectivo push -> clic deja pull (in) sin marca.
    setup_pipe_with_port(rc, p, src)
    rc.cmd(f"linepipes arrow {pos(p)} west in")
    rc.cmd(f"linepipes mark {pos(src)} output")
    time.sleep(0.15)
    before_out = rc.cmd(f"linepipes info {pos(p)}")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_wrench(rc, bot)
    bot.cmd(f"USE {pos(p)} {WEST}")
    time.sleep(0.25)
    after_out = rc.cmd(f"linepipes info {pos(p)}")
    mark_out_ok = ("marca output" in before_out and "modo push" in before_out
                   and "marca output" not in after_out and "modo pull" in after_out
                   and block_is(rc, p, "line_pipe", "west_arrow=in"))
    check("H7-F4 puerto items/Ender: clic derecho con llave alterna Extraccion(in/pull) <-> Insercion(out/push) sin tocar CONNECTIONS ni el puerto; con marca INPUT/OUTPUT (prioridad) limpia la marca y cambia el modo efectivo",
          toggle_ok and mark_ok and mark_out_ok,
          f"toggle={toggle_ok} ({info0.splitlines()[2] if len(info0.splitlines())>2 else info0!r}/{info1.splitlines()[2] if len(info1.splitlines())>2 else ''!r}) mark={mark_ok} markOut={mark_out_ok}")


def test_item_port_shift_remove(rc, bot, check):
    p = (1, 100, 0)
    src = (0, 100, 0)
    setup_pipe_with_port(rc, p, src)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_wrench(rc, bot)
    bot.cmd(f"REMOVE {pos(p)} {WEST}")
    time.sleep(0.3)
    inv = player_items(rc)
    ok = (port_bytes(rc, p) == ["0b"] * 6
          and block_is(rc, p, "line_pipe", "west=false")
          and inv.get("linepipes:port", 0) == 1
          and inv.get("linepipes:pipe_wrench", 0) == 1)
    check("H7-F4 Shift + llave sobre el puerto instalado lo quita, devuelve el item linepipes:port y deja CONNECTIONS=false sin tocar la llave",
          ok, f"ports={port_bytes(rc, p)} inv={inv}")


def test_item_arm_and_core(rc, bot, check):
    clean(rc)
    p1 = (1, 100, 0)
    p2 = (2, 100, 0)
    p3 = (3, 100, 0)
    for p in (p1, p2, p3):
        rc.cmd(f"setblock {pos(p)} linepipes:line_pipe")
    time.sleep(0.2)
    connected0 = (block_is(rc, p1, "line_pipe", "east=true")
                  and block_is(rc, p2, "line_pipe", "west=true,east=true")
                  and block_is(rc, p3, "line_pipe", "west=true"))
    bot_reset(rc, bot, x=4.5, z=0.5)
    give_wrench(rc, bot)
    # Clic normal sobre el brazo east de p2: gira su flecha sin desconectar.
    arrow_before = block_is(rc, p2, "line_pipe", "east_arrow=out")
    bot.cmd(f"USE {pos(p2)} {EAST}")
    time.sleep(0.25)
    arm_toggle = (arrow_before and block_is(rc, p2, "line_pipe", "east_arrow=in")
                  and block_is(rc, p2, "line_pipe", "east=true,west=true"))
    # Clic normal sobre el cuerpo/cara superior de p2: conserva el respaldo de
    # brazo mas cercano (empate -> WEST por orden de Direction).
    bot.cmd(f"USE {pos(p2)} {UP}")
    time.sleep(0.25)
    core_fallback = block_is(rc, p2, "line_pipe", "west_arrow=in,east_arrow=in")
    # Shift + llave sobre brazo east de p1: desconecta p1.east y p2.west.
    bot.cmd(f"REMOVE {pos(p1)} {EAST}")
    time.sleep(0.3)
    cut = (block_is(rc, p1, "line_pipe", "east=false")
           and block_is(rc, p2, "line_pipe", "west=false")
           and disconnected_bytes(rc, p1)[EAST] == 1
           and disconnected_bytes(rc, p2)[WEST] == 1)
    # Shift + llave sobre la cara este del nucleo de p1 (sin brazo): reconecta.
    bot.cmd(f"REMOVE {pos(p1)} {EAST}")
    time.sleep(0.3)
    back = (block_is(rc, p1, "line_pipe", "east=true")
            and block_is(rc, p2, "line_pipe", "west=true")
            and disconnected_bytes(rc, p1)[EAST] == 0
            and disconnected_bytes(rc, p2)[WEST] == 0)
    check("H7-F4 items: clic normal sobre brazo gira su flecha; sobre el cuerpo conserva el respaldo de brazo mas cercano; Shift sobre brazo desconecta ambos lados y Shift sobre la cara este del nucleo (sin brazo) reconecta esa direccion",
          connected0 and arm_toggle and core_fallback and cut and back,
          f"conn={connected0} arm={arm_toggle} core={core_fallback} cut={cut}/{disconnected_bytes(rc, p1)} back={back}/{disconnected_bytes(rc, p1)}")


def test_liquid_wrench(rc, bot, check):
    clean(rc)
    tank = (0, 100, 0)
    lp = (1, 100, 0)
    tank2 = (2, 100, 0)
    rc.cmd(f"setblock {pos(tank)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(lp)} linepipes:liquid_line_pipe")
    rc.cmd(f"setblock {pos(tank2)} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(lp)} west install copper")
    rc.cmd(f"linepipes arrow {pos(lp)} west out")
    time.sleep(0.2)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_wrench(rc, bot)
    bot.cmd(f"USE {pos(lp)} {WEST}")
    time.sleep(0.25)
    toggle1 = block_is(rc, lp, "liquid_line_pipe", "west_arm=in")
    bot.cmd(f"USE {pos(lp)} {WEST}")
    time.sleep(0.25)
    toggle2 = block_is(rc, lp, "liquid_line_pipe", "west_arm=out")
    # Shift + llave sobre puerto: lo quita y devuelve el item.
    bot.cmd(f"REMOVE {pos(lp)} {WEST}")
    time.sleep(0.3)
    inv = player_items(rc)
    removed = (block_is(rc, lp, "liquid_line_pipe", "west_arm=none")
               and inv.get("linepipes:port", 0) == 1)
    # Dos tuberias de liquido adyacentes: Shift sobre brazo east desconecta,
    # Shift sobre cara este del nucleo reconecta.
    clean(rc)
    lp1 = (1, 100, 0)
    lp2 = (2, 100, 0)
    rc.cmd(f"setblock {pos(lp1)} linepipes:liquid_line_pipe")
    rc.cmd(f"setblock {pos(lp2)} linepipes:liquid_line_pipe")
    time.sleep(0.2)
    conn = (block_is(rc, lp1, "liquid_line_pipe", "east_arm=out")
            and block_is(rc, lp2, "liquid_line_pipe", "west_arm=out"))
    bot_reset(rc, bot, x=4.5, z=0.5)
    give_wrench(rc, bot)
    bot.cmd(f"REMOVE {pos(lp1)} {EAST}")
    time.sleep(0.3)
    cut = (block_is(rc, lp1, "liquid_line_pipe", "east_arm=none")
           and block_is(rc, lp2, "liquid_line_pipe", "west_arm=none")
           and disconnected_bytes(rc, lp1)[EAST] == 1)
    bot.cmd(f"REMOVE {pos(lp1)} {EAST}")
    time.sleep(0.3)
    back = (block_is(rc, lp1, "liquid_line_pipe", "east_arm=out")
            and block_is(rc, lp2, "liquid_line_pipe", "west_arm=out")
            and disconnected_bytes(rc, lp1)[EAST] == 0)
    check("H7-F4 liquidos: clic de llave sobre puerto alterna Extraccion(in)<->Insercion(out); Shift lo quita y devuelve el puerto; Shift sobre brazo desconecta y sobre la cara del nucleo reconecta",
          toggle1 and toggle2 and removed and conn and cut and back,
          f"toggle={toggle1}/{toggle2} removed={removed} conn={conn} cut={cut} back={back}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static(check)
    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        if bot_available():
            bot = PortBot()
            try:
                test_item_port_toggle_and_markers(rc, bot, check)
                test_item_port_shift_remove(rc, bot, check)
                test_item_arm_and_core(rc, bot, check)
                test_liquid_wrench(rc, bot, check)
            finally:
                bot.close()
        else:
            for name in (
                "H7-F4 puerto items/Ender: alterna Extraccion<->Insercion y limpia marcas",
                "H7-F4 Shift+llave quita puerto y devuelve item",
                "H7-F4 brazo/nucleo: desconecta, reconecta y conserva respaldo",
                "H7-F4 liquidos: alterna, quita, desconecta y reconecta",
            ):
                check(name, None, "OMITIDA: falta node o mineflayer")
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")
        rc.sock.close()

    print("\n=== RESUMEN H7-F4 ===")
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
