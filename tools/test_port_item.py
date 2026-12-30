"""Prueba del item Puerto de conexion en el servidor Forge de prueba.

Comprueba que el puerto es un objeto aparte de la tuberia: sin puerto
instalado no hay flujo, se instala por comando en la cara que toca el
inventario, se puede quitar y deja de ser destino, y se guarda en NBT.

Uso: python tools\\test_port_item.py
Requiere el servidor encendido con RCON en 127.0.0.1:25575 y password prueba123.
"""

import re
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


def port(rc, pipe, face, rest):
    return rc.cmd(f"linepipes port {pos(pipe)} {face} {rest}")


def iron(rc, p):
    return count_items(rc, p).get("minecraft:iron_ingot", 0)


def counts(rc):
    return (iron(rc, SRC), iron(rc, A), iron(rc, B))


def reset(rc, ports=True):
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
    for x in (1, 2, 3):
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
    if ports:
        port(rc, P1, "west", "install")
        port(rc, P2, "south", "install")
        port(rc, P3, "south", "install")
    time.sleep(0.3)
    for p in (SRC, A, B):
        rc.cmd(f"linepipes mark {pos(p)} clear")


def port_bytes(rc, pipe):
    body = rc.cmd(f"data get block {pos(pipe)} Ports")
    return [value.lower() for value in re.findall(r"\d+[bB]", body)]


def main():
    rc = Rcon()
    results = []

    # --- 1: el item existe y su receta esta cargada
    reset(rc, ports=False)
    recipes = rc.cmd("linepipes recipes")
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=2,distance=..3]")
    summon = rc.cmd('summon minecraft:item 1 100 2 {Item:{id:"linepipes:port",Count:1b}}')
    data = rc.cmd(
        "data get entity @e[type=minecraft:item,x=1,y=100,z=2,distance=..1,limit=1] Item")
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=2,distance=..3]")
    ok = ("linepipes:port: cargada" in recipes and "linepipes:port" in data
          and "unknown" not in (summon or "").lower())
    results.append(("Item linepipes:port registrado y receta cargada", ok,
                    f"recetas={recipes!r} data={data[:110]!r}"))

    # --- 2: sin puertos instalados la red no mueve nada aunque las flechas
    #        y los modos automaticos esten bien puestos
    reset(rc, ports=False)
    fill(rc, SRC, "minecraft:iron_ingot", 8, 1)
    moved = run_cycles(rc, 10)
    got = counts(rc)
    info = rc.cmd(f"linepipes info {pos(P1)}")
    ok = moved == 0 and got == (8, 0, 0) and "Puertos: 0" in info
    results.append(("Sin puertos instalados no hay flujo (0 movidos, fuente intacta)", ok,
                    f"movidos={moved} estado={got} info={info.splitlines()[-1:]!r}"))

    # --- 3: instalar puertos por comando en las caras que tocan los barriles
    reset(rc, ports=False)
    r_src = port(rc, P1, "west", "install")
    r_a = port(rc, P2, "south", "install")
    r_b = port(rc, P3, "south", "install")
    info = rc.cmd(f"linepipes info {pos(P1)}")
    fill(rc, SRC, "minecraft:iron_ingot", 8, 1)
    moved = run_cycles(rc, 90)
    got = counts(rc)
    ok = ("Puerto instalado" in r_src and "Puerto instalado" in r_a
          and "Puerto instalado" in r_b and "Puertos: 3" in info
          and got == (0, 8, 0))
    results.append(("Con puertos instalados en SRC y A/B, los 8 objetos van a A", ok,
                    f"movidos={moved} estado={got}"))

    # --- 4: install rechaza caras sin inventario y repetidas; los filtros
    #        por comando exigen un puerto instalado en esa cara
    reset(rc, ports=False)
    bad_face = port(rc, P1, "north", "install")
    no_port_filter = port(rc, P1, "west", "extract add minecraft:iron_ingot")
    no_port_list = port(rc, P1, "west", "extract list")
    first = port(rc, P1, "west", "install")
    again = port(rc, P1, "west", "install")
    ok = ("no toca ningun inventario" in bad_face.lower()
          and "no tiene un puerto instalado" in no_port_filter.lower()
          and "no tiene un puerto instalado" in no_port_list.lower()
          and "Puerto instalado" in first and "ya tiene un puerto instalado" in again
          and port_bytes(rc, P1) == ["0b", "0b", "0b", "0b", "1b", "0b"])
    results.append(("install rechaza caras sin inventario y puertos repetidos; filtros exigen puerto",
                    ok, f"{bad_face!r} | {no_port_filter!r} | {again!r}"))

    # --- 5: quitar el puerto de A lo saca de destinos y devuelve/borra sus
    #        filtros; al reinstalarlo vuelve a recibir
    reset(rc, ports=True)
    port(rc, P2, "south", "insert add minecraft:iron_ingot")
    before = port(rc, P2, "south", "insert list")
    removed = port(rc, P2, "south", "remove")
    missing = port(rc, P2, "south", "remove")
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    run_cycles(rc, 90)
    bypass = counts(rc)
    reinstalled = port(rc, P2, "south", "install")
    after = port(rc, P2, "south", "insert list")
    # Vacia B para que la demanda no tape la preferencia por A al reinstalar su puerto.
    rc.cmd(f"setblock {pos(B)} minecraft:air")
    rc.cmd(f"setblock {pos(B)} minecraft:barrel")
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    run_cycles(rc, 90)
    back = counts(rc)
    ok = ("1/3" in before and "Puerto quitado" in removed
          and "no tiene ningun puerto instalado" in missing
          and bypass == (0, 0, 4) and "Puerto instalado" in reinstalled
          and "0/3" in after and back == (0, 4, 0))
    results.append(("Quitar el puerto de A deriva los 4 objetos a B y limpia su filtro; reinstalarlo lo reactiva",
                    ok, f"antes={before!r} sinA={bypass} tras={back} filtro={after!r}"))

    # --- 6: quitar el puerto de la fuente corta toda la salida
    reset(rc, ports=True)
    port(rc, P1, "west", "remove")
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    run_cycles(rc, 10)
    blocked = counts(rc)
    port(rc, P1, "west", "install")
    run_cycles(rc, 90)
    flowing = counts(rc)
    ok = blocked == (4, 0, 0) and flowing == (0, 4, 0)
    results.append(("Quitar el puerto de la fuente bloquea la salida; reinstalarlo la reabre",
                    ok, f"sinPuerto={blocked} conPuerto={flowing}"))

    # --- 7: el estado de los puertos se guarda en el NBT del bloque (Ports)
    reset(rc, ports=True)
    p1 = port_bytes(rc, P1)
    p2 = port_bytes(rc, P2)
    p3 = port_bytes(rc, P3)
    nbt = rc.cmd(f"data get block {pos(P2)}")
    ok = (p1 == ["0b", "0b", "0b", "0b", "1b", "0b"]
          and p2 == ["0b", "0b", "0b", "1b", "0b", "0b"]
          and p3 == ["0b", "0b", "0b", "1b", "0b", "0b"]
          and "Ports" in nbt)
    results.append(("Persistencia: los puertos instalados viven en el NBT Ports del tubo",
                    ok, f"P1={p1} P2={p2} P3={p3}"))

    # Deja los puertos instalados y guarda para comprobar la persistencia tras reiniciar.
    rc.cmd("save-all flush")
    time.sleep(0.4)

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
