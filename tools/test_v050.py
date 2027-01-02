"""Pruebas de la version 0.5.0 en el servidor Forge de prueba.

Cubre:
  1. Prioridad y orden por comando: valores en /linepipes info, NBT, persistencia
     tras guardar y recargar el chunk, efecto real en el despacho e invalidacion
     inmediata de la cache de red al cambiarlos.
  2. Pantalla del puerto con bot mineflayer (protocolo vanilla + paquetes Forge):
     encabezado con cara e inventario conectado, botones -/+ de prioridad y
     orden sincronizados por ContainerData y persistidos en el BlockEntity,
     clamp 0..99, y efecto en el despacho de los cambios hechos desde la GUI.
  3. Shift-clic del inventario del jugador hacia las 9 casillas visibles del
     modo activo (un solo objeto real, sin duplicar ni perder; si estan llenas
     no usa el filtro oculto) y de vuelta al inventario.
  4. Quitar un puerto agachado con la mano vacia: el item linepipes:port va
     primero al inventario del jugador; con el inventario lleno cae al suelo.

Uso: python tools/test_v050.py
Requiere el servidor encendido con RCON en 127.0.0.1:25575 y password prueba123.
Las pruebas de GUI y de quitar puerto con jugador usan tools/bot/port_gui.mjs
(node + mineflayer); si no esta disponible se marcan como OMITIDAS.
"""

import json
import os
import re
import select
import shutil
import subprocess
import sys
import time

from test_linepipes import Rcon, count_items, fill

ARENA_CLEAR = "fill -2 99 -4 8 102 5 minecraft:air"
ARENA_FLOOR = "fill -2 99 -4 8 99 5 minecraft:stone"
BOT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot")
BOT_SCRIPT = os.path.join(BOT_DIR, "port_gui.mjs")
BOT_NAME = "LpGuiBot"

PIPE = (1, 100, 0)
SRC = (0, 100, 0)
SOUTH_DEST = (1, 100, 1)
NORTH_DEST = (1, 100, -1)
DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)
FAR_PIPE = (1604, 100, 1604)
FAR_INV = (1603, 100, 1604)
FAR_CHUNK = "1600 1600"


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def clean(rc):
    # H8-F6: romper una tuberia con puertos/acoples coloca un bloque suelto en
    # el tick siguiente; se limpia dos veces para no dejar restos entre pruebas.
    for _ in range(2):
        rc.cmd(ARENA_CLEAR)
        rc.cmd(ARENA_FLOOR)
        rc.cmd("kill @e[type=minecraft:item,x=4,y=100,z=0,distance=..40]")
        time.sleep(0.12)


def kill_drops(rc, p=PIPE, radius=6):
    rc.cmd(f"kill @e[type=minecraft:item,x={p[0]},y={p[1]},z={p[2]},distance=..{radius}]")


def drops(rc, p=PIPE, radius=5):
    body = rc.cmd(
        f"execute as @e[type=minecraft:item,x={p[0]},y={p[1]},z={p[2]},distance=..{radius}]"
        " run data get entity @s Item")
    counts = {}
    for match in re.finditer(r'id:\s*"([^"]+)"[^}]*?Count:\s*(\d+)b', body):
        key = match.group(1)
        counts[key] = counts.get(key, 0) + int(match.group(2))
    return counts


def int_array(rc, p, key):
    body = rc.cmd(f"data get block {pos(p)} {key}")
    match = re.search(r"\[I;\s*([^\]]*)\]", body)
    if not match:
        return []
    return [int(value.strip()) for value in match.group(1).split(",") if value.strip()]


def port_bytes(rc, p):
    body = rc.cmd(f"data get block {pos(p)} Ports")
    return [value.lower() for value in re.findall(r"\d+[bB]", body)]


def filter_items(rc, p, face, side):
    body = rc.cmd(f"data get block {pos(p)} PortFilters.{face}.{side}.Items")
    return [(m.group(1), int(m.group(2)))
            for m in re.finditer(r'id:\s*"([^"]+)"[^}]*?Count:\s*(\d+)b', body)]


def player_items(rc, name=BOT_NAME):
    body = rc.cmd(f"data get entity {name} Inventory")
    counted = {}
    for chunk in re.findall(r"\{([^{}]*)\}", body):
        item = re.search(r'id:\s*"([^"]+)"', chunk)
        count = re.search(r"Count:\s*(\d+)b", chunk)
        if item and count:
            key = item.group(1)
            counted[key] = counted.get(key, 0) + int(count.group(1))
    return counted


def moved_in_run(rc, origin):
    body = rc.cmd(f"linepipes run {pos(origin)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def run_cycles(rc, origin, times):
    total = 0
    for _ in range(times):
        total += max(0, moved_in_run(rc, origin))
    return total


def info_has(rc, origin, *needles):
    body = rc.cmd(f"linepipes info {pos(origin)}")
    return all(needle in body for needle in needles), body


def bot_available():
    if shutil.which("node") is None:
        return False
    return os.path.isfile(BOT_SCRIPT) and os.path.isdir(
        os.path.join(BOT_DIR, "node_modules", "mineflayer"))


class PortBot:
    """Cliente de pruebas que abre la pantalla del puerto y pulsa sus controles."""

    def __init__(self, name=BOT_NAME):
        self.name = name
        self.proc = subprocess.Popen(
            ["node", BOT_SCRIPT, "127.0.0.1", os.environ.get("LINEPIPES_GAME_PORT", "25565"), name],
            cwd=BOT_DIR, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1)
        line = self._read(15000)
        if not line or line.get("event") != "ready":
            raise RuntimeError(f"el bot no arranco: {line}")

    def _read(self, timeout=12):
        ready, _, _ = select.select([self.proc.stdout], [], [], timeout)
        if not ready:
            return None
        raw = self.proc.stdout.readline()
        if not raw:
            return None
        raw = raw.strip()
        if not raw.startswith("{"):
            return None
        return json.loads(raw)

    def cmd(self, line):
        if self.proc.poll() is not None:
            return {"ok": False, "event": "dead", "error": "bot process exited"}
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()
        reply = self._read()
        if reply is None:
            return {"ok": False, "event": "timeout", "error": f"sin respuesta a {line}"}
        return reply

    def close(self):
        try:
            self.cmd("CLOSE")
            self.cmd("QUIT")
            self.proc.wait(timeout=3)
        except Exception:
            self.proc.kill()


def setup_single_port(rc, mode=None):
    """Tubo en PIPE junto a un barril al oeste, con puerto en la cara oeste."""
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(PIPE)} west install")
    if mode is not None:
        rc.cmd(f"linepipes mode {pos(PIPE)} west {mode}")
    time.sleep(0.08)


def setup_two_destinations(rc):
    """Fuente al oeste y dos destinos (sur y norte) a la misma distancia."""
    clean(rc)
    for p, block in ((SRC, "minecraft:barrel"),
                     (SOUTH_DEST, "minecraft:barrel"),
                     (NORTH_DEST, "minecraft:barrel"),
                     (PIPE, "linepipes:line_pipe")):
        rc.cmd(f"setblock {pos(p)} {block}")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} south out")
    rc.cmd(f"linepipes arrow {pos(PIPE)} north out")
    rc.cmd(f"linepipes port {pos(PIPE)} west install")
    rc.cmd(f"linepipes port {pos(PIPE)} south install")
    rc.cmd(f"linepipes port {pos(PIPE)} north install")
    time.sleep(0.1)


def reset_barrels(rc):
    for p in (SOUTH_DEST, NORTH_DEST):
        rc.cmd(f"setblock {pos(p)} minecraft:air")
    for p in (SOUTH_DEST, NORTH_DEST):
        rc.cmd(f"setblock {pos(p)} minecraft:barrel")
    time.sleep(0.05)


def bot_reset(rc, bot, x=2.5, z=0.5):
    bot.cmd("CLOSE")
    rc.cmd(f"gamemode survival {BOT_NAME}")
    rc.cmd(f"tp {BOT_NAME} {x} 100 {z} 90 0")
    rc.cmd(f"clear {BOT_NAME}")
    time.sleep(0.3)
    bot.cmd("HAND 8")


def give_bot(rc, item, count, slot=9):
    rc.cmd(f"item replace entity {BOT_NAME} container.{slot} with {item} {count}")


# ---------------------------------------------------------------------------
# 1. Prioridad y orden: comandos, NBT, persistencia, despacho y cache
# ---------------------------------------------------------------------------

def test_priority_order_commands(rc, check):
    setup_single_port(rc)
    rc.cmd(f"linepipes priority {pos(PIPE)} west 5")
    rc.cmd(f"linepipes order {pos(PIPE)} west 9")
    prio = int_array(rc, PIPE, "Priorities")
    order = int_array(rc, PIPE, "Orders")
    ok_info, info = info_has(rc, PIPE, "prio 5", "orden 9")
    # La cara oeste es el indice 4 en el orden DOWN,UP,NORTH,SOUTH,WEST,EAST.
    ok = (ok_info and len(prio) == 6 and prio[WEST] == 5
          and len(order) == 6 and order[WEST] == 9)
    check("Prioridad y orden por comando: /linepipes info y NBT del tubo coinciden",
          ok, f"prio={prio} orden={order} info_ok={ok_info} info={info!r}")


def test_priority_order_persistence(rc, check):
    # Chunk lejos del spawn para poder descargarlo y recargarlo desde disco.
    rc.cmd(f"forceload add {FAR_CHUNK}")
    rc.cmd(f"setblock {pos(FAR_INV)} minecraft:barrel")
    rc.cmd(f"setblock {pos(FAR_PIPE)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(FAR_PIPE)} west install")
    rc.cmd(f"linepipes priority {pos(FAR_PIPE)} west 7")
    rc.cmd(f"linepipes order {pos(FAR_PIPE)} west 3")
    rc.cmd("save-all flush")
    time.sleep(0.4)
    saved_prio = int_array(rc, FAR_PIPE, "Priorities")
    saved_order = int_array(rc, FAR_PIPE, "Orders")
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    time.sleep(2.2)
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.5)
    loaded_prio = int_array(rc, FAR_PIPE, "Priorities")
    loaded_order = int_array(rc, FAR_PIPE, "Orders")
    ok_info, info = info_has(rc, FAR_PIPE, "prio 7", "orden 3")
    ok = (len(saved_prio) == 6 and saved_prio[WEST] == 7
          and saved_order[WEST] == 3
          and loaded_prio == saved_prio and loaded_order == saved_order
          and ok_info)
    check("Prioridad y orden persisten en NBT al guardar y recargar el chunk",
          ok, f"guardado={saved_prio}/{saved_order} cargado={loaded_prio}/{loaded_order} "
              f"info_ok={ok_info}")
    rc.cmd(f"setblock {pos(FAR_PIPE)} minecraft:air")
    rc.cmd(f"setblock {pos(FAR_INV)} minecraft:air")
    rc.cmd(f"forceload remove {FAR_CHUNK}")


def test_priority_dispatch(rc, check):
    setup_two_destinations(rc)
    # La prioridad manda aunque el orden y el llenado prefieran el otro destino.
    rc.cmd(f"linepipes priority {pos(PIPE)} south 5")
    rc.cmd(f"linepipes priority {pos(PIPE)} north 0")
    rc.cmd(f"linepipes order {pos(PIPE)} south 9")
    rc.cmd(f"linepipes order {pos(PIPE)} north 0")
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    run_cycles(rc, PIPE, 6)
    south = count_items(rc, SOUTH_DEST)
    north = count_items(rc, NORTH_DEST)
    ok = south == {"minecraft:iron_ingot": 4} and north == {}
    check("Prioridad en despacho: el destino con prioridad 5 recibe todo aunque tenga orden 9",
          ok, f"sur={south} norte={north}")


def test_order_dispatch(rc, check):
    setup_two_destinations(rc)
    rc.cmd(f"linepipes priority {pos(PIPE)} south 0")
    rc.cmd(f"linepipes priority {pos(PIPE)} north 0")
    # Empate de prioridad y de llenado: gana el orden de linea menor.
    rc.cmd(f"linepipes order {pos(PIPE)} south 9")
    rc.cmd(f"linepipes order {pos(PIPE)} north 0")
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    run_cycles(rc, PIPE, 6)
    first_south = count_items(rc, SOUTH_DEST)
    first_north = count_items(rc, NORTH_DEST)
    # Se vacian los destinos y se invierte el orden.
    reset_barrels(rc)
    rc.cmd(f"linepipes order {pos(PIPE)} south 0")
    rc.cmd(f"linepipes order {pos(PIPE)} north 9")
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    run_cycles(rc, PIPE, 6)
    second_south = count_items(rc, SOUTH_DEST)
    second_north = count_items(rc, NORTH_DEST)
    ok = (first_south == {} and first_north == {"minecraft:iron_ingot": 4}
          and second_south == {"minecraft:iron_ingot": 4} and second_north == {})
    check("Orden de linea en despacho: con todo empatado gana el orden menor",
          ok, f"orden_norte0={first_south}/{first_north} "
              f"orden_sur0={second_south}/{second_north}")


def test_priority_order_cache_invalidation(rc, check):
    setup_two_destinations(rc)
    rc.cmd(f"linepipes priority {pos(PIPE)} south 0")
    rc.cmd(f"linepipes priority {pos(PIPE)} north 0")
    rc.cmd(f"linepipes order {pos(PIPE)} south 0")
    rc.cmd(f"linepipes order {pos(PIPE)} north 9")
    # Se calienta la cache con un ciclo real y se envia el primer objeto.
    fill(rc, SRC, "minecraft:iron_ingot", 1, 1, 0)
    run_cycles(rc, PIPE, 3)
    south_first = count_items(rc, SOUTH_DEST)
    # Cambio de prioridad por comando: el siguiente objeto debe ir al norte
    # aunque la cache ya estuviera construida y el sur tenga orden menor.
    rc.cmd(f"linepipes priority {pos(PIPE)} north 5")
    fill(rc, SRC, "minecraft:gold_ingot", 1, 1, 0)
    run_cycles(rc, PIPE, 3)
    north_second = count_items(rc, NORTH_DEST)
    south_second = count_items(rc, SOUTH_DEST)
    # Se cambia de nuevo la prioridad (y el orden) sin esperar al TTL de la cache.
    rc.cmd(f"linepipes order {pos(PIPE)} south 9")
    rc.cmd(f"linepipes order {pos(PIPE)} north 0")
    rc.cmd(f"linepipes priority {pos(PIPE)} north 0")
    rc.cmd(f"linepipes priority {pos(PIPE)} south 5")
    fill(rc, SRC, "minecraft:copper_ingot", 1, 1, 0)
    run_cycles(rc, PIPE, 3)
    south_third = count_items(rc, SOUTH_DEST)
    north_third = count_items(rc, NORTH_DEST)
    ok = (south_first == {"minecraft:iron_ingot": 1}
          and north_second == {"minecraft:gold_ingot": 1}
          and "minecraft:gold_ingot" not in south_second
          and south_third.get("minecraft:copper_ingot") == 1
          and "minecraft:copper_ingot" not in north_third)
    check("Cambiar prioridad u orden invalida la cache y cambia el destino en el ciclo siguiente",
          ok, f"sur1={south_first} norte2={north_second} sur2={south_second} "
              f"sur3={south_third} norte3={north_third}")


# ---------------------------------------------------------------------------
# 2. GUI del puerto: encabezado, botones y despacho
# ---------------------------------------------------------------------------

def test_gui_header(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(SOUTH_DEST)} minecraft:furnace")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(PIPE)} west install")
    rc.cmd(f"linepipes port {pos(PIPE)} south install")
    time.sleep(0.1)
    bot_reset(rc, bot)
    west = bot.cmd(f"OPEN {pos(PIPE)} {WEST}")
    south = bot.cmd(f"OPEN {pos(PIPE)} {SOUTH}")
    bot.cmd("CLOSE")
    ok = (west.get("ok") and south.get("ok")
          and west.get("title", {}).get("translate") == "container.linepipes.port"
          and west.get("faceOrdinal") == WEST
          and west.get("inventory", {}).get("translate") == "block.minecraft.barrel"
          and south.get("faceOrdinal") == SOUTH
          and south.get("inventory", {}).get("translate") == "block.minecraft.furnace")
    check("GUI: el encabezado muestra la cara del tubo y el inventario vecino de cada puerto",
          ok, f"oeste={west} sur={south}")


def test_gui_buttons_sync_and_clamp(rc, bot, check):
    setup_single_port(rc)
    rc.cmd(f"linepipes priority {pos(PIPE)} west 98")
    rc.cmd(f"linepipes order {pos(PIPE)} west 1")
    bot_reset(rc, bot)
    opened = bot.cmd(f"OPEN {pos(PIPE)} {WEST}")
    initial = opened.get("data", {})
    plus_prio = bot.cmd("BUTTON 9")
    prio_nbt = int_array(rc, PIPE, "Priorities")
    plus_prio_again = bot.cmd("BUTTON 9")
    prio_clamped_nbt = int_array(rc, PIPE, "Priorities")
    minus_order = bot.cmd("BUTTON 10")
    order_nbt = int_array(rc, PIPE, "Orders")
    minus_order_again = bot.cmd("BUTTON 10")
    order_clamped_nbt = int_array(rc, PIPE, "Orders")
    minus_prio = bot.cmd("BUTTON 8")
    plus_order = bot.cmd("BUTTON 11")
    final_prio = int_array(rc, PIPE, "Priorities")
    final_order = int_array(rc, PIPE, "Orders")
    bot.cmd("CLOSE")
    ok_info, info = info_has(rc, PIPE, "prio 98", "orden 1")
    ok = (opened.get("ok") and initial.get("6") == 98 and initial.get("7") == 1
          and plus_prio.get("data", {}).get("6") == 99 and prio_nbt[WEST] == 99
          and plus_prio_again.get("data", {}).get("6") == 99
          and prio_clamped_nbt[WEST] == 99
          and minus_order.get("data", {}).get("7") == 0 and order_nbt[WEST] == 0
          and minus_order_again.get("data", {}).get("7") == 0
          and order_clamped_nbt[WEST] == 0
          and minus_prio.get("data", {}).get("6") == 98
          and plus_order.get("data", {}).get("7") == 1
          and final_prio[WEST] == 98 and final_order[WEST] == 1 and ok_info)
    check("GUI: botones -/+ de prioridad y orden sincronizan el valor, guardan en el bloque y limitan 0..99",
          ok, f"inicial={initial} prio+={plus_prio.get('data')} prio_nbt={prio_nbt} "
              f"prio_limite={prio_clamped_nbt} orden-={minus_order.get('data')} "
              f"orden_nbt={order_nbt} orden_limite={order_clamped_nbt} "
              f"final={final_prio}/{final_order} info_ok={ok_info} info={info!r}")


def test_gui_priority_dispatch(rc, bot, check):
    setup_two_destinations(rc)
    rc.cmd(f"linepipes priority {pos(PIPE)} south 0")
    rc.cmd(f"linepipes priority {pos(PIPE)} north 0")
    rc.cmd(f"linepipes order {pos(PIPE)} south 9")
    rc.cmd(f"linepipes order {pos(PIPE)} north 0")
    bot_reset(rc, bot)
    opened = bot.cmd(f"OPEN {pos(PIPE)} {SOUTH}")
    pressed = bot.cmd("BUTTON 9")
    bot.cmd("CLOSE")
    prio = int_array(rc, PIPE, "Priorities")
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    run_cycles(rc, PIPE, 6)
    south = count_items(rc, SOUTH_DEST)
    north = count_items(rc, NORTH_DEST)
    ok = (opened.get("ok") and opened.get("faceOrdinal") == SOUTH
          and pressed.get("data", {}).get("6") == 1 and prio[SOUTH] == 1
          and south == {"minecraft:iron_ingot": 4} and north == {})
    check("GUI: subir la prioridad con el boton + en la cara sur desvia los 4 objetos alli",
          ok, f"prio={prio} sur={south} norte={north} data={pressed.get('data')}")


def test_gui_order_dispatch(rc, bot, check):
    setup_two_destinations(rc)
    rc.cmd(f"linepipes priority {pos(PIPE)} south 0")
    rc.cmd(f"linepipes priority {pos(PIPE)} north 0")
    rc.cmd(f"linepipes order {pos(PIPE)} south 2")
    rc.cmd(f"linepipes order {pos(PIPE)} north 1")
    bot_reset(rc, bot)
    opened = bot.cmd(f"OPEN {pos(PIPE)} {SOUTH}")
    first = bot.cmd("BUTTON 10")
    second = bot.cmd("BUTTON 10")
    bot.cmd("CLOSE")
    order = int_array(rc, PIPE, "Orders")
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    run_cycles(rc, PIPE, 6)
    south = count_items(rc, SOUTH_DEST)
    north = count_items(rc, NORTH_DEST)
    ok = (opened.get("ok") and first.get("data", {}).get("7") == 1
          and second.get("data", {}).get("7") == 0 and order[SOUTH] == 0
          and south == {"minecraft:iron_ingot": 4} and north == {})
    check("GUI: bajar el orden con el boton - en la cara sur hace que gane a la cara norte",
          ok, f"orden={order} sur={south} norte={north} data={second.get('data')}")


# ---------------------------------------------------------------------------
# 3. Shift-clic no toca filtros fantasma
# ---------------------------------------------------------------------------

def test_gui_shift_extract(rc, bot, check):
    setup_single_port(rc, mode="pull")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract add minecraft:iron_ingot")
    bot_reset(rc, bot)
    give_bot(rc, "minecraft:iron_ingot", 5, 9)
    time.sleep(0.25)
    opened = bot.cmd(f"OPEN {pos(PIPE)} {WEST}")
    shifted = bot.cmd("SHIFT minecraft:iron_ingot")
    extract_after = filter_items(rc, PIPE, "west", "Extract")
    insert_after = filter_items(rc, PIPE, "west", "Insert")
    inv_after = player_items(rc)
    again = bot.cmd("SHIFT minecraft:iron_ingot")
    extract_again = filter_items(rc, PIPE, "west", "Extract")
    inv_again = player_items(rc)
    back = bot.cmd("SHIFT_AT 0")
    extract_back = filter_items(rc, PIPE, "west", "Extract")
    inv_back = player_items(rc)
    bot.cmd("CLOSE")
    slots = shifted.get("slots", {})
    slots_again = again.get("slots", {})
    ok = (opened.get("ok") and shifted.get("ok") and shifted.get("changed")
          and slots.get("0") == "iron_ingot x1" and slots.get("30") == "iron_ingot x5"
          and slots.get("3") is None
          and extract_after == [("minecraft:iron_ingot", 1)] and insert_after == []
          and inv_after.get("minecraft:iron_ingot") == 5
          and again.get("ok") and again.get("changed")
          and slots_again.get("3") == "iron_ingot x5" and slots_again.get("30") is None
          and extract_again == extract_after
          and inv_again.get("minecraft:iron_ingot") == 5
          and back.get("ok") and back.get("changed") and extract_back == []
          and inv_back.get("minecraft:iron_ingot") == 5)
    check("Shift-clic (QUICK_MOVE): inventario principal -> hotbar -> inventario sin tocar el filtro fantasma; sobre el filtro lo borra sin tocar el inventario",
          ok, f"slots={slots} vuelta={slots_again} extracto={extract_after}/{extract_again}/{extract_back} "
              f"inventario={inv_after}/{inv_again}/{inv_back}")


def test_gui_shift_insert_priority(rc, bot, check):
    setup_single_port(rc, mode="push")
    rc.cmd(f"linepipes port {pos(PIPE)} west insert add minecraft:gold_ingot")
    bot_reset(rc, bot)
    give_bot(rc, "minecraft:gold_ingot", 3, 9)
    time.sleep(0.25)
    opened = bot.cmd(f"OPEN {pos(PIPE)} {WEST}")
    shifted = bot.cmd("SHIFT minecraft:gold_ingot")
    extract_after = filter_items(rc, PIPE, "west", "Extract")
    insert_after = filter_items(rc, PIPE, "west", "Insert")
    inv_after = player_items(rc)
    again = bot.cmd("SHIFT minecraft:gold_ingot")
    insert_again = filter_items(rc, PIPE, "west", "Insert")
    inv_again = player_items(rc)
    back = bot.cmd("SHIFT_AT 0")
    insert_back = filter_items(rc, PIPE, "west", "Insert")
    inv_back = player_items(rc)
    bot.cmd("CLOSE")
    slots = shifted.get("slots", {})
    slots_again = again.get("slots", {})
    ok = (opened.get("ok") and shifted.get("ok") and shifted.get("changed")
          and slots.get("0") == "gold_ingot x1" and slots.get("30") == "gold_ingot x3"
          and slots.get("3") is None
          and extract_after == [] and insert_after == [("minecraft:gold_ingot", 1)]
          and inv_after.get("minecraft:gold_ingot") == 3
          and again.get("ok") and again.get("changed")
          and slots_again.get("3") == "gold_ingot x3" and slots_again.get("30") is None
          and insert_again == insert_after
          and inv_again.get("minecraft:gold_ingot") == 3
          and back.get("ok") and back.get("changed") and insert_back == []
          and inv_back.get("minecraft:gold_ingot") == 3)
    check("Shift-clic (QUICK_MOVE) en modo insercion: inventario principal <-> hotbar sin tocar el filtro; sobre el filtro lo borra sin duplicar",
          ok, f"slots={slots} vuelta={slots_again} extraer={extract_after} insertar={insert_after}/{insert_again}/{insert_back} "
              f"inventario={inv_after}/{inv_again}/{inv_back}")


def test_gui_shift_full_fallback(rc, bot, check):
    setup_single_port(rc, mode="pull")
    three = ("minecraft:iron_ingot", "minecraft:gold_ingot", "minecraft:copper_ingot")
    for item in three:
        rc.cmd(f"linepipes port {pos(PIPE)} west extract add {item}")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract add minecraft:netherite_ingot")
    time.sleep(0.1)
    bot_reset(rc, bot)
    give_bot(rc, "minecraft:netherite_ingot", 2, 9)
    time.sleep(0.25)
    opened = bot.cmd(f"OPEN {pos(PIPE)} {WEST}")
    shifted = bot.cmd("SHIFT minecraft:netherite_ingot")
    extract_after = filter_items(rc, PIPE, "west", "Extract")
    insert_after = filter_items(rc, PIPE, "west", "Insert")
    inv_after = player_items(rc)
    back = bot.cmd("SHIFT_AT 30")
    inv_back = player_items(rc)
    bot.cmd("CLOSE")
    slots = shifted.get("slots", {})
    slots_back = back.get("slots", {})
    ok = (opened.get("ok") and shifted.get("ok") and shifted.get("changed")
          and slots.get("30") == "netherite_ingot x2" and slots.get("3") is None
          and not any(value.startswith("netherite_ingot") for key, value in slots.items()
                      if key != "30")
          and slots.get("0") == "iron_ingot x1"
          and len(extract_after) == 3
          and insert_after == []
          and inv_after.get("minecraft:netherite_ingot") == 2
          and inv_back.get("minecraft:netherite_ingot") == 2
          and slots_back.get("3") == "netherite_ingot x2")
    check("Shift-clic con el filtro visible lleno (3/3) mueve solo entre inventario y hotbar, sin usar el filtro oculto ni tocar filtros",
          ok, f"slots={slots} vuelta={slots_back} extraer={len(extract_after)} insertar={insert_after} "
              f"inventario={inv_after}/{inv_back}")


def test_remove_port_to_inventory(rc, bot, check):
    setup_single_port(rc)
    rc.cmd(f"linepipes port {pos(PIPE)} west extract add minecraft:iron_ingot")
    bot_reset(rc, bot, x=4.5, z=0.5)
    kill_drops(rc)
    removed = bot.cmd(f"REMOVE {pos(PIPE)} {WEST}")
    time.sleep(0.25)
    counted = player_items(rc)
    ground = drops(rc, PIPE, radius=4)
    ports = port_bytes(rc, PIPE)
    filter_left = filter_items(rc, PIPE, "west", "Extract")
    # El filtro cae al suelo junto al tubo; si el bot esta cerca puede recogerlo.
    # Se exige exactamente 1 de hierro entre suelo e inventario, 1 puerto en el
    # inventario y ningun puerto en el suelo (sin duplicar ni perder).
    iron_total = counted.get("minecraft:iron_ingot", 0) + ground.get("minecraft:iron_ingot", 0)
    ok = (removed.get("ok") and ports[WEST] == "0b"
          and counted.get("linepipes:port") == 1
          and "linepipes:port" not in ground
          and iron_total == 0
          and filter_left == [])
    check("Quitar puerto agachado con la mano vacia devuelve linepipes:port al inventario del jugador",
          ok, f"puertos={ports} inventario={counted} suelo={ground} filtro={filter_left}")


def test_remove_port_last_slot_and_command_drop(rc, bot, check):
    setup_single_port(rc)
    bot_reset(rc, bot, x=4.5, z=0.5)
    # 35 de 36 casillas llenas; la casilla 8 (hotbar en la mano) queda libre.
    for slot in list(range(0, 8)) + list(range(9, 36)):
        rc.cmd(f"item replace entity {BOT_NAME} container.{slot} with minecraft:cobblestone 64")
    time.sleep(0.25)
    kill_drops(rc)
    removed = bot.cmd(f"REMOVE {pos(PIPE)} {WEST}")
    time.sleep(0.3)
    counted = player_items(rc)
    ground = drops(rc, PIPE, radius=4)
    ports = port_bytes(rc, PIPE)
    # El comando sin jugador (consola) mantiene la caida del item al suelo.
    rc.cmd(f"linepipes port {pos(PIPE)} west install")
    kill_drops(rc)
    rc.cmd(f"linepipes port {pos(PIPE)} west remove")
    time.sleep(0.25)
    command_ground = drops(rc, PIPE, radius=4)
    ok = (removed.get("ok") and ports[WEST] == "0b"
          and counted.get("linepipes:port") == 1
          and counted.get("minecraft:cobblestone") == 64 * 35
          and "linepipes:port" not in ground
          and command_ground == {"linepipes:port": 1})
    check("Quitar puerto con 35/36 casillas llenas usa el ultimo hueco; el comando sin jugador tira el puerto al suelo",
          ok, f"puertos={ports} inventario={counted} suelo_jugador={ground} "
              f"suelo_comando={command_ground}")


GUI_TESTS = [
    ("GUI: el encabezado muestra la cara del tubo y el inventario vecino de cada puerto",
     test_gui_header),
    ("GUI: botones -/+ de prioridad y orden sincronizan el valor, guardan en el bloque y limitan 0..99",
     test_gui_buttons_sync_and_clamp),
    ("GUI: subir la prioridad con el boton + en la cara sur desvia los 4 objetos alli",
     test_gui_priority_dispatch),
    ("GUI: bajar el orden con el boton - en la cara sur hace que gane a la cara norte",
     test_gui_order_dispatch),
    ("Shift-clic inventario principal -> hotbar -> inventario no toca el filtro fantasma; sacar la entrada del filtro solo la borra",
     test_gui_shift_extract),
    ("Shift-clic en modo insercion mueve inventario principal <-> hotbar sin tocar filtros ni duplicar",
     test_gui_shift_insert_priority),
    ("Shift-clic con el filtro visible lleno (3/3) mueve solo entre inventario y hotbar, sin usar el filtro oculto",
     test_gui_shift_full_fallback),
    ("Quitar puerto agachado con la mano vacia devuelve linepipes:port al inventario del jugador",
     test_remove_port_to_inventory),
    ("Quitar puerto con 35/36 casillas llenas usa el ultimo hueco; el comando sin jugador tira el puerto al suelo",
     test_remove_port_last_slot_and_command_drop),
]


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    rc.cmd("forceload add -2 -2 10 8")
    try:
        test_priority_order_commands(rc, check)
        test_priority_order_persistence(rc, check)
        test_priority_dispatch(rc, check)
        test_order_dispatch(rc, check)
        test_priority_order_cache_invalidation(rc, check)
        if bot_available():
            bot = PortBot()
            try:
                for _, fn in GUI_TESTS:
                    fn(rc, bot, check)
            finally:
                bot.close()
        else:
            for name, _ in GUI_TESTS:
                check(name, None, "OMITIDA: falta node o tools/bot/node_modules/mineflayer")
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")
        rc.cmd(f"forceload remove {FAR_CHUNK}")

    print("\n=== RESUMEN v0.5.0 ===")
    failed = 0
    skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag = "OMITIDA"
            skipped += 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}" + (f" {note}" if note and not ok else ""))
        if not ok and note:
            print(f"    detalle: {note}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
