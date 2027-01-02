"""H10-F5 (H9-F5): puerto solicitante para mantener existencias.

Cubre:
- Estatico: RequesterConfig en NBT Requesters, comando /linepipes requester,
  PipeTransit.requesterRoom/sinkRoom aplicado en bestDownstreamSink,
  collectExitCandidates, extractFromPort, applyHigherPriorityClaims,
  isSinkPort y reachable; linea de Jade del solicitante.
- Integracion: trae de la red solo lo que falta hasta N=5 y se detiene;
  al bajar de N vuelve a pedir; no pide ni acepta otros items; con cofre
  lleno no pierde ni duplica; con red insuficiente entrega lo disponible sin
  duplicar; al apagarlo deja de pedir; persiste al recargar el chunk.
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
FAR_DEST = (3205, 100, 3204)
FAR_SRC = (3203, 100, 3204)
FAR_CHUNK = "3200 3200"


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def wait_count(rc, p, item, expected, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if count_items(rc, p).get(item, 0) == expected:
            return True
        time.sleep(0.12)
    return count_items(rc, p).get(item, 0) == expected


def static_checks(check):
    problems = []
    cfg = read("RequesterConfig.java")
    for needle in ("boolean enabled", "String itemId", "int target", "MAX_TARGET",
                   "matches(ItemStack", "countIn(", "save()", "load(CompoundTag"):
        if needle not in cfg:
            problems.append(f"RequesterConfig sin {needle}")
    pip = read("PipeBlockEntity.java")
    for needle in ("RequesterConfig[] requesters", 'tag.put("Requesters"',
                   'tag.getCompound("Requesters")', "requester(Direction"):
        if needle not in pip:
            problems.append(f"PipeBlockEntity sin {needle}")
    transit = read("PipeTransit.java")
    for needle in ("static int requesterRoom(", "static int sinkRoom(",
                   "requesterRoom(level, pos, face, stack, TransitPromises.reservations(level, pos),",
                   "requester.matches(stack)", "requester.target() - have - incoming",
                   "int room = sinkRoom(sink.level()", "if (sinkRoom(curLevel, curPos, face",
                   "if (sinkRoom(level, pos, face"):
        if needle not in transit:
            problems.append(f"PipeTransit sin {needle}")
    cmd = read("LinePipesCommand.java")
    for needle in ('literal("requester")', "requesterSet", "requesterOff", "requesterInfo",
                   "RequesterConfig.MAX_TARGET"):
        if needle not in cmd:
            problems.append(f"Command sin {needle}")
    data = read("PipeDisplayData.java")
    for needle in ("PORT_REQUESTER_ITEM", "PORT_REQUESTER_COUNT", "linepipes.jade.port.requester"):
        if needle not in data:
            problems.append(f"PipeDisplayData sin {needle}")
    check("H10-F5 estatico: RequesterConfig persistente, limite exacto en PipeTransit y comando/Jade",
          not problems, "; ".join(problems[:8]))


def setup(rc):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 20 104 20 minecraft:air")
    src, pipe, dst = (10, 100, 10), (11, 100, 10), (12, 100, 10)
    rc.cmd(f"setblock {pos(src)} minecraft:barrel")
    rc.cmd(f"setblock {pos(pipe)} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos(dst)} minecraft:barrel")
    time.sleep(0.12)
    rc.cmd(f"linepipes port {pos(pipe)} west install iron")
    rc.cmd(f"linepipes port {pos(pipe)} east install iron")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    time.sleep(0.12)
    return src, pipe, dst


def test_requester_exact_and_resume(rc, check):
    src, pipe, dst = setup(rc)
    rc.cmd(f"linepipes requester {pos(pipe)} east minecraft:iron_ingot 5")
    info = rc.cmd(f"linepipes requester {pos(pipe)} east info")
    fill(rc, src, "minecraft:iron_ingot", 20, 1)
    filled = wait_count(rc, dst, "minecraft:iron_ingot", 5, 5.0)
    left = count_items(rc, src).get("minecraft:iron_ingot", 0)
    time.sleep(1.2)
    stops = count_items(rc, dst).get("minecraft:iron_ingot", 0) == 5 and \
        count_items(rc, src).get("minecraft:iron_ingot", 0) == left == 15
    # Bajar existencias: retira 2 y debe traer exactamente 2 mas.
    rc.cmd(f"item replace block 12 100 10 container.0 with minecraft:iron_ingot 3")
    refill = wait_count(rc, dst, "minecraft:iron_ingot", 5, 5.0)
    left2 = count_items(rc, src).get("minecraft:iron_ingot", 0)
    check("H10-F5 trae solo lo que falta hasta N=5, se detiene y al bajar vuelve a pedir exactamente lo faltante",
          "iron_ingot" in info and "x5" in info and filled and stops and refill and left2 == 13,
          f"info={info[:100]} filled={filled} left={left} stops={stops} refill={refill} left2={left2}")

    # No acepta ni pide otros items: oro en la fuente no debe llegar al destino.
    fill(rc, src, "minecraft:gold_ingot", 20, 1, start=1)
    time.sleep(1.2)
    only_iron = (count_items(rc, dst).get("minecraft:gold_ingot", 0) == 0
                 and count_items(rc, src).get("minecraft:gold_ingot", 0) == 20
                 and count_items(rc, dst).get("minecraft:iron_ingot", 0) == 5)
    check("H10-F5 el puerto solicitante no pide ni deja entrar otros items distintos al solicitado",
          only_iron, f"dst={count_items(rc, dst)} src={count_items(rc, src)}")


def test_requester_full_and_insufficient(rc, check):
    src, pipe, dst = setup(rc)
    rc.cmd(f"linepipes requester {pos(pipe)} east minecraft:iron_ingot 5")
    fill(rc, dst, "minecraft:stone", 27 * 64, 27)  # cofre lleno de piedra
    fill(rc, src, "minecraft:iron_ingot", 10, 1)
    time.sleep(1.5)
    full_ok = (count_items(rc, dst).get("minecraft:iron_ingot", 0) == 0
               and count_items(rc, src).get("minecraft:iron_ingot", 0) == 10)
    # Libera 1 slot: entran exactamente 5 lingotes, el resto se queda.
    rc.cmd("item replace block 12 100 10 container.0 with minecraft:air")
    freed = wait_count(rc, dst, "minecraft:iron_ingot", 5, 5.0)
    left = count_items(rc, src).get("minecraft:iron_ingot", 0)
    stones = count_items(rc, dst).get("minecraft:stone", 0)
    check("H10-F5 con el cofre lleno no pierde ni duplica; al liberar un hueco entran exactamente 5 lingotes",
          full_ok and freed and left == 5 and stones == 26 * 64,
          f"full={full_ok} freed={freed} left={left} stones={stones} dst={count_items(rc, dst)}")

    # Red insuficiente: destino pierde 4 y fuente solo tiene 2 -> entran 2, sin duplicar.
    src, pipe, dst = setup(rc)
    rc.cmd(f"linepipes requester {pos(pipe)} east minecraft:iron_ingot 5")
    fill(rc, dst, "minecraft:iron_ingot", 1, 1)
    fill(rc, src, "minecraft:iron_ingot", 2, 1)
    time.sleep(1.8)
    got = count_items(rc, dst).get("minecraft:iron_ingot", 0)
    left_src = count_items(rc, src).get("minecraft:iron_ingot", 0)
    # Retira 2 del destino: vuelve a quedar en 1; no hay mas en la red.
    rc.cmd("item replace block 12 100 10 container.0 with minecraft:iron_ingot 1")
    time.sleep(1.2)
    stays = count_items(rc, dst).get("minecraft:iron_ingot", 0) == 1 and left_src == 0
    check("H10-F5 con red insuficiente trae solo lo disponible sin duplicar (1+2=3 exactos) y luego no inventa items",
          got == 3 and left_src == 0 and stays,
          f"got={got} left_src={left_src} stays={stays} dst={count_items(rc, dst)}")


def test_requester_off_jade_persistence(rc, check):
    src, pipe, dst = setup(rc)
    rc.cmd(f"linepipes requester {pos(pipe)} east minecraft:iron_ingot 4")
    fill(rc, src, "minecraft:iron_ingot", 10, 1)
    fill(rc, dst, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.8)
    stays4 = count_items(rc, dst).get("minecraft:iron_ingot", 0) == 4
    jade = rc.cmd(f"linepipes jade {pos(pipe)} 11.98 100.5 10.5 east")
    jade_ok = "Requester" in jade or "Solicitante" in jade
    rc.cmd(f"linepipes requester {pos(pipe)} east off")
    off_info = rc.cmd(f"linepipes requester {pos(pipe)} east info")
    off_ok = "off" in off_info.lower()
    check("H10-F5 Jade muestra el solicitante y el comando off lo desactiva",
          stays4 and jade_ok and off_ok,
          f"stays4={stays4} jade={jade[:120]} off={off_ok} info={off_info[:80]}")

    # Persistencia en chunk lejano.
    rc.cmd("forceload add 3200 3200")
    time.sleep(0.1)
    rc.cmd(f"setblock {pos(FAR_SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(FAR_PIPE)} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos(FAR_DEST)} minecraft:barrel")
    time.sleep(0.12)
    rc.cmd(f"linepipes port {pos(FAR_PIPE)} west install iron")
    rc.cmd(f"linepipes port {pos(FAR_PIPE)} east install iron")
    rc.cmd(f"linepipes arrow {pos(FAR_PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(FAR_PIPE)} east out")
    rc.cmd(f"linepipes requester {pos(FAR_PIPE)} east minecraft:diamond 3")
    before = rc.cmd(f"data get block {pos(FAR_PIPE)} Requesters.east")
    rc.cmd("save-all flush")
    time.sleep(0.4)
    rc.cmd("forceload remove 3200 3200")
    time.sleep(2.2)
    rc.cmd("forceload add 3200 3200")
    time.sleep(0.6)
    after = rc.cmd(f"data get block {pos(FAR_PIPE)} Requesters.east")
    info_after = rc.cmd(f"linepipes requester {pos(FAR_PIPE)} east info")
    persisted = ("minecraft:diamond" in after and "Count: 3" in after
                 and "diamond x3" in info_after)
    check("H10-F5 la configuracion del puerto solicitante persiste en NBT al recargar el chunk",
          persisted, f"before={before[:160]} after={after[:160]} info={info_after[:100]}")
    rc.cmd(f"setblock {pos(FAR_PIPE)} minecraft:air")
    rc.cmd(f"setblock {pos(FAR_SRC)} minecraft:air")
    rc.cmd(f"setblock {pos(FAR_DEST)} minecraft:air")
    rc.cmd("forceload remove 3200 3200")


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, bool(ok)))
        print(("[OK] " if ok else "[FALLO] ") + name + (f" :: {note}" if (note and not ok) else ""), flush=True)

    static_checks(check)
    test_requester_exact_and_resume(rc, check)
    test_requester_full_and_insufficient(rc, check)
    test_requester_off_jade_persistence(rc, check)
    ok = sum(1 for _, passed in results if passed)
    print(f"Total: {ok}/{len(results)} comprobaciones OK, {len(results) - ok} fallidas")
    rc.cmd("forceload remove 0 0 32 32")
    rc.sock.close()
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
