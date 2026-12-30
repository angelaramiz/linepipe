"""Pruebas de la version 0.4.2 en el servidor Forge de prueba (RCON).

Cubre:
  1. Cofres dobles: extraccion desde una mitad, insercion y capacidad/espacio
     libre contando las 54 casillas, y dos puertos en mitades del mismo cofre
     doble sin auto-transferencia entre mitades (se trata como un inventario).
  2. Hornos: item fundible por la cara UP, combustible por una cara lateral,
     resultado por la cara DOWN, y items no validos para una cara que no se
     pierden ni bloquean otros destinos validos.
  3. Tolvas: insercion con backpressure cuando la tolva esta llena y
     extraccion desde una tolva.
  4. Creativo y drops: rotura sin jugador, rotura real con bot mineflayer en
     supervivencia (caen puerto, filtros y tuberia) y en creativo (no cae
     nada), y quitar/limpiar puertos sin duplicar ni perder objetos.

Uso: python tools/test_v042.py
Requiere el servidor encendido con RCON en 127.0.0.1:25575 y password prueba123.
Las pruebas de rotura por jugador usan el bot de tools/bot/ (node + mineflayer);
si no esta disponible se marcan como OMITIDAS.
"""

import os
import re
import sys
import time

from test_linepipes import Rcon, count_items, fill
from test_v031 import bot_available, break_with_bot

ARENA_CLEAR = "fill -2 98 -4 10 102 5 minecraft:air"


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def clean(rc):
    for _ in range(2):
        rc.cmd(ARENA_CLEAR)
        rc.cmd("kill @e[type=minecraft:item,x=4,y=100,z=0,distance=..40]")
        time.sleep(0.12)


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


def slots(rc, p):
    """Devuelve {slot: (id, cantidad)} de un inventario."""
    body = rc.cmd(f"data get block {pos(p)} Items")
    result = {}
    for chunk in re.findall(r"\{([^{}]*)\}", body):
        slot = re.search(r"Slot:\s*(\d+)b", chunk)
        item = re.search(r'id:\s*"([^"]+)"', chunk)
        count = re.search(r"Count:\s*(\d+)b", chunk)
        if slot and item and count:
            result[int(slot.group(1))] = (item.group(1), int(count.group(1)))
    return result


def drops(rc, p, radius=5):
    """Cuenta los objetos tirados al suelo cerca de p: {id: cantidad}."""
    body = rc.cmd(
        f"execute as @e[type=minecraft:item,x={p[0]},y={p[1]},z={p[2]},distance=..{radius}]"
        " run data get entity @s Item")
    counts = {}
    for match in re.finditer(r'id:\s*"([^"]+)"[^}]*?Count:\s*(\d+)b', body):
        key = match.group(1)
        counts[key] = counts.get(key, 0) + int(match.group(2))
    return counts


def kill_drops(rc, p):
    rc.cmd(f"kill @e[type=minecraft:item,x={p[0]},y={p[1]},z={p[2]},distance=..6]")


def port_bytes(rc, pipe):
    body = rc.cmd(f"data get block {pos(pipe)} Ports")
    return [value.lower() for value in re.findall(r"\d+[bB]", body)]


def double_chest(rc, left=(2, 100, 0), right=(3, 100, 0)):
    """Coloca un cofre doble orientado al norte: left al oeste, right al este."""
    rc.cmd(f"setblock {pos(left)} minecraft:chest[facing=north,type=left]")
    rc.cmd(f"setblock {pos(right)} minecraft:chest[facing=north,type=right]")
    time.sleep(0.05)


def fill_slots(rc, p, item, count, start, end):
    for index in range(start, end):
        rc.cmd(f"item replace block {pos(p)} container.{index} with {item} {count}")


# ---------------------------------------------------------------------------
# 1. Cofres dobles
# ---------------------------------------------------------------------------

def test_double_chest_extract(rc, check):
    clean(rc)
    double_chest(rc)
    # Los objetos estan en la mitad derecha; el puerto solo toca la izquierda.
    rc.cmd("item replace block 3 100 0 container.0 with minecraft:iron_ingot 4")
    rc.cmd("setblock 2 100 -1 linepipes:line_pipe")
    rc.cmd("setblock 1 100 -1 linepipes:line_pipe")
    rc.cmd("setblock 1 100 -2 minecraft:barrel")
    rc.cmd("linepipes arrow 2 100 -1 south in")
    rc.cmd("linepipes arrow 2 100 -1 west out")
    rc.cmd("linepipes arrow 1 100 -1 east in")
    rc.cmd("linepipes arrow 1 100 -1 north out")
    rc.cmd("linepipes port 2 100 -1 south install")
    rc.cmd("linepipes port 1 100 -1 north install")
    time.sleep(0.1)
    ok_info, _ = info_has(rc, (2, 100, -1), "Puertos: 2")
    run_cycles(rc, (2, 100, -1), 6)
    dest = count_items(rc, (1, 100, -2))
    left = count_items(rc, (2, 100, 0))
    right = count_items(rc, (3, 100, 0))
    check("Cofre doble: extrae por una mitad los objetos guardados en la otra mitad",
          ok_info and dest.get("minecraft:iron_ingot", 0) == 4 and not left and not right,
          f"info={ok_info} destino={dest} izquierda={left} derecha={right}")


def test_double_chest_insert_space(rc, check):
    clean(rc)
    left = (2, 100, 0)
    right = (3, 100, 0)
    double_chest(rc, left, right)
    # 54 casillas llenas: 27 en cada mitad. El cofre doble esta al 100 %.
    fill_slots(rc, left, "minecraft:cobblestone", 64, 0, 27)
    fill_slots(rc, right, "minecraft:cobblestone", 64, 0, 27)
    rc.cmd("setblock 2 100 -2 minecraft:barrel")
    rc.cmd("setblock 2 100 -1 linepipes:line_pipe")
    rc.cmd("linepipes arrow 2 100 -1 north in")
    rc.cmd("linepipes arrow 2 100 -1 south out")
    rc.cmd("linepipes port 2 100 -1 north install")
    rc.cmd("linepipes port 2 100 -1 south install")
    time.sleep(0.1)
    ok_info, info = info_has(rc, (2, 100, -1), "Puertos: 2", "lleno 100%")
    fill(rc, (2, 100, -2), "minecraft:iron_ingot", 2, 1)
    blocked = run_cycles(rc, (2, 100, -1), 4)
    src_full = count_items(rc, (2, 100, -2)).get("minecraft:iron_ingot", 0)
    cry = count_items(rc, right).get("minecraft:cobblestone", 0)
    cly = count_items(rc, left).get("minecraft:cobblestone", 0)
    # Se libera una sola casilla en la mitad derecha (la que no toca el puerto).
    rc.cmd(f"item replace block {pos(right)} container.5 with minecraft:air")
    run_cycles(rc, (2, 100, -1), 6)
    src_after = count_items(rc, (2, 100, -2))
    right_slots = slots(rc, right)
    left_slots = slots(rc, left)
    ok = (ok_info and blocked == 0 and src_full == 2 and cly == 27 * 64 and cry == 27 * 64
          and not src_after and right_slots.get(5) == ("minecraft:iron_ingot", 2)
          and left_slots.get(5) == ("minecraft:cobblestone", 64))
    check("Cofre doble: insercion y espacio libre cuentan las 54 casillas y respetan el lleno",
          ok, f"info={ok_info} bloqueado={blocked} fuente_llena={src_full} "
              f"fuente={src_after} derecha_slot5={right_slots.get(5)} "
              f"izquierda={cly} derecha={cry}")


def test_double_chest_no_self_transfer(rc, check):
    clean(rc)
    left = (2, 100, 0)
    right = (3, 100, 0)
    double_chest(rc, left, right)
    rc.cmd(f"item replace block {pos(left)} container.0 with minecraft:iron_ingot 10")
    p1 = (2, 100, -1)   # toca la mitad izquierda por el norte
    p2 = (3, 100, 1)    # toca la mitad derecha por el sur
    route = [p1, (2, 101, -1), (3, 101, -1), (4, 101, -1),
             (4, 101, 0), (4, 101, 1), (3, 101, 1), p2]
    for p in route:
        rc.cmd(f"setblock {pos(p)} linepipes:line_pipe")
    rc.cmd("linepipes arrow 2 100 -1 south in")
    rc.cmd("linepipes arrow 2 100 -1 up out")
    rc.cmd("linepipes arrow 2 101 -1 down in")
    rc.cmd("linepipes arrow 2 101 -1 east out")
    rc.cmd("linepipes arrow 3 101 -1 west in")
    rc.cmd("linepipes arrow 3 101 -1 east out")
    rc.cmd("linepipes arrow 4 101 -1 west in")
    rc.cmd("linepipes arrow 4 101 -1 south out")
    rc.cmd("linepipes arrow 4 101 0 north in")
    rc.cmd("linepipes arrow 4 101 0 south out")
    rc.cmd("linepipes arrow 4 101 1 north in")
    rc.cmd("linepipes arrow 4 101 1 west out")
    rc.cmd("linepipes arrow 3 101 1 east in")
    rc.cmd("linepipes arrow 3 101 1 down out")
    rc.cmd("linepipes arrow 3 100 1 up in")
    rc.cmd("linepipes arrow 3 100 1 north out")
    rc.cmd("linepipes port 2 100 -1 south install")
    rc.cmd("linepipes port 3 100 1 north install")
    time.sleep(0.1)
    ok_info, info = info_has(rc, p1, "Red de 8 tubos", "Puertos: 1")
    moved = run_cycles(rc, p1, 6)
    left_slots = slots(rc, left)
    right_slots = slots(rc, right)
    ok = (ok_info and moved == 0 and left_slots.get(0) == ("minecraft:iron_ingot", 10)
          and not right_slots)
    check("Cofre doble: dos puertos en mitades del mismo cofre no se auto-transfieren",
          ok, f"info={ok_info} movidos={moved} izquierda={left_slots} derecha={right_slots} "
              f"info_txt={info!r}")


# ---------------------------------------------------------------------------
# 2. Hornos
# ---------------------------------------------------------------------------

def setup_furnace_rig(rc):
    """Red de 6 tubos alrededor de un horno con 5 puertos y 2 cofres de salida."""
    clean(rc)
    blocks = {
        (0, 100, 0): "minecraft:barrel",     # fuente
        (1, 100, 0): "linepipes:line_pipe",  # P0
        (2, 100, 0): "linepipes:line_pipe",  # P1 (junto al horno por el oeste)
        (3, 100, 0): "minecraft:furnace",    # horno
        (2, 101, 0): "linepipes:line_pipe",  # U (encima de P1)
        (3, 101, 0): "linepipes:line_pipe",  # T (encima del horno)
        (2, 99, 0): "linepipes:line_pipe",   # D (debajo de P1)
        (3, 99, 0): "linepipes:line_pipe",   # B (debajo del horno)
        (2, 100, 1): "minecraft:barrel",     # destino alternativo (invalido)
        (4, 99, 0): "minecraft:barrel",      # destino del resultado fundido
    }
    for p, block in blocks.items():
        rc.cmd(f"setblock {pos(p)} {block}")
    # Flechas: fuente -> P0 -> P1; P1 reparte a U->T, al horno por el lado,
    # a D->B y al destino alternativo; B saca el resultado hacia el este.
    rc.cmd("linepipes arrow 1 100 0 west in")
    rc.cmd("linepipes arrow 1 100 0 east out")
    rc.cmd("linepipes arrow 2 100 0 west in")
    rc.cmd("linepipes arrow 2 100 0 east out")
    rc.cmd("linepipes arrow 2 100 0 up out")
    rc.cmd("linepipes arrow 2 100 0 down out")
    rc.cmd("linepipes arrow 2 100 0 south out")
    rc.cmd("linepipes arrow 2 101 0 down in")
    rc.cmd("linepipes arrow 2 101 0 east out")
    rc.cmd("linepipes arrow 3 101 0 west in")
    rc.cmd("linepipes arrow 3 101 0 down out")
    rc.cmd("linepipes arrow 2 99 0 up in")
    rc.cmd("linepipes arrow 2 99 0 east out")
    rc.cmd("linepipes arrow 3 99 0 west in")
    rc.cmd("linepipes arrow 3 99 0 up in")
    rc.cmd("linepipes arrow 3 99 0 east out")
    for pipe, face in (((1, 100, 0), "west"), ((2, 100, 0), "east"),
                       ((2, 100, 0), "south"), ((3, 101, 0), "down"),
                       ((3, 99, 0), "up"), ((3, 99, 0), "east")):
        rc.cmd(f"linepipes port {pos(pipe)} {face} install")
    time.sleep(0.1)


def test_furnace_faces(rc, check):
    setup_furnace_rig(rc)
    # El puerto superior solo admite el fundible; el lateral solo combustible.
    # El resultado sale por abajo hacia el cofre de (4,99,0); el cofre de
    # (2,100,1) recibe lo que ninguna cara del horno acepta.
    for cmd in (
        "linepipes port 3 101 0 down insert whitelist",
        "linepipes port 3 101 0 down insert add minecraft:raw_iron",
        "linepipes port 2 100 0 east insert whitelist",
        "linepipes port 2 100 0 east insert add minecraft:coal",
        "linepipes priority 3 101 0 down 90",
        "linepipes priority 2 100 0 east 90",
    ):
        rc.cmd(cmd)
    ok_info, info = info_has(rc, (1, 100, 0), "Red de 6 tubos", "Puertos: 6")
    # El controlador es el tubo de menor coordenada (BlockPos compara Y primero):
    # el tubo inferior D en 2,99,0.
    ok_info = ok_info and "controlador en 2, 99, 0" in info
    fill(rc, (0, 100, 0), "minecraft:raw_iron", 4, 1, 0)
    fill(rc, (0, 100, 0), "minecraft:coal", 4, 1, 1)
    fill(rc, (0, 100, 0), "minecraft:gold_ingot", 2, 1, 2)
    time.sleep(0.1)
    run_cycles(rc, (1, 100, 0), 16)
    src = count_items(rc, (0, 100, 0))
    furnace = slots(rc, (3, 100, 0))
    fallback = count_items(rc, (2, 100, 1))
    output = count_items(rc, (4, 99, 0))
    # El horno puede encenderse durante la prueba (consume 1 carbon y quizas
    # empieza a fundir), asi que se comprueba el reparto por caras y que los
    # 4 fundibles siguen repartidos entre entrada, salida y cofre de resultado.
    raw_in = furnace.get(0, ("", 0))[1] if furnace.get(0, ("", 0))[0] == "minecraft:raw_iron" else 0
    ingot_out = furnace.get(2, ("", 0))[1] if furnace.get(2, ("", 0))[0] == "minecraft:iron_ingot" else 0
    ingot_dest = output.get("minecraft:iron_ingot", 0)
    coal_slot = furnace.get(1, ("", 0))
    ok = (ok_info and not src
          and raw_in + ingot_out + ingot_dest == 4
          and coal_slot[0] == "minecraft:coal" and coal_slot[1] in (3, 4)
          and set(furnace) <= {0, 1, 2}
          and fallback == {"minecraft:gold_ingot": 2}
          and set(output) <= {"minecraft:iron_ingot"})
    check("Horno: fundible por UP, combustible por el lado y lo invalido va al destino alternativo",
          ok, f"info={ok_info} fuente={src} horno={furnace} alternativo={fallback} "
              f"resultado={output} info_txt={info!r}")


def test_furnace_invalid_side(rc, check):
    clean(rc)
    blocks = {
        (0, 100, 0): "minecraft:barrel",
        (1, 100, 0): "linepipes:line_pipe",
        (2, 100, 0): "linepipes:line_pipe",
        (3, 100, 0): "minecraft:furnace",
        (2, 100, 1): "minecraft:barrel",
    }
    for p, block in blocks.items():
        rc.cmd(f"setblock {pos(p)} {block}")
    rc.cmd("linepipes arrow 1 100 0 west in")
    rc.cmd("linepipes arrow 1 100 0 east out")
    rc.cmd("linepipes arrow 2 100 0 west in")
    rc.cmd("linepipes arrow 2 100 0 east out")
    rc.cmd("linepipes arrow 2 100 0 south out")
    rc.cmd("linepipes port 1 100 0 west install")
    rc.cmd("linepipes port 2 100 0 east install")
    rc.cmd("linepipes port 2 100 0 south install")
    rc.cmd("linepipes priority 2 100 0 east 10")
    time.sleep(0.1)
    ok_info, _ = info_has(rc, (1, 100, 0), "Puertos: 3")
    # Sin filtro en el lateral: el hierro no es combustible y el horno lo
    # rechaza por esa cara; debe caer al destino alternativo sin perderse.
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 2, 1, 0)
    fill(rc, (0, 100, 0), "minecraft:coal", 2, 1, 1)
    time.sleep(0.1)
    run_cycles(rc, (1, 100, 0), 10)
    src = count_items(rc, (0, 100, 0))
    furnace = slots(rc, (3, 100, 0))
    fallback = count_items(rc, (2, 100, 1))
    ok = (ok_info and not src
          and furnace.get(1) == ("minecraft:coal", 2)
          and 0 not in furnace
          and fallback == {"minecraft:iron_ingot": 2})
    check("Horno: rechaza un item no combustible por el lado sin perderlo ni bloquear el combustible",
          ok, f"info={ok_info} fuente={src} horno={furnace} alternativo={fallback}")


def test_furnace_output_down(rc, check):
    clean(rc)
    furnace = (3, 100, 0)
    pipe = (3, 99, 0)
    out = (4, 99, 0)
    rc.cmd(f"setblock {pos(furnace)} minecraft:furnace")
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(out)} minecraft:barrel")
    rc.cmd("linepipes arrow 3 99 0 up in")
    rc.cmd("linepipes arrow 3 99 0 east out")
    rc.cmd("linepipes port 3 99 0 up install")
    rc.cmd("linepipes port 3 99 0 east install")
    rc.cmd(f"item replace block {pos(furnace)} container.0 with minecraft:raw_iron 1")
    rc.cmd(f"item replace block {pos(furnace)} container.1 with minecraft:coal 1")
    time.sleep(0.1)
    ok_info, _ = info_has(rc, pipe, "Puertos: 2")
    deadline = time.time() + 16
    got = 0
    while time.time() < deadline:
        got = count_items(rc, out).get("minecraft:iron_ingot", 0)
        if got >= 1:
            break
        run_cycles(rc, pipe, 1)
        time.sleep(0.4)
    out_slots = count_items(rc, out)
    furnace_slots = slots(rc, furnace)
    ok = ok_info and got == 1 and out_slots == {"minecraft:iron_ingot": 1} and 2 not in furnace_slots
    check("Horno: el resultado fundido sale por la cara DOWN hacia el cofre",
          ok, f"info={ok_info} resultado={out_slots} horno={furnace_slots}")


# ---------------------------------------------------------------------------
# 3. Tolvas
# ---------------------------------------------------------------------------

def test_hopper_insert_backpressure(rc, check):
    clean(rc)
    blocks = {
        (0, 100, 0): "minecraft:barrel",
        (1, 100, 0): "linepipes:line_pipe",
        (2, 100, 0): "linepipes:line_pipe",
        (3, 100, 0): "minecraft:hopper",
    }
    for p, block in blocks.items():
        rc.cmd(f"setblock {pos(p)} {block}")
    rc.cmd("linepipes arrow 1 100 0 west in")
    rc.cmd("linepipes arrow 1 100 0 east out")
    rc.cmd("linepipes arrow 2 100 0 west in")
    rc.cmd("linepipes arrow 2 100 0 east out")
    rc.cmd("linepipes port 1 100 0 west install")
    rc.cmd("linepipes port 2 100 0 east install")
    fill(rc, (3, 100, 0), "minecraft:cobblestone", 64 * 5, 5)
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    ok_info, info = info_has(rc, (1, 100, 0), "Puertos: 2", "lleno 100%")
    blocked = run_cycles(rc, (1, 100, 0), 5)
    src_full = count_items(rc, (0, 100, 0)).get("minecraft:iron_ingot", 0)
    hopper_full = slots(rc, (3, 100, 0))
    rc.cmd("item replace block 3 100 0 container.0 with minecraft:air")
    run_cycles(rc, (1, 100, 0), 6)
    src_after = count_items(rc, (0, 100, 0))
    hopper_after = slots(rc, (3, 100, 0))
    ok = (ok_info and blocked == 0 and src_full == 4
          and hopper_full.get(0) == ("minecraft:cobblestone", 64)
          and not src_after
          and hopper_after.get(0) == ("minecraft:iron_ingot", 4))
    check("Tolva: insercion con backpressure cuando esta llena y paso al liberar una casilla",
          ok, f"info={ok_info} bloqueado={blocked} fuente_llena={src_full} "
              f"fuente={src_after} tolva0={hopper_after.get(0)} info_txt={info!r}")


def test_hopper_extract(rc, check):
    clean(rc)
    hopper = (0, 100, 0)
    pipe = (1, 100, 0)
    dest = (2, 100, 0)
    rc.cmd(f"setblock {pos(hopper)} minecraft:hopper")
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(dest)} minecraft:barrel")
    rc.cmd("linepipes arrow 1 100 0 west in")
    rc.cmd("linepipes arrow 1 100 0 east out")
    rc.cmd("linepipes port 1 100 0 west install")
    rc.cmd("linepipes port 1 100 0 east install")
    fill(rc, hopper, "minecraft:iron_ingot", 4, 1, 0)
    fill(rc, hopper, "minecraft:gold_ingot", 2, 1, 1)
    time.sleep(0.1)
    ok_info, _ = info_has(rc, pipe, "Puertos: 2")
    run_cycles(rc, pipe, 10)
    src = slots(rc, hopper)
    got = count_items(rc, dest)
    ok = (ok_info and not src
          and got == {"minecraft:iron_ingot": 4, "minecraft:gold_ingot": 2})
    check("Tolva: extraccion hacia la tuberia y entrega completa en el destino",
          ok, f"info={ok_info} tolva={src} destino={got}")


# ---------------------------------------------------------------------------
# 4. Creativo y drops
# ---------------------------------------------------------------------------

def setup_drop_pipe(rc):
    """Tuberia P2 en (2,100,0) con dos puertos (oeste y sur) y filtros en ambos."""
    clean(rc)
    rc.cmd("fill 0 99 -3 4 99 3 minecraft:stone")
    blocks = {
        (0, 100, 0): "minecraft:barrel",
        (1, 100, 0): "linepipes:line_pipe",
        (2, 100, 0): "linepipes:line_pipe",
        (3, 100, 0): "linepipes:line_pipe",
        (2, 100, 1): "minecraft:barrel",
        (2, 100, -1): "minecraft:barrel",
        (3, 100, 1): "minecraft:barrel",
    }
    for p, block in blocks.items():
        rc.cmd(f"setblock {pos(p)} {block}")
    for x in (1, 2, 3):
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
    rc.cmd("linepipes port 1 100 0 west install")
    rc.cmd("linepipes port 2 100 0 south install")
    rc.cmd("linepipes port 2 100 0 north install")
    rc.cmd("linepipes port 3 100 0 south install")
    # Filtros en las dos caras de P2: 4 objetos de filtro en total.
    rc.cmd("linepipes port 2 100 0 south extract add minecraft:iron_ingot")
    rc.cmd("linepipes port 2 100 0 south insert add minecraft:copper_ingot")
    rc.cmd("linepipes port 2 100 0 north extract add minecraft:gold_ingot")
    rc.cmd("linepipes port 2 100 0 north insert add minecraft:diamond")
    time.sleep(0.15)
    kill_drops(rc, (2, 100, 0))


DROP_FILTERS = {
    "minecraft:iron_ingot": 1,
    "minecraft:copper_ingot": 1,
    "minecraft:gold_ingot": 1,
    "minecraft:diamond": 1,
}


def test_break_drops_no_player(rc, check):
    setup_drop_pipe(rc)
    rc.cmd("setblock 2 100 0 minecraft:air")
    time.sleep(0.2)
    got = drops(rc, (2, 100, 0))
    loose = "Test passed" in rc.cmd("execute if block 2 100 0 linepipes:loose_attachment")
    ports = rc.cmd("data get block 2 100 0 Ports")
    filters = rc.cmd("data get block 2 100 0 PortFilters")
    preserved = (loose and "1B, 1B" in ports and all(k in filters for k in DROP_FILTERS))
    check("Rotura sin jugador (H8-F6): los 2 puertos y los 4 filtros quedan intactos en el bloque suelto, sin drops",
          got == {} and preserved, f"drops={got} loose={loose} filters_ok={all(k in filters for k in DROP_FILTERS)}")


def test_break_drops_with_bot(rc, check):
    if not bot_available():
        check("Jugador en supervivencia rompe la tuberia con 2 puertos: caen tuberia, puertos y filtros",
              None, "OMITIDA: falta node o tools/bot/node_modules/mineflayer")
        check("Jugador en creativo rompe la tuberia con 2 puertos: no cae ningun objeto",
              None, "OMITIDA: falta node o tools/bot/node_modules/mineflayer")
        return
    for gamemode, label, expect in (
            ("survival",
             "Jugador en supervivencia rompe la tuberia con 2 puertos: cae solo la tuberia; puertos y filtros quedan en el bloque suelto",
             {"linepipes:line_pipe": 1}),
            ("creative",
             "Jugador en creativo rompe la tuberia con 2 puertos: no cae ningun objeto; puertos y filtros quedan en el bloque suelto",
             {})):
        setup_drop_pipe(rc)
        broke = break_with_bot(rc, (2, 100, 0), gamemode)
        time.sleep(0.3)
        got = drops(rc, (2, 100, 0))
        loose = "Test passed" in rc.cmd("execute if block 2 100 0 linepipes:loose_attachment")
        ports = rc.cmd("data get block 2 100 0 Ports")
        filters = rc.cmd("data get block 2 100 0 PortFilters")
        ok = bool(broke) and got == expect and loose and "1B, 1B" in ports             and all(k in filters for k in DROP_FILTERS)
        check(label, ok, f"roto={broke} drops={got} loose={loose}")


def test_port_remove_drops(rc, check):
    clean(rc)
    pipe = (2, 100, 0)
    rc.cmd("setblock 1 100 0 minecraft:barrel")
    rc.cmd("setblock 3 100 0 minecraft:barrel")
    rc.cmd("setblock 2 100 1 minecraft:barrel")
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(pipe)} west install")
    rc.cmd(f"linepipes port {pos(pipe)} south install")
    # Filtros cara oeste: hierro, oro (extraer) y cobre (insertar)
    rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:gold_ingot")
    rc.cmd(f"linepipes port {pos(pipe)} west insert add minecraft:copper_ingot")
    # Filtros cara sur: diamante (extraer), esmeralda y lapislazuli (insertar)
    rc.cmd(f"linepipes port {pos(pipe)} south extract add minecraft:diamond")
    rc.cmd(f"linepipes port {pos(pipe)} south insert add minecraft:emerald")
    rc.cmd(f"linepipes port {pos(pipe)} south insert add minecraft:lapis_lazuli")
    time.sleep(0.1)
    kill_drops(rc, pipe)
    rc.cmd(f"linepipes port {pos(pipe)} west remove")
    time.sleep(0.15)
    got_remove = drops(rc, pipe)
    expected_remove = {"linepipes:port": 1, "minecraft:iron_ingot": 1,
                       "minecraft:gold_ingot": 1, "minecraft:copper_ingot": 1}
    south_extract = rc.cmd(f"linepipes port {pos(pipe)} south extract list")
    south_insert = rc.cmd(f"linepipes port {pos(pipe)} south insert list")
    ports_mid = port_bytes(rc, pipe)
    kill_drops(rc, pipe)
    rc.cmd(f"setblock {pos(pipe)} minecraft:air")
    time.sleep(0.15)
    got_break = drops(rc, pipe)
    # H8-F6: el puerto sur y sus filtros quedan en el bloque suelto, sin drops.
    loose_south = "Test passed" in rc.cmd(f"execute if block {pos(pipe)} linepipes:loose_attachment")
    south_filters = rc.cmd(f"data get block {pos(pipe)} PortFilters")
    ok = (got_remove == expected_remove and got_break == {}
          and "diamond" in south_extract and "1/3" in south_extract
          and "emerald" in south_insert and "lapis_lazuli" in south_insert
          and loose_south and "diamond" in south_filters and "lapis_lazuli" in south_filters
          and ports_mid == ["0b", "0b", "0b", "1b", "0b", "0b"])
    check("Quitar un puerto: caen su puerto y sus filtros; al romper la tuberia el otro puerto queda en el bloque suelto sin duplicar items",
          ok, f"quitar={got_remove} romper={got_break} puertos={ports_mid} "
              f"sur_extraer={south_extract!r} sur_insertar={south_insert!r}")


def test_port_clear_drops(rc, check):
    clean(rc)
    pipe = (2, 100, 0)
    rc.cmd("setblock 1 100 0 minecraft:barrel")
    rc.cmd("setblock 3 100 0 minecraft:barrel")
    rc.cmd("setblock 2 100 1 minecraft:barrel")
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(pipe)} west install")
    rc.cmd(f"linepipes port {pos(pipe)} south install")
    rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:gold_ingot")
    rc.cmd(f"linepipes port {pos(pipe)} west insert add minecraft:copper_ingot")
    rc.cmd(f"linepipes port {pos(pipe)} south extract add minecraft:diamond")
    rc.cmd(f"linepipes port {pos(pipe)} south insert add minecraft:emerald")
    rc.cmd(f"linepipes port {pos(pipe)} south insert add minecraft:lapis_lazuli")
    time.sleep(0.1)
    kill_drops(rc, pipe)
    rc.cmd(f"linepipes port {pos(pipe)} west extract clear")
    time.sleep(0.15)
    got_clear_extract = drops(rc, pipe)
    west_extract = rc.cmd(f"linepipes port {pos(pipe)} west extract list")
    west_insert = rc.cmd(f"linepipes port {pos(pipe)} west insert list")
    ports_after_clear = port_bytes(rc, pipe)
    kill_drops(rc, pipe)
    rc.cmd(f"linepipes port {pos(pipe)} west insert clear")
    time.sleep(0.15)
    got_clear_insert = drops(rc, pipe)
    kill_drops(rc, pipe)
    rc.cmd(f"linepipes port {pos(pipe)} south remove")
    time.sleep(0.15)
    got_remove_south = drops(rc, pipe)
    kill_drops(rc, pipe)
    rc.cmd(f"setblock {pos(pipe)} minecraft:air")
    time.sleep(0.15)
    got_break = drops(rc, pipe)
    total = {}
    for part in (got_clear_extract, got_clear_insert, got_remove_south, got_break):
        for key, value in part.items():
            total[key] = total.get(key, 0) + value
    expected_total = {"linepipes:port": 1, "minecraft:iron_ingot": 1,
                      "minecraft:gold_ingot": 1, "minecraft:copper_ingot": 1,
                      "minecraft:diamond": 1, "minecraft:emerald": 1,
                      "minecraft:lapis_lazuli": 1}
    ok = (got_clear_extract == {"minecraft:iron_ingot": 1, "minecraft:gold_ingot": 1}
          and got_clear_insert == {"minecraft:copper_ingot": 1}
          and got_remove_south == {"linepipes:port": 1, "minecraft:diamond": 1,
                                   "minecraft:emerald": 1, "minecraft:lapis_lazuli": 1}
          and got_break == {}
          and total == expected_total
          and "0/3" in west_extract and "1/3" in west_insert
          and ports_after_clear == ["0b", "0b", "0b", "1b", "1b", "0b"])
    check("Limpiar filtros de puerto: caen solo esos objetos y el puerto sigue; sin duplicar ni perder",
          ok, f"limpiar_extraer={got_clear_extract} limpiar_insertar={got_clear_insert} "
              f"quitar_sur={got_remove_south} romper={got_break} total={total} "
              f"puertos={ports_after_clear} oeste_extraer={west_extract!r} "
              f"oeste_insertar={west_insert!r}")


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    rc.cmd("forceload add -2 -2 10 8")
    try:
        test_double_chest_extract(rc, check)
        test_double_chest_insert_space(rc, check)
        test_double_chest_no_self_transfer(rc, check)
        test_furnace_faces(rc, check)
        test_furnace_invalid_side(rc, check)
        test_furnace_output_down(rc, check)
        test_hopper_insert_backpressure(rc, check)
        test_hopper_extract(rc, check)
        test_break_drops_no_player(rc, check)
        test_break_drops_with_bot(rc, check)
        test_port_remove_drops(rc, check)
        test_port_clear_drops(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN v0.4.2 ===")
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
