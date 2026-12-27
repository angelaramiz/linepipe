"""Prueba de la llave de tuberia y las flechas manuales en el servidor de prueba.

Uso: python tools\\test_arrows.py
Requiere el servidor encendido con RCON en 127.0.0.1:25575 y password prueba123.
"""

import time

from test_linepipes import Rcon, count_items, fill, run_cycles

SRC = (0, 100, 0)
P1 = (1, 100, 0)
P2 = (2, 100, 0)
P3 = (3, 100, 0)
A = (2, 100, 1)
B = (3, 100, 1)


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def iron(rc, p):
    return count_items(rc, p).get("minecraft:iron_ingot", 0)


def counts(rc):
    return (iron(rc, SRC), iron(rc, A), iron(rc, B))


def arrow(rc, p, face, value):
    return rc.cmd(f"linepipes arrow {pos(p)} {face} {value}")


def setup(rc):
    """Tuberia nueva sin tocar: las seis flechas nacen en out."""
    rc.cmd("forceload add -2 -2 8 8")
    rc.cmd("fill -2 99 -2 8 101 4 minecraft:air")
    rc.cmd("setblock 0 100 0 minecraft:barrel")
    rc.cmd("setblock 2 100 1 minecraft:barrel")
    rc.cmd("setblock 3 100 1 minecraft:barrel")
    rc.cmd("setblock 1 100 0 linepipes:line_pipe")
    rc.cmd("setblock 2 100 0 linepipes:line_pipe")
    rc.cmd("setblock 3 100 0 linepipes:line_pipe")
    # Puertos en las caras que tocan los barriles (SRC oeste de P1; A y B sur).
    rc.cmd("linepipes port 1 100 0 west install")
    rc.cmd("linepipes port 2 100 0 south install")
    rc.cmd("linepipes port 3 100 0 south install")
    time.sleep(0.3)
    for p in (SRC, A, B):
        rc.cmd(f"linepipes mark {pos(p)} clear")


def main():
    rc = Rcon()
    results = []

    # --- 1: tuberia nueva, todas las flechas hacia fuera: no hay entradas,
    #       por tanto la red no mueve nada aunque las estaciones esten vacias
    setup(rc)
    fill(rc, SRC, "minecraft:iron_ingot", 8, 1)
    moved = run_cycles(rc, 10)
    got = counts(rc)
    results.append(("Tuberia nueva (todo out): no hay fuente, no se mueve nada",
                    moved == 0 and got == (8, 0, 0), f"movidos={moved} estado={got}"))

    # --- 2: alinear las flechas al este (brazos oeste in, resto out) ya basta,
    #       sin tocar modos ni marcas: fuente -> A (la mas cercana)
    setup(rc)
    for p in (P1, P2, P3):
        arrow(rc, p, "west", "in")
    fill(rc, SRC, "minecraft:iron_ingot", 8, 1)
    run_cycles(rc, 90)
    got = counts(rc)
    results.append(("Flechas al este: 8 objetos de la fuente a A, sin tocar modos",
                    got == (0, 8, 0), f"movidos={moved} estado={got}"))

    # --- 3: la union entre dos tubos solo pasa si las flechas continuan el
    #       mismo sentido: P1 este OUT y P2 oeste IN. Las otras tres parejas
    #       (in/out, out/out, in/in) bloquean el paso.
    joint = {}
    for leaving, entering in (("out", "in"), ("in", "out"), ("out", "out"), ("in", "in")):
        setup(rc)
        arrow(rc, P1, "west", "in")
        arrow(rc, P1, "east", leaving)
        arrow(rc, P2, "west", entering)
        fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
        moved = run_cycles(rc, 10)
        got = counts(rc)
        joint[(leaving, entering)] = (moved, got)
    ok = (joint[("out", "in")][1] == (0, 4, 0)
          and all(joint[key][1] == (4, 0, 0) for key in (("in", "out"), ("out", "out"), ("in", "in"))))
    results.append(("Union P1-P2: solo pasa con P1 este out y P2 oeste in; las otras tres bloquean",
                    ok, str(joint)))

    # --- 4: flechas al oeste: A pasa a ser fuente (sur in) y SRC destino
    #       (oeste out), con P2 -> P1 abierto y P2 -> P3 cerrado
    setup(rc)
    arrow(rc, P2, "south", "in")
    arrow(rc, P2, "west", "out")
    arrow(rc, P2, "east", "in")
    arrow(rc, P1, "east", "in")
    arrow(rc, P1, "west", "out")
    fill(rc, A, "minecraft:iron_ingot", 5, 1)
    moved = run_cycles(rc, 90)
    got = counts(rc)
    results.append(("Flechas al oeste: A (sur in) vacia sus 5 en SRC y B no recibe",
                    got == (5, 0, 0), f"movidos={moved} estado={got}"))

    # --- 5: girar el brazo de A hacia dentro lo saca de destinos: lo que
    #       manda SRC ya no va a A y sigue hasta B por el tronco alineado
    setup(rc)
    for p in (P1, P2, P3):
        arrow(rc, p, "west", "in")
    arrow(rc, P2, "south", "in")
    fill(rc, SRC, "minecraft:iron_ingot", 6, 1)
    moved = run_cycles(rc, 90)
    got = counts(rc)
    results.append(("Girar A a in: deja de recibir y los 6 objetos siguen hasta B",
                    got == (0, 0, 6), f"movidos={moved} estado={got}"))

    # --- 6: bifurcacion: con A fuente (sur in) y rumbo a B abierto (P2 este
    #       out, P3 oeste in), los 5 objetos salen de A hacia B; SRC tiene
    #       la flecha hacia dentro (fuente) y no recibe nada
    setup(rc)
    arrow(rc, P2, "south", "in")
    arrow(rc, P2, "east", "out")
    arrow(rc, P3, "west", "in")
    arrow(rc, P1, "west", "in")
    fill(rc, A, "minecraft:iron_ingot", 5, 1)
    moved = run_cycles(rc, 90)
    got = counts(rc)
    results.append(("Bifurcacion: A fuente envia sus 5 objetos a B y SRC no recibe",
                    got == (0, 0, 5), f"movidos={moved} estado={got}"))

    # Deja flechas conocidas (las mismas que test_wrench) para comprobar la
    # persistencia tras reiniciar el servidor.
    setup(rc)
    arrow(rc, P1, "west", "in")
    arrow(rc, P1, "east", "in")
    arrow(rc, P1, "up", "in")
    arrow(rc, P2, "west", "in")
    rc.cmd("save-all flush")
    time.sleep(0.4)

    print("\n=== RESUMEN ===")
    failed = 0
    for name, ok, note in results:
        print(f"[{'OK' if ok else 'FALLO'}] {name} {note}")
        failed += 0 if ok else 1
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
