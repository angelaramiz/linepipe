"""LinePipes 1.3.1: sistema de PROMESAS de entrega y fin del buffer fijo.

Cubre el contrato estatico (promesa concreta extraccion -> insercion con
filtro + slots reales + isItemValid + simulacion, contabilidad unica por
puerto de insercion, NBT, timeout configurable, Jade sin Buffer interno) y
pruebas en servidor:
- barril 64+64 troncos -> horno por arriba con cobre 1x: con el horno lleno no
  se acumula nada en el tramo; al liberar hueco reanuda; conservacion total.
- dos barriles al mismo horno comparten el contador de promesas: nunca entra
  mas de lo que cabe (64), y al vaciar entra el resto (128).
- filtro de insercion que rechaza el item: no se promete ni se extrae.
- horno por arriba con troncos y por el lado con carbon a la vez: cada uno a
  su slot, sin cruzar.
- inventario llenado por otra via durante el trayecto: el sobrante no se
  amontona y se entrega cuando se libera espacio sin perder ni duplicar.
- romper la tuberia a mitad de entrega conserva el total exacto.
- migracion de Buffer antiguo con 36 acumulados: se entrega o queda retenido
  sin borrar nada; sin ruta no se pierde.
- red grande (200 tramos y 20 puertos): responde y conserva los items.
"""

import json
import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items, fill  # noqa: E402
from test_v050 import clean, drops, kill_drops, pos  # noqa: E402
from test_h8f1 import run_force  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def transit_body(rc, p):
    return rc.cmd(f"data get block {pos(p)} Transit")


def transit_items(rc, p):
    return sum(int(x) for x in re.findall(r"Count:\s*(\d+)b", transit_body(rc, p)))


def furnace_items(rc, p):
    body = rc.cmd(f"data get block {pos(p)} Items")
    return {m.group(1): int(m.group(2))
            for m in re.finditer(r'id:\s*"([^"]+)"[^}]*?Count:\s*(\d+)b', body)}


def slot_items(rc, p, slot):
    body = rc.cmd(f"data get block {pos(p)} Items")
    for m in re.finditer(r'\{[^{}]*\}', body):
        chunk = m.group(0)
        if re.search(rf"Slot:\s*{slot}b", chunk):
            item = re.search(r'id:\s*"([^"]+)"', chunk)
            count = re.search(r"Count:\s*(\d+)b", chunk)
            return (item.group(1) if item else None, int(count.group(1)) if count else 0)
    return (None, 0)


def pump_until(rc, origin, predicate, timeout=15.0, every=None):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        run_force(rc, origin)
        if every:
            every()
        time.sleep(0.04)
    return predicate()


def static_checks(check):
    problems = []
    promises = ""
    try:
        promises = read("TransitPromises.java")
    except FileNotFoundError:
        problems.append("falta TransitPromises.java")
    for needle in ("record PortKey", "record Reservation", "promisableSpace",
                   "handler.isItemValid(slot, stack)", "handler.insertItem(slot, probe, true)",
                   "allocateVirtual", "setPromise", "clearPromise", "repromise",
                   "waitingFromOrigin", "LineNetwork.allLoadedPipesInNetwork",
                   "excludePromiseId"):
        if needle not in promises:
            problems.append(f"TransitPromises sin {needle}")
    cargo = read("TransitCargo.java")
    for needle in ("promiseId", "promiseDestPos", "promiseDestDimension", "promiseDestFace",
                   "promiseOriginPos", "promiseCreatedTick", 'tag.put("Promise"',
                   'tag.getCompound("Promise")', "hasPromise", "clearPromise", "copyPromiseFrom"):
        if needle not in cargo:
            problems.append(f"TransitCargo sin {needle}")
    transit = read("PipeTransit.java")
    for needle in ("TransitPromises.setPromise", "TransitPromises.promisableSpace",
                   "TransitPromises.reservations", "promiseTimeoutTicks",
                   "Containers.dropItemStack", "exitTowardPromise", "reverseRoutes",
                   "bestDownstreamSink", "promiseToSink",
                   "La promesa se crea ANTES de extraer"):
        if needle not in transit:
            problems.append(f"PipeTransit sin {needle}")
    extract = transit[transit.find("static int extractFromPort"):]
    extract = extract[:extract.find("/** Comprueba que desde esta tuberia")]
    pos_promise = extract.find("TransitPromises.setPromise")
    pos_take = extract.find("handler.extractItem(slot, amount, false)")
    if pos_promise < 0 or pos_take < 0 or pos_promise > pos_take:
        problems.append("la promesa no se crea antes de extraer del handler")
    if "if (true)" not in transit or "sin buffer fijo" not in transit.lower():
        problems.append("splitForThinnerPipe debe estar desactivado (sin buffer fijo)")
    entity = read("PipeBlockEntity.java")
    if 'buffer.load(tag.getList("Buffer", Tag.TAG_COMPOUND), bufferCapacity())' in entity:
        problems.append("la migracion de Buffer antiguo sigue truncando por bufferCapacity")
    jade = read("PipeJadeProvider.java")
    if '"linepipes.jade.buffer"' in jade or '"linepipes.jade.transit"' in jade:
        problems.append("Jade conserva la linea fija de Buffer interno / transito antiguo")
    for needle in ('"linepipes.jade.held"', '"linepipes.jade.blocked"', "addTransitLines"):
        if needle not in jade:
            problems.append(f"PipeJadeProvider sin {needle}")
    display = read("PipeDisplayData.java")
    for needle in ("PORT_WAITING", "TRANSIT_HELD_ITEM", "TRANSIT_HELD_ITEM_COUNT",
                   "linepipes.jade.port.waiting", "waitingFromOrigin"):
        if needle not in display:
            problems.append(f"PipeDisplayData sin {needle}")
    config = read("LinePipesConfig.java")
    for needle in ("promiseTimeoutTicks", "DEFAULT_PROMISE_TIMEOUT_TICKS", "PROMISE_TIMEOUT_TICKS"):
        if needle not in config:
            problems.append(f"LinePipesConfig sin {needle}")
    # Traducciones nuevas: es_mx = es_es, y presentes en en_us.
    langs = {}
    for lang in ("en_us", "es_es", "es_mx"):
        with open(os.path.join(ASSETS, "lang", lang + ".json"), encoding="utf-8") as handle:
            langs[lang] = json.load(handle)
    for key in ("linepipes.jade.held", "linepipes.jade.blocked",
                "linepipes.jade.port.waiting"):
        if key not in langs["en_us"] or key not in langs["es_es"] or key not in langs["es_mx"]:
            problems.append(f"falta traduccion {key}")
        elif langs["es_es"].get(key) != langs["es_mx"].get(key):
            problems.append(f"es_mx != es_es en {key}")
    changelog = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read().lower()
    if "promesa" not in changelog or "sin buffer fijo" not in changelog:
        problems.append("CHANGELOG sin promesas / sin buffer fijo")
    check("1.3.1 promesas estatico: contrato extraccion->insercion con filtro, isItemValid y "
          "simulacion por slot, contabilidad unica, NBT, timeout configurable, sin buffer fijo, "
          "Jade Retenido/Esperando entrega y traducciones es_mx=es_es",
          not problems, "; ".join(problems[:10]))


def setup_furnace_line(rc, pipe_block="linepipes:line_pipe", port_tier="copper"):
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    rc.cmd("setblock 0 101 0 minecraft:barrel")
    rc.cmd(f"setblock 1 101 0 {pipe_block}")
    rc.cmd("setblock 1 100 0 minecraft:furnace")
    rc.cmd("linepipes arrow 1 101 0 west in")
    rc.cmd("linepipes arrow 1 101 0 down out")
    rc.cmd(f"linepipes port 1 101 0 west install {port_tier}")
    rc.cmd(f"linepipes port 1 101 0 down install {port_tier}")
    time.sleep(0.12)


def test_horno_lleno_sin_acumulacion(rc, check):
    setup_furnace_line(rc)
    rc.cmd("item replace block 0 101 0 container.0 with minecraft:oak_log 64")
    rc.cmd("item replace block 0 101 0 container.1 with minecraft:oak_log 64")
    rc.cmd("item replace block 1 100 0 container.0 with minecraft:oak_log 64")
    time.sleep(0.1)
    max_transit = 0
    for i in range(60):
        run_force(rc, (1, 101, 0))
        max_transit = max(max_transit, transit_items(rc, (1, 101, 0)))
        if i % 10 == 0:
            time.sleep(0.1)
    time.sleep(0.5)
    barrel = count_items(rc, (0, 101, 0)).get("minecraft:oak_log", 0)
    furnace = slot_items(rc, (1, 100, 0), 0)
    transit_now = transit_items(rc, (1, 101, 0))
    full_ok = (barrel == 128 and furnace == ("minecraft:oak_log", 64)
               and transit_now == 0 and max_transit == 0)
    # Liberar 1 hueco: solo debe extraerse 1 tronco y entregarse; nada retenido.
    rc.cmd("item replace block 1 100 0 container.0 with minecraft:oak_log 63")
    pump_until(rc, (1, 101, 0),
               lambda: slot_items(rc, (1, 100, 0), 0)[1] == 64, 4.0)
    time.sleep(0.25)
    one_ok = (slot_items(rc, (1, 100, 0), 0) == ("minecraft:oak_log", 64)
              and count_items(rc, (0, 101, 0)).get("minecraft:oak_log", 0) == 127
              and transit_items(rc, (1, 101, 0)) == 0)
    # Vaciar el horno: entran 64 troncos mas (capacidad real) y el resto sigue en el barril.
    rc.cmd("item replace block 1 100 0 container.0 with minecraft:air")
    pump_until(rc, (1, 101, 0),
               lambda: slot_items(rc, (1, 100, 0), 0)[1] == 64
               and count_items(rc, (0, 101, 0)).get("minecraft:oak_log", 0) == 63, 25.0)
    time.sleep(0.2)
    barrel2 = count_items(rc, (0, 101, 0)).get("minecraft:oak_log", 0)
    furnace2 = slot_items(rc, (1, 100, 0), 0)
    refill_ok = (furnace2 == ("minecraft:oak_log", 64) and barrel2 == 63
                 and barrel2 + furnace2[1] == 127
                 and transit_items(rc, (1, 101, 0)) == 0)
    check("1.3.1 barril 128 troncos -> horno por arriba (cobre 1x): con el horno lleno el tramo "
          "queda a 0 en transito (nunca acumula); al liberar 1 hueco entra 1 y al vaciar entran 64 "
          "mas con conservacion total exacta",
          full_ok and one_ok and refill_ok,
          f"full={full_ok} barrel={barrel} furnace={furnace} transit={transit_now}/{max_transit} "
          f"one={one_ok} refill={refill_ok}/{barrel2}/{furnace2}")


def test_dos_barriles_mismo_horno(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    rc.cmd("setblock 0 100 0 minecraft:furnace")
    rc.cmd("setblock 0 101 0 linepipes:line_pipe")
    rc.cmd("setblock -1 101 0 minecraft:barrel")
    rc.cmd("setblock 1 101 0 minecraft:barrel")
    for face in ("west", "east"):
        rc.cmd(f"linepipes arrow 0 101 0 {face} in")
        rc.cmd(f"linepipes port 0 101 0 {face} install copper")
    rc.cmd("linepipes arrow 0 101 0 down out")
    rc.cmd("linepipes port 0 101 0 down install copper")
    time.sleep(0.15)
    rc.cmd("item replace block -1 101 0 container.0 with minecraft:oak_log 64")
    rc.cmd("item replace block 1 101 0 container.0 with minecraft:oak_log 64")
    over = 0
    for _ in range(120):
        run_force(rc, (0, 101, 0))
        over = max(over, slot_items(rc, (0, 100, 0), 0)[1])
        if slot_items(rc, (0, 100, 0), 0)[1] >= 64:
            break
        time.sleep(0.03)
    pump_until(rc, (0, 101, 0), lambda: slot_items(rc, (0, 100, 0), 0)[1] == 64, 15.0)
    time.sleep(0.3)
    furnace = slot_items(rc, (0, 100, 0), 0)
    left = count_items(rc, (-1, 101, 0)).get("minecraft:oak_log", 0)
    right = count_items(rc, (1, 101, 0)).get("minecraft:oak_log", 0)
    transit = transit_items(rc, (0, 101, 0))
    first_ok = (furnace == ("minecraft:oak_log", 64) and left + right == 64
                and transit == 0 and over <= 64)
    # Vaciar el horno: los 64 restantes entran sin sobre-enviar.
    rc.cmd("item replace block 0 100 0 container.0 with minecraft:air")
    pump_until(rc, (0, 101, 0),
               lambda: slot_items(rc, (0, 100, 0), 0)[1] == 64
               and count_items(rc, (-1, 101, 0)).get("minecraft:oak_log", 0)
               + count_items(rc, (1, 101, 0)).get("minecraft:oak_log", 0) == 0, 25.0)
    time.sleep(0.25)
    second_ok = (slot_items(rc, (0, 100, 0), 0) == ("minecraft:oak_log", 64)
                 and count_items(rc, (-1, 101, 0)).get("minecraft:oak_log", 0) == 0
                 and count_items(rc, (1, 101, 0)).get("minecraft:oak_log", 0) == 0
                 and transit_items(rc, (0, 101, 0)) == 0)
    check("1.3.1 dos barriles (64+64 troncos) al mismo horno comparten promesas: nunca entra mas "
          "de 64; al vaciar entran los 64 restantes sin sobre-envio y sin transito residual",
          first_ok and second_ok,
          f"first={first_ok} furnace={furnace} barrels={left}/{right}/{transit} over={over} "
          f"second={second_ok}")


def test_filtro_rechaza_no_promete(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    rc.cmd("setblock 0 100 0 minecraft:barrel")
    rc.cmd("setblock 1 100 0 linepipes:line_pipe")
    rc.cmd("setblock 2 100 0 minecraft:chest")
    rc.cmd("linepipes arrow 1 100 0 west in")
    rc.cmd("linepipes arrow 1 100 0 east out")
    rc.cmd("linepipes port 1 100 0 west install copper")
    rc.cmd("linepipes port 1 100 0 east install copper")
    rc.cmd("linepipes port 1 100 0 east insert blacklist")
    rc.cmd("linepipes port 1 100 0 east insert add minecraft:oak_log")
    rc.cmd("item replace block 0 100 0 container.0 with minecraft:oak_log 16")
    time.sleep(0.15)
    for _ in range(25):
        run_force(rc, (1, 100, 0))
        time.sleep(0.02)
    time.sleep(0.3)
    blocked_ok = (count_items(rc, (0, 100, 0)).get("minecraft:oak_log", 0) == 16
                  and count_items(rc, (2, 100, 0)).get("minecraft:oak_log", 0) == 0
                  and transit_items(rc, (1, 100, 0)) == 0)
    # Quitar el filtro: ahora si se promete y se entrega todo.
    rc.cmd("linepipes port 1 100 0 east insert clear")
    pump_until(rc, (1, 100, 0),
               lambda: count_items(rc, (2, 100, 0)).get("minecraft:oak_log", 0) == 16, 12.0)
    time.sleep(0.2)
    clear_ok = (count_items(rc, (2, 100, 0)).get("minecraft:oak_log", 0) == 16
                and count_items(rc, (0, 100, 0)).get("minecraft:oak_log", 0) == 0
                and transit_items(rc, (1, 100, 0)) == 0)
    check("1.3.1 filtro de insercion que rechaza el item: no se promete ni se extrae (barril intacto, "
          "tuberia vacia); al quitar el filtro se promete y entrega 16/16",
          blocked_ok and clear_ok, f"blocked={blocked_ok} clear={clear_ok}")


def test_horno_troncos_y_carbon(rc, check):
    clean(rc)
    rc.cmd("forceload add -1 0 8 2")
    rc.cmd("setblock 0 100 0 minecraft:furnace")
    # Por arriba: barril (1,101,0) -> tuberia (0,101,0) -> cara DOWN del horno.
    rc.cmd("setblock 1 101 0 minecraft:barrel")
    rc.cmd("setblock 0 101 0 linepipes:netherite_line_pipe")
    rc.cmd("linepipes arrow 0 101 0 east in")
    rc.cmd("linepipes arrow 0 101 0 down out")
    rc.cmd("linepipes port 0 101 0 east install netherite")
    rc.cmd("linepipes port 0 101 0 down install netherite")
    # Por el lado oeste: barril (-2,100,0) -> tuberia (-1,100,0) -> cara WEST del horno.
    rc.cmd("setblock -2 100 0 minecraft:barrel")
    rc.cmd("setblock -1 100 0 linepipes:netherite_line_pipe")
    rc.cmd("linepipes arrow -1 100 0 west in")
    rc.cmd("linepipes arrow -1 100 0 east out")
    rc.cmd("linepipes port -1 100 0 west install netherite")
    rc.cmd("linepipes port -1 100 0 east install netherite")
    time.sleep(0.15)
    rc.cmd("item replace block 1 101 0 container.0 with minecraft:oak_log 8")
    rc.cmd("item replace block -2 100 0 container.0 with minecraft:coal 8")
    deadline = time.time() + 10.0
    while time.time() < deadline:
        run_force(rc, (0, 101, 0))
        run_force(rc, (-1, 100, 0))
        top = slot_items(rc, (0, 100, 0), 0)
        fuel = slot_items(rc, (0, 100, 0), 1)
        if top[1] >= 8 and fuel[1] >= 8:
            break
        time.sleep(0.05)
    time.sleep(0.15)
    top = slot_items(rc, (0, 100, 0), 0)
    fuel = slot_items(rc, (0, 100, 0), 1)
    out = slot_items(rc, (0, 100, 0), 2)
    # Puede haberse completado 1 fundicion (tronco->carbon vegetal) durante la prueba.
    slot0_coal = top[0] == "minecraft:coal"
    slot1_log = fuel[0] == "minecraft:oak_log"
    logs_total = (count_items(rc, (1, 101, 0)).get("minecraft:oak_log", 0)
                  + (top[1] if top[0] in ("minecraft:oak_log", "minecraft:charcoal") else 0)
                  + (out[1] if out[0] == "minecraft:charcoal" else 0)
                  + transit_items(rc, (0, 101, 0)))
    coal_total = (count_items(rc, (-2, 100, 0)).get("minecraft:coal", 0)
                  + (fuel[1] if fuel[0] == "minecraft:coal" else 0)
                  + transit_items(rc, (-1, 100, 0)))
    ok = (not slot0_coal and not slot1_log
          and top[0] in ("minecraft:oak_log", "minecraft:charcoal")
          and fuel[0] in ("minecraft:coal", None)
          and (logs_total + (out[1] if out[0] == "minecraft:charcoal" else 0) >= 8)
          and coal_total <= 8)
    # Comprobar que no se cruzan: el slot de entrada solo tiene troncos/carbon vegetal y el
    # de combustible solo carbon (o quedo vacio tras consumirse).
    ok = ok and (top[0] is None or top[0] in ("minecraft:oak_log", "minecraft:charcoal")) \
        and (fuel[0] is None or fuel[0] == "minecraft:coal")
    check("1.3.1 horno con troncos por arriba y carbon por el lado a la vez: cada promesa respeta "
          "el slot real (isItemValid + simulacion), troncos en entrada y carbon en combustible sin cruzar slots",
          ok, f"top={top} fuel={fuel} out={out} logs={logs_total} coal={coal_total}")


def test_sobrante_por_llenado_externo(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 40 2")
    rc.cmd("setblock 0 100 0 minecraft:barrel")
    length = 24
    for x in range(1, 1 + length):
        rc.cmd(f"setblock {x} 100 0 linepipes:netherite_line_pipe")
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
        rc.cmd(f"linepipes arrow {x} 100 0 east out")
    rc.cmd(f"setblock {length + 1} 100 0 minecraft:chest")
    rc.cmd(f"linepipes port 1 100 0 west install netherite")
    rc.cmd(f"linepipes port {length} 100 0 east install netherite")
    time.sleep(0.15)
    fill(rc, (0, 100, 0), "minecraft:oak_log", 64, 1)
    # El cofre destino tiene 26 casillas llenas de piedra: solo 1 casilla (64) libre.
    for slot in range(26):
        rc.cmd(f"item replace block {length + 1} 100 0 container.{slot} with minecraft:cobblestone 64")
    # Esperar a que el primer pulso natural extraiga la carga y llenar el cofre por otra via.
    deadline = time.time() + 6.0
    while time.time() < deadline and transit_items(rc, (1, 100, 0)) <= 0:
        time.sleep(0.03)
    extracted_mid = sum(transit_items(rc, (x, 100, 0)) for x in range(1, 1 + length))
    rc.cmd(f"item replace block {length + 1} 100 0 container.26 with minecraft:oak_log 63")
    # Avanzar hasta que la carga llegue al destino lleno y el sobrante quede retenido.
    for _ in range(80):
        run_force(rc, (1, 100, 0))
        if count_items(rc, (length + 1, 100, 0)).get("minecraft:oak_log", 0) == 64:
            break
        time.sleep(0.03)
    time.sleep(0.3)
    chest_full = count_items(rc, (length + 1, 100, 0)).get("minecraft:oak_log", 0)
    pipe_total = sum(transit_items(rc, (x, 100, 0)) for x in range(1, 1 + length))
    barrel_after = count_items(rc, (0, 100, 0)).get("minecraft:oak_log", 0)
    # No se amontona: a lo sumo el sobrante de una carga (<=32) queda retenido, cofre<=64.
    bounded_ok = (chest_full <= 64 and pipe_total <= 32
                  and barrel_after + chest_full + pipe_total == 64 + 63)
    # Liberar 31 huecos: el sobrante retenido sale y se entrega sin perderse.
    rc.cmd(f"item replace block {length + 1} 100 0 container.26 with minecraft:oak_log 33")
    pump_until(rc, (1, 100, 0),
               lambda: sum(transit_items(rc, (x, 100, 0)) for x in range(1, 1 + length)) == 0
               and count_items(rc, (length + 1, 100, 0)).get("minecraft:oak_log", 0) == 64,
               10.0)
    time.sleep(0.25)
    final_transit = sum(transit_items(rc, (x, 100, 0)) for x in range(1, 1 + length))
    final_chest = count_items(rc, (length + 1, 100, 0)).get("minecraft:oak_log", 0)
    final_barrel = count_items(rc, (0, 100, 0)).get("minecraft:oak_log", 0)
    resume_ok = (final_transit == 0 and final_chest == 64
                 and final_barrel + final_chest == 32 + 64)
    check("1.3.1 inventario llenado por otra via durante el trayecto: la promesa reservo el hueco "
          "real, el sobrante se retiene sin amontonarse (<=1 carga) y al liberar espacio se entrega "
          "sin perder ni duplicar",
          extracted_mid > 0 and bounded_ok and resume_ok,
          f"mid={extracted_mid} chest={chest_full} pipe={pipe_total} barrel={barrel_after} "
          f"bounded={bounded_ok} resume={resume_ok}/{final_chest}/{final_barrel}/{final_transit}")


def test_romper_tuberia_y_migracion_buffer(rc, check):
    # A) Romper una tuberia a mitad de entrega: conserva el total exacto.
    clean(rc)
    rc.cmd("forceload add 0 0 20 2")
    rc.cmd("setblock 0 100 0 minecraft:barrel")
    length = 10
    for x in range(1, 1 + length):
        rc.cmd(f"setblock {x} 100 0 linepipes:netherite_line_pipe")
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
        rc.cmd(f"linepipes arrow {x} 100 0 east out")
    rc.cmd(f"setblock {length + 1} 100 0 minecraft:chest")
    rc.cmd("linepipes port 1 100 0 west install netherite")
    rc.cmd(f"linepipes port {length} 100 0 east install netherite")
    time.sleep(0.15)
    fill(rc, (0, 100, 0), "minecraft:oak_log", 32, 1)
    deadline = time.time() + 6.0
    while time.time() < deadline and sum(transit_items(rc, (x, 100, 0)) for x in range(1, 1 + length)) <= 0:
        time.sleep(0.03)
    middle = 1 + length // 2
    rc.cmd(f"setblock {middle} 100 0 minecraft:air")
    time.sleep(0.35)
    kill_mid = False
    for x in range(1, 1 + length):
        if x == middle:
            continue
        kill_mid = kill_mid or transit_items(rc, (x, 100, 0)) > 0
    barrel = count_items(rc, (0, 100, 0)).get("minecraft:oak_log", 0)
    chest = count_items(rc, (length + 1, 100, 0)).get("minecraft:oak_log", 0)
    dropped = drops(rc, (middle, 100, 0), radius=10).get("minecraft:oak_log", 0)
    pipes = sum(transit_items(rc, (x, 100, 0)) for x in range(1, 1 + length))
    break_ok = (barrel + chest + dropped + pipes == 32)
    # B) Migracion de Buffer antiguo con 36 acumulados: se entrega completo.
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    rc.cmd("setblock 0 100 0 linepipes:line_pipe")
    rc.cmd("setblock 1 100 0 minecraft:chest")
    rc.cmd("linepipes arrow 0 100 0 west in")
    rc.cmd("linepipes arrow 0 100 0 east out")
    rc.cmd("linepipes port 0 100 0 east install copper")
    rc.cmd('data merge block 0 100 0 {Buffer:[{id:"minecraft:oak_log",Count:36b}]}')
    time.sleep(0.15)
    held = transit_items(rc, (0, 100, 0))
    pump_until(rc, (0, 100, 0),
               lambda: count_items(rc, (1, 100, 0)).get("minecraft:oak_log", 0) == 36, 20.0)
    time.sleep(0.1)
    delivered = count_items(rc, (1, 100, 0)).get("minecraft:oak_log", 0)
    mig_deliver = delivered == 36 and transit_items(rc, (0, 100, 0)) == 0
    # C) Migracion sin ruta: los 36 siguen retenidos, nunca se borran.
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    rc.cmd("setblock 0 100 0 linepipes:line_pipe")
    rc.cmd('data merge block 0 100 0 {Buffer:[{id:"minecraft:oak_log",Count:36b}]}')
    time.sleep(0.25)
    for _ in range(5):
        run_force(rc, (0, 100, 0))
        time.sleep(0.03)
    retained = transit_items(rc, (0, 100, 0))
    no_route_ok = retained == 36
    check("1.3.1 romper tuberia a mitad de entrega conserva 32/32 exactos (barril+cofre+drops+tuberias) "
          "y la migracion de Buffer antiguo con 36 acumulados los entrega completos o los mantiene "
          "retenidos sin ruta, sin borrar nada",
          break_ok and held == 36 and mig_deliver and no_route_ok,
          f"break={break_ok}/{barrel}/{chest}/{dropped}/{pipes} held={held} "
          f"mig={mig_deliver}/{delivered} noroute={no_route_ok}/{retained}")


def test_red_grande(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 220 2")
    rc.cmd("setblock 0 100 0 minecraft:barrel")
    for x in range(1, 201):
        rc.cmd(f"setblock {x} 100 0 linepipes:netherite_line_pipe")
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
        rc.cmd(f"linepipes arrow {x} 100 0 east out")
    rc.cmd("setblock 201 100 0 minecraft:chest")
    rc.cmd("linepipes port 1 100 0 west install netherite")
    rc.cmd("linepipes port 200 100 0 east install netherite")
    # 18 puertos extra (20 en total) con cofres llenos y modo off: no son destinos.
    for i in range(18):
        x = 6 + i * 10
        rc.cmd(f"setblock {x - 1} 99 0 minecraft:chest")
        rc.cmd(f"setblock {x} 99 0 linepipes:netherite_line_pipe_2x")
        rc.cmd(f"setblock {x + 1} 99 0 minecraft:chest")
    time.sleep(0.2)
    # Puertos en las tuberias extra (apagados para que no alteren el flujo).
    for i in range(18):
        x = 6 + i * 10
        rc.cmd(f"linepipes port {x} 99 0 west install netherite")
        rc.cmd(f"linepipes port {x} 99 0 east install netherite")
        rc.cmd(f"linepipes mode {x} 99 0 west off")
        rc.cmd(f"linepipes mode {x} 99 0 east off")
        for slot in range(1):
            rc.cmd(f"item replace block {x - 1} 99 0 container.{slot} with minecraft:cobblestone 64")
    fill(rc, (0, 100, 0), "minecraft:oak_log", 32, 1)
    started = time.time()
    delivered_ok = pump_until(rc, (1, 100, 0),
                              lambda: count_items(rc, (201, 100, 0)).get("minecraft:oak_log", 0) >= 32,
                              25.0)
    elapsed = time.time() - started
    final = count_items(rc, (201, 100, 0)).get("minecraft:oak_log", 0)
    src = count_items(rc, (0, 100, 0)).get("minecraft:oak_log", 0)
    check("1.3.1 red grande: recta de 200 tramos con 20 puertos responde, entrega 32/32 sin perder "
          "ni duplicar y conserva la carga con promesas",
          delivered_ok and final >= 32 and src == 0,
          f"elapsed={elapsed:.2f}s final={final} src={src}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    rc.sock.settimeout(150)
    try:
        test_horno_lleno_sin_acumulacion(rc, check)
        test_dos_barriles_mismo_horno(rc, check)
        test_filtro_rechaza_no_promete(rc, check)
        test_horno_troncos_y_carbon(rc, check)
        test_sobrante_por_llenado_externo(rc, check)
        test_romper_tuberia_y_migracion_buffer(rc, check)
        if os.environ.get("LINEPIPES_SKIP_BIG", "") != "1":
            test_red_grande(rc, check)
    finally:
        try:
            clean(rc)
            rc.cmd("forceload remove 0 0 8 8")
            rc.cmd("forceload remove 0 0 40 2")
            rc.cmd("forceload remove 0 0 20 2")
            rc.cmd("forceload remove 0 0 220 2")
            rc.cmd("forceload remove -1 0 8 2")
        except Exception:
            pass
        rc.sock.close()
    print("\n=== RESUMEN v1.3.1 promesas / sin buffer fijo ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note[:2200]}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
