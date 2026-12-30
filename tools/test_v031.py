"""Pruebas del paquete de correcciones 0.3.1 en el servidor Forge de prueba.

Cubre:
  1. Drops al romper una tuberia: rotura sin jugador (setblock/servidor) y, si
     hay un bot de pruebas disponible, rotura real de jugador en supervivencia
     (con drops) y en creativo (sin puertos ni filtros en el suelo).
  2. Comandos port ... remove (devuelve el item linepipes:port y los objetos de
     sus filtros) y port ... clear (deja caer los objetos del filtro sin perder
     la lista de filtros del otro lado ni el puerto).
  3. Destino de mayor prioridad que no acepta el item (estacion de pociones con
     hierro): no detiene la linea, el item pasa al siguiente destino valido.

Uso: python tools\\test_v031.py
Requiere el servidor encendido con RCON en 127.0.0.1:25575 y password prueba123.

Las dos pruebas de rotura por jugador necesitan un cliente bot (mineflayer).
Si no esta disponible se marcan como OMITIDA y el resto se ejecuta igual.
Para prepararlo:  cd tools/bot && npm install
"""

import os
import re
import shutil
import subprocess
import sys
import time

from test_linepipes import Rcon, count_items, fill, run_cycles

SRC = (0, 100, 0)
P1 = (1, 100, 0)
P2 = (2, 100, 0)
P3 = (3, 100, 0)
A = (2, 100, 1)
B = (3, 100, 1)

BOT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot")


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def port(rc, pipe, face, rest):
    return rc.cmd(f"linepipes port {pos(pipe)} {face} {rest}")


def iron(rc, p):
    return count_items(rc, p).get("minecraft:iron_ingot", 0)


def setup(rc, a_block="minecraft:barrel"):
    """Tubo 0 -> 1 -> 2 con fuente en SRC, destinos en A y B y puertos puestos."""
    rc.cmd("forceload add -2 -2 8 8")
    rc.cmd("fill -2 99 -2 8 101 4 minecraft:air")
    # H8-F6: al romper una tuberia con puertos queda un bloque suelto; una
    # segunda pasada de aire deja el area limpia antes de montar la siguiente.
    rc.cmd("fill -2 99 -2 8 101 4 minecraft:air")
    rc.cmd("setblock 0 100 0 minecraft:barrel")
    rc.cmd(f"setblock {pos(A)} {a_block}")
    rc.cmd(f"setblock {pos(B)} minecraft:barrel")
    for p in (P1, P2, P3):
        rc.cmd(f"setblock {pos(p)} linepipes:line_pipe")
    # Plataforma solida bajo la zona del tubo: lo que caiga al romperlo se
    # queda junto a el (sin rebotar fuera del alcance de la prueba).
    rc.cmd("fill 0 99 -3 4 99 3 minecraft:stone")
    for x in (1, 2, 3):
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
    port(rc, P1, "west", "install")
    port(rc, P2, "south", "install")
    port(rc, P3, "south", "install")
    time.sleep(0.2)
    for p in (SRC, A, B):
        rc.cmd(f"linepipes mark {pos(p)} clear")
        rc.cmd(f"linepipes priority {pos(P2)} south 0")
    kill_drops(rc)


def kill_drops(rc, p=P1):
    rc.cmd(f"kill @e[type=minecraft:item,x={p[0]},y={p[1]},z={p[2]},distance=..5]")


def drops(rc, p=P1):
    """Cuenta los objetos tirados al suelo cerca de p: {id: cantidad}."""
    body = rc.cmd(
        f"execute as @e[type=minecraft:item,x={p[0]},y={p[1]},z={p[2]},distance=..5]"
        " run data get entity @s Item")
    counts = {}
    for match in re.finditer(r'id:\s*"([^"]+)"[^}]*?Count:\s*(\d+)b', body):
        key = match.group(1)
        counts[key] = counts.get(key, 0) + int(match.group(2))
    return counts


def port_bytes(rc, pipe):
    body = rc.cmd(f"data get block {pos(pipe)} Ports")
    return [value.lower() for value in re.findall(r"\d+[bB]", body)]


def bot_available():
    if shutil.which("node") is None:
        return False
    return os.path.isdir(os.path.join(BOT_DIR, "node_modules", "mineflayer"))


def break_with_bot(rc, pipe, gamemode, bot_name="LpTestBot"):
    """Ordena al bot romper la tuberia en el modo indicado; True si lo logro."""
    if not bot_available():
        return None
    rc.cmd(f"op {bot_name}")
    # El bot se coloca a tres bloques del tubo, de pie sobre una barrera:
    # asi mira al tubo, lo alcanza y no recoge lo que caiga al suelo.
    rc.cmd(f"setblock {pipe[0] + 3} {pipe[1] - 1} {pipe[2]} minecraft:barrier")
    script = os.path.join(BOT_DIR, "break_block.mjs")
    result = subprocess.run(
        ["node", script, "127.0.0.1", "25565", bot_name,
         str(pipe[0]), str(pipe[1]), str(pipe[2]), gamemode],
        cwd=BOT_DIR, capture_output=True, text=True, timeout=90)
    sys.stdout.write(result.stdout)
    if result.returncode != 0:
        sys.stdout.write(result.stderr)
    time.sleep(0.5)
    still = rc.cmd(f"execute if block {pos(pipe)} linepipes:line_pipe")
    return result.returncode == 0 and "Test passed" not in still


def main():
    rc = Rcon()
    results = []

    # --- 1: rotura sin jugador (setblock): H8-F6 deja el puerto en un bloque suelto
    setup(rc)
    port(rc, P2, "south", "extract add minecraft:iron_ingot")
    port(rc, P2, "south", "insert add minecraft:copper_ingot")
    kill_drops(rc, P2)
    rc.cmd(f"setblock {pos(P2)} minecraft:air")
    time.sleep(0.15)
    got = drops(rc, P2)
    loose = rc.cmd(f"execute if block {pos(P2)} linepipes:loose_attachment")
    ports = rc.cmd(f"data get block {pos(P2)} Ports")
    filters = rc.cmd(f"data get block {pos(P2)} PortFilters")
    ok = (got == {} and "Test passed" in loose and "south" in filters
          and "iron_ingot" in filters and "copper_ingot" in filters
          and "1B" in ports)
    results.append(("Rotura sin jugador: el puerto y sus filtros quedan intactos en el bloque suelto, sin drops",
                    ok, f"drops={got} loose={loose.strip()} ports={ports[-40:]!r} filters_ok={'iron_ingot' in filters and 'copper_ingot' in filters}"))

    # --- 2: comando port ... remove: devuelve el item del puerto y los filtros
    setup(rc)
    port(rc, P2, "south", "extract add minecraft:iron_ingot")
    port(rc, P2, "south", "extract add minecraft:gold_ingot")
    port(rc, P2, "south", "insert add minecraft:copper_ingot")
    kill_drops(rc, P2)
    removed = port(rc, P2, "south", "remove")
    got = drops(rc, P2)
    extract_after = port(rc, P2, "south", "extract list")
    insert_after = port(rc, P2, "south", "insert list")
    nbt_filters = rc.cmd(f"data get block {pos(P2)} PortFilters")
    ports_after = port_bytes(rc, P2)
    expected = {"linepipes:port": 1, "minecraft:iron_ingot": 1,
                "minecraft:gold_ingot": 1, "minecraft:copper_ingot": 1}
    # Sin puerto instalado, los comandos de filtro responden que no hay puerto;
    # el NBT de filtros del tubo queda vacio.
    ok = (got == expected and "Puerto quitado" in removed
          and "no tiene un puerto instalado" in extract_after.lower()
          and "no tiene un puerto instalado" in insert_after.lower()
          and "iron_ingot" not in nbt_filters and "copper_ingot" not in nbt_filters
          and ports_after == ["0b", "0b", "0b", "0b", "0b", "0b"])
    results.append(("Comando port ... remove: devuelve linepipes:port y los objetos de sus filtros",
                    ok, f"drops={got} puertos={ports_after}"))

    # --- 3: comando port ... clear: deja caer solo los objetos de ese filtro
    setup(rc)
    port(rc, P2, "south", "extract add minecraft:iron_ingot")
    port(rc, P2, "south", "extract add minecraft:gold_ingot")
    port(rc, P2, "south", "insert add minecraft:copper_ingot")
    kill_drops(rc, P2)
    cleared = port(rc, P2, "south", "extract clear")
    got = drops(rc, P2)
    extract_after = port(rc, P2, "south", "extract list")
    insert_after = port(rc, P2, "south", "insert list")
    ports_after = port_bytes(rc, P2)
    expected = {"minecraft:iron_ingot": 1, "minecraft:gold_ingot": 1}
    # La lista de extraccion queda vacia (0/3); la de insercion y el puerto siguen.
    ok = (got == expected and "borrado" in cleared
          and "0/3" in extract_after and "1/3" in insert_after
          and "minecraft:copper_ingot" in insert_after
          and ports_after == ["0b", "0b", "0b", "1b", "0b", "0b"])
    results.append(("Comando port ... clear: los objetos del filtro caen al suelo y el puerto sigue",
                    ok, f"drops={got} extraer={extract_after!r} insertar={insert_after!r}"))

    # --- 3b: tras el clear el filtro ya no restringe y el flujo funciona.
    # El filtro de insercion de A (lista blanca de cobre) sigue puesto: el cobre
    # sale de la fuente y entra en A; antes del clear estaba bloqueado.
    kill_drops(rc, P2)
    fill(rc, SRC, "minecraft:copper_ingot", 4, 1)
    run_cycles(rc, 90)
    copper_a = count_items(rc, A).get("minecraft:copper_ingot", 0)
    copper_src = count_items(rc, SRC).get("minecraft:copper_ingot", 0)
    ok = copper_a == 4 and copper_src == 0
    results.append(("Tras clear el filtro de extraccion deja salir el cobre hacia A",
                    ok, f"cobre SRC={copper_src} A={copper_a} B={count_items(rc, B)}"))

    # --- 4: destino de mayor prioridad que no acepta el item no bloquea la linea
    setup(rc, a_block="minecraft:brewing_stand")
    rc.cmd(f"linepipes priority {pos(P2)} south 5")
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    run_cycles(rc, 90)
    stand = count_items(rc, A)
    got = (iron(rc, SRC), iron(rc, B))
    ok = got == (0, 4) and iron(rc, A) == 0 and "iron_ingot" not in str(stand)
    results.append(("El puesto de pociones (prioridad 5) no acepta hierro: los 4 objetos caen a B",
                    ok, f"SRC/B={got} pociones={stand}"))

    # --- 4b: el mismo puesto si acepta botellas de vidrio (desde los lados solo
    #         admite botellas y polvo de blaze; la ranura de ingredientes es solo por arriba)
    setup(rc, a_block="minecraft:brewing_stand")
    rc.cmd(f"linepipes priority {pos(P2)} south 5")
    rc.cmd(f"item replace block {pos(SRC)} container.0 with minecraft:glass_bottle 3")
    rc.cmd(f"item replace block {pos(SRC)} container.1 with minecraft:iron_ingot 3")
    run_cycles(rc, 120)
    stand = count_items(rc, A)
    ok = (stand.get("minecraft:glass_bottle", 0) == 3 and iron(rc, B) == 3
          and iron(rc, A) == 0 and iron(rc, SRC) == 0
          and count_items(rc, SRC) == {})
    results.append(("Espacio real por objeto: el puesto recibe 3 botellas y el hierro va a B",
                    ok, f"pociones={stand} SRC={count_items(rc, SRC)} B={count_items(rc, B)}"))

    # --- 5 y 6: rotura real por jugador (bot) en supervivencia y en creativo
    for gamemode, label, expect_drops in (
            ("survival", "Jugador en supervivencia rompe la tuberia: cae solo la tuberia; puerto y filtros quedan en el bloque suelto", True),
            ("creative", "Jugador en creativo rompe la tuberia: no cae nada; puerto y filtros quedan en el bloque suelto", False)):
        setup(rc)
        port(rc, P2, "south", "extract add minecraft:iron_ingot")
        port(rc, P2, "south", "insert add minecraft:copper_ingot")
        kill_drops(rc, P2)
        if not bot_available():
            results.append((label, None, "OMITIDA: falta node o tools/bot/node_modules/mineflayer"))
            continue
        broke = break_with_bot(rc, P2, gamemode)
        got = drops(rc, P2)
        # H8-F6: el puerto/filtros quedan en el bloque suelto; en supervivencia
        # solo cae el item de la tuberia, en creativo no cae nada.
        loose = "Test passed" in rc.cmd(f"execute if block {pos(P2)} linepipes:loose_attachment")
        missing = {"linepipes:line_pipe": 1} if expect_drops else {}
        ok = bool(broke) and got == missing and loose
        results.append((label, ok, f"roto={broke} drops={got} loose={loose}"))

    print("\n=== RESUMEN ===")
    failed = 0
    skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag = "OMITIDA"
            skipped += 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name} {note}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    kill_drops(rc, P1)
    kill_drops(rc, P2)
    rc.cmd(f"setblock {pos(P2)} minecraft:air")
    rc.cmd(f"setblock {P2[0] + 3} {P2[1] - 1} {P2[2]} minecraft:air")
    rc.cmd(f"setblock {pos(A)} minecraft:barrel")
    rc.cmd("forceload remove -2 -2 8 8")
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
