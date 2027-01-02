"""H9-F2: existencias objetivo y encendido por redstone simple en la banca.

Cubre objetivo N exacto, resultados multiples y reanudacion, modo continuo,
conteo en salida + transito + destinos (cofre doble, dos rutas al mismo cofre,
filtro que bloquea destino, destino descargado), redstone vanilla (palanca) en
los tres modos incluido apagado durante la fabricacion, valores invalidos de N,
botones de GUI y persistencia de N/modo.
"""

import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items  # noqa: E402
from test_v050 import (BOT_NAME, PortBot, bot_available, bot_reset, clean,  # noqa: E402
                       pos)
from test_h8f1 import run_force  # noqa: E402
from test_h9f1 import (BENCH, bench_info, nbt_items, reset_bench, set_input,  # noqa: E402
                       set_output, set_pattern, wait_for)

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def set_target(rc, n, p=BENCH):
    return rc.cmd(f"linepipes bench target {pos(p)} {n}")


def set_redstone(rc, mode, p=BENCH):
    return rc.cmd(f"linepipes bench redstone {pos(p)} {mode}")


def set_continuous(rc, flag, p=BENCH):
    return rc.cmd(f"linepipes bench continuous {pos(p)} {'true' if flag else 'false'}")


def set_lever(rc, p, powered):
    rc.cmd(f"setblock {pos(p)} minecraft:lever[face=floor,facing=north,powered={'true' if powered else 'false'}]")


def clear_area(rc, p, radius=3):
    x, y, z = p
    for _ in range(2):
        rc.cmd(f"fill {x-radius} {y-2} {z-radius} {x+radius+20} {y+3} {z+radius} minecraft:air")
        time.sleep(0.08)


def static_checks(check):
    problems = []
    be = read("AutoCraftingBenchBlockEntity.java")
    for needle in ("StockCounter.count", "redstoneEnabled", "REQUIRE_ON", "target", "continuous",
                   "REDSTONE_OFF", "TARGET_REACHED", "WAITING_CHUNKS", "cachedStock", "cachedStockComplete",
                   'tag.putInt("Target"', 'tag.getInt("Target")', 'tag.putBoolean("Continuous"',
                   'tag.putString("RedstoneMode"', "getBestNeighborSignal", "countInputItems",
                   "stockCacheTick >= 10L", "invalidateStockCache"):
        if needle not in be:
            problems.append(f"BE sin {needle}")
    stock = read("StockCounter.java")
    for needle in ("LineNetwork.pipesInNetwork", "countTransit", "originBench", "ChestBlock",
                   "PipeTransit.canExitToPipe", "PipeTransit.adapterTargets", "WirelessLinks.activePeer",
                   "complete = false", "InsertFilter" if False else "insertFilter(face).allows",
                   "countInputItems", "isLoaded"):
        if needle not in stock:
            problems.append(f"StockCounter sin {needle}")
    cargo = read("TransitCargo.java")
    for needle in ("originBench", "originBenchDim", '"OriginBench"'):
        if needle not in cargo:
            problems.append(f"TransitCargo sin {needle}")
    transit = read("PipeTransit.java")
    if "instanceof AutoCraftingBenchBlockEntity" not in transit or "originBench = sourcePos" not in transit:
        problems.append("PipeTransit no marca OriginBench al extraer de una banca")
    menu = read("AutoCraftingBenchMenu.java")
    for needle in ("BUTTON_TARGET_MINUS_10", "BUTTON_CONTINUOUS", "BUTTON_REDSTONE",
                   "bench.setTarget", "bench.cycleRedstoneMode", "bench.setContinuous"):
        if needle not in menu:
            problems.append(f"Menu sin {needle}")
    screen = read("AutoCraftingBenchScreen.java")
    for needle in ("updateButtons", "BUTTON_REDSTONE", "BUTTON_CONTINUOUS", "targetX"):
        if needle not in screen:
            problems.append(f"Screen sin {needle}")
    cmd = read("LinePipesCommand.java")
    for needle in ("bad_bench" if False else "BAD_BENCH_TARGET", "benchTarget", "benchRedstone",
                   "benchContinuous"):
        if needle not in cmd:
            problems.append(f"Command sin {needle}")
    docs = read(os.path.join("..", "..", "README.md")) if False else ""
    import subprocess
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=180)
    out = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0 or "OK:" not in out:
        problems.append("check_models fallo: " + out[-200:])
    check("H9-F2 estatico: banca con objetivo N, modo continuo, 3 modos de redstone (nueva REQUIRE_ON), "
          "conteo en salida+transito+destinos con dedupe de cofre doble/rutas/filtros y espera en chunks descargados, "
          "botones GUI y comandos validados",
          not problems, "; ".join(problems[:8]))


def test_target_multiple_resume_and_continuous(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    reset_bench(rc)
    set_redstone(rc, "ignore")
    # Receta de resultado 1 (mesa de trabajo) con objetivo N=3: 3 crafteos exactos.
    set_pattern(rc, {0: "minecraft:oak_planks", 1: "minecraft:oak_planks",
                     3: "minecraft:oak_planks", 4: "minecraft:oak_planks"})
    set_target(rc, 3)
    set_input(rc, [(0, "minecraft:oak_planks", 16)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:crafting_table", 0) == 3, 5.0)
    time.sleep(0.8)
    out3 = nbt_items(rc, BENCH, "Output")
    in_left = nbt_items(rc, BENCH, "Input")
    info3 = bench_info(rc)
    exact_ok = (out3.get("minecraft:crafting_table", 0) == 3
                and in_left.get("minecraft:oak_planks", 0) == 4
                and info3.get("estado") == "objetivo_alcanzado"
                and info3.get("existencias") == "3" and info3.get("objetivo") == "3")
    # Retirar 1 producto -> existencias 2 < 3, vuelve a fabricar 1 y consume 4 planos.
    set_output(rc, [(0, "minecraft:crafting_table", 2)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:crafting_table", 0) == 3, 4.0)
    out_resume = nbt_items(rc, BENCH, "Output")
    in_resume = nbt_items(rc, BENCH, "Input")
    resume_ok = (out_resume.get("minecraft:crafting_table", 0) == 3
                 and in_resume == {})
    # Resultado multiple (palos x4), objetivo 5: ultimo crafteo rebasa a 8 y se conserva.
    reset_bench(rc)
    set_redstone(rc, "ignore")
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    set_target(rc, 5)
    set_input(rc, [(0, "minecraft:oak_planks", 8)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 8, 4.5)
    time.sleep(0.7)
    multi_out = nbt_items(rc, BENCH, "Output")
    multi_info = bench_info(rc)
    multi_ok = (multi_out.get("minecraft:stick", 0) == 8
                and multi_info.get("estado") == "objetivo_alcanzado"
                and multi_info.get("existencias") == "8"
                and nbt_items(rc, BENCH, "Input").get("minecraft:oak_planks", 0) == 4)
    # Modo continuo ignora el objetivo y agota los ingredientes.
    set_continuous(rc, True)
    set_target(rc, 1)
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 16
             and bench_info(rc).get("estado") == "faltan_ingredientes", 5.0)
    cont_out = nbt_items(rc, BENCH, "Output")
    cont_info = bench_info(rc)
    cont_ok = (cont_out.get("minecraft:stick", 0) == 16
               and cont_info.get("continuo") == "si"
               and nbt_items(rc, BENCH, "Input") == {}
               and cont_info.get("estado") == "faltan_ingredientes")
    # Volver a modo objetivo no borra items y respeta N.
    set_continuous(rc, False)
    time.sleep(0.3)
    back_ok = (nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 16
               and bench_info(rc).get("continuo") == "no")
    # N invalido rechazado en servidor; el valor valido persiste en NBT.
    before_target = bench_info(rc).get("objetivo")
    bad0 = set_target(rc, 0)
    badneg = set_target(rc, -4)
    after_target = bench_info(rc).get("objetivo")
    raw_target = rc.cmd(f"data get block {pos(BENCH)} Target")
    invalid_ok = ("Objetivo invalido" in bad0 and "Objetivo invalido" in badneg
                  and before_target == after_target and raw_target.strip().endswith("1"))
    ok = exact_ok and resume_ok and multi_ok and cont_ok and back_ok and invalid_ok
    check("H9-F2 objetivo/existencias: mesa result1 con N=3 fabrica 3 y para, al retirar 1 reanuda y consume justo 4 planos; "
          "palos x4 con N=5 produce 8 y conserva el excedente; modo continuo agota ingredientes; N=0/-4 rechazados sin cambiar el objetivo",
          ok, f"exact={exact_ok}/{out3}/{in_left}/{info3.get('raw')} resume={resume_ok}/{out_resume}/{in_resume} "
              f"multi={multi_ok}/{multi_out}/{multi_info.get('raw')} cont={cont_ok}/{cont_out}/{cont_info.get('raw')} "
              f"back={back_ok} invalid={invalid_ok}/{bad0!r}/{badneg!r}/{raw_target!r}")


def test_gui_buttons(rc, check):
    if not bot_available():
        check("H9-F2 GUI botones objetivo/continuo/redstone", None, "OMITIDA: falta mineflayer")
        return
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    reset_bench(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    bot = PortBot()
    try:
        bot_reset(rc, bot, x=3.5, z=0.5)
        opened = bot.cmd(f"OPEN {pos(BENCH)} 1")
        base_target = int(bench_info(rc).get("objetivo"))
        bot.cmd("BUTTON 2")  # +1
        plus1 = int(bench_info(rc).get("objetivo"))
        bot.cmd("BUTTON 3")  # +10
        plus10 = int(bench_info(rc).get("objetivo"))
        bot.cmd("BUTTON 1")  # -1
        minus1 = int(bench_info(rc).get("objetivo"))
        bot.cmd("BUTTON 0")  # -10
        minus10 = int(bench_info(rc).get("objetivo"))
        cont0 = bench_info(rc).get("continuo")
        bot.cmd("BUTTON 4")
        cont1 = bench_info(rc).get("continuo")
        red0 = bench_info(rc).get("redstone")
        bot.cmd("BUTTON 5")
        red1 = bench_info(rc).get("redstone")
        bot.cmd("BUTTON 5")
        red2 = bench_info(rc).get("redstone")
        bot.cmd("CLOSE")
        ok = (opened.get("ok") and opened.get("slotCount") == 52
              and plus1 == base_target + 1 and plus10 == plus1 + 10
              and minus1 == plus10 - 1 and minus10 == minus1 - 10
              and cont0 == "no" and cont1 == "si"
              and red0 == "on" and red1 == "off" and red2 == "ignore")
        check("H9-F2 GUI botones: abrir banca (52 casillas), +1/+10/-1/-10 cambian objetivo, boton continuo alterna no->si, "
              "boton redstone cicla on->off->ignore",
              ok, f"open={opened.get('ok')} targets={base_target}/{plus1}/{plus10}/{minus1}/{minus10} "
                  f"cont={cont0}->{cont1} red={red0}->{red1}->{red2}")
    finally:
        try:
            bot.cmd("CLOSE")
        except Exception:
            pass
        bot.close()


def setup_bench_to_chest(rc):
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    rc.cmd("setblock 0 100 0 minecraft:air")
    reset_bench(rc)
    set_redstone(rc, "ignore")
    set_pattern(rc, {0: "minecraft:oak_planks", 1: "minecraft:oak_planks",
                     3: "minecraft:oak_planks", 4: "minecraft:oak_planks"})
    rc.cmd(f"setblock 3 100 0 linepipes:iron_line_pipe")
    rc.cmd(f"setblock 4 100 0 minecraft:chest")
    rc.cmd(f"linepipes port 3 100 0 west install netherite")
    rc.cmd(f"linepipes port 3 100 0 east install netherite")
    rc.cmd(f"linepipes arrow 3 100 0 west in")
    rc.cmd(f"linepipes arrow 3 100 0 east out")
    time.sleep(0.18)


def test_stock_destinations_double_and_routes(rc, check):
    # A) Cuenta inventario destino: cofre con 2 mesas, N=3 -> fabrica solo 1.
    setup_bench_to_chest(rc)
    rc.cmd("item replace block 4 100 0 container.0 with minecraft:crafting_table 2")
    set_target(rc, 3)
    set_input(rc, [(0, "minecraft:oak_planks", 16)])
    wait_for(lambda: count_items(rc, (4, 100, 0)).get("minecraft:crafting_table", 0) == 3, 5.0)
    time.sleep(0.6)
    dest3 = count_items(rc, (4, 100, 0)).get("minecraft:crafting_table", 0)
    left_after = nbt_items(rc, BENCH, "Input").get("minecraft:oak_planks", 0)
    dest_ok = (dest3 == 3 and left_after == 12
               and bench_info(rc).get("estado") == "objetivo_alcanzado")
    # B) Cofre doble cuenta una vez: 2 mesas en el doble cofre, N=3 -> fabrica 1 (total 3).
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    reset_bench(rc)
    set_redstone(rc, "ignore")
    set_pattern(rc, {0: "minecraft:oak_planks", 1: "minecraft:oak_planks",
                     3: "minecraft:oak_planks", 4: "minecraft:oak_planks"})
    rc.cmd("setblock 3 100 0 minecraft:air")
    rc.cmd("setblock 3 100 0 linepipes:iron_line_pipe")
    rc.cmd("setblock 4 100 0 minecraft:chest")
    rc.cmd("setblock 5 100 0 minecraft:chest")
    rc.cmd("linepipes port 3 100 0 west install netherite")
    rc.cmd("linepipes port 3 100 0 east install netherite")
    rc.cmd("linepipes arrow 3 100 0 west in")
    rc.cmd("linepipes arrow 3 100 0 east out")
    time.sleep(0.18)
    rc.cmd("item replace block 4 100 0 container.0 with minecraft:crafting_table 2")
    set_target(rc, 3)
    set_input(rc, [(0, "minecraft:oak_planks", 16)])
    def double_total():
        return (count_items(rc, (4, 100, 0)).get("minecraft:crafting_table", 0)
                + count_items(rc, (5, 100, 0)).get("minecraft:crafting_table", 0))
    wait_for(lambda: double_total() == 3, 5.0)
    time.sleep(0.6)
    dbl_total = double_total()
    dbl_ok = (dbl_total == 3 and nbt_items(rc, BENCH, "Input").get("minecraft:oak_planks", 0) == 12)
    # C) Dos rutas/puertos al mismo cofre: cuenta una sola vez y fabrica justo 1.
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    reset_bench(rc)
    set_redstone(rc, "ignore")
    set_pattern(rc, {0: "minecraft:oak_planks", 1: "minecraft:oak_planks",
                     3: "minecraft:oak_planks", 4: "minecraft:oak_planks"})
    # banca (2,0); pipe1 (3,0) al oeste del cofre (4,0); ruta2: pipe2 (2,1) - puente (3,1) - pipe3 (4,1) al sur del cofre.
    for p in ((3, 100, 0), (2, 100, 1), (3, 100, 1), (4, 100, 1)):
        rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe")
    rc.cmd("setblock 4 100 0 minecraft:chest")
    for cmd in ("linepipes port 3 100 0 west install netherite",
                "linepipes arrow 3 100 0 west in",
                "linepipes port 3 100 0 east install netherite",
                "linepipes arrow 3 100 0 east out",
                "linepipes port 2 100 1 north install netherite",
                "linepipes arrow 2 100 1 north in",
                "linepipes port 4 100 1 north install netherite",
                "linepipes arrow 4 100 1 north out"):
        rc.cmd(cmd)
    for p in ((2, 100, 1), (3, 100, 1), (4, 100, 1)):
        rc.cmd(f"linepipes arrow {pos(p)} west in")
        rc.cmd(f"linepipes arrow {pos(p)} east out")
    time.sleep(0.2)
    rc.cmd("item replace block 4 100 0 container.0 with minecraft:crafting_table 2")
    set_target(rc, 3)
    set_input(rc, [(0, "minecraft:oak_planks", 16)])
    wait_for(lambda: count_items(rc, (4, 100, 0)).get("minecraft:crafting_table", 0) == 3, 5.0)
    time.sleep(0.7)
    routes_count = count_items(rc, (4, 100, 0)).get("minecraft:crafting_table", 0)
    routes_left = nbt_items(rc, BENCH, "Input").get("minecraft:oak_planks", 0)
    routes_ok = (routes_count == 3 and routes_left == 12)
    # D) Filtro que bloquea el destino: ese cofre no cuenta; la banca llena su salida hasta N.
    setup_bench_to_chest(rc)
    rc.cmd("item replace block 4 100 0 container.0 with minecraft:crafting_table 2")
    rc.cmd("linepipes port 3 100 0 east insert clear")
    rc.cmd("linepipes port 3 100 0 east insert add minecraft:crafting_table")
    rc.cmd("linepipes port 3 100 0 east insert blacklist")
    set_target(rc, 3)
    set_input(rc, [(0, "minecraft:oak_planks", 16)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:crafting_table", 0) == 3, 5.0)
    time.sleep(0.7)
    filt_out = nbt_items(rc, BENCH, "Output").get("minecraft:crafting_table", 0)
    filt_chest = count_items(rc, (4, 100, 0)).get("minecraft:crafting_table", 0)
    filt_ok = (filt_out == 3 and filt_chest == 2
               and nbt_items(rc, BENCH, "Input").get("minecraft:oak_planks", 0) == 4)
    ok = dest_ok and dbl_ok and routes_ok and filt_ok
    check("H9-F2 destinos: cofre con 2 mesas y N=3 fabrica solo 1; cofre doble cuenta una vez (total 3); dos rutas/puertos al mismo cofre cuentan una vez; "
          "filtro negro que bloquea el destino lo excluye del conteo (salida propia llena 3 y cofre queda 2)",
          ok, f"dest={dest_ok}/{dest3}/{left_after} dbl={dbl_ok}/{dbl_total} routes={routes_ok}/{routes_count}/{routes_left} "
              f"filt={filt_ok}/{filt_out}/{filt_chest}")


def test_redstone_modes_pause_and_persist(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    reset_bench(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    set_lever(rc, (2, 101, 0), False)
    time.sleep(0.15)
    # Banca nueva: modo REQUIRE_ON; palanca apagada detiene aunque haya ingredientes.
    set_target(rc, 64)
    set_input(rc, [(0, "minecraft:oak_planks", 8)])
    time.sleep(0.8)
    new_off = bench_info(rc)
    default_ok = (new_off.get("redstone") == "on" and new_off.get("estado") == "apagada_redstone"
                  and nbt_items(rc, BENCH, "Output") == {}
                  and nbt_items(rc, BENCH, "Input").get("minecraft:oak_planks", 0) == 8)
    # Encender palanca: fabrica.
    set_lever(rc, (2, 101, 0), True)
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) >= 8, 3.0)
    on_ok = nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) >= 8
    # Apagado a mitad: con progreso 3 y palanca apagada conserva progreso e ingredientes; al encender reanuda.
    reset_bench(rc)
    set_lever(rc, (2, 101, 0), False)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    set_target(rc, 64)
    set_input(rc, [(0, "minecraft:oak_planks", 4)])
    rc.cmd(f"data merge block {pos(BENCH)} {{Progress:3}}")
    time.sleep(0.25)
    paused = bench_info(rc)
    input_paused = nbt_items(rc, BENCH, "Input")
    out_paused = nbt_items(rc, BENCH, "Output")
    time.sleep(0.75)
    frozen = (nbt_items(rc, BENCH, "Output") == out_paused
              and nbt_items(rc, BENCH, "Input") == input_paused
              and out_paused == {}
              and bench_info(rc).get("estado") == "apagada_redstone"
              and bench_info(rc).get("progreso") == "3/10")
    set_lever(rc, (2, 101, 0), True)
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 4, 4.0)
    pause_ok = (paused.get("estado") == "apagada_redstone"
                and paused.get("progreso") == "3/10"
                and out_paused == {} and input_paused.get("minecraft:oak_planks", 0) == 4
                and frozen and nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 4)
    # Productos ya fabricados salen por puertos con la banca apagada.
    reset_bench(rc)
    set_lever(rc, (2, 101, 0), False)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    set_output(rc, [(0, "minecraft:stick", 8)])
    rc.cmd("setblock 3 100 0 linepipes:iron_line_pipe")
    rc.cmd("setblock 4 100 0 minecraft:chest")
    rc.cmd("linepipes port 3 100 0 west install netherite")
    rc.cmd("linepipes port 3 100 0 east install netherite")
    rc.cmd("linepipes arrow 3 100 0 west in")
    rc.cmd("linepipes arrow 3 100 0 east out")
    time.sleep(0.15)
    for _ in range(4):
        run_force(rc, (3, 100, 0))
        time.sleep(0.06)
    off_drain_ok = (bench_info(rc).get("estado") == "apagada_redstone"
                    and count_items(rc, (4, 100, 0)).get("minecraft:stick", 0) == 8)
    # Modo ignore: fabrica con palanca apagada.
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    reset_bench(rc)
    set_redstone(rc, "ignore")
    set_lever(rc, (2, 101, 0), False)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    set_target(rc, 4)
    set_input(rc, [(0, "minecraft:oak_planks", 2)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 4, 3.0)
    ignore_ok = nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 4
    # Modo off (funcionar sin senal): con palanca apagada fabrica; con palanca encendida se apaga.
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    reset_bench(rc)
    set_redstone(rc, "off")
    set_lever(rc, (2, 101, 0), False)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    set_target(rc, 4)
    set_input(rc, [(0, "minecraft:oak_planks", 2)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 4, 3.0)
    off_unpowered = nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 4
    set_input(rc, [(0, "minecraft:oak_planks", 2)])
    set_lever(rc, (2, 101, 0), True)
    time.sleep(0.8)
    off_powered = (bench_info(rc).get("estado") == "apagada_redstone"
                   and nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 4)
    require_off_ok = off_unpowered and off_powered
    # Persistencia de N, modo y continuo al descargar/recargar chunk.
    far = (1604, 100, 1604)
    rc.cmd("forceload add 1600 1600")
    rc.cmd(f"setblock {pos(far)} minecraft:air")
    rc.cmd(f"setblock {pos(far)} linepipes:auto_crafting_bench")
    set_target(rc, 17, far)
    set_redstone(rc, "off", far)
    set_continuous(rc, True, far)
    rc.cmd("save-all flush")
    rc.cmd("forceload remove 1600 1600")
    time.sleep(0.5)
    rc.cmd("forceload add 1600 1600")
    time.sleep(0.7)
    far_info = bench_info(rc, far)
    persist_ok = (far_info.get("objetivo") == "17" and far_info.get("redstone") == "off"
                  and far_info.get("continuo") == "si")
    rc.cmd("forceload remove 1600 1600")
    ok = (default_ok and on_ok and pause_ok and off_drain_ok and ignore_ok
          and require_off_ok and persist_ok)
    check("H9-F2 redstone vanilla: banca nueva en REQUIRE_ON se apaga con palanca apagada; encender fabrica; apagar a mitad conserva progreso/ingredientes y reanuda; "
          "productos salen por puertos aun apagada; modos ignore y sin-senal verificados; N/modo/continuo persisten al recargar",
          ok, f"default={default_ok}/{new_off.get('raw')} on={on_ok} pause={pause_ok}/{paused.get('raw')}/"
              f"{out_paused}/{input_paused} drain={off_drain_ok} ignore={ignore_ok} reqoff={require_off_ok} persist={persist_ok}/{far_info.get('raw')}")


def build_long_output_line(rc, x0=20, z=20):
    clear_area(rc, (x0, 100, z), radius=2)
    for _ in range(2):
        rc.cmd(f"fill {x0-2} 99 {z-3} {x0+24} 102 {z+3} minecraft:air")
        time.sleep(0.08)
    rc.cmd(f"forceload add {x0-4} {z-4} {x0+24} {z+4}")
    bench = (x0, 100, z)
    rc.cmd(f"setblock {pos(bench)} linepipes:auto_crafting_bench")
    for x in range(x0 + 1, x0 + 21):
        rc.cmd(f"setblock {x} 100 {z} linepipes:gold_line_pipe")
    dst = (x0 + 21, 100, z)
    rc.cmd(f"setblock {pos(dst)} minecraft:chest")
    for x in range(x0 + 1, x0 + 21):
        rc.cmd(f"linepipes arrow {x} 100 {z} west in")
        rc.cmd(f"linepipes arrow {x} 100 {z} east out")
    rc.cmd(f"linepipes port {x0 + 1} 100 {z} west install netherite")
    rc.cmd(f"linepipes port {x0 + 20} 100 {z} east install netherite")
    time.sleep(0.2)
    return bench, dst


def test_long_transit_shared_and_unloaded(rc, check):
    # A) Tuberia larga: los items en transito cuentan; con N=2 y planos de sobra no hay sobreproduccion.
    bench, dst = build_long_output_line(rc, 20, 20)
    reset_bench(rc, bench)
    set_redstone(rc, "ignore", bench)
    set_pattern(rc, {0: "minecraft:oak_planks", 1: "minecraft:oak_planks",
                     3: "minecraft:oak_planks", 4: "minecraft:oak_planks"}, bench)
    set_input(rc, [(0, "minecraft:oak_planks", 32)], bench)
    set_target(rc, 2, bench)
    wait_for(lambda: count_items(rc, dst).get("minecraft:crafting_table", 0) == 2, 12.0, step=0.15)
    time.sleep(1.2)
    long_dest = count_items(rc, dst).get("minecraft:crafting_table", 0)
    long_input = nbt_items(rc, bench, "Input").get("minecraft:oak_planks", 0)
    long_out = nbt_items(rc, bench, "Output")
    long_info = bench_info(rc, bench)
    transit_ok = (long_dest == 2 and long_input == 24 and long_out == {}
                  and long_info.get("estado") == "objetivo_alcanzado"
                  and long_info.get("existencias") == "2")
    # B) Dos bancas comparten destino: cuentan lo que la otra tiene en transito y no sobreproducen.
    z2 = 30
    for _ in range(2):
        rc.cmd(f"fill 15 99 {z2-3} 35 102 {z2+3} minecraft:air")
        time.sleep(0.08)
    rc.cmd(f"forceload add 15 {z2-4} 35 {z2+4}")
    bench_a = (20, 100, z2)
    junction = (21, 100, z2)
    bench_b = (21, 100, z2 - 1)
    chest = (28, 100, z2)
    rc.cmd(f"setblock {pos(bench_a)} linepipes:auto_crafting_bench")
    rc.cmd(f"setblock {pos(bench_b)} linepipes:auto_crafting_bench")
    for x in range(21, 28):
        rc.cmd(f"setblock {x} 100 {z2} linepipes:gold_line_pipe")
    rc.cmd(f"setblock {pos(chest)} minecraft:chest")
    rc.cmd(f"linepipes port {pos(junction)} west install netherite")
    rc.cmd(f"linepipes arrow {pos(junction)} west in")
    rc.cmd(f"linepipes port {pos(junction)} north install netherite")
    rc.cmd(f"linepipes arrow {pos(junction)} north in")
    for x in range(21, 28):
        rc.cmd(f"linepipes arrow {x} 100 {z2} west in")
        rc.cmd(f"linepipes arrow {x} 100 {z2} east out")
    rc.cmd(f"linepipes port {pos((27, 100, z2))} east install netherite")
    time.sleep(0.2)
    for b in (bench_a, bench_b):
        reset_bench(rc, b)
        set_redstone(rc, "on", b)  # configurar apagadas; se encienden juntas al final
        set_pattern(rc, {0: "minecraft:oak_planks", 1: "minecraft:oak_planks",
                         3: "minecraft:oak_planks", 4: "minecraft:oak_planks"}, b)
        set_input(rc, [(0, "minecraft:oak_planks", 32)], b)
        set_target(rc, 2, b)
    time.sleep(0.15)
    for b in (bench_a, bench_b):
        set_redstone(rc, "ignore", b)
    wait_for(lambda: count_items(rc, chest).get("minecraft:crafting_table", 0) >= 2, 10.0, step=0.15)
    time.sleep(1.5)
    shared_dest = count_items(rc, chest).get("minecraft:crafting_table", 0)
    used_a = 32 - nbt_items(rc, bench_a, "Input").get("minecraft:oak_planks", 0)
    used_b = 32 - nbt_items(rc, bench_b, "Input").get("minecraft:oak_planks", 0)
    shared_ok = (shared_dest == 2 and used_a + used_b == 8)
    # C) Destino en chunk descargado: la banca espera sin consumir; al recargar reanuda.
    # La banca y el primer tramo quedan en el chunk 100 forzado; el chunk 103
    # (cofre) queda a 3 chunks y se descarga al retirar su forceload. Los chunks
    # 101/102 pueden seguir cargados como borde por la propagacion de tickets.
    bench_far = (1614, 100, 1600)
    chest_pos = (1648, 100, 1600)
    first_pipe = (1615, 100, 1600)
    last_pipe = (1647, 100, 1600)
    rc.cmd("forceload add 1600 1600 1663 1600")
    for _ in range(2):
        rc.cmd("fill 1598 99 1598 1665 102 1602 minecraft:air")
        time.sleep(0.08)
    rc.cmd(f"setblock {pos(bench_far)} linepipes:auto_crafting_bench")
    for x in range(1615, 1648):
        rc.cmd(f"setblock {x} 100 1600 linepipes:gold_line_pipe")
    rc.cmd(f"setblock {pos(chest_pos)} minecraft:chest")
    for x in range(1615, 1648):
        rc.cmd(f"linepipes arrow {x} 100 1600 west in")
        rc.cmd(f"linepipes arrow {x} 100 1600 east out")
    rc.cmd(f"linepipes port {pos(first_pipe)} west install netherite")
    rc.cmd(f"linepipes port {pos(last_pipe)} east install netherite")
    time.sleep(0.2)
    rc.cmd(f"item replace block {pos(chest_pos)} container.0 with minecraft:crafting_table 2")
    set_redstone(rc, "ignore", bench_far)
    set_pattern(rc, {0: "minecraft:oak_planks", 1: "minecraft:oak_planks",
                     3: "minecraft:oak_planks", 4: "minecraft:oak_planks"}, bench_far)
    set_target(rc, 3, bench_far)
    set_input(rc, [(0, "minecraft:oak_planks", 16)], bench_far)
    # Retira el forceload de los chunks 101..103; solo queda forzado el 100.
    rc.cmd("forceload remove 1616 1600 1663 1600")
    time.sleep(0.9)
    unloaded_info = bench_info(rc, bench_far)
    unloaded_in = nbt_items(rc, bench_far, "Input")
    unloaded_out = nbt_items(rc, bench_far, "Output")
    unloaded_ok = (unloaded_info.get("estado") == "esperando_chunks"
                   and unloaded_info.get("completo") == "no"
                   and unloaded_in.get("minecraft:oak_planks", 0) == 16
                   and unloaded_out == {})
    rc.cmd("forceload add 1616 1600 1663 1600")
    time.sleep(0.9)
    for _ in range(8):
        if count_items(rc, chest_pos).get("minecraft:crafting_table", 0) == 3:
            break
        run_force(rc, first_pipe)
        time.sleep(0.2)
    time.sleep(0.5)
    loaded_dest = count_items(rc, chest_pos).get("minecraft:crafting_table", 0)
    loaded_ok = (loaded_dest == 3
                 and nbt_items(rc, bench_far, "Input").get("minecraft:oak_planks", 0) == 12)
    rc.cmd("forceload remove 1600 1600 1663 1600")
    ok = transit_ok and shared_ok and unloaded_ok and loaded_ok
    check("H9-F2 transito/compartido/chunks: recta de 20 tuberias con N=2 envia 2 mesas y conserva 24 planos (sin sobreproducir); "
          "dos bancas con destino comun producen solo 2 en total (4 planos cada una como mucho); destino en chunk descargado deja estado esperando_chunks sin consumir y al recargar completa hasta 3",
          ok, f"transit={transit_ok}/{long_dest}/{long_input}/{long_out}/{long_info.get('raw')} "
              f"shared={shared_ok}/{shared_dest}/{used_a}/{used_b} "
              f"unloaded={unloaded_ok}/{unloaded_info.get('raw')}/{unloaded_in}/{unloaded_out} loaded={loaded_ok}/{loaded_dest}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    try:
        test_target_multiple_resume_and_continuous(rc, check)
        test_gui_buttons(rc, check)
        test_stock_destinations_double_and_routes(rc, check)
        test_redstone_modes_pause_and_persist(rc, check)
        test_long_transit_shared_and_unloaded(rc, check)
    finally:
        clean(rc)
        rc.cmd("fill 15 99 15 45 102 35 minecraft:air")
        rc.cmd("fill 1598 99 1598 1665 102 1602 minecraft:air")
        for cmd in ("forceload remove 0 0 8 8", "forceload remove 1600 1600",
                    "forceload remove 16 16 44 24", "forceload remove 15 26 35 34",
                    "forceload remove 1600 1600 1663 1600"):
            rc.cmd(cmd)
        rc.sock.close()
    print("\n=== RESUMEN H9-F2 existencias y redstone ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note[:2000]}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
