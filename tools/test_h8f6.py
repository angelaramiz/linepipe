"""Pruebas nuevas H8-F6 (correccion de Angel): romper la tuberia deja el puerto/acople.

Cubre:
  1. Estatico: PipeBlock/LiquidPipeBlock.onRemove delegan en LooseAdoption en
     vez de soltar puertos/acoples; el bloque ligero conserva NBT, forma,
     renderer, Jade y llave; al romper el bloque suelto caen items con NBT.
  2. Servidor con bot mineflayer:
     - puerto con filtro: romper la tuberia deja un loose_attachment con su
       tier, modo, flechas y filtros intactos (sin drops sueltos); la tuberia
       nueva lo adopta al colocarse y transfiere respetando el filtro;
     - romper el bloque suelto directamente suelta los items port con NBT;
     - acople de items: romper la tuberia que lo sostiene lo conserva en la
       tuberia vecina y la tuberia nueva vuelve a conectar/transferir;
     - acople de liquidos: misma persistencia en la junta;
     - cliente real mineflayer: romper la tuberia como jugador (supervivencia
       para items y creativo para liquidos) deja el loose_attachment visible en
       el cliente (blockAt con stateId no nulo) sin recargar chunk, ademas de
       conservar su NBT en servidor.

Uso: python tools/test_h8f6.py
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
from test_h8f1 import give, item_count, coupling_bytes, run_force
from test_h8f2 import tank_fill, tank_count, tank_empty, run_force as liquid_force

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
SRC = (0, 100, 0)
PIPE = (1, 100, 0)
DST = (2, 100, 0)
A = (1, 100, 0)
B = (2, 100, 0)
DST3 = (3, 100, 0)
WEST = 4
EAST = 5


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    return command_ok(rc, f"execute if block {pos(p)} {block}{suffix}")


def clean_all(rc):
    clean(rc)
    time.sleep(0.15)
    clean(rc)


def loose_bytes(rc, p, key):
    body = rc.cmd(f"data get block {pos(p)} {key}")
    match = re.search(r"\[B;\s*([^\]]*)\]", body)
    return [int(v) for v in re.findall(r"(-?\d+)[bB]", match.group(1))] if match else []


def item_dump(rc, p, radius=4):
    return rc.cmd(f"execute as @e[type=minecraft:item,x={p[0]},y={p[1]},z={p[2]},distance=..{radius}] run data get entity @s Item")


def static_checks(check):
    problems = []
    lp = read("LinePipes.java")
    pb = read("PipeBlock.java")
    lb = read("LiquidPipeBlock.java")
    for label, src in (("PipeBlock", pb), ("LiquidPipeBlock", lb)):
        for needle in ("LooseAdoption.onPipeRemoved(server", "LooseAdoption.onPipeRemoved"):
            if needle not in src:
                problems.append(f"{label} sin {needle}")
        if "dropFilters(level, pos)" in src or "LinePipes.portItemFor(pipe.portTier(direction))" in src:
            problems.append(f"{label} sigue soltando puertos/filtros al romperse")
    loose = read("LooseAttachmentBlock.java")
    for needle in ("LooseAdoption.stash(server, pos, loose.snapshot())", "LooseAdoption.dropAll",
                   "placeLoose", "canBeReplaced"):
        if needle not in loose:
            problems.append(f"LooseAttachmentBlock sin {needle}")
    adopt = read("LooseAdoption.java")
    for needle in ("onPipeRemoved(ServerLevel", "PORT_TAG", "COUPLING_TAG", "portStackFromLoose",
                   "couplingStackFromLoose", "applyToPipe", "applyToLiquid", "installCoupling",
                   "stash(server, pos, data.snapshot())", "ConcurrentLinkedQueue",
                   "TickEvent.ServerTickEvent", "getTickCount() + 1"):
        if needle not in adopt:
            problems.append(f"LooseAdoption sin {needle}")
    if adopt.count("LooseAttachmentBlock.placeLoose(server, pos, data.snapshot())") > 0:
        problems.append("LooseAdoption.onPipeRemoved sigue colocando el bloque suelto sincronicamente")
    if "getServer().execute(" in adopt:
        problems.append("LooseAdoption sigue usando execute() (inmediato en el hilo del servidor)")
    if "LooseAdoption::onServerTick" not in lp:
        problems.append("LinePipes no registra LooseAdoption::onServerTick")
    loose_block = read("LooseAttachmentBlock.java")
    for needle in ("ClientboundBlockEntityDataPacket.create(loose)", "sendBlockUpdated(pos, old, placed, 3)"):
        if needle not in loose_block:
            problems.append(f"LooseAttachmentBlock sin sincronizacion {needle}")
    be = read("LooseAttachmentBlockEntity.java")
    for needle in ("couplingTiers", "Couplings", "setCoupling", "removeCoupling", "couplingMask"):
        if needle not in be:
            problems.append(f"LooseAttachmentBlockEntity sin {needle}")
    wrench = read("PipeWrenchItem.java")
    for needle in ("useOnLoose", "LooseAdoption.removePort", "LooseAdoption.removeCoupling", "loose.togglePort"):
        if needle not in wrench:
            problems.append(f"PipeWrenchItem sin {needle}")
    check("H8-F6 estatico: al romper la tuberia se conservan puertos/acoples en LooseAttachmentBlock (sin drops directos), con NBT, llave, Jade y caida de items con NBT al romper el bloque suelto",
          not problems, "; ".join(problems[:8]))


def test_port_filters_survive_and_transfer(rc, bot, check):
    clean_all(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    rc.cmd(f"linepipes port {pos(PIPE)} west install iron")
    rc.cmd(f"linepipes port {pos(PIPE)} east install iron")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract add minecraft:iron_ingot")
    time.sleep(0.25)
    before_info = rc.cmd(f"linepipes info {pos(PIPE)}")
    before_ok = ("Puertos: 2" in before_info and "filtroExtraer[blanca 1 sin meta]" in before_info
                 and "modo pull" in before_info and "modo push" in before_info)
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..4]")
    # Romper la tuberia (mismo camino que onRemove de una rotura real).
    rc.cmd(f"setblock {pos(PIPE)} minecraft:air")
    time.sleep(0.35)
    loose = (block_is(rc, PIPE, "linepipes:loose_attachment")
             and not block_is(rc, PIPE, "linepipes:line_pipe")
             and "iron_ingot" not in item_dump(rc, PIPE))
    ports_raw = rc.cmd(f"data get block {pos(PIPE)} Ports")
    filters_raw = rc.cmd(f"data get block {pos(PIPE)} PortFilters")
    loose_data = (loose_bytes(rc, PIPE, "Ports") == [0, 0, 0, 0, 1, 1]
                  and "iron_ingot" in filters_raw and "Whitelist: 1b" in filters_raw)
    jade_w = rc.cmd(f"linepipes jade {pos(PIPE)} 1.05 100.5 0.5 west")
    jade_e = rc.cmd(f"linepipes jade {pos(PIPE)} 1.95 100.5 0.5 east")
    jade_ok = ("Iron Port (Tier 2)" in jade_w and "Filters: 1/6 · whitelist · Iron Ingot" in jade_w
               and "loose port (no pipe)" in jade_w and "▼ Insertion" in jade_e)
    # Colocar tuberia nueva: adopta ambos puertos y conserva filtros/modos.
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
    time.sleep(0.45)
    adopted = (block_is(rc, PIPE, "linepipes:line_pipe")
               and not block_is(rc, PIPE, "linepipes:loose_attachment")
               and port_bytes(rc, PIPE) == ["0b", "0b", "0b", "0b", "1b", "1b"])
    after_filters = rc.cmd(f"data get block {pos(PIPE)} PortFilters")
    after_info = rc.cmd(f"linepipes info {pos(PIPE)}")
    adopted_data = ("iron_ingot" in after_filters and "filtroExtraer[blanca 1 sin meta]" in after_info
                    and "modo pull" in after_info and "modo push" in after_info)
    # Flujo real respetando el filtro (solo hierro; el oro queda en la fuente).
    fill(rc, SRC, "minecraft:iron_ingot", 2, 1)
    fill(rc, SRC, "minecraft:gold_ingot", 2, 1, start=1)
    time.sleep(0.2)
    moved = 0
    for _ in range(8):
        m = moved_in_run(rc, PIPE)
        if m > 0:
            moved += m
    src = count_items(rc, SRC)
    dst = count_items(rc, DST)
    flow = (moved >= 1 and dst.get("minecraft:iron_ingot", 0) >= 1
            and dst.get("minecraft:gold_ingot", 0) == 0
            and src.get("minecraft:gold_ingot", 0) == 2)
    # Romper de nuevo la tuberia y luego el bloque suelto: caen items port con NBT.
    rc.cmd(f"setblock {pos(PIPE)} minecraft:air")
    time.sleep(0.3)
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..4]")
    rc.cmd(f"setblock {pos(PIPE)} minecraft:air")
    time.sleep(0.3)
    dropped = item_dump(rc, PIPE)
    drop_ok = (dropped.count("linepipes:iron_port") == 2
               and dropped.count("LoosePort") >= 2
               and "iron_ingot" in dropped)
    check("H8-F6 puerto: romper la tuberia deja bloque suelto con puertos oeste/este, tier, modos, filtro de hierro y sin drops; Jade muestra el puerto y pie suelto; la tuberia nueva lo adopta, conserva el filtro y solo transfiere hierro; romper el bloque suelto suelta 2 puertos con NBT",
          before_ok and loose and loose_data and jade_ok and adopted and adopted_data and flow and drop_ok,
          f"before={before_ok} loose={loose} data={loose_data} jade={jade_ok} adopted={adopted}/{port_bytes(rc, PIPE)} adoptData={adopted_data} flow={flow}/{moved}/{dst} drops={drop_ok}/{dropped[:400]!r} jadeW={jade_w!r} jadeE={jade_e!r}")


def test_coupling_survives_pipe_break(rc, bot, check):
    clean_all(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(A)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(B)} linepipes:gold_line_pipe_4x")
    rc.cmd(f"setblock {pos(DST3)} minecraft:barrel")
    for p in (A, B):
        rc.cmd(f"linepipes arrow {pos(p)} west in")
        rc.cmd(f"linepipes arrow {pos(p)} east out")
    rc.cmd(f"linepipes port {pos(A)} west install netherite")
    rc.cmd(f"linepipes port {pos(B)} east install netherite")
    time.sleep(0.2)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:item_coupling_t2", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.35)
    bot.cmd("CLOSE")
    c_a = coupling_bytes(rc, A)
    c_b = coupling_bytes(rc, B)
    installed = c_a[EAST] == 2 or c_b[WEST] == 2
    holder = A if c_a[EAST] == 2 else B
    other = B if holder == A else A
    holder_face = EAST if holder == A else WEST
    other_face = WEST if holder == A else EAST
    hi = rc.cmd(f"linepipes info {pos(A)}")
    info_before = "Acople item T2" in hi and "Red de 2 tubos" in hi
    # Romper la tuberia que sostiene el acople: no debe caer item ni perderse.
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..5]")
    rc.cmd(f"setblock {pos(holder)} minecraft:air")
    time.sleep(0.4)
    other_c = coupling_bytes(rc, other)
    transferred = other_c[other_face] == 2
    # El soporte de la tuberia rota conserva el puerto que tuviera (aqui el
    # puerto oeste de la fuente); el acople ya vive en la tuberia vecina.
    holder_had_port = port_bytes(rc, holder)[WEST] == "1b"
    loose_ok = (block_is(rc, holder, "linepipes:loose_attachment")
                if holder_had_port else not block_is(rc, holder, "linepipes:loose_attachment"))
    no_drop = "item_coupling_t2" not in item_dump(rc, holder, radius=5)
    # La tuberia nueva ocupa el hueco y el acople sigue conectando la red.
    new_block = "linepipes:line_pipe" if holder == A else "linepipes:gold_line_pipe_4x"
    rc.cmd(f"setblock {pos(holder)} {new_block}")
    time.sleep(0.45)
    hi2 = rc.cmd(f"linepipes info {pos(A)}")
    reconnect = ("Red de 2 tubos" in hi2 and "Acople item T2" in hi2
                 and (("copper 1x <-> gold 4x" in hi2) or ("gold 4x <-> copper 1x" in hi2)))
    fill(rc, SRC, "minecraft:iron_ingot", 8, 1)
    time.sleep(0.15)
    moved = 0
    for _ in range(8):
        m = moved_in_run(rc, A)
        if m > 0:
            moved += m
    flow = moved >= 1 and count_items(rc, DST3).get("minecraft:iron_ingot", 0) >= 1
    check("H8-F6 acople items: romper la tuberia que sostiene el acople T2 no lo suelta: queda en la tuberia vecina, la tuberia nueva lo reconecta (Red de 2 tubos, Acople item T2) y transfiere",
          installed and info_before and transferred and loose_ok and no_drop and reconnect and flow,
          f"installed={installed}/{c_a}/{c_b} holder={holder} other={other} transferred={transferred}/{other_c} looseok={loose_ok} nodrop={no_drop} reconnect={reconnect} flow={flow}/{moved}/{count_items(rc, DST3)} info={hi2[:220]!r}")


def test_liquid_coupling_survives_pipe_break(rc, bot, check):
    clean_all(rc)
    rc.cmd(f"setblock {pos(SRC)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(A)} linepipes:liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos(B)} linepipes:iron_liquid_line_pipe")
    rc.cmd(f"setblock {pos(DST3)} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(A)} west install netherite")
    rc.cmd(f"linepipes port {pos(B)} east install netherite")
    time.sleep(0.2)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:liquid_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.35)
    bot.cmd("CLOSE")
    c_a = coupling_bytes(rc, A)
    c_b = coupling_bytes(rc, B)
    installed = c_a[EAST] == 1 or c_b[WEST] == 1
    holder = A if c_a[EAST] == 1 else B
    other = B if holder == A else A
    other_face = WEST if holder == A else EAST
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..5]")
    rc.cmd(f"setblock {pos(holder)} minecraft:air")
    time.sleep(0.4)
    other_c = coupling_bytes(rc, other)
    transferred = other_c[other_face] == 1
    no_drop = "liquid_coupling_t1" not in item_dump(rc, holder, radius=5)
    new_block = "linepipes:liquid_line_pipe_2x" if holder == A else "linepipes:iron_liquid_line_pipe"
    rc.cmd(f"setblock {pos(holder)} {new_block}")
    time.sleep(0.45)
    for p in (A, B):
        rc.cmd(f"linepipes arrow {pos(p)} west in")
        rc.cmd(f"linepipes arrow {pos(p)} east out")
    time.sleep(0.2)
    info = rc.cmd(f"linepipes info {pos(A)}")
    reconnect = ("Red de liquidos de 2 tubos" in info and "Acople liquido T1" in info
                 and "canales abiertos 1/2" in info)
    tank_fill(rc, SRC, "minecraft:water", 2000)
    tank_empty(rc, DST3)
    time.sleep(0.15)
    moved = liquid_force(rc, A)
    flow = moved >= 250 and tank_count(rc, DST3, "minecraft:water") >= 250
    check("H8-F6 acople liquidos: romper la tuberia que sostiene el acople T1 lo mantiene en la vecina, la tuberia nueva reconecta la red de 2 tubos con canales abiertos 1/2 y transfiere agua",
          installed and transferred and no_drop and reconnect and flow,
          f"installed={installed}/{c_a}/{c_b} holder={holder} transferred={transferred}/{other_c} nodrop={no_drop} reconnect={reconnect} flow={flow}/{moved}/{tank_count(rc, DST3, 'minecraft:water')} info={info[:260]!r}")


def test_client_real_block_after_player_break(rc, bot, check):
    # H8-F6: rotura real como jugador; el cliente mineflayer debe ver el bloque
    # suelto en blockAt al instante (sin recargar chunk ni consultar RCON).
    clean_all(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    rc.cmd(f"linepipes port {pos(PIPE)} west install iron")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract add minecraft:iron_ingot")
    time.sleep(0.25)
    bot_reset(rc, bot, x=3.5, z=0.5)
    rc.cmd(f"gamemode survival {BOT_NAME}")
    time.sleep(0.2)
    dig = bot.cmd(f"DIG {PIPE[0]} {PIPE[1]} {PIPE[2]} survival")
    seen = bot.cmd(f"BLOCK {PIPE[0]} {PIPE[1]} {PIPE[2]}")
    item_id = seen.get("stateId")
    item_visible = (dig.get("ok") and dig.get("initialId") not in (None, 0)
                    and item_id not in (None, 0) and item_id != dig.get("initialId"))
    item_server = (block_is(rc, PIPE, "linepipes:loose_attachment")
                   and loose_bytes(rc, PIPE, "Ports") == [0, 0, 0, 0, 1, 0]
                   and "iron_ingot" in rc.cmd(f"data get block {pos(PIPE)} PortFilters")
                   and "linepipes:iron_port" not in item_dump(rc, PIPE))
    rc.cmd(f"gamemode survival {BOT_NAME}")
    # Liquidos: misma comprobacion rompiendo en creativo (onRemove de LiquidPipeBlock).
    clean_all(rc)
    rc.cmd(f"setblock {pos(SRC)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:liquid_line_pipe_2x")
    rc.cmd(f"linepipes port {pos(PIPE)} west install netherite")
    time.sleep(0.25)
    bot_reset(rc, bot, x=3.5, z=0.5)
    rc.cmd(f"gamemode creative {BOT_NAME}")
    time.sleep(0.2)
    dig_l = bot.cmd(f"DIG {PIPE[0]} {PIPE[1]} {PIPE[2]} creative")
    seen_l = bot.cmd(f"BLOCK {PIPE[0]} {PIPE[1]} {PIPE[2]}")
    liquid_id = seen_l.get("stateId")
    liquid_visible = (dig_l.get("ok") and dig_l.get("initialId") not in (None, 0)
                      and liquid_id not in (None, 0) and liquid_id != dig_l.get("initialId"))
    liquid_server = (block_is(rc, PIPE, "linepipes:loose_attachment")
                     and loose_bytes(rc, PIPE, "Ports") == [0, 0, 0, 0, 1, 0]
                     and "linepipes:netherite_port" not in item_dump(rc, PIPE))
    rc.cmd(f"gamemode survival {BOT_NAME}")
    check("H8-F6 cliente real: romper como jugador (items en supervivencia y liquidos en creativo) deja visible el loose_attachment en mineflayer blockAt sin recargar chunk tras el tick diferido (stateId no nulo y distinto del tubo) y el servidor conserva puerto/filtro sin duplicar items",
          item_visible and item_server and liquid_visible and liquid_server,
          f"item_dig={dig} item_seen={seen} item_server={item_server}; liquid_dig={dig_l} liquid_seen={seen_l} liquid_server={liquid_server}")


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
                test_port_filters_survive_and_transfer(rc, bot, check)
                test_coupling_survives_pipe_break(rc, bot, check)
                test_liquid_coupling_survives_pipe_break(rc, bot, check)
                test_client_real_block_after_player_break(rc, bot, check)
            finally:
                bot.close()
        else:
            check("H8-F6 servidor", None, "OMITIDA: falta node o mineflayer")
    finally:
        clean_all(rc)
        rc.sock.close()

    print("\n=== RESUMEN H8-F6 ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note[:1600]}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
