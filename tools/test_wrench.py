"""Prueba de la llave de tuberia y las flechas manuales en el servidor de prueba.

Uso: python tools\\test_wrench.py
Requiere el servidor encendido con RCON en 127.0.0.1:25575 y password prueba123.
"""

import time

from test_linepipes import Rcon, count_items, fill, run_cycles

SRC = (0, 100, 0)
A = (2, 100, 1)
B = (3, 100, 1)
PIPE = (1, 100, 0)
PIPE2 = (2, 100, 0)
ALL_OUT = ("[north_arrow=out,south_arrow=out,east_arrow=out,west_arrow=out,"
           "up_arrow=out,down_arrow=out]")


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def reset(rc):
    """Tuberia nueva, sin girar ninguna flecha."""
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
    # Puertos en las caras que tocan los barriles (SRC oeste de P1; A y B sur).
    rc.cmd("linepipes port 1 100 0 west install")
    rc.cmd("linepipes port 2 100 0 south install")
    rc.cmd("linepipes port 3 100 0 south install")
    time.sleep(0.3)
    for p in (SRC, A, B):
        rc.cmd(f"linepipes mark {pos(p)} clear")


def has_state(rc, p, state):
    reply = rc.cmd(f"execute if block {pos(p)} linepipes:line_pipe{state}")
    return "passed" in reply.lower() and "failed" not in reply.lower()


def count(rc, p):
    return count_items(rc, p).get("minecraft:iron_ingot", 0)


def main():
    rc = Rcon()
    results = []

    # --- 1: toda tuberia nueva nace con las seis flechas hacia fuera
    reset(rc)
    ok = has_state(rc, PIPE, ALL_OUT)
    results.append(("Tuberia nueva: las 6 flechas nacen en out", ok, ""))

    # --- 2: el comando gira la flecha del brazo pedido y solo de ese
    r_in = rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    west_in = has_state(rc, PIPE, "[west_arrow=in,east_arrow=out,up_arrow=out]")
    r_up = rc.cmd(f"linepipes arrow {pos(PIPE)} up dentro")
    up_in = has_state(rc, PIPE, "[up_arrow=in,down_arrow=out]")
    r_toggle = rc.cmd(f"linepipes arrow {pos(PIPE)} west toggle")
    west_out = has_state(rc, PIPE, "[west_arrow=out,up_arrow=in]")
    r_girar = rc.cmd(f"linepipes arrow {pos(PIPE)} up girar")
    up_out = has_state(rc, PIPE, ALL_OUT)
    r_bad = rc.cmd(f"linepipes arrow {pos(PIPE)} west sideways")
    r_barrel = rc.cmd(f"linepipes arrow {pos(SRC)} west in")
    ok = (west_in and up_in and west_out and up_out and "west: in" in r_in
          and "entra al tubo" in r_in and "up: in" in r_up and "west: out" in r_toggle
          and "up: out" in r_girar and "Direccion invalida" in r_bad
          and "no tiene una tuberia" in r_barrel)
    results.append(("Comando arrow: in/dentro, toggle/girar, solo el brazo pedido y errores",
                    ok, f"in={r_in!r} toggle={r_toggle!r} malo={r_bad!r}"))

    # --- 3: el estado de las flechas admite las 6 caras y se puede fijar con setblock
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe[north_arrow=in,south_arrow=in,"
           "east_arrow=in,west_arrow=in,up_arrow=in,down_arrow=in]")
    time.sleep(0.2)
    ok = has_state(rc, PIPE, "[north_arrow=in,south_arrow=in,east_arrow=in,west_arrow=in,"
                             "up_arrow=in,down_arrow=in]")
    results.append(("Blockstate: las 6 propiedades <cara>_arrow existen y aceptan in", ok, ""))

    # --- 4: receta de la llave cargada y item registrado
    reset(rc)
    recipes = rc.cmd("linepipes recipes")
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=2,distance=..3]")
    summon = rc.cmd('summon minecraft:item 1 100 2 {Item:{id:"linepipes:pipe_wrench",Count:1b}}')
    data = rc.cmd("data get entity @e[type=minecraft:item,x=1,y=100,z=2,distance=..1,limit=1] Item")
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=2,distance=..3]")
    ok = ("linepipes:pipe_wrench: cargada" in recipes and "linepipes:port_marker: cargada" in recipes
          and "linepipes:line_pipe: cargada" in recipes and "linepipes:pipe_wrench" in data)
    results.append(("Receta pipe_wrench cargada e item linepipes:pipe_wrench registrado", ok,
                    f"recetas={recipes!r} data={data[:90]!r}"))

    # --- 5: girar flechas con el comando (lo mismo que hace la llave) basta
    #       para que los objetos salgan de la fuente; todo sigue en modo auto
    reset(rc)
    fill(rc, SRC, "minecraft:iron_ingot", 3, 1)
    idle = run_cycles(rc, 6)
    before = (count(rc, SRC), count(rc, A))
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE2)} west in")
    moved = run_cycles(rc, 10)
    after = (count(rc, SRC), count(rc, A), count(rc, B))
    ok = idle == 0 and before == (3, 0) and moved >= 1 and after == (0, 3, 0)
    results.append(("Flechas en la fuente y el tronco: sin tocar modos, 3 objetos van a A", ok,
                    f"parado={idle} antes={before} movidos={moved} despues={after}"))

    # Deja flechas conocidas en el mundo y guarda para comprobar la persistencia.
    rc.cmd(f"linepipes arrow {pos(PIPE)} up in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east in")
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
