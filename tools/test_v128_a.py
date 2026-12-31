"""Prueba v1.2.8 ronda 1 bug A: circuito original de Angel.

Barril (extraccion arriba, insercion al lado) + horno (insercion arriba y al
lado, extraccion abajo) unidos por la columna central. Debe salir materia
prima del barril, el horno funde y los lingotes vuelven al barril.
"""

import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items, fill  # noqa: E402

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


def pipe_ring(rc):
    """Anillo del adj1: horno en -3, barril en +3, columna central en x=0."""
    rc.cmd("setblock -3 100 0 minecraft:furnace")
    rc.cmd("setblock 3 100 0 minecraft:barrel")
    for x in (-3, 3):
        for y in list(range(97, 100)) + list(range(101, 104)):
            rc.cmd(f"setblock {x} {y} 0 linepipes:line_pipe")
    for x in range(-2, 3):
        rc.cmd(f"setblock {x} 103 0 linepipes:line_pipe")
        rc.cmd(f"setblock {x} 97 0 linepipes:line_pipe")
    for y in range(98, 103):
        rc.cmd(f"setblock 0 {y} 0 linepipes:line_pipe")
    for x in (-2, -1, 1, 2):
        rc.cmd(f"setblock {x} 100 0 linepipes:line_pipe")


def test_a_circuit(rc, check):
    clean(rc)
    pipe_ring(rc)
    # Barril: extraccion arriba (3,101,0 down in) e insercion al lado (2,100,0 east out).
    rc.cmd("linepipes arrow 3 101 0 down in")
    rc.cmd("linepipes port 3 101 0 down install")
    rc.cmd("linepipes arrow 2 100 0 east out")
    rc.cmd("linepipes port 2 100 0 east install")
    # Horno: insercion arriba (-3,101,0 down out), al lado (-2,100,0 west out)
    # y extraccion abajo (-3,99,0 up in).
    rc.cmd("linepipes arrow -3 101 0 down out")
    rc.cmd("linepipes port -3 101 0 down install")
    rc.cmd("linepipes arrow -2 100 0 west out")
    rc.cmd("linepipes port -2 100 0 west install")
    rc.cmd("linepipes arrow -3 99 0 up in")
    rc.cmd("linepipes port -3 99 0 up install")
    # Filtros de Angel: el lado del horno solo admite carbon y la entrada
    # superior solo hierro bruto; los lingotes no vuelven al horno.
    rc.cmd("linepipes port -2 100 0 west insert whitelist")
    rc.cmd("linepipes port -2 100 0 west insert add minecraft:coal")
    rc.cmd("linepipes port -3 101 0 down insert whitelist")
    rc.cmd("linepipes port -3 101 0 down insert add minecraft:raw_iron")
    time.sleep(0.15)
    info = rc.cmd("linepipes info 0 100 0")
    fill(rc, (3, 100, 0), "minecraft:raw_iron", 2, 1, 0)
    fill(rc, (3, 100, 0), "minecraft:coal", 2, 1, 1)
    time.sleep(0.15)
    lit = False
    ingots = 0
    deadline = time.time() + 25
    while time.time() < deadline:
        body = rc.cmd("execute if block -3 100 0 minecraft:furnace[lit=true]")
        if "passed" in body.lower() or "success" in body.lower():
            lit = True
        ingots = count_items(rc, (3, 100, 0)).get("minecraft:iron_ingot", 0)
        if ingots >= 1 and lit:
            break
        time.sleep(0.3)
    barrel = count_items(rc, (3, 100, 0))
    furnace = count_items(rc, (-3, 100, 0))
    ok = ("Puertos: 5" in info and lit and ingots >= 1
          and furnace.get("minecraft:iron_ingot", 0) == 0)
    check("A: circuito exacto de Angel (barril/horno/columna central) - el horno funde y los lingotes vuelven al barril",
          ok, f"info={info[:200]!r} lit={lit} ingots={ingots} barril={barrel} horno={furnace}")


def test_a_large_batch(rc, check):
    """Mismo circuito con lote mayor al presupuesto por pulso y filtro de
    extraccion en el barril: el horno debe recibir materia prima y combustible
    aunque el barril aun conserve lingotes (el filtro blanco del horno gana al
    bonus de "mismo item" del barril) y los lingotes quedan en el barril."""
    clean(rc)
    pipe_ring(rc)
    rc.cmd("linepipes arrow 3 101 0 down in")
    rc.cmd("linepipes port 3 101 0 down install")
    rc.cmd("linepipes port 3 101 0 down extract add minecraft:raw_iron")
    rc.cmd("linepipes port 3 101 0 down extract add minecraft:coal")
    rc.cmd("linepipes arrow 2 100 0 east out")
    rc.cmd("linepipes port 2 100 0 east install")
    rc.cmd("linepipes arrow -3 101 0 down out")
    rc.cmd("linepipes port -3 101 0 down install")
    rc.cmd("linepipes arrow -2 100 0 west out")
    rc.cmd("linepipes port -2 100 0 west install")
    rc.cmd("linepipes arrow -3 99 0 up in")
    rc.cmd("linepipes port -3 99 0 up install")
    rc.cmd("linepipes port -2 100 0 west insert whitelist")
    rc.cmd("linepipes port -2 100 0 west insert add minecraft:coal")
    rc.cmd("linepipes port -3 101 0 down insert whitelist")
    rc.cmd("linepipes port -3 101 0 down insert add minecraft:raw_iron")
    time.sleep(0.15)
    fill(rc, (3, 100, 0), "minecraft:raw_iron", 8, 1, 0)
    fill(rc, (3, 100, 0), "minecraft:coal", 8, 1, 1)
    time.sleep(0.15)
    lit = False
    ingots = 0
    deadline = time.time() + 25
    while time.time() < deadline:
        body = rc.cmd("execute if block -3 100 0 minecraft:furnace[lit=true]")
        if "passed" in body.lower() or "success" in body.lower():
            lit = True
        ingots = count_items(rc, (3, 100, 0)).get("minecraft:iron_ingot", 0)
        if lit and ingots >= 1:
            break
        time.sleep(0.3)
    barrel = count_items(rc, (3, 100, 0))
    furnace = count_items(rc, (-3, 100, 0))
    ok = (lit and ingots >= 1
          and furnace.get("minecraft:raw_iron", 0) >= 4
          and furnace.get("minecraft:iron_ingot", 0) == 0
          and barrel.get("minecraft:iron_ingot", 0) == ingots)
    check("A2: circuito de Angel con lote de 8+8 y filtro de extraccion - el filtro blanco del horno gana al barril que aun guarda items, funde y devuelve lingotes al barril",
          ok, f"lit={lit} lingotes={ingots} barril={barrel} horno={furnace}")


def static_checks(check):
    net = read("LineNetwork.java")
    problems = []
    if "seenHandlers" in net:
        problems.append("LineNetwork sigue usando seenHandlers")
    if "hasBranch" not in net or "isBranch" not in net:
        problems.append("directedEdges sin regla de cruce")
    check("v1.2.8 A estatico: collectPorts conserva caras/roles y el cruce se abre solo",
          not problems, "; ".join(problems))


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    rc.cmd("forceload add -6 -3 6 3")
    try:
        static_checks(check)
        test_a_circuit(rc, check)
        test_a_large_batch(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove -6 -3 6 3")

    print("\n=== RESUMEN v1.2.8 A ===")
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
