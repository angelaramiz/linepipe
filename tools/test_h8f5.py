"""Pruebas nuevas H8-F5: Shift+clic en la cara de cofre/tanque con puerto.

Cubre:
  1. Estatico: LooseAttachmentBlock/Entity registrados, render por codigo,
     PortItem crea el bloque suelto cuando no hay tuberia y aplica NBT,
     PipeDisplayData/Jade/llave reconocen el bloque suelto, check_models.
  2. Servidor con bot mineflayer:
     - con tuberia adyacente: Shift+clic derecho con puerto sobre la cara del
       cofre lo instala en la cara de la tuberia que da al cofre;
     - sin tuberia: queda un bloque suelto en la posicion de la tuberia, en la
       cara del cofre, conserva tier/modo y lo adopta la tuberia nueva;
     - repetir con otro puerto sobre la misma cara no consume;
     - tanque + puerto: mismo comportamiento en liquidos;
     - la tuberia que adopta el puerto reconoce el modo y transfiere.

Uso: python tools/test_h8f5.py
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
from test_h8f1 import give, item_count
from test_h8f2 import tank_fill, tank_count, tank_empty, run_force as liquid_force

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
SRC = (0, 100, 0)
PIPE = (1, 100, 0)
DST = (2, 100, 0)
WEST = 4


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    return command_ok(rc, f"execute if block {pos(p)} {block}{suffix}")


def data_line(rc, p, key):
    return rc.cmd(f"data get block {pos(p)} {key}")


def loose_bytes(rc, p, key):
    body = data_line(rc, p, key)
    match = re.search(r"\[B;\s*([^\]]*)\]", body)
    if not match:
        return []
    return [int(v) for v in re.findall(r"(-?\d+)[bB]", match.group(1))]


def static_checks(check):
    problems = []
    lp = read("LinePipes.java")
    for needle in ('"loose_attachment"', "new LooseAttachmentBlock(", "LOOSE_ATTACHMENT_ENTITY"):
        if needle not in lp:
            problems.append(f"LinePipes sin {needle}")
    port = read("PortItem.java")
    for needle in ("linepipes.message.port_left_for_pipe", "LinePipes.LOOSE_ATTACHMENT",
                   "setPort(face, tier, PortMode.PULL, FlowArrow.IN", "LooseAdoption.applyPortTag"):
        if needle not in port:
            problems.append(f"PortItem sin {needle}")
    loose = read("LooseAttachmentBlock.java")
    for needle in ("canBeReplaced", "placeLoose", "playerWillDestroy", "LooseAdoption.stash",
                   "LooseAdoption.dropAll", "shapeAt"):
        if needle not in loose:
            problems.append(f"LooseAttachmentBlock sin {needle}")
    be = read("LooseAttachmentBlockEntity.java")
    for needle in ("portMask()", "setPort(", "removePort(", "PortFilters", "FluidPortFilters",
                   "getUpdateTag()", "getUpdatePacket()", "hitAt(", "shape()"):
        if needle not in be:
            problems.append(f"LooseAttachmentBlockEntity sin {needle}")
    setup = read("ClientSetup.java")
    if "LooseAttachmentRenderer::new" not in setup:
        problems.append("ClientSetup sin renderer de bloque suelto")
    jade = read("PipeJadeProvider.java")
    for needle in ("LooseAttachmentBlockEntity", "buildLoosePort(", "buildLooseCoupling("):
        if needle not in jade:
            problems.append(f"PipeJadeProvider sin {needle}")
    plugin = read("JadePlugin.java")
    for needle in ("LooseAttachmentBlock.class", "LooseAttachmentBlockEntity.class"):
        if needle not in plugin:
            problems.append(f"JadePlugin sin {needle}")
    wrench = read("PipeWrenchItem.java")
    if "useOnLoose(" not in wrench or "loose.togglePort(" not in wrench:
        problems.append("PipeWrenchItem sin manejo de bloque suelto")
    for lang in ("en_us", "es_es", "es_mx"):
        import json
        data = json.loads(open(os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "lang", lang + ".json"), encoding="utf-8").read())
        for key in ("block.linepipes.loose_attachment", "linepipes.message.port_left_for_pipe",
                    "linepipes.jade.port.footer.loose"):
            if not str(data.get(key, "")).strip():
                problems.append(f"{lang}: falta {key}")
    check("H8-F5 estatico: bloque/BlockEntity ligero loose_attachment registrado con renderer y Jade, PortItem crea el puerto suelto cuando no hay tuberia y aplica NBT, llave y formas lo reconocen y claves en 3 idiomas",
          not problems, "; ".join(problems[:8]))


def test_item_chest_with_pipe(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    time.sleep(0.2)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:iron_port", 1)
    bot.cmd(f"REMOVE {pos(SRC)} 5")
    time.sleep(0.35)
    bot.cmd("CLOSE")
    installed = (port_bytes(rc, PIPE)[WEST] == "1b"
                 and drift_tier(rc) == [0, 0, 0, 0, 1, 0]
                 and item_count(rc, "linepipes:iron_port") == 0)
    rc.cmd(f"linepipes port {pos(PIPE)} east install iron")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    time.sleep(0.2)
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.2)
    moved = sum(max(0, moved_in_run(rc, PIPE)) for _ in range(6))
    delivered = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    remaining = count_items(rc, SRC).get("minecraft:iron_ingot", 0)
    # El tick natural puede despachar antes de los ciclos forzados; se valida
    # el resultado final, no que todos los items pasen por `run`.
    flow = delivered == 4 and remaining == 0
    check("H8-F5 cofre con tuberia: Shift+clic con puerto de hierro en la cara este del cofre instala el puerto en la cara oeste de la tuberia adyacente, conserva tier/consumo y transfiere",
          installed and flow, f"installed={installed}/{port_bytes(rc, PIPE)} tier={drift_tier(rc)} moved={moved} dst={delivered} src={remaining}")


def drift_tier(rc):
    body = rc.cmd(f"data get block {pos(PIPE)} PortTiers")
    match = re.search(r"\[B;\s*([^\]]*)\]", body)
    return [int(v) for v in re.findall(r"(-?\d+)[bB]", match.group(1))] if match else []


def test_item_chest_without_pipe_adopts(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    time.sleep(0.2)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:gold_port", 1)
    bot.cmd(f"REMOVE {pos(SRC)} 5")
    time.sleep(0.35)
    bot.cmd("CLOSE")
    loose_ok = (item_count(rc, "linepipes:gold_port") == 0
                and block_is(rc, PIPE, "linepipes:loose_attachment")
                and loose_bytes(rc, PIPE, "Ports") == [0, 0, 0, 0, 1, 0]
                and loose_bytes(rc, PIPE, "PortTiers") == [0, 0, 0, 0, 2, 0]
                and loose_bytes(rc, PIPE, "PortModes") == [0, 0, 0, 0, 1, 0]
                and data_line(rc, PIPE, "Liquid").strip().endswith("0b"))
    jade = rc.cmd(f"linepipes jade {pos(PIPE)} 1.05 100.5 0.5 west")
    jade_ok = ("Gold Port (Tier 3)" in jade and "Filters: 0/9 · no filters" in jade
               and "loose port (no pipe)" in jade and "Effective limit: 16 items/cycle" in jade)
    # Repetir con otro puerto sobre la misma cara no consume.
    give(rc, bot, "linepipes:port", 1)
    bot.cmd(f"REMOVE {pos(SRC)} 5")
    time.sleep(0.3)
    bot.cmd("CLOSE")
    repeat_ok = item_count(rc, "linepipes:port") == 1 and block_is(rc, PIPE, "linepipes:loose_attachment")
    # Colocar la tuberia nueva: la adopta sin reinstalar.
    rc.cmd(f"setblock {pos(PIPE)} linepipes:iron_line_pipe")
    time.sleep(0.5)
    adopted = (not block_is(rc, PIPE, "linepipes:loose_attachment")
               and block_is(rc, PIPE, "linepipes:iron_line_pipe")
               and port_bytes(rc, PIPE)[WEST] == "1b"
               and drift_tier(rc) == [0, 0, 0, 0, 2, 0])
    jade2 = rc.cmd(f"linepipes jade {pos(PIPE)} 1.05 100.5 0.5 west")
    adopted_jade = ("Gold Port (Tier 3)" in jade2 and "in Iron Pipe (1x)" in jade2
                    and "Effective limit: 4 items/cycle" in jade2)
    # Flujo real con el puerto adoptado + salida al barril.
    rc.cmd(f"linepipes port {pos(PIPE)} east install iron")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    time.sleep(0.2)
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.2)
    moved = sum(max(0, moved_in_run(rc, PIPE)) for _ in range(8))
    delivered = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    remaining = count_items(rc, SRC).get("minecraft:iron_ingot", 0)
    flow = delivered == 4 and remaining == 0
    check("H8-F5 cofre sin tuberia: Shift+clic con puerto de oro crea el bloque suelto en la posicion de la tuberia (tier/modo, 0/9 filtros, limite 16), repetir no consume, la tuberia nueva lo adopta al colocarse con limite efectivo 4 y transfiere",
          loose_ok and jade_ok and repeat_ok and adopted and adopted_jade and flow,
          f"loose={loose_ok} jade={jade_ok} repeat={repeat_ok} adopted={adopted} adoptedJade={adopted_jade} flow={flow}/{moved} dst={delivered} src={remaining} jade={jade!r} jade2={jade2!r}")


def test_tank_liquid_without_pipe(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(DST)} linepipes:test_tank")
    time.sleep(0.2)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:gold_port", 1)
    bot.cmd(f"REMOVE {pos(SRC)} 5")
    time.sleep(0.35)
    bot.cmd("CLOSE")
    loose_ok = (item_count(rc, "linepipes:gold_port") == 0
                and block_is(rc, PIPE, "linepipes:loose_attachment")
                and data_line(rc, PIPE, "Liquid").strip().endswith("1b")
                and "liquid" in data_line(rc, PIPE, "Kind")
                and loose_bytes(rc, PIPE, "PortTiers") == [0, 0, 0, 0, 2, 0])
    jade = rc.cmd(f"linepipes jade {pos(PIPE)} 1.05 100.5 0.5 west")
    jade_ok = ("Gold Port (Tier 3)" in jade and "Assigned channel: 1" in jade
               and "Effective limit: 1000 mB/cycle" in jade
               and "loose port (no pipe)" in jade)
    rc.cmd(f"setblock {pos(PIPE)} linepipes:liquid_line_pipe")
    time.sleep(0.5)
    adopted = (not block_is(rc, PIPE, "linepipes:loose_attachment")
               and block_is(rc, PIPE, "linepipes:liquid_line_pipe")
               and port_bytes(rc, PIPE)[WEST] == "1b"
               and loose_bytes(rc, PIPE, "PortTiers") == [0, 0, 0, 0, 2, 0])
    jade2 = rc.cmd(f"linepipes jade {pos(PIPE)} 1.05 100.5 0.5 west")
    adopted_jade = ("Gold Port (Tier 3)" in jade2 and "Assigned channel: 1" in jade2
                    and "in Copper Liquid Pipe (1x)" in jade2)
    rc.cmd(f"linepipes port {pos(PIPE)} east install iron")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    tank_fill(rc, SRC, "minecraft:water", 2000)
    tank_empty(rc, DST)
    time.sleep(0.1)
    moved = liquid_force(rc, PIPE)
    dst_water = tank_count(rc, DST, "minecraft:water")
    src_water = tank_count(rc, SRC, "minecraft:water")
    flow = dst_water >= 250 and src_water < 2000
    check("H8-F5 tanque sin tuberia: Shift+clic con puerto en la cara del tanque crea bloque suelto liquido (canal 1, 1000 mB/ciclo), la tuberia de liquidos nueva lo adopta y transfiere agua",
          loose_ok and jade_ok and adopted and adopted_jade and flow,
          f"loose={loose_ok} jade={jade_ok} adopted={adopted} adoptedJade={adopted_jade} flow={flow}/{moved}/dst={dst_water}/src={src_water} jade={jade!r} jade2={jade2!r}")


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
                test_item_chest_with_pipe(rc, bot, check)
                test_item_chest_without_pipe_adopts(rc, bot, check)
                test_tank_liquid_without_pipe(rc, bot, check)
            finally:
                bot.close()
        else:
            check("H8-F5 servidor", None, "OMITIDA: falta node o mineflayer")
    finally:
        clean(rc)
        rc.sock.close()

    print("\n=== RESUMEN H8-F5 ===")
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
