"""Pruebas nuevas H7-F3: Shift + clic derecho con el Puerto sobre cofre/inventario/tanque.

Cubre:
  1. Estatico: PortItem.useOn desvia bloques no-tuberia a useOnAdjacentInventory;
     exige Shift, usa clickedFace y clickedFace.getOpposite(), valida
     ITEM_HANDLER (items/Ender) y FLUID_HANDLER (liquidos), reutiliza
     installOnPipe/installOnLiquidPipe/installPort, consumo solo tras instalar,
     sonido y mensajes; sin puerto no hay conexion (v0.8.4) y la instalacion
     directa sobre tuberia sigue presente.
  2. Servidor con bot mineflayer (interacciones reales Shift + clic derecho):
     - cofre junto a tuberia sin puerto: no hay conexion ni flujo;
     - Shift + puerto sobre la cara del cofre instala el puerto en la cara
       opuesta de la tuberia adyacente, consume 1 y no toca el cofre; con flujo
       real posterior;
     - barril (inventario generico) igual;
     - repetir sobre puerto ya instalado no consume y no cambia nada;
     - sin tuberia adyacente o con bloque no-tuberia no consume;
     - tanque (test_tank, FLUID_HANDLER) + tuberia de liquidos instala el puerto
       en la cara opuesta y consume; cofre+liquida y tanque+items no instalan ni
       consumen;
     - la instalacion directa sobre la tuberia (clic normal con puerto) sigue
       funcionando.

Uso: python tools/test_h7f3.py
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

from test_linepipes import Rcon, count_items, fill
from test_v050 import (
    PortBot, bot_available, bot_reset, clean, give_bot, moved_in_run,
    player_items, port_bytes, pos, BOT_NAME,
)

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)
SRC = (0, 100, 0)
PIPE = (1, 100, 0)
DST = (2, 100, 0)


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    return command_ok(rc, f"execute if block {pos(p)} linepipes:{block}{suffix}")


def give_port(rc, bot, count=1, slot=8):
    bot.cmd("CLOSE")
    rc.cmd(f"item replace entity {BOT_NAME} container.{slot} with linepipes:port {count}")
    time.sleep(0.2)
    bot.cmd(f"HAND {slot}")


def port_count(rc):
    return player_items(rc).get("linepipes:port", 0)


def run_cycles(rc, origin, times):
    return sum(max(0, moved_in_run(rc, origin)) for _ in range(times))


def liquid_port_mask(rc, p):
    line = rc.cmd(f"linepipes shape {pos(p)}")
    match = re.search(r"Puertos:\s*(\d+)", line)
    return int(match.group(1)) if match else -1


def test_static(check):
    src = read("PortItem.java")
    problems = []
    for needle in ("useOnAdjacentInventory", "player.isShiftKeyDown()",
                   "clickedFace.getOpposite()", "clickedPos.relative(clickedFace)",
                   "ForgeCapabilities.ITEM_HANDLER", "ForgeCapabilities.FLUID_HANDLER",
                   "installOnPipe", "installOnLiquidPipe", "pipe.installPort(face, tier)",
                   "getItemInHand().shrink(1)", "SoundEvents.ITEM_FRAME_ADD_ITEM",
                   "linepipes.message.port_installed", "linepipes.message.fluid_port_installed",
                   "linepipes.message.port_already_installed", "PipeBlock.openPortScreen",
                   "useOnLiquidPipe", "LiquidPipeBlock.fluidFaceFor"):
        if needle not in src:
            problems.append(f"PortItem sin {needle}")
    pipe = read("PipeBlock.java")
    liquid = read("LiquidPipeBlock.java")
    if "pipeEntity.hasPort(direction)" not in pipe or "ForgeCapabilities.ITEM_HANDLER" not in pipe:
        problems.append("PipeBlock.computeConnections no mantiene la regla v0.8.4")
    if "pipeEntity.hasPort(direction)" not in liquid or "ForgeCapabilities.FLUID_HANDLER" not in liquid:
        problems.append("LiquidPipeBlock.computeConnections no mantiene la regla v0.8.4")
    check("H7-F3 estatico: Shift+clic en bloque no-tuberia con ITEM_HANDLER/FLUID_HANDLER instala en la tuberia adyacente en la cara opuesta, reutiliza installPort/consumo/sonido/mensajes y conserva v0.8.4 e instalacion directa",
          not problems, "; ".join(problems[:8]))


def test_chest_shift_click_and_flow(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    time.sleep(0.2)
    no_port_before = (port_bytes(rc, PIPE) == ["0b"] * 6
                      and block_is(rc, PIPE, "line_pipe", "west=false"))
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    moved0 = run_cycles(rc, PIPE, 4)
    v084 = no_port_before and moved0 == 0 and count_items(rc, SRC)=={"minecraft:iron_ingot": 4} and count_items(rc, DST)=={}
    # Shift + clic derecho con el puerto sobre la cara ESTE del cofre (adyacente
    # al oeste de la tuberia en x=1).
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_port(rc, bot, 1)
    bot.cmd(f"REMOVE {pos(SRC)} {EAST}")
    time.sleep(0.35)
    bot.cmd("CLOSE")
    installed = (port_bytes(rc, PIPE) == ["0b", "0b", "0b", "0b", "1b", "0b"]
                 and block_is(rc, PIPE, "line_pipe", "west=true,east=false")
                 and port_count(rc) == 0
                 and command_ok(rc, f"execute if block {pos(SRC)} minecraft:chest"))
    # Ya instalado: repetir no consume.
    give_port(rc, bot, 1)
    bot.cmd(f"REMOVE {pos(SRC)} {EAST}")
    time.sleep(0.3)
    bot.cmd("CLOSE")
    not_consumed_again = (port_count(rc) == 1
                          and port_bytes(rc, PIPE) == ["0b", "0b", "0b", "0b", "1b", "0b"])
    # Flujo real con puerto oeste (instalado via cofre) y puerto este por comando.
    rc.cmd(f"linepipes port {pos(PIPE)} east install")
    time.sleep(0.2)
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    moved = run_cycles(rc, PIPE, 8)
    flow = moved >= 1 and count_items(rc, SRC) == {} and count_items(rc, DST) == {"minecraft:iron_ingot": 4}
    check("H7-F3 cofre: sin puerto no hay conexion ni flujo (v0.8.4); Shift+clic derecho con el Puerto en la cara este del cofre instala el puerto en la cara oeste (opuesta) de la tuberia adyacente, consume 1 y no toca el cofre; repetir no consume; el flujo real funciona",
          v084 and installed and not_consumed_again and flow,
          f"v084={v084} installed={installed}/{port_bytes(rc, PIPE)}/{port_count(rc)} again={not_consumed_again} flow={flow}/{moved}")


def test_barrel_and_no_targets(rc, bot, check):
    # Barril como inventario generico.
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:gold_line_pipe")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_port(rc, bot, 1)
    bot.cmd(f"REMOVE {pos(SRC)} {EAST}")
    time.sleep(0.35)
    bot.cmd("CLOSE")
    barrel_ok = (port_bytes(rc, PIPE) == ["0b", "0b", "0b", "0b", "1b", "0b"]
                 and port_count(rc) == 0
                 and block_is(rc, PIPE, "gold_line_pipe", "west=true"))
    # Sin tuberia adyacente (H8-F5): el puerto queda listo en un bloque suelto.
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_port(rc, bot, 1)
    bot.cmd(f"REMOVE {pos(SRC)} {EAST}")
    time.sleep(0.3)
    bot.cmd("CLOSE")
    no_pipe_ok = (port_count(rc) == 0
                  and command_ok(rc, f"execute if block {pos(PIPE)} linepipes:loose_attachment"))
    # Bloque adyacente que no es tuberia (piedra): no consume.
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"setblock {pos(PIPE)} minecraft:stone")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_port(rc, bot, 1)
    bot.cmd(f"REMOVE {pos(SRC)} {EAST}")
    time.sleep(0.3)
    bot.cmd("CLOSE")
    stone_ok = (port_count(rc) == 1
                and command_ok(rc, f"execute if block {pos(PIPE)} minecraft:stone"))
    check("H7-F3 barril y fallos: Shift+clic con Puerto sobre un barril instala en la tuberia adyacente; sin tuberia al lado (H8-F5) queda un puerto suelto listo y con piedra no consume ni modifica nada",
          barrel_ok and no_pipe_ok and stone_ok,
          f"barrel={barrel_ok} nopipe={no_pipe_ok}/{port_count(rc)} stone={stone_ok}")


def test_liquid_and_wrong_combinations(rc, bot, check):
    # Tanque (FLUID_HANDLER) + tuberia de liquidos.
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:liquid_line_pipe")
    rc.cmd(f"setblock {pos(DST)} linepipes:test_tank")
    time.sleep(0.2)
    before_mask = liquid_port_mask(rc, PIPE)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_port(rc, bot, 1)
    bot.cmd(f"REMOVE {pos(SRC)} {EAST}")
    time.sleep(0.35)
    bot.cmd("CLOSE")
    liquid_ok = (before_mask == 0 and liquid_port_mask(rc, PIPE) == (1 << 4)
                 and port_count(rc) == 0)
    # Cofre + tuberia de liquidos: sin FLUID_HANDLER no instala ni consume.
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:liquid_line_pipe")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_port(rc, bot, 1)
    bot.cmd(f"REMOVE {pos(SRC)} {EAST}")
    time.sleep(0.3)
    bot.cmd("CLOSE")
    chest_liquid_ok = liquid_port_mask(rc, PIPE) == 0 and port_count(rc) == 1
    # Tanque + tuberia de items: sin ITEM_HANDLER no instala ni consume.
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_port(rc, bot, 1)
    bot.cmd(f"REMOVE {pos(SRC)} {EAST}")
    time.sleep(0.3)
    bot.cmd("CLOSE")
    tank_ok = port_bytes(rc, PIPE) == ["0b"] * 6 and port_count(rc) == 1
    check("H7-F3 liquidos y combinaciones incorrectas: tanque (FLUID_HANDLER) + tuberia de liquidos instala el puerto en la cara opuesta y consume 1; cofre+liquida y tanque+items no instalan ni consumen",
          liquid_ok and chest_liquid_ok and tank_ok,
          f"liquid={liquid_ok}/{before_mask}->{liquid_port_mask(rc, PIPE)}/{port_count(rc)} chestLiquid={chest_liquid_ok} tankItem={tank_ok}")


def test_direct_install_preserved(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
    bot_reset(rc, bot, x=2.5, z=0.5)
    give_port(rc, bot, 1)
    bot.cmd(f"USE {pos(PIPE)} {WEST}")
    time.sleep(0.35)
    bot.cmd("CLOSE")
    ok = (port_bytes(rc, PIPE) == ["0b", "0b", "0b", "0b", "1b", "0b"]
          and port_count(rc) == 0
          and block_is(rc, PIPE, "line_pipe", "west=true"))
    check("H7-F3 instalacion directa conservada: clic derecho normal con el Puerto sobre la tuberia junto al barril instala en esa cara oeste y consume 1",
          ok, f"ports={port_bytes(rc, PIPE)} count={port_count(rc)}")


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
                test_chest_shift_click_and_flow(rc, bot, check)
                test_barrel_and_no_targets(rc, bot, check)
                test_liquid_and_wrong_combinations(rc, bot, check)
                test_direct_install_preserved(rc, bot, check)
            finally:
                bot.close()
        else:
            for name in (
                "H7-F3 cofre: sin puerto no hay conexion ni flujo; Shift+clic con Puerto en cara este del cofre instala en cara oeste de la tuberia y consume; repetir no consume; flujo funciona",
                "H7-F3 barril y fallos: barril instala; sin tuberia o con piedra no consume",
                "H7-F3 liquidos: tanque+liquida instala; cofre+liquida y tanque+items no consumen",
                "H7-F3 instalacion directa conservada sobre la tuberia",
            ):
                check(name, None, "OMITIDA: falta node o mineflayer")
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")
        rc.sock.close()

    print("\n=== RESUMEN H7-F3 ===")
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
