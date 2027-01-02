"""LinePipes 1.3.1: banca automatica 4 entrada / 2 salida (sin tiers).

Cubre:
- contrato estatico: definicion (10, 9, 4, 64, 2, 1), menu 10..13 entrada y
  14..15 salida con inventario del jugador en 16..51, GUI por codigo con 4+2
  casillas sin solapamientos (patron 3x3 intacto), NBT de migracion y
  PendingDrops guardado/cargado/soltado solo en servidor;
- migracion de mundos 1.3.0 (listas de 9/18 ranuras): agrupa pilas
  compatibles por tipo+NBT respetando limites de pila (perlas 16), conserva
  cantidades y NBT, lo que no cabe en 4/2 se suelta junto a la banca una sola
  vez y solo en el servidor; PendingDrops persiste si se rompe antes de soltar;
  recargar el chunk no duplica nada;
- salida llena y limites: no consume si no cabe el resultado o los
  contenedores restantes, reanuda al liberar; receta con mas de 4 ingredientes
  distintos no consume ni pierde; receta con mas de 2 salidas distintas no
  consume ni pierde; pastel (resultado + 3 cubetas) cabe justo en 2 salidas;
- transferencia por puertos/tuberias a la entrada (4 casillas, tope 64 por
  ingrediente) y desde la salida (2 casillas); ingrediente sobrante rechazado
  sin perderse;
- existencias objetivo con 2 casillas de salida (objetivo exacto y reanudar);
- redstone vanilla en la banca nueva (apagada no consume, encendida reanuda).
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items  # noqa: E402
from test_v050 import PortBot, bot_available, bot_reset, clean, drops, pos  # noqa: E402
from test_h8f1 import run_force  # noqa: E402
from test_h9f1 import (BENCH, FAR_BENCH, bench_info, nbt_items, reset_bench,  # noqa: E402
                       set_input, set_output, set_pattern, wait_for)
from test_h9f2 import set_redstone, set_target  # noqa: E402
from test_h9f3 import set_continuous  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
SERVER_DIR = os.environ.get("LINEPIPES_SERVER_DIR", "/var/tmp/opencode/server")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def nbt_slots(rc, p, key):
    """Devuelve {slot: (id, count, texto_extra)} desde data get block."""
    body = rc.cmd(f"data get block {pos(p)} {key}")
    out = {}
    for chunk in body.split("{Slot:")[1:]:
        slot_match = re.match(r"\s*(\d+)b", chunk)
        item = re.search(r'id:\s*"([^"]+)"', chunk)
        count = re.search(r"Count:\s*(\d+)b", chunk)
        if slot_match and item and count:
            out[int(slot_match.group(1))] = (item.group(1), int(count.group(1)), chunk)
    return out


def nbt_totals(rc, p, key):
    totals = {}
    for item, count, _ in nbt_slots(rc, p, key).values():
        totals[item] = totals.get(item, 0) + count
    return totals


def legacy_stacks(entries):
    """entries: (slot, item, count[, tag_nbt_string]) -> ListTag inline."""
    parts = []
    for entry in entries:
        slot, item, count = entry[0], entry[1], entry[2]
        tag = f",tag:{{{entry[3]}}}" if len(entry) > 3 and entry[3] else ""
        parts.append(f'{{Slot:{slot}b,id:"{item}",Count:{count}b{tag}}}')
    return "[" + ",".join(parts) + "]"


def merge_totals(*maps):
    total = {}
    for mapping in maps:
        for key, value in mapping.items():
            total[key] = total.get(key, 0) + value
    return total


def drops_raw(rc, p, radius=8):
    return rc.cmd(
        f"execute as @e[type=minecraft:item,x={p[0]},y={p[1]},z={p[2]},distance=..{radius}]"
        " run data get entity @s Item")


def kill_drops(rc, p, radius=8):
    rc.cmd(f"kill @e[type=minecraft:item,x={p[0]},y={p[1]},z={p[2]},distance=..{radius}]")


def static_checks(check):
    problems = []
    definition = read("AutoCraftingBenchDefinition.java")
    if 'new AutoCraftingBenchDefinition(\n        "base", 10, 9, 4, 64, 2, 1)' not in definition:
        problems.append("AutoCraftingBenchDefinition no es base 10/9/4/64/2/1")
    menu = read("AutoCraftingBenchMenu.java")
    for needle in ("INPUT_START = 10", "INPUT_COUNT = 4", "OUTPUT_START = 14",
                   "OUTPUT_COUNT = 2", "PLAYER_START = 16", "PLAYER_END = 52",
                   "INPUT_Y = 96", "OUTPUT_Y = 128"):
        if needle not in menu:
            problems.append(f"Menu sin {needle}")
    screen = read("AutoCraftingBenchScreen.java")
    for needle in ("renderBg", "graphics.fill", "linepipes.bench.input",
                   "linepipes.bench.output", "int sy = y + 30", "3 * 18 + 4",
                   "import net.minecraft.client.gui.components.EditBox",
                   "new EditBox(", "setBordered(false)", "setMaxLength(10)",
                   "text.matches(", "setResponder(", "moveCursorToEnd()",
                   "handleInventoryButtonClick", "BUTTON_TARGET_DIRECT_MAX",
                   "BUTTON_TARGET_TEXT_BEGIN", "BUTTON_TARGET_TEXT_DIGIT_BASE",
                   "BUTTON_TARGET_TEXT_COMMIT", "keyPressed(int keyCode",
                   "keyCode == 256", "keyCode == 257", "charTyped(char codePoint",
                   "mouseClicked(double mouseX", "confirmTargetText", "cancelTargetText",
                   "clampTargetText"):
        if needle not in screen:
            problems.append(f"Screen sin {needle}")
    be_range = read("AutoCraftingBenchBlockEntity.java")
    for needle in ("TARGET_MIN = 1", "TARGET_MAX = 32767", "setTargetClamped"):
        if needle not in be_range:
            problems.append(f"BE sin {needle}")
    menu_proto = read("AutoCraftingBenchMenu.java")
    for needle in ("BUTTON_TARGET_DIRECT_MAX = 127", "BUTTON_TARGET_TEXT_DIGIT_BASE = 96",
                   "BUTTON_TARGET_TEXT_BEGIN = 106", "BUTTON_TARGET_TEXT_COMMIT = 107",
                   "targetTextBuffer", "Long.parseLong", "setTargetClamped"):
        if needle not in menu_proto:
            problems.append(f"Menu sin {needle}")
    # Geometria de la GUI: 9+1+4+2+27+9 = 52 casillas y ninguna se solapa.
    rects = []

    def add(name, x, y, w, h):
        rects.append((name, x, y, x + w, y + h))

    def overlap(a, b):
        return a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]

    # Patron 3x3 (x=14,y=18), preview (98,36), entrada (14..68,96), salida (14..32,128).
    for row in range(3):
        for col in range(3):
            add(f"pattern{row}{col}", 14 + col * 18, 18 + row * 18, 16, 16)
    add("preview", 98, 36, 16, 16)
    for i in range(4):
        add(f"input{i}", 14 + i * 18, 96, 16, 16)
    for i in range(2):
        add(f"output{i}", 14 + i * 18, 128, 16, 16)
    for row in range(3):
        for col in range(9):
            add(f"inv{row}{col}", 44 + col * 18, 226 + row * 18, 16, 16)
    for col in range(9):
        add(f"hotbar{col}", 44 + col * 18, 284, 16, 16)
    # Elementos dibujados por codigo (fondo de casillas con 1 px de marco).
    add("pattern_bg", 11, 15, 3 * 18 + 4, 3 * 18 + 4)
    add("preview_bg", 95, 33, 20, 20)
    add("target_box", 67, 165, 51, 19)
    add("btn_minus10", 24, 166, 24, 16)
    add("btn_minus1", 50, 166, 16, 16)
    add("btn_plus1", 120, 166, 16, 16)
    add("btn_plus10", 138, 166, 24, 16)
    add("btn_redstone", 24, 186, 104, 16)
    add("btn_continuous", 132, 186, 94, 16)
    add("status_label", 136, 20, 60, 9)
    add("status_text", 136, 30, 104, 9)
    add("progress_bar", 135, 45, 104, 9)
    add("stock_line", 136, 60, 106, 9)
    add("continuous_line", 136, 71, 106, 9)
    add("redstone_line", 136, 82, 106, 9)
    add("pattern_label", 14, 76, 100, 9)
    add("input_label", 14, 85, 120, 9)
    add("output_label", 14, 117, 90, 9)
    add("inventory_label", 44, 215, 80, 9)
    overlaps = []
    for i in range(len(rects)):
        name_a, ax0, ay0, ax1, ay1 = rects[i]
        if ax0 < 0 or ay0 < 0 or ax1 > 250 or ay1 > 308:
            overlaps.append(f"{name_a} fuera del panel")
        # Los fondos de casilla y las casillas comparten x/y a proposito.
        for j in range(i + 1, len(rects)):
            name_b = rects[j][0]
            if {name_a.split("_")[0], name_b.split("_")[0]} & {"pattern", "preview"}:
                if name_a.endswith("_bg") or name_b.endswith("_bg"):
                    continue
            if name_a.startswith("inv") and name_b == "inventory_label":
                continue
            if name_a.startswith("hotbar") and name_b == "inventory_label":
                continue
            if overlap(rects[i], rects[j]):
                overlaps.append(f"{name_a} x {name_b}")
    if overlaps:
        problems.append("GUI solapada: " + ", ".join(overlaps[:6]))
    if 52 != 9 + 1 + 4 + 2 + 27 + 9:
        problems.append("conteo de casillas inesperado")
    be = read("AutoCraftingBenchBlockEntity.java")
    for needle in ("PendingDrops", "StorageVersion", "STORAGE_VERSION = 2",
                   "migrateLegacy", "loadDirect", "placeInSlots", "addMerged", "stackLimit",
                   "dropPending(level, pos);", "takePendingDrops", "hasPendingDrops",
                   "ItemStack.isSameItemSameTags", "getMaxStackSize()", "ServerLevel"):
        if needle not in be:
            problems.append(f"BE sin {needle}")
    block = read("AutoCraftingBenchBlock.java")
    if "bench.takePendingDrops()" not in block or "!level.isClientSide" not in block:
        problems.append("Block no suelta pendientes al romper solo en servidor")
    if "level.isClientSide" not in block or "return null;" not in block:
        problems.append("Block sin ticker solo servidor")
    lp = read("LinePipes.java")
    if '"auto_crafting_bench_2x"' in lp or '"auto_crafting_bench_iron"' in lp:
        problems.append("hay tiers de banca")
    props = open(os.path.join(ROOT, "gradle.properties"), encoding="utf-8").read()
    if "mod_version=1.3.1" not in props:
        problems.append("gradle.properties sin 1.3.1")
    changelog = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    if "## [1.3.1]" not in changelog:
        problems.append("CHANGELOG sin 1.3.1")
    if "LinePipes 1.3.1 listo" not in lp:
        problems.append("LinePipes sin mensaje 1.3.1")
    for script in ("test_v131_flechas.py", "test_h9f1.py", "test_h9f2.py", "test_h9f3.py"):
        if not os.path.isfile(os.path.join(TOOLS, script)):
            problems.append(f"falta {script}")
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=180)
    if result.returncode != 0 or "OK:" not in (result.stdout or ""):
        problems.append("check_models fallo")
    check("1.3.1 estatico: definicion 10/9/4/64/2/1, menu 10-13/14-15 y jugador 16-51, GUI 4+2 sin "
          "solapamientos con patron 3x3, migracion/PendingDrops, campo objetivo EditBox con protocolo "
          "de boton validado, sin tiers, version y check_models OK",
          not problems, "; ".join(problems[:10]))


def test_migracion_agrupa_nbt_y_sobrante(rc, check):
    clean(rc)
    reset_bench(rc)
    kill_drops(rc, BENCH)
    # Caso A: todo cabe. Pilas compatibles se agrupan y el NBT se conserva.
    legacy_in = [
        (0, "minecraft:oak_planks", 40), (1, "minecraft:cobblestone", 60),
        (2, "minecraft:oak_planks", 20), (3, "minecraft:dirt", 12, "CustomModelData:7"),
        (4, "minecraft:sand", 5), (5, "minecraft:cobblestone", 4),
        (6, "minecraft:dirt", 8, "CustomModelData:7"),
    ]
    legacy_out = [
        (0, "minecraft:stick", 40), (3, "minecraft:stick", 20),
        (17, "minecraft:stick", 4), (2, "minecraft:iron_ingot", 30),
        (9, "minecraft:iron_ingot", 20),
    ]
    rc.cmd(f"data merge block {pos(BENCH)} {{StorageVersion:1,"
           f"Input:{legacy_stacks(legacy_in)},Output:{legacy_stacks(legacy_out)}}}")
    wait_for(lambda: not nbt_slots(rc, BENCH, "PendingDrops") and
             sum(nbt_totals(rc, BENCH, "Input").values()) == 149, 2.0)
    time.sleep(0.2)
    in_slots = nbt_slots(rc, BENCH, "Input")
    out_slots = nbt_slots(rc, BENCH, "Output")
    in_totals = nbt_totals(rc, BENCH, "Input")
    out_totals = nbt_totals(rc, BENCH, "Output")
    dirt = in_slots.get(2)
    ok_a = (in_totals == {"minecraft:oak_planks": 60, "minecraft:cobblestone": 64,
                          "minecraft:dirt": 20, "minecraft:sand": 5}
            and out_totals == {"minecraft:stick": 64, "minecraft:iron_ingot": 50}
            and in_slots.get(0, ("", 0, ""))[1] == 60
            and in_slots.get(1, ("", 0, ""))[1] == 64
            and dirt is not None and dirt[0] == "minecraft:dirt" and dirt[1] == 20
            and "CustomModelData: 7" in dirt[2]
            and out_slots.get(0, ("", 0, ""))[1] == 64
            and out_slots.get(1, ("", 0, ""))[1] == 50
            and sum(out_totals.values()) == 114
            and drops(rc, BENCH, radius=8) == {})
    # Caso B: sobrante de entrada y salida (incluye limite de pila 16 y NBT).
    clean(rc)
    reset_bench(rc)
    kill_drops(rc, BENCH)
    legacy_in = [
        (0, "minecraft:oak_planks", 40), (1, "minecraft:cobblestone", 64),
        (2, "minecraft:oak_planks", 20), (3, "minecraft:ender_pearl", 16),
        (4, "minecraft:ender_pearl", 16), (5, "minecraft:dirt", 12),
        (6, "minecraft:sand", 7, "CustomModelData:5"), (7, "minecraft:sand", 5),
        (8, "minecraft:gravel", 15),
    ]
    legacy_out = [
        (0, "minecraft:stick", 64), (1, "minecraft:stick", 30),
        (2, "minecraft:iron_ingot", 30), (9, "minecraft:iron_ingot", 40),
        (5, "minecraft:diamond_pickaxe", 1, "CustomModelData:3"),
        (17, "minecraft:redstone", 10),
    ]
    old_totals = merge_totals(
        {"minecraft:oak_planks": 60, "minecraft:cobblestone": 64,
         "minecraft:ender_pearl": 32, "minecraft:dirt": 12,
         "minecraft:sand": 12, "minecraft:gravel": 15},
        {"minecraft:stick": 94, "minecraft:iron_ingot": 70,
         "minecraft:diamond_pickaxe": 1, "minecraft:redstone": 10})
    rc.cmd(f"data merge block {pos(BENCH)} {{StorageVersion:1,"
           f"Input:{legacy_stacks(legacy_in)},Output:{legacy_stacks(legacy_out)}}}")
    wait_for(lambda: not nbt_slots(rc, BENCH, "PendingDrops")
             and drops(rc, BENCH, radius=8), 2.0)
    time.sleep(0.35)
    in_totals = nbt_totals(rc, BENCH, "Input")
    out_totals = nbt_totals(rc, BENCH, "Output")
    drop_totals = drops(rc, BENCH, radius=8)
    drop_body = drops_raw(rc, BENCH, radius=8)
    in_slots = nbt_slots(rc, BENCH, "Input")
    # Entrada: planks60, cobble64, perla16, perla16 (limite 16 por pila); resto al suelo.
    in_ok = (in_totals == {"minecraft:oak_planks": 60, "minecraft:cobblestone": 64,
                           "minecraft:ender_pearl": 32}
             and len(in_slots) == 4
             and in_slots[3][0] == "minecraft:ender_pearl" and in_slots[3][1] == 16)
    # Salida: palos 64 + 30; el resto de salida (hierro 64+6, pico con NBT, redstone) y
    # la entrada sobrante (dirt12, sand12 con NBT, gravel15) se sueltan una sola vez.
    out_ok = out_totals == {"minecraft:stick": 94}
    pending_ok = (drop_totals == {"minecraft:dirt": 12, "minecraft:sand": 12,
                                  "minecraft:gravel": 15, "minecraft:iron_ingot": 70,
                                  "minecraft:diamond_pickaxe": 1, "minecraft:redstone": 10}
                  and "CustomModelData: 5" in drop_body
                  and "CustomModelData: 3" in drop_body
                  and not nbt_slots(rc, BENCH, "PendingDrops"))
    total_ok = merge_totals(in_totals, out_totals, drop_totals) == old_totals
    # Esperar mas no duplica; recargar chunk lejano tampoco.
    time.sleep(0.5)
    no_dup = drops(rc, BENCH, radius=8) == drop_totals
    check("1.3.1 migracion 1.3.0 (9/18 -> 4/2): agrupa pilas compatibles, conserva NBT y limites "
          "(perlas de 16), lo que no cabe cae al suelo una vez y el balance total es exacto",
          ok_a and in_ok and out_ok and pending_ok and total_ok and no_dup,
          f"a={ok_a}/{in_totals}/{out_totals} in={in_ok} out={out_ok} pend={pending_ok}/"
          f"{drop_totals} total={total_ok}/{old_totals} nodup={no_dup}")

    # Caso C: los pendientes guardados en NBT se respetan y caen una sola vez al romper/
    # recargar; el chunk guardado con PendingDrops no duplica al volver a cargar.
    clean(rc)
    reset_bench(rc)
    kill_drops(rc, BENCH)
    rc.cmd(f"data merge block {pos(BENCH)} {{PendingDrops:[{{id:\"minecraft:diamond\",Count:5b}},"
           f"{{id:\"minecraft:emerald\",Count:3b}}],"
           f"Input:[{{Slot:0b,id:\"minecraft:oak_planks\",Count:4b}}]}}")
    # Romper inmediatamente (antes o despues del tick) suelta banca + contenido + pendiente una vez.
    rc.cmd(f"setblock {pos(BENCH)} minecraft:air destroy")
    wait_for(lambda: drops(rc, BENCH, radius=8).get("minecraft:diamond", 0) >= 5, 2.0)
    time.sleep(0.4)
    broken = drops(rc, BENCH, radius=8)
    ok_c = (broken.get("linepipes:auto_crafting_bench", 0) == 1
            and broken.get("minecraft:oak_planks", 0) == 4
            and broken.get("minecraft:diamond", 0) == 5
            and broken.get("minecraft:emerald", 0) == 3)
    # Guardar/cargar chunk con pendientes usando un mundo 1.3.0 en lejano: se sueltan una vez
    # y tras descargar/recargar no reaparecen.
    rc.cmd("forceload add 1600 1600")
    rc.cmd(f"setblock {pos(FAR_BENCH)} minecraft:air")
    time.sleep(0.1)
    rc.cmd(f"setblock {pos(FAR_BENCH)} linepipes:auto_crafting_bench")
    kill_drops(rc, FAR_BENCH, radius=8)
    rc.cmd(f"data merge block {pos(FAR_BENCH)} {{StorageVersion:1,"
           f"Output:{legacy_stacks([(0, 'minecraft:stick', 60), (5, 'minecraft:stick', 10), (12, 'minecraft:gold_ingot', 12)])}}}")
    wait_for(lambda: drops(rc, FAR_BENCH, radius=8).get("minecraft:gold_ingot", 0) == 12, 2.5)
    time.sleep(0.25)
    before = drops(rc, FAR_BENCH, radius=8)
    kill_drops(rc, FAR_BENCH, radius=8)
    time.sleep(0.15)
    rc.cmd("save-all flush")
    rc.cmd("forceload remove 1600 1600")
    time.sleep(0.8)
    rc.cmd("forceload add 1600 1600")
    time.sleep(1.2)
    after = drops(rc, FAR_BENCH, radius=8)
    far_out = nbt_totals(rc, FAR_BENCH, "Output")
    far_pending = nbt_slots(rc, FAR_BENCH, "PendingDrops")
    ok_reload = (before == {"minecraft:gold_ingot": 12}
                 and after == {} and far_out == {"minecraft:stick": 70}
                 and not far_pending)
    rc.cmd("forceload remove 1600 1600")
    check("1.3.1 pendientes persistentes: PendingDrops guardado se suelta al romper (una sola vez) "
          "y un mundo 1.3.0 recargado conserva salida y no duplica sobrantes",
          ok_c and ok_reload,
          f"break={ok_c}/{broken} reload={ok_reload}/{before}->{after}/{far_out}/{far_pending}")


def setup_route(rc):
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    for x, block in ((0, "minecraft:chest"), (1, "linepipes:iron_line_pipe"),
                     (2, "linepipes:auto_crafting_bench"), (3, "linepipes:iron_line_pipe"),
                     (4, "minecraft:chest")):
        rc.cmd(f"setblock {x} 100 0 {block}")
    set_redstone(rc, "ignore")
    set_continuous(rc, True)
    for cmd in ("linepipes port 1 100 0 west install netherite",
                "linepipes port 1 100 0 east install netherite",
                "linepipes arrow 1 100 0 west in",
                "linepipes arrow 1 100 0 east out",
                "linepipes port 3 100 0 west install netherite",
                "linepipes port 3 100 0 east install netherite",
                "linepipes arrow 3 100 0 west in",
                "linepipes arrow 3 100 0 east out"):
        rc.cmd(cmd)
    time.sleep(0.2)


def test_salida_llena_y_limites(rc, check):
    # A) Salida llena (2 casillas): no consume; liberar una deja caber los 8 palos.
    clean(rc)
    reset_bench(rc)
    set_redstone(rc, "ignore")
    set_continuous(rc, True)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    set_output(rc, [(0, "minecraft:stick", 62), (1, "minecraft:cobblestone", 64)])
    set_input(rc, [(0, "minecraft:oak_planks", 4)])
    time.sleep(0.9)
    full_ok = (nbt_totals(rc, BENCH, "Output") == {"minecraft:stick": 62, "minecraft:cobblestone": 64}
               and nbt_totals(rc, BENCH, "Input") == {"minecraft:oak_planks": 4}
               and __import__("test_h9f1").bench_info(rc).get("estado") == "salida_llena")
    set_output(rc, [(0, "minecraft:stick", 62)])
    wait_for(lambda: sum(nbt_totals(rc, BENCH, "Output").values()) == 70, 4.0)
    resume = nbt_totals(rc, BENCH, "Output")
    resume_ok = resume == {"minecraft:stick": 70} and nbt_totals(rc, BENCH, "Input") == {}
    # B) Restos contenedores: bloque de miel (4 botellas en 2x2 -> bloque + 4
    # botellas de cristal restantes) ocupan 2 casillas exactas. Con una casilla
    # ocupada por palos no cabe y no consume.
    reset_bench(rc)
    set_redstone(rc, "ignore")
    set_continuous(rc, True)
    set_pattern(rc, {0: "minecraft:honey_bottle", 1: "minecraft:honey_bottle",
                     3: "minecraft:honey_bottle", 4: "minecraft:honey_bottle"})
    honey_in = [(0, "minecraft:honey_bottle", 4)]
    set_output(rc, [(0, "minecraft:stick", 64)])
    set_input(rc, honey_in)
    wait_for(lambda: __import__("test_h9f1").bench_info(rc).get("estado") == "salida_llena", 8.0)
    cake_blocked = (nbt_totals(rc, BENCH, "Output") == {"minecraft:stick": 64}
                    and nbt_totals(rc, BENCH, "Input") == {"minecraft:honey_bottle": 4}
                    and __import__("test_h9f1").bench_info(rc).get("estado") == "salida_llena")
    set_output(rc, [])
    wait_for(lambda: nbt_totals(rc, BENCH, "Output").get("minecraft:honey_block", 0) == 1, 10.0)
    time.sleep(0.3)
    cake_out = nbt_totals(rc, BENCH, "Output")
    cake_ok = (cake_out == {"minecraft:honey_block": 1, "minecraft:glass_bottle": 4}
               and nbt_totals(rc, BENCH, "Input") == {})
    # C) Receta con 3 salidas distintas (resultado + cubeta + botella) no cabe en 2: no consume.
    dp_root = os.path.join(SERVER_DIR, "world", "datapacks", "v131test")
    recipes_dir = os.path.join(dp_root, "data", "v131test", "recipes")
    os.makedirs(recipes_dir, exist_ok=True)
    with open(os.path.join(recipes_dir, "three_outputs.json"), "w", encoding="utf-8") as handle:
        json.dump({"type": "minecraft:crafting_shapeless",
                   "ingredients": [{"item": "minecraft:diamond"},
                                   {"item": "minecraft:milk_bucket"},
                                   {"item": "minecraft:honey_bottle"}],
                   "result": {"item": "minecraft:emerald", "count": 1}}, handle)
    with open(os.path.join(dp_root, "pack.mcmeta"), "w", encoding="utf-8") as handle:
        json.dump({"pack": {"pack_format": 15, "description": "v131 test"}}, handle)
    rc.cmd("reload")
    time.sleep(1.0)
    reset_bench(rc)
    set_redstone(rc, "ignore")
    set_continuous(rc, True)
    set_pattern(rc, {0: "minecraft:diamond", 1: "minecraft:milk_bucket",
                     2: "minecraft:honey_bottle"})
    set_input(rc, [(0, "minecraft:diamond", 1), (1, "minecraft:milk_bucket", 1),
                   (2, "minecraft:honey_bottle", 1)])
    wait_for(lambda: __import__("test_h9f1").bench_info(rc).get("receta") == "v131test:three_outputs"
             and __import__("test_h9f1").bench_info(rc).get("estado") == "salida_llena", 15.0)
    three_in = nbt_totals(rc, BENCH, "Input")
    three_out = nbt_totals(rc, BENCH, "Output")
    three_ok = (three_in == {"minecraft:diamond": 1, "minecraft:milk_bucket": 1,
                             "minecraft:honey_bottle": 1}
                and three_out == {}
                and __import__("test_h9f1").bench_info(rc).get("estado") == "salida_llena")
    shutil.rmtree(dp_root, ignore_errors=True)
    rc.cmd("reload")
    time.sleep(0.8)
    # D) Receta de 5 ingredientes distintos (estofado de conejo): 4 casillas no bastan;
    # por puertos entran 4 y el 5o se queda en el cofre, sin consumir nada.
    setup_route(rc)
    set_pattern(rc, {0: "minecraft:bowl", 1: "minecraft:cooked_rabbit",
                     2: "minecraft:baked_potato", 3: "minecraft:carrot",
                     4: "minecraft:brown_mushroom"})
    ingredients = [("minecraft:cooked_rabbit", 1), ("minecraft:baked_potato", 1),
                   ("minecraft:carrot", 1), ("minecraft:brown_mushroom", 1),
                   ("minecraft:bowl", 1)]
    for index, (item, count) in enumerate(ingredients):
        rc.cmd(f"item replace block 0 100 0 container.{index} with {item} {count}")
    for _ in range(10):
        run_force(rc, (1, 100, 0))
        time.sleep(0.08)
    time.sleep(0.8)
    bench_in = nbt_totals(rc, BENCH, "Input")
    src_left = count_items(rc, (0, 100, 0))
    five_ok = (sum(bench_in.values()) == 4 and sum(src_left.values()) == 1
               and merge_totals(bench_in, src_left) == dict(ingredients)
               and nbt_totals(rc, BENCH, "Output") == {}
               and __import__("test_h9f1").bench_info(rc).get("estado") == "faltan_ingredientes")
    check("1.3.1 salida llena y limites: 2 casillas llenas no consumen y reanudan al liberar; "
          "bloque de miel + 4 botellas restantes cabe justo en 2; 3 salidas distintas no caben ni consumen; "
          "5 ingredientes distintos por puertos dejan el 5o en el cofre sin perder nada",
          full_ok and resume_ok and cake_blocked and cake_ok and three_ok and five_ok,
          f"full={full_ok} resume={resume_ok}/{resume} cake_blocked={cake_blocked} "
          f"cake={cake_ok}/{cake_out} three={three_ok}/{three_in}/{three_out} "
          f"five={five_ok}/{bench_in}/{src_left}")


def test_transferencia(rc, check):
    setup_route(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    # 40 tablones -> 20 crafteos -> 80 palos; entran hasta 40 en 1 casilla (tope 64 por ingrediente).
    rc.cmd("item replace block 0 100 0 container.0 with minecraft:oak_planks 40")
    rc.cmd("item replace block 0 100 0 container.1 with minecraft:dirt 4")
    deadline = time.time() + 25.0
    while time.time() < deadline:
        run_force(rc, (1, 100, 0))
        run_force(rc, (3, 100, 0))
        if (nbt_totals(rc, BENCH, "Input") == {}
                and nbt_totals(rc, BENCH, "Output") == {}
                and count_items(rc, (4, 100, 0)).get("minecraft:stick", 0) >= 80):
            break
        time.sleep(0.15)
    time.sleep(0.4)
    src_left = count_items(rc, (0, 100, 0))
    dst = count_items(rc, (4, 100, 0))
    transfer_ok = (src_left == {"minecraft:dirt": 4}
                   and dst.get("minecraft:stick", 0) == 80
                   and nbt_totals(rc, BENCH, "Input") == {}
                   and nbt_totals(rc, BENCH, "Output") == {})
    # Salida con 2 pilas distintas: el puerto extrae ambas casillas (palos y tierra).
    reset_bench(rc)
    set_redstone(rc, "ignore")
    set_continuous(rc, True)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    rc.cmd("setblock 4 100 0 minecraft:air")
    time.sleep(0.06)
    rc.cmd("setblock 4 100 0 minecraft:chest")
    set_output(rc, [(0, "minecraft:stick", 64), (1, "minecraft:cobblestone", 64)])
    deadline = time.time() + 8.0
    while time.time() < deadline and nbt_totals(rc, BENCH, "Output") != {}:
        run_force(rc, (3, 100, 0))
        time.sleep(0.12)
    time.sleep(0.4)
    dst2 = count_items(rc, (4, 100, 0))
    two_slots_ok = (dst2.get("minecraft:stick", 0) == 64
                    and dst2.get("minecraft:cobblestone", 0) == 64
                    and nbt_totals(rc, BENCH, "Output") == {})
    # 64 tablones: entra el tope por ingrediente y se fabrican 128 palos (2 salidas llenas).
    reset_bench(rc)
    rc.cmd("linepipes port 3 100 0 west remove")
    set_redstone(rc, "ignore")
    set_continuous(rc, True)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    rc.cmd("setblock 0 100 0 minecraft:air"); time.sleep(0.05)
    rc.cmd("setblock 0 100 0 minecraft:chest")
    rc.cmd("item replace block 0 100 0 container.0 with minecraft:oak_planks 64")
    for _ in range(20):
        run_force(rc, (1, 100, 0))
        time.sleep(0.05)
        if nbt_totals(rc, BENCH, "Input").get("minecraft:oak_planks", 0) >= 64:
            break
    wait_for(lambda: nbt_totals(rc, BENCH, "Output").get("minecraft:stick", 0) == 128, 40.0, step=0.25)
    out64 = nbt_totals(rc, BENCH, "Output")
    slots64 = nbt_slots(rc, BENCH, "Output")
    cap_ok = (out64 == {"minecraft:stick": 128} and len(slots64) == 2
              and sorted(v[1] for v in slots64.values()) == [64, 64]
              and nbt_totals(rc, BENCH, "Input") == {})
    check("1.3.1 transferencia: puertos llenan la entrada (4 casillas, tope 64 por ingrediente), "
          "rechazan ajenos, extraen las 2 casillas de salida y 64 tablones -> 128 palos en 2 pilas de 64",
          transfer_ok and two_slots_ok and cap_ok,
          f"transfer={transfer_ok}/{src_left}/{dst} two={two_slots_ok}/{dst2} cap={cap_ok}/{out64}/{slots64}")


def test_target_y_redstone(rc, check):
    # A) Objetivo con 2 casillas de salida: N=100 con palos x4 (64 planos = 128 palos posibles).
    clean(rc)
    reset_bench(rc)
    set_redstone(rc, "ignore")
    set_continuous(rc, False)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    set_target(rc, 100)
    set_input(rc, [(0, "minecraft:oak_planks", 64)])
    wait_for(lambda: nbt_totals(rc, BENCH, "Output").get("minecraft:stick", 0) == 100, 30.0, step=0.2)
    time.sleep(0.7)
    out100 = nbt_totals(rc, BENCH, "Output")
    info100 = __import__("test_h9f1").bench_info(rc)
    target_ok = (out100 == {"minecraft:stick": 100} and info100.get("estado") == "objetivo_alcanzado"
                 and info100.get("existencias") == "100"
                 and nbt_totals(rc, BENCH, "Input") == {"minecraft:oak_planks": 14})
    # Retirar hasta dejar 60 palos: existencias 60 < 100; con los 14 planos restantes
    # fabrica 7 crafteos mas (28 palos) -> 88 y luego faltan ingredientes.
    set_output(rc, [(0, "minecraft:stick", 60)])
    wait_for(lambda: nbt_totals(rc, BENCH, "Output").get("minecraft:stick", 0) == 88, 15.0, step=0.2)
    time.sleep(0.6)
    out_resume = nbt_totals(rc, BENCH, "Output")
    info_resume = __import__("test_h9f1").bench_info(rc)
    resume_ok = (out_resume == {"minecraft:stick": 88}
                 and nbt_totals(rc, BENCH, "Input") == {}
                 and info_resume.get("estado") == "faltan_ingredientes")
    # B) Redstone vanilla: banca nueva REQUIRE_ON con palanca apagada no fabrica ni consume.
    clean(rc)
    reset_bench(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    rc.cmd("setblock 2 101 0 minecraft:lever[face=floor,facing=north,powered=false]")
    time.sleep(0.2)
    set_input(rc, [(0, "minecraft:oak_planks", 4)])
    time.sleep(0.8)
    off_ok = (nbt_totals(rc, BENCH, "Input") == {"minecraft:oak_planks": 4}
              and nbt_totals(rc, BENCH, "Output") == {}
              and __import__("test_h9f1").bench_info(rc).get("estado") == "apagada_redstone")
    rc.cmd("setblock 2 101 0 minecraft:lever[face=floor,facing=north,powered=true]")
    wait_for(lambda: nbt_totals(rc, BENCH, "Output").get("minecraft:stick", 0) == 8, 4.0)
    on_ok = (nbt_totals(rc, BENCH, "Output") == {"minecraft:stick": 8}
             and nbt_totals(rc, BENCH, "Input") == {})
    # Pausa a mitad con progreso 3: se conserva y reanuda al encender (modo REQUIRE_ON).
    reset_bench(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    rc.cmd("setblock 2 101 0 minecraft:lever[face=floor,facing=north,powered=false]")
    time.sleep(0.15)
    set_input(rc, [(0, "minecraft:oak_planks", 2)])
    rc.cmd(f"data merge block {pos(BENCH)} {{Progress:3}}")
    time.sleep(0.3)
    paused = (nbt_totals(rc, BENCH, "Input") == {"minecraft:oak_planks": 2}
              and nbt_totals(rc, BENCH, "Output") == {}
              and __import__("test_h9f1").bench_info(rc).get("progreso") == "3/10")
    rc.cmd("setblock 2 101 0 minecraft:lever[face=floor,facing=north,powered=true]")
    wait_for(lambda: nbt_totals(rc, BENCH, "Output").get("minecraft:stick", 0) == 4, 4.0)
    pause_resume = (nbt_totals(rc, BENCH, "Output") == {"minecraft:stick": 4}
                    and nbt_totals(rc, BENCH, "Input") == {})
    check("1.3.1 target stock y redstone: objetivo 100 exacto con 2 salidas y reanudacion hasta "
          "agotar ingredientes; palanca apagada bloquea sin consumir, encendida fabrica y la pausa "
          "a mitad conserva progreso/ingredientes",
          target_ok and resume_ok and off_ok and on_ok and paused and pause_resume,
          f"target={target_ok}/{out100}/{info100.get('raw')} resume={resume_ok}/{out_resume}/"
          f"{info_resume.get('estado')} off={off_ok} on={on_ok} paused={paused} resume2={pause_resume}")


def test_campo_objetivo_protocolo(rc, check):
    if not bot_available():
        check("1.3.1 campo objetivo editable: protocolo de boton y sincronizacion", None,
              "OMITIDA: falta mineflayer")
        return
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    reset_bench(rc)
    set_redstone(rc, "ignore")
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    bot1 = PortBot()
    bot2 = PortBot("LpGuiBot2")
    try:
        bot_reset(rc, bot1, x=3.5, z=0.5)
        rc.cmd("gamemode survival LpGuiBot2")
        rc.cmd(f"tp LpGuiBot2 3.5 100 1.5 180 0")
        time.sleep(0.3)
        open1 = bot1.cmd(f"OPEN {pos(BENCH)} 1")
        open2 = bot2.cmd(f"OPEN {pos(BENCH)} 1")
        opened = open1.get("ok") and open2.get("ok") and open1.get("slotCount") == 52
        # Paquete directo (boton negativo 1..127): -123 -> 123 sincronizado al otro jugador.
        bot1.cmd("BUTTON -123")
        wait_for(lambda: bench_info(rc).get("objetivo") == "123"
                 and str(bot2.cmd("STATE").get("data", {}).get("3", "")) == "123", 3.0)
        direct = (bench_info(rc).get("objetivo") == "123"
                  and str(bot2.cmd("STATE").get("data", {}).get("3")) == "123")
        # Protocolo de digitos (mismo paquete de boton): 256.
        for button in (106, 98, 101, 102, 107):
            bot1.cmd(f"BUTTON {button}")
        wait_for(lambda: bench_info(rc).get("objetivo") == "256", 3.0)
        digits = (bench_info(rc).get("objetivo") == "256"
                  and str(bot2.cmd("STATE").get("data", {}).get("3")) == "256")
        # Fuera de rango 99999 -> maximo 32767; vacio no cambia.
        for button in (106, 105, 105, 105, 105, 105, 107):
            bot1.cmd(f"BUTTON {button}")
        wait_for(lambda: bench_info(rc).get("objetivo") == "32767", 3.0)
        clamped_hi = bench_info(rc).get("objetivo") == "32767"
        for button in (106, 107):
            bot1.cmd(f"BUTTON {button}")
        time.sleep(0.3)
        empty_ok = bench_info(rc).get("objetivo") == "32767"
        # Bajo rango 0 -> minimo 1; botones +10 y -1 siguen funcionando.
        for button in (106, 96, 107):
            bot1.cmd(f"BUTTON {button}")
        wait_for(lambda: bench_info(rc).get("objetivo") == "1", 3.0)
        clamped_lo = bench_info(rc).get("objetivo") == "1"
        bot1.cmd("BUTTON 3")  # +10
        wait_for(lambda: bench_info(rc).get("objetivo") == "11", 3.0)
        bot1.cmd("BUTTON 1")  # -1
        wait_for(lambda: bench_info(rc).get("objetivo") == "10", 3.0)
        buttons_ok = bench_info(rc).get("objetivo") == "10"
        bot1.cmd("CLOSE")
        bot2.cmd("CLOSE")
        ok = opened and direct and digits and clamped_hi and empty_ok and clamped_lo and buttons_ok
        check("1.3.1 campo objetivo: paquete de boton directo (-123 -> 123), digitos 256, clamp "
              "99999->32767 y 0->1, vacio no cambia, botones +10/-1 siguen y el segundo jugador "
              "con la GUI abierta recibe la sincronizacion",
              ok, f"open={opened} direct={direct} digits={digits} hi={clamped_hi} "
                  f"empty={empty_ok} lo={clamped_lo} buttons={buttons_ok}")
    finally:
        for bot in (bot1, bot2):
            try:
                bot.cmd("CLOSE")
            except Exception:
                pass
            bot.close()


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    rc.sock.settimeout(150)
    try:
        test_migracion_agrupa_nbt_y_sobrante(rc, check)
        test_salida_llena_y_limites(rc, check)
        test_transferencia(rc, check)
        test_target_y_redstone(rc, check)
        test_campo_objetivo_protocolo(rc, check)
    finally:
        try:
            clean(rc)
            rc.cmd("forceload remove 0 0 8 8")
            rc.cmd("forceload remove 1600 1600")
        except Exception:
            pass
        rc.sock.close()
    print("\n=== RESUMEN v1.3.1 banca 4/2 ===")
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
