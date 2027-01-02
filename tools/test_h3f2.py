"""Pruebas H3-F2 (LinePipes 0.9.0): Round-Robin del Hierro.

Cubre:
  1. Estaticas: contrato en LineNetwork/PipeBlockEntity (anillo Round-Robin solo
     para PipeTier.IRON, turno RoundRobinTurn guardado/cargado en NBT, resto de
     metales conserva destinations/score) y documentacion.
  2. Servidor: cruce de Hierro con 3 salidas; reparto parejo por turnos, salida
     llena se salta y se reincorpora sin acaparar, salida desconectada se salta
     y al volver recibe lo mismo que las demas, persistencia real de
     RoundRobinTurn al descargar/recargar el chunk.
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
PIPE_ENTITY = os.path.join(JAVA_DIR, "PipeBlockEntity.java")
LINE_NETWORK = os.path.join(JAVA_DIR, "LineNetwork.java")
README = os.path.join(ROOT, "README.md")
DOCS = os.path.join(ROOT, "docs")
CHANGELOG = os.path.join(ROOT, "CHANGELOG.md")

SRC = (0, 100, 0)
PIPE = (1, 100, 0)
A = (1, 100, 1)    # sur, orden 0
B = (1, 100, -1)   # norte, orden 1
C = (2, 100, 0)    # este, orden 2
FAR_CHUNK = "1600 1600"
FSRC = (1603, 100, 1604)
FPIPE = (1604, 100, 1604)
FA = (1604, 100, 1605)
FB = (1604, 100, 1603)
FC = (1605, 100, 1604)


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def moved_in_run(rc, origin):
    body = rc.cmd(f"linepipes run {pos(origin)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def run_until_empty(rc, origin, source_pos, item, limit=20):
    total = 0
    for _ in range(limit):
        left = count_items(rc, source_pos).get(item, 0)
        if left <= 0:
            break
        total += max(0, moved_in_run(rc, origin))
        time.sleep(0.03)
    return total


def counts(rc):
    return tuple(count_items(rc, p).get("minecraft:iron_ingot", 0) for p in (A, B, C))


def setup_cross(rc, src=SRC, pipe=PIPE, a=A, b=B, c=C):
    clean(rc)
    for p, block in ((src, "minecraft:barrel"), (pipe, "linepipes:iron_line_pipe"),
                     (a, "minecraft:barrel"), (b, "minecraft:barrel"), (c, "minecraft:barrel")):
        rc.cmd(f"setblock {pos(p)} {block}")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes arrow {pos(pipe)} south out")
    rc.cmd(f"linepipes arrow {pos(pipe)} north out")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    for face in ("west", "south", "north", "east"):
        rc.cmd(f"linepipes port {pos(pipe)} {face} install iron")
    rc.cmd(f"linepipes order {pos(pipe)} south 0")
    rc.cmd(f"linepipes order {pos(pipe)} north 1")
    rc.cmd(f"linepipes order {pos(pipe)} east 2")
    time.sleep(0.15)


def fill_barrel(rc, p, item, per_slot=64, slots=27):
    for slot in range(slots):
        rc.cmd(f"item replace block {pos(p)} container.{slot} with {item} {per_slot}")


def turn_of(rc, pipe):
    body = rc.cmd(f"data get block {pos(pipe)} RoundRobinTurn").strip()
    match = re.search(r"(-?\d+)\s*$", body)
    return int(match.group(1)) if match else None


def test_static_contract(check):
    net = read(LINE_NETWORK)
    transit = read(os.path.join(JAVA_DIR, "PipeTransit.java"))
    entity = read(PIPE_ENTITY)
    problems = []
    for needle in ("isLocalIronCrossing", "pipe.roundRobinTurn()", "advanceRoundRobinTurn()",
                   "compareStable", "chooseExit"):
        if needle not in transit:
            problems.append(f"PipeTransit sin {needle}")
    if "anyIron" in net or "component.ironRoundRobin" in net:
        problems.append("LineNetwork conserva el anyIron por componente")
    if "PipeTier.IRON" not in transit:
        problems.append("PipeTransit no limita el round-robin local a Hierro")
    if "Integer.compare(b.priority, a.priority)" not in transit or "Integer.compare(a.order, b.order)" not in transit:
        problems.append("anillo sin prioridad/orden")
    if "Long.compare(b.score(), a.score())" not in transit or "bestDownstreamSink" not in transit:
        problems.append("otros metales perdieron el enrutamiento por score")
    for needle in ('tag.putInt("RoundRobinTurn", roundRobinTurn)',
                   'roundRobinTurn = Math.max(0, tag.getInt("RoundRobinTurn"))'):
        if needle not in entity:
            problems.append(f"PipeBlockEntity sin {needle}")
    if "super.setChanged();" not in entity[entity.find("setRoundRobinTurn"):entity.find("setRoundRobinTurn") + 500]:
        problems.append("setRoundRobinTurn no marca guardado sin invalidar red")
    docs = read(README).lower()
    diseno = read(os.path.join(DOCS, "LINE PIPES - DISENO.md")).lower()
    changelog = read(CHANGELOG)
    for label, text in (("README", docs), ("DISENO", diseno)):
        if "round-robin" not in text or "hierro" not in text:
            problems.append(f"{label} sin Round-Robin de Hierro")
        if "prioridad" not in text or "orden" not in text:
            problems.append(f"{label} sin convivencia con prioridad/orden")
    if "[0.9.0]" not in changelog or "H3-F2" not in changelog:
        problems.append("CHANGELOG sin H3-F2 en [0.9.0]")
    check("H3-F2 estatico: Round-Robin local solo en cruces de Hierro con turno propio, anillo estable por prioridad/orden, RoundRobinTurn persistido en NBT y documentado",
          not problems, "; ".join(problems))


def test_even_round_robin(rc, check):
    setup_cross(rc)
    # Evita que el tick natural altere el conteo inicial: llena justo antes.
    fill(rc, SRC, "minecraft:iron_ingot", 24, 1)
    run_until_empty(rc, PIPE, SRC, "minecraft:iron_ingot")
    time.sleep(0.15)
    a, b, c = counts(rc)
    total = a + b + c
    turn = turn_of(rc, PIPE)
    info = rc.cmd(f"linepipes info {pos(PIPE)}")
    ok = (total == 24 and (a, b, c) == (8, 8, 8) and turn is not None and turn >= 24 and turn == total
          and "Round-Robin Hierro: turno" in info)
    check("H3-F2 reparto parejo: un cruce de Hierro con 3 salidas validas reparte 24 objetos en 8/8/8 por turnos (no llena una antes que otra)",
          ok, f"total={total} counts={a,b,c} turn={turn} info={info!r}")


def test_full_output_skipped_and_rejoins(rc, check):
    setup_cross(rc)
    fill_barrel(rc, B, "minecraft:cobblestone")
    fill(rc, SRC, "minecraft:iron_ingot", 24, 1)
    run_until_empty(rc, PIPE, SRC, "minecraft:iron_ingot")
    time.sleep(0.15)
    a1, b1, c1 = counts(rc)
    skipped_ok = (a1 + b1 + c1) == 24 and b1 == 0 and a1 == 12 and c1 == 12
    # Vacia B y vuelve a poner lingotes: B se reincorpora sin acaparar (4 items -> 2/1/1 como maximo).
    rc.cmd(f"setblock {pos(B)} minecraft:air")
    time.sleep(0.05)
    rc.cmd(f"setblock {pos(B)} minecraft:barrel")
    time.sleep(0.15)
    fill(rc, SRC, "minecraft:iron_ingot", 24, 1)
    run_until_empty(rc, PIPE, SRC, "minecraft:iron_ingot")
    time.sleep(0.15)
    a2, b2, c2 = counts(rc)
    da, db, dc = a2 - a1, b2 - b1, c2 - c1
    rejoin_ok = (da + db + dc) == 24 and (da, db, dc) == (8, 8, 8)
    check("H3-F2 salida llena: B llena se salta (A/C 12/12) y al vaciarse se reincorpora sin acaparar (siguiente ronda 8/8/8)",
          skipped_ok and rejoin_ok,
          f"primera=({a1},{b1},{c1}) segunda=({a2},{b2},{c2}) deltas={(da, db, dc)}")


def test_disconnected_output_skipped_and_rejoins(rc, check):
    setup_cross(rc)
    rc.cmd(f"linepipes port {pos(PIPE)} north remove")
    time.sleep(0.15)
    fill(rc, SRC, "minecraft:iron_ingot", 12, 1)
    run_until_empty(rc, PIPE, SRC, "minecraft:iron_ingot")
    time.sleep(0.15)
    a1, b1, c1 = counts(rc)
    cut_ok = (a1 + b1 + c1) == 12 and b1 == 0 and a1 == 6 and c1 == 6
    rc.cmd(f"linepipes port {pos(PIPE)} north install iron")
    time.sleep(0.15)
    fill(rc, SRC, "minecraft:iron_ingot", 12, 1)
    run_until_empty(rc, PIPE, SRC, "minecraft:iron_ingot")
    time.sleep(0.15)
    a2, b2, c2 = counts(rc)
    da, db, dc = a2 - a1, b2 - b1, c2 - c1
    back_ok = (da + db + dc) == 12 and (da, db, dc) == (4, 4, 4)
    check("H3-F2 salida desconectada: B sin puerto se salta (A/C 6/6); al reinstalar el puerto recibe 4 de 12 como las demas, sin acaparar",
          cut_ok and back_ok,
          f"cortada=({a1},{b1},{c1}) reincorporada=({a2},{b2},{c2}) deltas={(da, db, dc)}")


def test_persistence_round_robin_turn(rc, check):
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.4)
    for p in (FSRC, FPIPE, FA, FB, FC):
        rc.cmd(f"setblock {pos(p)} minecraft:air")
    time.sleep(0.1)
    for p, block in ((FSRC, "minecraft:barrel"), (FPIPE, "linepipes:iron_line_pipe"),
                     (FA, "minecraft:barrel"), (FB, "minecraft:barrel"), (FC, "minecraft:barrel")):
        rc.cmd(f"setblock {pos(p)} {block}")
    rc.cmd(f"linepipes arrow {pos(FPIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(FPIPE)} south out")
    rc.cmd(f"linepipes arrow {pos(FPIPE)} north out")
    rc.cmd(f"linepipes arrow {pos(FPIPE)} east out")
    for face in ("west", "south", "north", "east"):
        rc.cmd(f"linepipes port {pos(FPIPE)} {face} install iron")
    rc.cmd(f"linepipes order {pos(FPIPE)} south 0")
    rc.cmd(f"linepipes order {pos(FPIPE)} north 1")
    rc.cmd(f"linepipes order {pos(FPIPE)} east 2")
    time.sleep(0.2)
    fill(rc, FSRC, "minecraft:iron_ingot", 4, 1)
    for _ in range(6):
        if count_items(rc, FSRC).get("minecraft:iron_ingot", 0) == 0:
            break
        moved_in_run(rc, FPIPE)
        time.sleep(0.03)
    before = tuple(count_items(rc, p).get("minecraft:iron_ingot", 0) for p in (FA, FB, FC))
    turn_before = turn_of(rc, FPIPE)
    pre_ok = before == (2, 1, 1) and turn_before is not None and turn_before >= 4
    rc.cmd("save-all flush")
    time.sleep(0.5)
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    time.sleep(2.3)
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.8)
    turn_after = turn_of(rc, FPIPE)
    after_counts = tuple(count_items(rc, p).get("minecraft:iron_ingot", 0) for p in (FA, FB, FC))
    # Siguiente objeto: si el turno persistio (4 % 3 = 1), va a FB (norte).
    fill(rc, FSRC, "minecraft:iron_ingot", 1, 1)
    for _ in range(8):
        if count_items(rc, FSRC).get("minecraft:iron_ingot", 0) == 0:
            break
        moved_in_run(rc, FPIPE)
        time.sleep(0.03)
    final = tuple(count_items(rc, p).get("minecraft:iron_ingot", 0) for p in (FA, FB, FC))
    persist_ok = (turn_after == turn_before and after_counts == before
                  and final == (2, 2, 1))
    check("H3-F2 persistencia NBT: RoundRobinTurn sobrevive a descargar/recargar el chunk y el siguiente objeto sigue el turno (va a la salida B, no reinicia en A)",
          pre_ok and persist_ok,
          f"antes={before} turno={turn_before} tras_recarga={after_counts} turno={turn_after} siguiente={final}")
    for p in (FSRC, FPIPE, FA, FB, FC):
        rc.cmd(f"setblock {pos(p)} minecraft:air")
    rc.cmd(f"forceload remove {FAR_CHUNK}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_contract(check)

    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        test_even_round_robin(rc, check)
        test_full_output_skipped_and_rejoins(rc, check)
        test_disconnected_output_skipped_and_rejoins(rc, check)
        test_persistence_round_robin_turn(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN H3-F2 ===")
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
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
