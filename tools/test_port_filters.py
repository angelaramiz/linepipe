"""Prueba de los filtros del puerto de conexion (extraccion e insercion).

Uso: python tools\\test_port_filters.py
Requiere el servidor encendido con RCON en 127.0.0.1:25575 y password prueba123.
"""

import time

from test_linepipes import Rcon, count_items, fill, run_cycles

SRC = (0, 100, 0)
P1 = (1, 100, 0)
P2 = (2, 100, 0)
A = (2, 100, 1)
NAMED = "minecraft:iron_ingot{LinePipesTest:1b}"


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def setup(rc):
    rc.cmd("forceload add -2 -2 8 8")
    rc.cmd("fill -2 99 -2 8 101 4 minecraft:air")
    rc.cmd("setblock 0 100 0 minecraft:barrel")
    rc.cmd("setblock 2 100 1 minecraft:barrel")
    rc.cmd("setblock 1 100 0 linepipes:line_pipe")
    rc.cmd("setblock 2 100 0 linepipes:line_pipe")
    # Flechas al este: SRC (oeste de P1) es fuente, A (sur de P2) es destino.
    # Puertos instalados en esas dos caras (sin puerto no hay flujo).
    rc.cmd("linepipes arrow 1 100 0 west in")
    rc.cmd("linepipes arrow 2 100 0 west in")
    rc.cmd("linepipes port 1 100 0 west install")
    rc.cmd("linepipes port 2 100 0 south install")
    time.sleep(0.3)
    for p in (SRC, A):
        rc.cmd(f"linepipes mark {pos(p)} clear")


def put(rc, p, slot, item, amount):
    rc.cmd(f"item replace block {pos(p)} container.{slot} with {item} {amount}")


def iron(rc, p):
    return count_items(rc, p).get("minecraft:iron_ingot", 0)


def copper(rc, p):
    return count_items(rc, p).get("minecraft:copper_ingot", 0)


def raw(rc, p):
    return rc.cmd(f"data get block {pos(p)} Items")


def port(rc, pipe, face, side, rest):
    return rc.cmd(f"linepipes port {pos(pipe)} {face} {side} {rest}")


def main():
    rc = Rcon()
    results = []

    # --- 1: filtro de extraccion con lista blanca: solo sale el cobre
    setup(rc)
    put(rc, SRC, 0, "minecraft:copper_ingot", 8)
    put(rc, SRC, 1, "minecraft:iron_ingot", 8)
    r_white = port(rc, P1, "west", "extract", "whitelist")
    r_add = port(rc, P1, "west", "extract", "add minecraft:copper_ingot")
    listing = port(rc, P1, "west", "extract", "list")
    run_cycles(rc, 90)
    ok = (copper(rc, A) == 8 and iron(rc, A) == 0
          and copper(rc, SRC) == 0 and iron(rc, SRC) == 8
          and "anadido" in r_add and "lista blanca" in listing
          and "metadatos no" in listing and "1/9" in listing
          and "minecraft:copper_ingot" in listing)
    results.append(("Extraccion lista blanca: sale el cobre y el hierro se queda",
                    ok, f"add={r_add!r} lista={listing!r} A=({copper(rc, A)},{iron(rc, A)}) "
                        f"SRC=({copper(rc, SRC)},{iron(rc, SRC)})"))

    # --- 2: filtro de extraccion con lista negra: el cobre no sale, el hierro si
    setup(rc)
    put(rc, SRC, 0, "minecraft:copper_ingot", 5)
    put(rc, SRC, 1, "minecraft:iron_ingot", 5)
    port(rc, P1, "west", "extract", "blacklist")
    port(rc, P1, "west", "extract", "add minecraft:copper_ingot")
    run_cycles(rc, 90)
    got = (copper(rc, SRC), iron(rc, SRC), copper(rc, A), iron(rc, A))
    results.append(("Extraccion lista negra: bloquea el cobre y deja salir el hierro",
                    got == (5, 0, 0, 5), f"SRC/A={got}"))

    # --- 3: filtro de insercion con lista blanca: a A solo entra el hierro
    setup(rc)
    put(rc, SRC, 0, "minecraft:copper_ingot", 6)
    put(rc, SRC, 1, "minecraft:iron_ingot", 6)
    r_add = port(rc, P2, "south", "insert", "add minecraft:iron_ingot")
    run_cycles(rc, 90)
    got = (copper(rc, SRC), iron(rc, SRC), copper(rc, A), iron(rc, A))
    ok = got == (6, 0, 0, 6) and "anadido" in r_add
    results.append(("Insercion lista blanca: a A solo entra el hierro; el cobre se queda",
                    ok, f"SRC/A={got} add={r_add!r}"))

    # --- 4: filtro de insercion con lista negra: a A entra todo menos el hierro
    setup(rc)
    put(rc, SRC, 0, "minecraft:copper_ingot", 4)
    put(rc, SRC, 1, "minecraft:iron_ingot", 4)
    port(rc, P2, "south", "insert", "blacklist")
    port(rc, P2, "south", "insert", "add minecraft:iron_ingot")
    run_cycles(rc, 90)
    got = (copper(rc, SRC), iron(rc, SRC), copper(rc, A), iron(rc, A))
    results.append(("Insercion lista negra: el hierro no entra en A y el cobre si",
                    got == (0, 4, 4, 0), f"SRC/A={got}"))

    # --- 5: metadatos desactivados (por defecto): el filtro por id vale para
    #        cualquier variante con NBT (el hierro normal y el renombrado salen)
    setup(rc)
    put(rc, SRC, 0, "minecraft:iron_ingot", 4)
    put(rc, SRC, 1, NAMED, 4)
    port(rc, P1, "west", "extract", "whitelist")
    port(rc, P1, "west", "extract", "add minecraft:iron_ingot")
    run_cycles(rc, 90)
    ok = iron(rc, A) == 8 and iron(rc, SRC) == 0
    results.append(("Metadatos off: filtro de hierro normal tambien saca el hierro con NBT",
                    ok, f"hierro A={iron(rc, A)} SRC={iron(rc, SRC)}"))

    # --- 6: metadatos activados: el filtro de hierro normal ya no saca la
    #        variante con NBT; solo sale el hierro normal
    setup(rc)
    put(rc, SRC, 0, "minecraft:iron_ingot", 4)
    put(rc, SRC, 1, NAMED, 4)
    r_meta = port(rc, P1, "west", "extract", "meta on")
    port(rc, P1, "west", "extract", "whitelist")
    port(rc, P1, "west", "extract", "add minecraft:iron_ingot")
    listing = port(rc, P1, "west", "extract", "list")
    run_cycles(rc, 90)
    leftover = raw(rc, SRC)
    ok = (iron(rc, A) == 4 and iron(rc, SRC) == 4 and "LinePipesTest" in leftover
          and "metadatos si" in listing and "si." in r_meta)
    results.append(("Metadatos on: el filtro normal solo saca el hierro normal; el NBT se queda",
                    ok, f"hierro A={iron(rc, A)} SRC={iron(rc, SRC)} lista={listing!r}"))

    # --- 7: metadatos activados con el hierro con NBT en el filtro: solo sale esa variante
    setup(rc)
    put(rc, SRC, 0, "minecraft:iron_ingot", 3)
    put(rc, SRC, 1, NAMED, 3)
    port(rc, P1, "west", "extract", "meta on")
    r_add = port(rc, P1, "west", "extract", f"add {NAMED}")
    run_cycles(rc, 90)
    placed = raw(rc, A)
    ok = iron(rc, A) == 3 and iron(rc, SRC) == 3 and "LinePipesTest" in placed and "anadido" in r_add
    results.append(("Metadatos on + filtro con NBT: solo sale el hierro con ese NBT",
                    ok, f"hierro A={iron(rc, A)} SRC={iron(rc, SRC)} add={r_add!r}"))

    # --- 8: metadatos activados en el filtro de insercion: a A solo entra la
    #        variante que coincide, el hierro normal se queda en la fuente
    setup(rc)
    put(rc, SRC, 0, "minecraft:iron_ingot", 3)
    put(rc, SRC, 1, NAMED, 3)
    port(rc, P2, "south", "insert", "meta on")
    port(rc, P2, "south", "insert", "whitelist")
    port(rc, P2, "south", "insert", "add minecraft:iron_ingot")
    run_cycles(rc, 90)
    placed = raw(rc, A)
    ok = (iron(rc, A) == 3 and iron(rc, SRC) == 3 and "LinePipesTest" not in placed)
    results.append(("Insercion con metadatos on: solo entra el hierro normal, no el NBT",
                    ok, f"hierro A={iron(rc, A)} SRC={iron(rc, SRC)}"))

    # --- 9: comandos de lista: repetido rechazado, lista llena y clear
    setup(rc)
    first = port(rc, P1, "west", "extract", "add minecraft:iron_ingot")
    dup = port(rc, P1, "west", "extract", "add minecraft:iron_ingot")
    added = 1
    items = ["copper_ingot", "gold_ingot", "diamond", "emerald", "coal", "redstone",
             "lapis_lazuli", "quartz"]
    for material in items:
        if port(rc, P1, "west", "extract", f"add minecraft:{material}").find("anadido") >= 0:
            added += 1
    full = port(rc, P1, "west", "extract", "add minecraft:netherite_ingot")
    before = port(rc, P1, "west", "extract", "list")
    cleared = port(rc, P1, "west", "extract", "clear")
    after = port(rc, P1, "west", "extract", "list")
    ok = ("anadido" in first and "no se pudo anadir" in dup and added == 9
          and "9/9" in before and "no se pudo anadir" in full
          and "borrado" in cleared and "0/9" in after)
    results.append(("Lista: 9 entradas maximo, repetidos rechazados y clear la vacia",
                    ok, f"added={added} before={before!r} full={full!r} after={after!r}"))

    # --- 10: los filtros y los ajustes se guardan en el bloque (NBT PortFilters)
    setup(rc)
    port(rc, P1, "west", "extract", "blacklist")
    port(rc, P1, "west", "extract", "meta on")
    port(rc, P1, "west", "extract", "add minecraft:copper_ingot")
    port(rc, P2, "south", "insert", "blacklist")
    port(rc, P2, "south", "insert", "add minecraft:iron_ingot")
    nbt = rc.cmd("data get block 1 100 0 PortFilters")
    ok = ("west" in nbt and "copper_ingot" in nbt and "MatchNbt: 1b" in nbt
          and "Whitelist: 0b" in nbt)
    results.append(("Persistencia: los filtros viven en el NBT PortFilters del tubo", ok,
                    f"nbt={nbt[:220]!r}"))

    # Deja filtros y ajustes conocidos para comprobar la persistencia tras reiniciar.
    port(rc, P1, "west", "extract", "blacklist")
    port(rc, P1, "west", "extract", "meta on")
    port(rc, P1, "west", "extract", "add minecraft:copper_ingot")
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
