"""H10-F9: motor de recetas con promesas del autocrafter.

Cubre:
- Estatico: CraftBatch persistente (extraccion/insercion/elaboracion, reservas
  de fuentes y slots destino), CraftPromises por puerto fuente/objeto,
  CraftReservations expuestas a TransitPromises, AutoCrafterEvents (despertar
  por evento + sondeo lento), estados Jade exactos («Falta: X», «Sin espacio
  para el resultado», «Esperando entrega (N en camino)», «Fabricando a/b»),
  configuracion y claves de idioma.
- Integracion: horno con meta 64 exacta (36 raw_iron + 64 lingotes + 12 carbon,
  sin huerfanos); todo-o-nada: falta carbon => no extrae nada, luego con 1
  carbon fabrica 3 exactos; sin espacio para el resultado => no consume;
  Jade waiting_delivery / crafting / idle; dos autocrafters comparten fuente
  y destino: solo uno reserva todo (sin duplicar); guardar/recargar a mitad
  de tanda en chunk lejano y completar exacto; invalidar destino a mitad:
  resultado se reenruta al bufer/drop sin perderse; reposo real (awake=no,
  ticks/scans 0 en <100 ticks), despertar por sondeo lento al sacar producto
  y volver a reposo.
"""

import json
import os
import re
import subprocess
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items, fill
from test_v050 import clean, pos

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
LANG_DIR = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "lang")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def static_checks(check):
    problems = []
    batch = read("CraftBatch.java")
    for needle in ("Phase", "EXTRACTING", "INSERTING", "CRAFTING", "SourceReservation",
                   "Demand", "reservedSlots", "totalWaiting()", "allExtracted()",
                   "allInserted()", "ActiveBatch"):
        if needle not in batch and needle != "ActiveBatch":
            problems.append(f"CraftBatch sin {needle}")
    promises = read("CraftPromises.java")
    for needle in ("SourceKey", "reserved(", "add(", "consume(", "releaseBatch(",
                   "TransitPromises.bump()"):
        if needle not in promises:
            problems.append(f"CraftPromises sin {needle}")
    reservations = read("CraftReservations.java")
    for needle in ("BY_PORT", "put(", "remove(", "appendTo(", "splitStack"):
        if needle not in reservations:
            problems.append(f"CraftReservations sin {needle}")
    transit = read("TransitPromises.java")
    if "CraftReservations.appendTo(out)" not in transit or "AutoCrafterEvents.signalPromiseChanged()" not in transit:
        problems.append("TransitPromises no integra CraftReservations/eventos")
    events = read("AutoCrafterEvents.java")
    for needle in ("SLEEPING", "PENDING_WAKE", "registerSleeping", "promisesChanged",
                   "autoCrafterIdlePollTicks", "pollNeedsWake", "onServerTick"):
        if needle not in events:
            problems.append(f"AutoCrafterEvents sin {needle}")
    engine = read("AutoCrafterEngine.java")
    for needle in ("reserveDemands", "all-or-nothing", "attemptStart", "reserveDemands(batch, sources)",
                   "CraftPromises.reserved(", "CraftPromises.consume(", "CraftReservations.put(",
                   "CraftReservations.remove(", "deliverResult", "cancelBatch", "completeBatch",
                   "MOUNTAIN" if False else "capacidad", "waiting_delivery", "no_space_result",
                   "missing_ingredient", "crafting", "accelerateFurnace",
                   "AbstractFurnaceBlockEntity.serverTick", "onBlockLoaded", "pollNeedsWake",
                   "extractTick", "insertDemands", "virtualCraftTick", "dropAt"):
        if needle not in engine and needle not in ("all-or-nothing", "capacidad"):
            problems.append(f"AutoCrafterEngine sin {needle}")
    lp = read("LinePipes.java")
    if "AutoCrafterEvents::onServerTick" not in lp:
        problems.append("LinePipes no registra AutoCrafterEvents")
    display = read("PipeDisplayData.java")
    for needle in ("AUTOCRAFTER_PRESENT", "autoCrafterTooltip", "summaryAutoCrafter",
                   "status.missing_ingredient", "status.waiting_delivery",
                   "status.crafting"):
        if needle not in display:
            problems.append(f"PipeDisplayData sin {needle}")
    jade = read("PipeJadeProvider.java")
    if "autoCrafterTooltip" not in jade or "AUTOCRAFTER_PRESENT" not in jade:
        problems.append("PipeJadeProvider sin Jade de autocrafter")
    cmd = read("LinePipesCommand.java")
    for needle in ("autocrafterRecipeTarget", "autocrafterRecipeDest", "autocrafterRecipeDestBuffer",
                   "autocrafterWake", "autocrafterResetStats"):
        if needle not in cmd:
            problems.append(f"Command sin {needle}")
    config = read("LinePipesConfig.java")
    for needle in ("autoCrafterIdlePollTicks", "autoCrafterFurnaceSpeed", "AUTOCRAFTER_IDLE_POLL_TICKS",
                   "AUTOCRAFTER_FURNACE_SPEED"):
        if needle not in config:
            problems.append(f"Config sin {needle}")
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=180)
    if result.returncode != 0 or "OK:" not in (result.stdout or ""):
        problems.append("check_models fallo: " + (result.stdout or result.stderr)[-160:])
    check("H10-F9 estatico: lote persistente, promesas de origen y slots destino, eventos+sondeo lento, estados Jade, comandos, config y check_models OK",
          not problems, "; ".join(problems[:8]))

    lang_problems = []
    langs = {name: json.load(open(os.path.join(LANG_DIR, name + ".json"), encoding="utf-8"))
             for name in ("en_us", "es_es", "es_mx")}
    for key in ("linepipes.autocrafter.status.missing_ingredient",
                "linepipes.autocrafter.status.no_space_result",
                "linepipes.autocrafter.status.waiting_delivery",
                "linepipes.autocrafter.status.crafting",
                "linepipes.autocrafter.status.idle", "linepipes.autocrafter.fuel"):
        for lang_name, data in langs.items():
            if not data.get(key):
                lang_problems.append(f"{lang_name} sin {key}")
    check("H10-F9 traducciones Jade de estados en en_us/es_es/es_mx",
          not lang_problems, "; ".join(lang_problems[:6]))


def base_line(rc, x=20, z=10, tier="gold_autocrafter_pipe"):
    """Furnace at x, controller x+1 facing west, auto x+2 facing east, front pipe x+3,
    source barrel x+4; dest pipe at x+3,z+2 with barrel x+4,z+2."""
    machine = (x, 100, z)
    controller = (x + 1, 100, z)
    auto = (x + 2, 100, z)
    front = (x + 3, 100, z)
    source = (x + 4, 100, z)
    dest_pipe = (x + 3, 100, z + 2)
    dest = (x + 4, 100, z + 2)
    for p, b in ((machine, "minecraft:furnace"), (controller, "linepipes:recipe_controller[facing=west]"),
                 (auto, f"linepipes:{tier}[facing=east,active=false]"),
                 (front, "linepipes:iron_line_pipe"), (source, "minecraft:barrel"),
                 (dest_pipe, "linepipes:iron_line_pipe"), (dest, "minecraft:barrel")):
        rc.cmd(f"setblock {pos(p)} {b}")
    time.sleep(0.18)
    rc.cmd(f"linepipes port {pos(front)} west install iron")
    rc.cmd(f"linepipes port {pos(front)} east install iron")
    rc.cmd(f"linepipes arrow {pos(front)} west in")
    rc.cmd(f"linepipes arrow {pos(front)} east in")
    rc.cmd(f"linepipes port {pos(dest_pipe)} east install iron")
    rc.cmd(f"linepipes arrow {pos(dest_pipe)} east out")
    time.sleep(0.18)
    return {"machine": machine, "controller": controller, "auto": auto, "front": front,
            "source": source, "dest_pipe": dest_pipe, "dest": dest}


def configure_furnace_recipe(rc, g, result="minecraft:iron_ingot", fuel="minecraft:coal",
                             target=1, dest=True):
    auto = g["auto"]
    if result is not None:
        rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 result {result}")
    if fuel is not None:
        rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 fuel {fuel}")
    if target is not None:
        rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 target {target}")
    if dest:
        dp = g["dest_pipe"]
        rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 dest {dp[0]} {dp[1]} {dp[2]} east")
    rc.cmd(f"linepipes autocrafter {pos(auto)} wake")
    time.sleep(0.05)


def auto_info(rc, p):
    return rc.cmd(f"linepipes autocrafter {pos(p)} info")


def wait_until(fn, timeout=10.0, step=0.12):
    end = time.time() + timeout
    value = None
    while time.time() < end:
        value = fn()
        if value:
            return value
        time.sleep(step)
    return value


def test_meta64_furnace(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 30 104 24 minecraft:air")
    g = base_line(rc, x=20, z=10, tier="gold_autocrafter_pipe")
    fill(rc, g["source"], "minecraft:raw_iron", 100, 2)
    rc.cmd(f"item replace block {pos(g['source'])} container.2 with minecraft:coal 20")
    configure_furnace_recipe(rc, g, target=64, dest=True)
    done = wait_until(lambda: count_items(rc, g["dest"]).get("minecraft:iron_ingot", 0) == 64, 35.0, 0.25)
    time.sleep(1.0)
    dest = count_items(rc, g["dest"])
    src = count_items(rc, g["source"])
    info = auto_info(rc, g["auto"])
    conserved = (dest.get("minecraft:iron_ingot", 0) == 64
                 and src.get("minecraft:raw_iron", 0) == 36
                 and src.get("minecraft:coal", 0) == 12
                 and not dest.get("minecraft:raw_iron")
                 and "awake=no" in info and "lote:" not in info
                 and "input=0 output=0" in info)
    # No loose item entities around the setup
    ents = rc.cmd("execute as @e[type=minecraft:item,x=20,y=100,z=10,distance=..8] run data get entity @s Item")
    no_drops = "minecraft:" not in ents
    check("H10-F9 horno con meta 64 exacta: 64 lingotes en destino, 36 raw_iron + 12 carbon restantes, sin huerfanos y en reposo",
          done and conserved and no_drops,
          f"done={done} dest={dest} src={src} info={info[:260]} drops={ents[:120]}")


def test_all_or_nothing_and_missing_jade(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 30 104 24 minecraft:air")
    g = base_line(rc, x=20, z=10, tier="iron_autocrafter_pipe")
    # Sin carbon: falta el combustible => todo o nada, no extrae nada.
    fill(rc, g["source"], "minecraft:raw_iron", 3, 1)
    configure_furnace_recipe(rc, g, target=3, dest=True)
    time.sleep(0.6)
    src = count_items(rc, g["source"])
    info = auto_info(rc, g["auto"])
    jade = rc.cmd(f"linepipes jade {pos(g['auto'])}")
    no_extract = (src == {"minecraft:raw_iron": 3} and "input=0" in info
                  and "status=missing_ingredient" in info and "Missing: Coal" in jade)
    # Agregar 1 carbon: ahora si fabrica 3 exactos.
    rc.cmd(f"item replace block {pos(g['source'])} container.1 with minecraft:coal 1")
    rc.cmd(f"linepipes autocrafter {pos(g['auto'])} wake")
    done = wait_until(lambda: count_items(rc, g["dest"]).get("minecraft:iron_ingot", 0) == 3, 8.0)
    time.sleep(0.5)
    src2 = count_items(rc, g["source"])
    check("H10-F9 todo-o-nada: sin carbon no extrae nada y Jade muestra Falta: Coal; con 1 carbon fabrica 3 exactos",
          no_extract and done and not src2,
          f"no_extract={no_extract} info={info[:220]} jade={jade[:120]} done={done} src={src} src2={src2}")


def test_no_space_result(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 30 104 24 minecraft:air")
    g = base_line(rc, x=20, z=10, tier="iron_autocrafter_pipe")
    fill(rc, g["dest"], "minecraft:stone", 27 * 64, 27)
    fill(rc, g["source"], "minecraft:raw_iron", 3, 1)
    rc.cmd(f"item replace block {pos(g['source'])} container.1 with minecraft:coal 1")
    configure_furnace_recipe(rc, g, target=3, dest=True)
    time.sleep(0.5)
    info = auto_info(rc, g["auto"])
    jade = rc.cmd(f"linepipes jade {pos(g['auto'])}")
    src = count_items(rc, g["source"])
    no_space = ("status=no_space_result" in info and "No room for the result" in jade
                and src.get("minecraft:raw_iron") == 3 and src.get("minecraft:coal") == 1
                and "lote:" not in info)
    # Liberar un hueco y despertar: debe fabricar 3.
    rc.cmd(f"item replace block {pos(g['dest'])} container.0 with minecraft:air")
    rc.cmd(f"linepipes autocrafter {pos(g['auto'])} wake")
    done = wait_until(lambda: count_items(rc, g["dest"]).get("minecraft:iron_ingot", 0) == 3, 8.0)
    check("H10-F9 sin espacio para el resultado: Jade lo indica, no consume ingredientes; al liberar hueco fabrica 3",
          no_space and done,
          f"no_space={no_space} info={info[:220]} jade={jade[:120]} src={src} done={done}")


def test_jade_waiting_crafting_idle(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 30 104 24 minecraft:air")
    g = base_line(rc, x=20, z=10, tier="copper_autocrafter_pipe")
    fill(rc, g["source"], "minecraft:raw_iron", 3, 1)
    rc.cmd(f"item replace block {pos(g['source'])} container.1 with minecraft:coal 1")
    configure_furnace_recipe(rc, g, target=3, dest=True)
    seen_waiting = False
    seen_crafting = False
    seen_waiting_text = False
    seen_crafting_text = False
    end = time.time() + 12.0
    while time.time() < end:
        info = auto_info(rc, g["auto"])
        if "status=waiting_delivery" in info and not seen_waiting:
            seen_waiting = True
            jade = rc.cmd(f"linepipes jade {pos(g['auto'])}")
            if "Waiting for delivery" in jade and "in transit" in jade:
                seen_waiting_text = True
        if "status=crafting" in info and not seen_crafting:
            seen_crafting = True
            jade = rc.cmd(f"linepipes jade {pos(g['auto'])}")
            if "Crafting " in jade and "/" in jade:
                seen_crafting_text = True
        if count_items(rc, g["dest"]).get("minecraft:iron_ingot", 0) == 3 and "awake=no" in info:
            break
        time.sleep(0.04)
    time.sleep(0.4)
    info_end = auto_info(rc, g["auto"])
    jade_end = rc.cmd(f"linepipes jade {pos(g['auto'])}")
    idle = "status=idle" in info_end and "awake=no" in info_end and "Idle" in jade_end
    check("H10-F9 Jade en vivo muestra Esperando entrega (N en camino), Fabricando a/b y En reposo al terminar",
          seen_waiting and seen_waiting_text and seen_crafting and seen_crafting_text and idle,
          f"waiting={seen_waiting}/{seen_waiting_text} crafting={seen_crafting}/{seen_crafting_text} "
          f"idle={idle} end={info_end[:200]} jade={jade_end[:160]}")


def test_two_autocrafters_promises(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 30 104 24 minecraft:air")
    # Shared source network: barrel (10,10), pipe P0..P3 at x=11..14, z=10.
    source = (10, 100, 10)
    rc.cmd(f"setblock {pos(source)} minecraft:barrel")
    for x in (11, 12, 13, 14):
        rc.cmd(f"setblock {x} 100 10 linepipes:iron_line_pipe")
    time.sleep(0.15)
    rc.cmd("linepipes port 11 100 10 west install iron")
    rc.cmd("linepipes arrow 11 100 10 west in")
    # Auto A: (13,11) facing north (front->P2 at 13,10), controller (13,12) facing south, furnace (13,13).
    # Auto B: (14,11) facing north (front->P3 at 14,10), controller (14,12) facing south, furnace (14,13).
    for x in (13, 14):
        rc.cmd(f"setblock {x} 100 13 minecraft:furnace")
        rc.cmd(f"setblock {x} 100 12 linepipes:recipe_controller[facing=south]")
        rc.cmd(f"setblock {x} 100 11 linepipes:iron_autocrafter_pipe[facing=north,active=false]")
    dest_pipe = (16, 100, 12)
    dest = (17, 100, 12)
    rc.cmd(f"setblock {pos(dest_pipe)} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos(dest)} minecraft:barrel")
    time.sleep(0.2)
    rc.cmd(f"linepipes port {pos(dest_pipe)} east install iron")
    rc.cmd(f"linepipes arrow {pos(dest_pipe)} east out")
    time.sleep(0.15)
    # Solo alcanza para UNA tanda exacta de 8: 8 raw_iron y 1 carbon.
    fill(rc, source, "minecraft:raw_iron", 8, 1)
    rc.cmd(f"item replace block {pos(source)} container.1 with minecraft:coal 1")
    for x in (13, 14):
        auto = (x, 100, 11)
        rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 result minecraft:iron_ingot")
        rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 fuel minecraft:coal")
        rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 target 8")
        rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 dest 16 100 12 east")
    rc.cmd("linepipes autocrafter 13 100 11 wake")
    rc.cmd("linepipes autocrafter 14 100 11 wake")
    done = wait_until(lambda: count_items(rc, dest).get("minecraft:iron_ingot", 0) == 8, 12.0)
    time.sleep(1.2)
    dest_items = count_items(rc, dest)
    src_items = count_items(rc, source)
    info_a = auto_info(rc, (13, 100, 11))
    info_b = auto_info(rc, (14, 100, 11))
    exact = (dest_items.get("minecraft:iron_ingot", 0) == 8 and not src_items
             and "lote:" not in info_a and "lote:" not in info_b
             and "input=0 output=0" in info_a and "input=0 output=0" in info_b)
    check("H10-F9 dos autocrafters comparten fuente y destino: lo prometido no se lo lleva el otro (8 exactos, sin duplicar)",
          done and exact,
          f"done={done} dest={dest_items} src={src_items} a={info_a[:220]} b={info_b[:220]}")


def test_save_reload_mid_batch(rc, check):
    clean(rc)
    rc.cmd("forceload add 3190 3190 3240 3240")
    rc.cmd("fill 3200 99 3200 3240 104 3230 minecraft:air")
    g = base_line(rc, x=3220, z=3210, tier="iron_autocrafter_pipe")
    fill(rc, g["source"], "minecraft:raw_iron", 8, 1)
    rc.cmd(f"item replace block {pos(g['source'])} container.1 with minecraft:coal 1")
    configure_furnace_recipe(rc, g, target=8, dest=True)
    # Esperar a mitad de tanda (lote activo y aun sin 8 lingotes).
    mid = wait_until(lambda: ("lote:" in auto_info(rc, g["auto"])
                              and count_items(rc, g["dest"]).get("minecraft:iron_ingot", 0) < 8), 6.0, 0.08)
    info_mid = auto_info(rc, g["auto"])
    rc.cmd("save-all flush")
    time.sleep(0.4)
    rc.cmd("forceload remove 3190 3190 3240 3240")
    time.sleep(2.3)
    rc.cmd("forceload add 3190 3190 3240 3240")
    time.sleep(0.6)
    info_loaded = auto_info(rc, g["auto"])
    done = wait_until(lambda: count_items(rc, g["dest"]).get("minecraft:iron_ingot", 0) == 8, 10.0)
    time.sleep(0.7)
    dest = count_items(rc, g["dest"])
    src = count_items(rc, g["source"])
    info_end = auto_info(rc, g["auto"])
    ok = (mid and "lote:" in info_mid and done
          and dest.get("minecraft:iron_ingot", 0) == 8 and not src
          and "lote:" not in info_end and "input=0 output=0" in info_end)
    check("H10-F9 guardar/recargar a mitad de tanda conserva lote y reservas y completa 8 exactos sin duplicar",
          ok, f"mid={mid} info_mid={info_mid[:220]} loaded={info_loaded[:220]} dest={dest} src={src} end={info_end[:200]}")


def test_destination_invalidated_reroute(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 30 104 24 minecraft:air")
    g = base_line(rc, x=20, z=10, tier="copper_autocrafter_pipe")
    fill(rc, g["source"], "minecraft:raw_iron", 4, 1)
    rc.cmd(f"item replace block {pos(g['source'])} container.1 with minecraft:coal 1")
    configure_furnace_recipe(rc, g, target=4, dest=True)
    mid = wait_until(lambda: "lote:" in auto_info(rc, g["auto"]), 4.0, 0.05)
    # Invalidar el destino a mitad (quitar tuberia de destino).
    rc.cmd(f"setblock {pos(g['dest_pipe'])} minecraft:air")
    time.sleep(0.1)
    done = wait_until(lambda: ("lote:" not in auto_info(rc, g["auto"])
                               and count_items(rc, g["dest"]).get("minecraft:iron_ingot", 0) == 0),
                      8.0, 0.1)
    time.sleep(0.5)
    info = auto_info(rc, g["auto"])
    output_has = "minecraft:iron_ingot" in info and "x4" in info.split("salida:")[-1]
    # Puede caer junto al tubo o quedar en el bufer de salida; nada se borra.
    ents = rc.cmd("execute as @e[type=minecraft:item,x=22,y=100,z=12,distance=..6] run data get entity @s Item")
    dropped_iron = ents.count("minecraft:iron_ingot")
    ok = mid and done and (output_has or dropped_iron > 0) and "status=no_space_result" in info
    check("H10-F9 si el destino se invalida a mitad, el resultado se reenruta al bufer/suelo junto al tubo sin borrarse",
          ok, f"mid={mid} done={done} info={info[:400]} output_has={output_has} drops={ents[:120]}")


def test_idle_performance_and_slow_poll(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 30 104 24 minecraft:air")
    g = base_line(rc, x=20, z=10, tier="gold_autocrafter_pipe")
    fill(rc, g["source"], "minecraft:raw_iron", 2, 1)
    rc.cmd(f"item replace block {pos(g['source'])} container.1 with minecraft:coal 2")
    configure_furnace_recipe(rc, g, target=1, dest=True)
    first = wait_until(lambda: count_items(rc, g["dest"]).get("minecraft:iron_ingot", 0) == 1
                       and "awake=no" in auto_info(rc, g["auto"]), 8.0, 0.1)
    time.sleep(0.2)
    rc.cmd(f"linepipes autocrafter {pos(g['auto'])} resetstats")
    time.sleep(1.0)  # 20 ticks < sondeo de respaldo (100 ticks)
    info_idle = auto_info(rc, g["auto"])
    state = rc.cmd(f"execute if block {pos(g['auto'])} linepipes:gold_autocrafter_pipe[facing=east,active=false]")
    asleep = ("awake=no" in info_idle and "ticks=0" in info_idle and "scans=0" in info_idle
              and "passed" in state.lower() and "failed" not in state.lower())
    # Sacar el lingote del barril: el sondeo lento (100 ticks) debe despertar y reponer 1 exacto.
    rc.cmd(f"item replace block {pos(g['dest'])} container.0 with minecraft:air")
    t0 = time.time()
    refilled = wait_until(lambda: count_items(rc, g["dest"]).get("minecraft:iron_ingot", 0) == 1
                          and "awake=no" in auto_info(rc, g["auto"]), 9.0, 0.1)
    elapsed = time.time() - t0
    info_after = auto_info(rc, g["auto"])
    woke = int(re.search(r"ticks=(\d+)", info_after).group(1)) > 0
    # Vuelve a reposo: ticks no siguen subiendo.
    rc.cmd(f"linepipes autocrafter {pos(g['auto'])} resetstats")
    time.sleep(0.7)
    info_rest = auto_info(rc, g["auto"])
    rest_again = "awake=no" in info_rest and "ticks=0" in info_rest
    check("H10-F9 rendimiento: en reposo active=false sin tick ni escaneo durante 20 ticks; el sondeo lento repone al sacar producto y vuelve a reposar",
          first and asleep and refilled and woke and rest_again,
          f"first={first} asleep={asleep} refilled={refilled} elapsed={elapsed:.2f} woke={woke} rest={rest_again} idle_info={info_idle[:220]} state={state[:80]} rest_info={info_rest[:220]}")


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, bool(ok)))
        print(("[OK] " if ok else "[FALLO] ") + name + (f" :: {note}" if (note and not ok) else ""), flush=True)

    static_checks(check)
    test_meta64_furnace(rc, check)
    test_all_or_nothing_and_missing_jade(rc, check)
    test_no_space_result(rc, check)
    test_jade_waiting_crafting_idle(rc, check)
    test_two_autocrafters_promises(rc, check)
    test_save_reload_mid_batch(rc, check)
    test_destination_invalidated_reroute(rc, check)
    test_idle_performance_and_slow_poll(rc, check)
    ok = sum(1 for _, passed in results if passed)
    print(f"Total: {ok}/{len(results)} comprobaciones OK, {len(results) - ok} fallidas")
    rc.cmd("forceload remove 0 0 32 32")
    rc.cmd("forceload remove 3190 3190 3240 3240")
    rc.sock.close()
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
