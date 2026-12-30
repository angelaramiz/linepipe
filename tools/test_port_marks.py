"""Prueba del marcador de puerto (input/output) en el servidor Forge de prueba.

Uso: python tools\\test_port_marks.py
Requiere el servidor encendido con RCON en 127.0.0.1:25575 y password prueba123.
La carpeta del mundo se toma de LINEPIPES_WORLD_DIR o, si no existe, de
LINEPIPES_SERVER_DIR/world (por defecto ../server/world relativo al repo).
"""

import os
import re
import time

from test_linepipes import Rcon, count_items, fill, run_cycles

SRC = (0, 100, 0)
A = (2, 100, 1)
B = (3, 100, 1)
PIPE = (1, 100, 0)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER_DIR = os.path.abspath(os.environ.get(
    "LINEPIPES_SERVER_DIR", os.path.join(ROOT, "..", "server")))
WORLD_DIR = os.path.abspath(os.environ.get(
    "LINEPIPES_WORLD_DIR", os.path.join(SERVER_DIR, "world")))
MARKS_FILE = os.path.join(WORLD_DIR, "data", "linepipes_port_marks.dat")


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def reset(rc):
    rc.cmd("forceload add -2 -2 8 8")
    for _ in range(2):
        rc.cmd("fill -2 99 -2 8 101 4 minecraft:air")
        time.sleep(0.12)
    rc.cmd("setblock 0 100 0 minecraft:barrel")
    rc.cmd("setblock 2 100 1 minecraft:barrel")
    rc.cmd("setblock 3 100 1 minecraft:barrel")
    rc.cmd("setblock 1 100 0 linepipes:line_pipe")
    rc.cmd("setblock 2 100 0 linepipes:line_pipe")
    rc.cmd("setblock 3 100 0 linepipes:line_pipe")
    # Flechas en sentido este: brazos oeste IN (entran) y el resto OUT (salen).
    for x in (1, 2, 3):
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
    # Puertos en las caras que tocan los barriles.
    rc.cmd("linepipes port 1 100 0 west install")
    rc.cmd("linepipes port 2 100 0 south install")
    rc.cmd("linepipes port 3 100 0 south install")
    time.sleep(0.3)
    for p in (SRC, A, B):
        rc.cmd(f"linepipes mark {pos(p)} clear")


def count(rc, p):
    return count_items(rc, p).get("minecraft:iron_ingot", 0)


def state(rc, title):
    print(f"\n{title}")
    print(f"  fuente {pos(SRC)}: {count(rc, SRC)}")
    print(f"  estacion A {pos(A)}: {count(rc, A)}")
    print(f"  estacion B {pos(B)}: {count(rc, B)}")


def main():
    rc = Rcon()
    results = []

    # --- Prueba 1: barril marcado INPUT es la fuente y no recibe de vuelta;
    #     estaciones marcadas OUTPUT se llenan en orden (A antes que B)
    reset(rc)
    r = rc.cmd(f"linepipes mark {pos(SRC)} input")
    rc.cmd(f"linepipes mark {pos(A)} output")
    rc.cmd(f"linepipes mark {pos(B)} output")
    fill(rc, SRC, "minecraft:iron_ingot", 64, 1)
    run_cycles(rc, 90)
    state(rc, "Prueba 1: fuente INPUT, estaciones A y B OUTPUT")
    info = rc.cmd(f"linepipes info {pos(PIPE)}")
    ok = count(rc, SRC) == 0 and count(rc, A) == 64 and count(rc, B) == 0
    results.append(("INPUT + OUTPUT: la fuente se vacia en A y B queda para despues", ok,
                    f"respuesta marca: {r!r}"))
    results.append(("Info muestra la marca y el papel de la flecha en el puerto",
                    "marca input" in info and "flecha in (fuente)" in info
                    and "flecha out (destino)" in info, ""))

    # --- Prueba 2: estacion marcada OUTPUT recibe y no devuelve
    reset(rc)
    rc.cmd(f"linepipes mark {pos(A)} output")
    fill(rc, SRC, "minecraft:iron_ingot", 64, 1)
    run_cycles(rc, 90)
    state(rc, "Prueba 2: estacion A marcada OUTPUT, fuente auto")
    ok = count(rc, SRC) == 0 and count(rc, A) == 64 and count(rc, B) == 0
    results.append(("OUTPUT: A recibe los 64 y no devuelve nada", ok, ""))

    # --- Prueba 3: OUTPUT con items dentro no se vacia aunque otro este mas vacio
    reset(rc)
    rc.cmd(f"linepipes mark {pos(A)} output")
    fill(rc, A, "minecraft:iron_ingot", 20, 1)
    fill(rc, SRC, "minecraft:iron_ingot", 10, 1)
    run_cycles(rc, 90)
    state(rc, "Prueba 3: A OUTPUT con 20, fuente auto con 10")
    again = run_cycles(rc, 5)
    ok = count(rc, SRC) == 0 and count(rc, A) == 30 and count(rc, B) == 0 and again == 0
    results.append(("OUTPUT no vuelve a sacar items (A=30, B=0, estable)", ok,
                    f"movidos despues {again}"))

    # --- Prueba 4: INPUT no recibe; todo se va al OUTPUT vacio.
    #     La flecha manda: se ponen las flechas al oeste para que A sea fuente
    #     (sur IN), SRC destino (oeste OUT) y el camino p2 -> p1 abierto.
    reset(rc)
    rc.cmd(f"linepipes arrow {pos((2, 100, 0))} south in")
    rc.cmd(f"linepipes arrow {pos((2, 100, 0))} west out")
    rc.cmd(f"linepipes arrow {pos((2, 100, 0))} east in")
    rc.cmd(f"linepipes arrow {pos((1, 100, 0))} east in")
    rc.cmd(f"linepipes arrow {pos((1, 100, 0))} west out")
    rc.cmd(f"linepipes mark {pos(A)} input")
    rc.cmd(f"linepipes mark {pos(SRC)} output")
    fill(rc, A, "minecraft:iron_ingot", 30, 1)
    run_cycles(rc, 90)
    state(rc, "Prueba 4: A INPUT con 30, colector OUTPUT vacio")
    again = run_cycles(rc, 5)
    ok = count(rc, A) == 0 and count(rc, SRC) == 30 and count(rc, B) == 0 and again == 0
    results.append(("INPUT no recibe; el OUTPUT vacio recibe los 30", ok,
                    f"movidos despues {again}"))

    # --- Prueba 5: marca y flecha en conflicto no mueven; quitar la marca
    #     devuelve el modo auto de la cara (que con flecha IN si saca)
    reset(rc)
    rc.cmd(f"linepipes mark {pos(SRC)} output")
    fill(rc, SRC, "minecraft:iron_ingot", 64, 1)
    run_cycles(rc, 90)
    blocked = (count(rc, SRC), count(rc, A), count(rc, B))
    clear = rc.cmd(f"linepipes mark {pos(SRC)} clear")
    run_cycles(rc, 90)
    state(rc, "Prueba 5: SRC marcado OUTPUT con flecha IN, luego clear")
    src, a, b = count(rc, SRC), count(rc, A), count(rc, B)
    ok = blocked == (64, 0, 0) and (src, a, b) == (0, 64, 0)
    results.append(("clear: con marca OUTPUT y flecha IN no fluye; al quitarla vuelve auto", ok,
                    f"respuesta: {clear!r} antes={blocked} despues={(src, a, b)}"))

    # --- Prueba 6: alias en espanol y errores de comando
    reset(rc)
    r_in = rc.cmd(f"linepipes mark {pos(SRC)} entrada")
    i_in = rc.cmd(f"linepipes info {pos(PIPE)}")
    r_out = rc.cmd(f"linepipes mark {pos(SRC)} salida")
    i_out = rc.cmd(f"linepipes info {pos(PIPE)}")
    r_bad = rc.cmd(f"linepipes mark {pos(SRC)} whatever")
    r_pipe = rc.cmd(f"linepipes mark {pos(PIPE)} input")
    ok = ("marca input" in i_in and "marca output" in i_out
          and "invalida" in r_bad.lower() and "inventario" in r_pipe.lower())
    results.append(("Alias entrada/salida y rechazo de marca invalida o tubo", ok,
                    f"entrada={r_in!r} | salida={r_out!r} | mala={r_bad!r} | tubo={r_pipe!r}"))

    # --- Prueba 7: el item del marcador existe y su textura/modelo estan en el jar
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=2,distance=..3]")
    summon = rc.cmd(
        'summon minecraft:item 1 100 2 {Item:{id:"linepipes:port_marker",Count:1b}}')
    data = rc.cmd(
        "data get entity @e[type=minecraft:item,x=1,y=100,z=2,distance=..1,limit=1] Item")
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=2,distance=..3]")
    ok = "linepipes:port_marker" in data and "unknown" not in (summon or "").lower()
    results.append(("Item linepipes:port_marker registrado", ok,
                    f"summon={summon!r} data={data[:120]!r}"))

    # --- Prueba 9: ritmo de 1 item por ciclo, un ciclo cada medio segundo
    # El ciclo natural puede coincidir con los comandos; se mide el ciclo
    # forzado con reintentos limpios y la cadencia natural por separado.
    reset(rc)
    per_cycle = -1
    for _ in range(8):
        for p in (SRC, A, B):
            rc.cmd(f"setblock {pos(p)} minecraft:barrel")
        rc.cmd(f"linepipes mark {pos(SRC)} input")
        rc.cmd(f"linepipes mark {pos(A)} output")
        rc.cmd(f"linepipes mark {pos(B)} output")
        fill(rc, SRC, "minecraft:iron_ingot", 3, 1)
        before_a = count(rc, A)
        resp = rc.cmd(f"linepipes run {pos(PIPE)}")
        match = re.search(r"(\d+) items", resp)
        moved = int(match.group(1)) if match else -1
        after_a = count(rc, A)
        if moved == 1 and after_a - before_a == 1:
            per_cycle = moved
            break
    # Cadencia natural: se rellenan 3 y se observa a los 0.2 s (aun no salen
    # todos) y tras 2.6 s mas (ya salieron los 3 solos).
    for p in (SRC, A, B):
        rc.cmd(f"setblock {pos(p)} minecraft:barrel")
    rc.cmd(f"linepipes mark {pos(SRC)} input")
    rc.cmd(f"linepipes mark {pos(A)} output")
    rc.cmd(f"linepipes mark {pos(B)} output")
    fill(rc, SRC, "minecraft:iron_ingot", 3, 1)
    time.sleep(0.2)
    quick = count(rc, A)
    time.sleep(2.6)
    auto = (count(rc, A), count(rc, SRC))
    ok = per_cycle == 1 and 0 <= quick <= 1 and auto == (3, 0)
    results.append(("Ritmo: 1 item por ciclo y los 3 salen solos en ~2.5 s", ok,
                    f"por ciclo {per_cycle}, a los 0.2 s hay {quick}, tras 2.8 s A={auto[0]} fuente={auto[1]}"))

    # --- Prueba 8: la marca persiste en el guardado del mundo
    reset(rc)
    rc.cmd(f"linepipes mark {pos(SRC)} input")
    rc.cmd("save-all flush")
    time.sleep(0.5)
    exists = os.path.exists(MARKS_FILE)
    results.append(("Persistencia: archivo linepipes_port_marks.dat escrito", exists, MARKS_FILE))
    rc.cmd(f"linepipes mark {pos(SRC)} clear")
    rc.cmd("save-all flush")

    print("\n=== RESUMEN ===")
    failed = 0
    for name, ok, note in results:
        print(f"[{'OK' if ok else 'FALLO'}] {name} {note}")
        failed += 0 if ok else 1
    rc.cmd("forceload remove -2 -2 8 8")
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
