"""v1.2.8 parte 2 punto 2: romper el puerto no rompe la tuberia.

Clic izquierdo real (bot mineflayer) sobre el collar del puerto:
  - quita solo ese puerto y devuelve su item (al suelo o al inventario);
  - la tuberia sigue siendo la misma y el otro puerto queda intacto;
  - romper despues la tuberia deja el puerto restante como bloque suelto;
  - aplica tambien a tuberias de liquidos (puerto junto al tanque).
"""

import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon  # noqa: E402
from test_v050 import (PortBot, bot_available, bot_reset, drops, player_items,  # noqa: E402
                       port_bytes, pos)

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ARENA = "fill -2 98 -3 4 103 3 minecraft:air"


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def clean(rc):
    for _ in range(3):
        rc.cmd(ARENA)
        rc.cmd(ARENA + " replace linepipes:loose_attachment")
        rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..16]")
        time.sleep(0.15)


def block_is(rc, p, block):
    reply = rc.cmd(f"execute if block {pos(p)} {block}").lower()
    return "passed" in reply and "failed" not in reply


def test_static(check):
    problems = []
    for name in ("PortBreak.java", "PortBreakClient.java", "LinePipesNetwork.java"):
        if not os.path.isfile(os.path.join(JAVA_DIR, name)):
            problems.append(f"falta {name}")
    lp = read("LinePipes.java")
    if "PortBreak::onLeftClick" not in lp or "LinePipesNetwork.register()" not in lp:
        problems.append("LinePipes sin listener PortBreak o canal de red")
    pb = read("PortBreak.java")
    for needle in ("LeftClickBlock", "hit.isPort()", "uninstallPort", "LiquidPipeBlockEntity",
                   "handleClientRequest", "SUPPRESS"):
        if needle not in pb:
            problems.append(f"PortBreak sin {needle}")
    pbc = read("PortBreakClient.java")
    if "LinePipesNetwork.sendBreakPort" not in pbc or "event.setCanceled(true)" not in pbc:
        problems.append("PortBreakClient no cancela el minado local y pide quitar el puerto al servidor")
    check("v1.2.8-2 romper puerto estatico: PortBreak escucha LeftClickBlock, valida hit.isPort() y desinstala en PipeBlockEntity y LiquidPipeBlockEntity",
          not problems, "; ".join(problems))


def test_item_port_break(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:chest")
    rc.cmd(f"setblock {pos((2, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install iron")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} east install gold")
    time.sleep(0.25)
    # El cofre tapa la cara oeste; se retira para apuntar al collar desde fuera.
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:air")
    time.sleep(0.2)
    bot = PortBot()
    try:
        bot_reset(rc, bot, x=-0.5, z=0.5)
        rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..8]")
        bot.cmd("LEFT_AT 1 100 0 0.08 0.5 0.5")
        time.sleep(0.45)
        stays = block_is(rc, (1, 100, 0), "linepipes:line_pipe")
        after = port_bytes(rc, (1, 100, 0))
        dropped = drops(rc, (1, 100, 0), radius=6)
        inv = player_items(rc)
        iron_ok = dropped.get("linepipes:iron_port", 0) + inv.get("linepipes:iron_port", 0) == 1
        gold_ok = (dropped.get("linepipes:gold_port", 0) == 0
                   and inv.get("linepipes:gold_port", 0) == 0)
        ok = stays and after[4] == "0b" and after[5] == "1b" and iron_ok and gold_ok
        check("Punto 2 items: clic izquierdo real en el collar del puerto oeste lo desinstala y devuelve su item; la tuberia sigue, el puerto este intacto",
              ok, f"stays={stays} ports={after} drops={dropped} inv={inv}")
    finally:
        bot.close()
    # Romper la tuberia restante conserva el puerto este como bloque suelto.
    rc.cmd(f"setblock {pos((1, 100, 0))} minecraft:air")
    time.sleep(0.5)
    loose = block_is(rc, (1, 100, 0), "linepipes:loose_attachment")
    loose_ports = port_bytes(rc, (1, 100, 0))
    check("Punto 2 transicion: romper la tuberia ya sin el puerto oeste deja el puerto este como loose_attachment (H8-F6)",
          loose and loose_ports[4] == "0b" and loose_ports[5] == "1b",
          f"loose={loose} ports={loose_ports}")


def test_liquid_port_break(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} linepipes:test_tank")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:liquid_line_pipe_2x")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install netherite")
    time.sleep(0.25)
    # El tanque se conserva; se apunta desde el norte al costado del collar
    # oeste (con suelo para que el bot no caiga mientras apunta).
    rc.cmd("fill 1 99 -2 1 99 -1 minecraft:stone")
    bot = PortBot()
    try:
        bot_reset(rc, bot, x=1.5, z=-1.2)
        rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..8]")
        bot.cmd("LEFT_AT 1 100 0 0.094 0.5 0.30")
        time.sleep(0.45)
        stays = block_is(rc, (1, 100, 0), "linepipes:liquid_line_pipe_2x")
        after = port_bytes(rc, (1, 100, 0))
        dropped = drops(rc, (1, 100, 0), radius=6)
        inv = player_items(rc)
        count = dropped.get("linepipes:netherite_port", 0) + inv.get("linepipes:netherite_port", 0)
        ok = stays and after[4] == "0b" and count == 1
        check("Punto 2 liquidos: clic izquierdo real en el puerto oeste de una tuberia de liquidos lo desinstala y devuelve su item; la tuberia 2x y el tanque siguen",
              ok, f"stays={stays} ports={after} drops={dropped} inv={inv}")
    finally:
        bot.close()


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static(check)
    if bot_available():
        rc = Rcon()
        try:
            test_item_port_break(rc, check)
            test_liquid_port_break(rc, check)
        finally:
            clean(rc)
            rc.sock.close()
    else:
        check("Punto 2 bot", None, "OMITIDA: falta mineflayer")

    print("\n=== RESUMEN v1.2.8 romper puerto ===")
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
