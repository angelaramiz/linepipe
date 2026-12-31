"""Prueba v1.2.8 ronda 1 bug B: round-robin de carbon vegetal.

Horno con extraccion abajo que reinyecta carbon a su propio combustible por el
lado y reparte ~50/50 con el barril de abajo, con el circuito vertical exacto.
"""

import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items  # noqa: E402
from test_v050 import pos  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ARENA = "fill -6 95 -3 6 105 3 minecraft:air"


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def clean(rc):
    for _ in range(4):
        rc.cmd(ARENA)
        rc.cmd(ARENA + " replace linepipes:loose_attachment")
        rc.cmd("kill @e[type=minecraft:item,x=0,y=100,z=0,distance=..80]")
        time.sleep(0.28)
    rc.cmd(ARENA + " replace linepipes:loose_attachment")
    rc.cmd("kill @e[type=minecraft:item,x=0,y=100,z=0,distance=..80]")
    time.sleep(0.2)


def test_b_charcoal(rc, check):
    clean(rc)
    furnace = (2, 100, 0)
    barrel = (0, 97, 0)
    rc.cmd(f"setblock {pos(furnace)} minecraft:furnace")
    rc.cmd(f"setblock {pos(barrel)} minecraft:barrel")
    # Red de hierro: P0 abajo del horno; rama al puerto lateral del horno C y
    # rama vertical que baja al puerto debajo del barril.
    pipes = [(2, 99, 0), (3, 99, 0), (3, 100, 0), (1, 99, 0), (1, 98, 0),
             (1, 97, 0), (1, 96, 0), (0, 96, 0)]
    for p in pipes:
        rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe")

    def arrow(p, face, val):
        rc.cmd(f"linepipes arrow {pos(p)} {face} {val}")

    arrow((2, 99, 0), "up", "in")
    arrow((2, 99, 0), "east", "out")
    arrow((2, 99, 0), "west", "out")
    arrow((3, 99, 0), "west", "in")
    arrow((3, 99, 0), "up", "out")
    arrow((3, 100, 0), "down", "in")
    arrow((3, 100, 0), "west", "out")
    arrow((1, 99, 0), "east", "in")
    arrow((1, 99, 0), "down", "out")
    arrow((1, 98, 0), "up", "in")
    arrow((1, 98, 0), "down", "out")
    arrow((1, 97, 0), "up", "in")
    arrow((1, 97, 0), "down", "out")
    arrow((1, 96, 0), "up", "in")
    arrow((1, 96, 0), "west", "out")
    arrow((0, 96, 0), "east", "in")
    arrow((0, 96, 0), "up", "out")
    # Puertos: extraccion abajo del horno, insercion al lado del mismo horno
    # y insercion debajo del barril.
    rc.cmd("linepipes port 2 99 0 up install iron")
    rc.cmd("linepipes port 3 100 0 west install iron")
    rc.cmd("linepipes port 0 96 0 up install iron")
    rc.cmd("item replace block 2 100 0 container.2 with minecraft:charcoal 12")
    time.sleep(0.15)
    for _ in range(30):
        rc.cmd(f"linepipes run {pos(pipes[0])}")
        time.sleep(0.04)
    time.sleep(0.3)
    in_barrel = count_items(rc, barrel).get("minecraft:charcoal", 0)
    in_furnace = count_items(rc, furnace).get("minecraft:charcoal", 0)
    body = rc.cmd(f"data get block {pos(furnace)} Items")
    slots = re.findall(r"Slot:\s*(\d+)b[^}]*?id:\s*\"minecraft:charcoal\"[^}]*?Count:\s*(\d+)b", body)
    fuel = sum(int(c) for s, c in slots if s == "1")
    output = sum(int(c) for s, c in slots if s == "2")
    ok = (in_barrel == 6 and in_furnace == 6 and fuel == 6 and output == 0)
    check("B: carbon vegetal del horno se reparte 50/50 entre su propio combustible por el lado y el barril de abajo",
          ok, f"barril={in_barrel} horno_total={in_furnace} combustible={fuel} salida={output} "
              f"slots={slots} raw={body[:300]!r}")


def static_checks(check):
    transit = read("PipeTransit.java")
    problems = []
    if "cargo.originPipe.equals(pos)" not in transit or "cargo.originFace == face.ordinal()" not in transit:
        problems.append("el transito local no distingue el mismo puerto de origen")
    if "bestDownstreamSink" not in transit or "portScore(" not in transit:
        problems.append("falta enrutamiento local por prioridad/score")
    check("v1.2.8 B estatico: el transito local permite el mismo inventario por otro puerto (R7) y conserva prioridad/score local",
          not problems, "; ".join(problems))


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    rc.cmd("forceload add -6 -3 6 3")
    try:
        static_checks(check)
        test_b_charcoal(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove -6 -3 6 3")

    print("\n=== RESUMEN v1.2.8 B ===")
    failed = 0
    for name, ok, note in results:
        tag = "OK" if ok else "FALLO"
        if not ok:
            failed += 1
        print(f"[{tag}] {name}" + (f" {note}" if note and not ok else ""))
        if not ok and note:
            print(f"    detalle: {note}")
    print(f"Total: {len(results) - failed} OK, {failed} fallidas")
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
