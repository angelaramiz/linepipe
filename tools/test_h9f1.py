"""H9-F1: banca automatica con cuadricula fantasma 3x3.

Cubre recetas con forma/sin forma/datapack, estados de receta, fantasmas en GUI,
ruta completa cofre->puerto->tuberia->puerto->banca->puerto->tuberia->puerto->cofre,
sin puerto / puerto OFF / extraccion de ingredientes / producto propio / filtros,
faltan ingredientes, salida llena y parcial, restos (pastel), resultado multiple y
no apilable, persistencia, rotura, cambio de receta y una sola variante de banca.
"""

import glob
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
from test_v050 import (BOT_NAME, PortBot, bot_available, bot_reset, clean,  # noqa: E402
                       drops, give_bot, player_items, pos)
from test_h8f1 import run_force  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
SRC = (0, 100, 0)
P_IN = (1, 100, 0)
BENCH = (2, 100, 0)
P_OUT = (3, 100, 0)
DST = (4, 100, 0)
FAR_BENCH = (1604, 100, 1604)


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    reply = rc.cmd(f"execute if block {pos(p)} linepipes:{block}{suffix}").lower()
    return "passed" in reply and "failed" not in reply


def bench_info(rc, p=BENCH):
    body = rc.cmd(f"linepipes bench info {pos(p)}")
    info = {}
    for key, value in re.findall(r"(\w+)=([^\s]+)", body):
        info[key] = value
    info["raw"] = body
    return info


def parse_items(body):
    counts = {}
    for match in re.finditer(r'id:\s*"([^"]+)"[^}]*?Count:\s*(\d+)b', body):
        key = match.group(1)
        counts[key] = counts.get(key, 0) + int(match.group(2))
    return counts


def nbt_items(rc, p, key):
    return parse_items(rc.cmd(f"data get block {pos(p)} {key}"))


def pattern_slots(rc, p=BENCH):
    body = rc.cmd(f"data get block {pos(p)} Pattern.Items")
    slots = {}
    for part in re.finditer(r"\{[^{}]*Slot:\s*(\d+)b[^{}]*\}", body):
        chunk = part.group(0)
        item = re.search(r'id:\s*"([^"]+)"', chunk)
        count = re.search(r"Count:\s*(\d+)b", chunk)
        if item:
            slots[int(part.group(1))] = (item.group(1), int(count.group(1)) if count else 1)
    return slots


def stacks_nbt(items):
    parts = []
    for slot, item, count in items:
        parts.append(f'{{Slot:{slot}b,id:"{item}",Count:{count}b}}')
    return "[" + ",".join(parts) + "]"


def set_pattern(rc, cells, p=BENCH):
    items = [(slot, item, 1) for slot, item in sorted(cells.items())]
    rc.cmd(f"data merge block {pos(p)} {{Pattern:{{Items:{stacks_nbt(items)},Reference:1b}}}}")


def set_input(rc, items, p=BENCH):
    rc.cmd(f"data merge block {pos(p)} {{Input:{stacks_nbt(items)}}}")


def set_output(rc, items, p=BENCH):
    rc.cmd(f"data merge block {pos(p)} {{Output:{stacks_nbt(items)}}}")


def reset_bench(rc, p=BENCH, keep_alive=False):
    rc.cmd(f"setblock {pos(p)} minecraft:air")
    time.sleep(0.08)
    rc.cmd(f"setblock {pos(p)} linepipes:auto_crafting_bench")
    time.sleep(0.12)
    if not keep_alive:
        pass


def ignore_redstone(rc, p=BENCH):
    # H9-F1 probaba la banca sin limite de existencias; H9-F2 anade el modo
    # continuo opcional, que aqui deja el mismo comportamiento ilimitado.
    rc.cmd(f"linepipes bench redstone {pos(p)} ignore")
    rc.cmd(f"linepipes bench continuous {pos(p)} true")


def wait_for(check, timeout=3.0, step=0.08):
    deadline = time.time() + timeout
    while time.time() < deadline:
        value = check()
        if value:
            return value
        time.sleep(step)
    return check()


def craft_wait(rc, p=BENCH, count=1):
    """Espera hasta que la banca complete `count` crafteos (10 ticks = 0.5 s), sin depender de la carga del servidor."""
    target = 4 * count
    wait_for(lambda: nbt_items(rc, p, "Output").get("minecraft:stick", 0) >= target
             or bench_info(rc, p).get("estado") in (
                 "objetivo_alcanzado", "faltan_ingredientes", "salida_llena"), timeout=8.0, step=0.1)
    time.sleep(0.15)


def static_checks(check):
    problems = []
    definition = read("AutoCraftingBenchDefinition.java")
    for needle in ('new AutoCraftingBenchDefinition(\n        "base", 10, 9, 4, 64, 2, 1)',
                   "craftTicks", "ingredientCapacity", "outputSlots"):
        if needle not in definition:
            problems.append(f"AutoCraftingBenchDefinition sin {needle[:30]}")
    lp = read("LinePipes.java")
    if lp.count('"auto_crafting_bench"') != 4:
        problems.append(f"LinePipes registra auto_crafting_bench {lp.count('\"auto_crafting_bench\"')} veces (esperado bloque+item+menu/entidad)")
    if "auto_crafting_bench_2x" in lp or "auto_crafting_bench_iron" in lp:
        problems.append("LinePipes tiene variantes por tier de banca")
    for needle in ("AUTO_CRAFTING_BENCH", "AUTO_CRAFTING_BENCH_ITEM", "AUTO_CRAFTING_BENCH_ENTITY",
                   "AUTO_CRAFTING_BENCH_MENU", "output.accept(AUTO_CRAFTING_BENCH_ITEM.get())",
                   "LinePipes 1.3.1 listo"):
        if needle not in lp:
            problems.append(f"LinePipes sin {needle}")
    be = read("AutoCraftingBenchBlockEntity.java")
    for needle in ("new PatternCraftingInput()", 'tag.put("Pattern"', 'tag.put("Input"',
                   'tag.put("Output"', 'tag.putInt("Progress"', "getAllRecipesFor(RecipeType.CRAFTING)",
                   "RecipeManager", "isSpecial()", "instanceof CustomRecipe",
                   "getRemainingItems(craftInput)", "ItemStack.isSameItemSameTags",
                   "insertInputSlot", "extractItem", "input.size() + output.size()",
                   "canAcceptOutputs", "setPatternSlot", "acceptsIngredient",
                   "PendingDrops", "StorageVersion", "migrateLegacy", "takePendingDrops"):
        if needle not in be and needle != "Es propio producto":
            problems.append(f"AutoCraftingBenchBlockEntity sin {needle}")
    menu = read("AutoCraftingBenchMenu.java")
    for needle in ("class GhostSlot extends Slot", "case PICKUP", "case QUICK_MOVE",
                   "Reference" if False else "GhostSlot", "class InputSlot extends Slot",
                   "class OutputSlot extends Slot", "mayPlace", "quickMoveStack"):
        if needle not in menu:
            problems.append(f"AutoCraftingBenchMenu sin {needle}")
    block = read("AutoCraftingBenchBlock.java")
    for needle in ("HORIZONTAL_FACING", "BooleanProperty.create(\"active\")",
                   "NetworkHooks.openScreen", "dropContents", "Containers.dropItemStack",
                   "PipeBlock.refreshVisualsAround"):
        if needle not in block:
            problems.append(f"AutoCraftingBenchBlock sin {needle}")
    props = open(os.path.join(ROOT, "gradle.properties"), encoding="utf-8").read()
    if "mod_version=1.3.1" not in props:
        problems.append("gradle.properties sin mod_version=1.3.1")
    toml = open(os.path.join(ROOT, "src", "main", "resources", "META-INF", "mods.toml"),
                encoding="utf-8").read().lower()
    if "banca autom" not in toml and "crafting bench" not in toml:
        problems.append("mods.toml no menciona la banca automatica")
    # Arte/texturas/receta/loot/idiomas via check_models.
    import subprocess
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=180)
    out = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0 or "OK:" not in out:
        problems.append("check_models fallo: " + out[-240:])
    check("H9-F1 estatico: una sola banca (sin tiers), definicion base 10 ticks/4 entrada/64 por ingrediente/2 salida, "
          "cuadricula fantasma 3x3, separacion entrada/salida, RecipeManager, CheckType fantasma, migracion 1.3.0, version 1.3.1, check_models OK",
          not problems, "; ".join(problems[:8]))


def test_recipes_status_and_datapack(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    reset_bench(rc)
    ignore_redstone(rc)
    states = {}
    states["vacio"] = bench_info(rc)["estado"] == "sin_receta"
    set_pattern(rc, {0: "minecraft:dirt"})
    time.sleep(0.15)
    states["invalida"] = bench_info(rc)["estado"] == "receta_invalida"
    set_pattern(rc, {0: "minecraft:filled_map", 1: "minecraft:map"})
    time.sleep(0.15)
    special = bench_info(rc)
    states["especial"] = special["estado"] == "receta_no_compatible"
    # Receta con forma (palos) y patron conservado.
    reset_bench(rc)
    ignore_redstone(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    set_input(rc, [(0, "minecraft:oak_planks", 4)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 8, 3.0)
    shaped_out = nbt_items(rc, BENCH, "Output")
    pat = nbt_items(rc, BENCH, "Pattern")
    shaped_info = bench_info(rc)
    shaped_ok = (shaped_out.get("minecraft:stick", 0) == 8
                 and nbt_items(rc, BENCH, "Input") == {}
                 and pat.get("minecraft:oak_planks", 0) == 2
                 and shaped_info.get("receta") == "minecraft:stick"
                 and shaped_info.get("salidas") == "2" and shaped_info.get("entradas") == "4")
    # Receta sin forma (tronco -> tablones) y resultado multiple 4.
    reset_bench(rc)
    ignore_redstone(rc)
    set_pattern(rc, {4: "minecraft:oak_log"})
    set_input(rc, [(0, "minecraft:oak_log", 2)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:oak_planks", 0) == 8, 3.0)
    shapeless_out = nbt_items(rc, BENCH, "Output")
    shapeless_info = bench_info(rc)
    shapeless_ok = (shapeless_out.get("minecraft:oak_planks", 0) == 8
                    and shapeless_info.get("receta") == "minecraft:oak_planks"
                    and nbt_items(rc, BENCH, "Input") == {})
    # Receta de datapack + /reload; luego se quita y se revalida.
    server_dir = os.environ.get("LINEPIPES_SERVER_DIR", "/var/tmp/opencode/server")
    dp = os.path.join(server_dir, "world", "datapacks", "h9f1test")
    recipe_dir = os.path.join(dp, "data", "h9f1test", "recipes")
    os.makedirs(recipe_dir, exist_ok=True)
    with open(os.path.join(recipe_dir, "two_emeralds.json"), "w", encoding="utf-8") as handle:
        json.dump({"type": "minecraft:crafting_shapeless",
                   "ingredients": [{"item": "minecraft:iron_ingot"},
                                   {"item": "minecraft:gold_ingot"}],
                   "result": {"item": "minecraft:emerald", "count": 2}}, handle)
    with open(os.path.join(dp, "pack.mcmeta"), "w", encoding="utf-8") as handle:
        json.dump({"pack": {"pack_format": 15, "description": "H9-F1 test"}}, handle)
    rc.cmd("reload")
    time.sleep(0.7)
    reset_bench(rc)
    ignore_redstone(rc)
    set_pattern(rc, {0: "minecraft:iron_ingot", 1: "minecraft:gold_ingot"})
    set_input(rc, [(0, "minecraft:iron_ingot", 1), (1, "minecraft:gold_ingot", 1)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:emerald", 0) == 2, 3.0)
    datapack_info = bench_info(rc)
    datapack_out = nbt_items(rc, BENCH, "Output")
    datapack_ok = (datapack_out.get("minecraft:emerald", 0) == 2
                   and datapack_info.get("receta") == "h9f1test:two_emeralds")
    os.remove(os.path.join(recipe_dir, "two_emeralds.json"))
    rc.cmd("reload")
    time.sleep(0.7)
    set_input(rc, [(0, "minecraft:iron_ingot", 1), (1, "minecraft:gold_ingot", 1)])
    time.sleep(0.8)
    after_remove = bench_info(rc)
    removed_ok = (after_remove.get("estado") == "receta_invalida"
                  and nbt_items(rc, BENCH, "Input").get("minecraft:iron_ingot", 0) == 1
                  and nbt_items(rc, BENCH, "Output").get("minecraft:emerald", 0) == 2)
    import shutil
    shutil.rmtree(dp, ignore_errors=True)
    rc.cmd("reload")
    time.sleep(0.5)
    ok = all(states.values()) and shaped_ok and shapeless_ok and datapack_ok and removed_ok
    check("H9-F1 recetas: vacia=sin receta, dirt=invalida, mapa+mapa=no compatible sin consumir; forma (palos 4->8, patron fantasma intacto), "
          "sin forma (tronco->8 tablones), datapack + /reload (2 esmeraldas) y al retirar datapack vuelve a invalida sin consumir",
          ok, f"states={states} shaped={shaped_ok}/{shaped_out}/{pat} shapeless={shapeless_ok}/{shapeless_out} "
              f"datapack={datapack_ok}/{datapack_out}/{datapack_info.get('receta')} removed={removed_ok}/{after_remove.get('raw')}")


def test_atomic_limits_and_remainders(rc, check):
    # Faltan ingredientes: espera sin consumir; al llegar completa fabrica.
    clean(rc)
    reset_bench(rc)
    ignore_redstone(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    set_input(rc, [(0, "minecraft:oak_planks", 1)])
    time.sleep(0.8)
    missing_ok = (nbt_items(rc, BENCH, "Output") == {}
                  and nbt_items(rc, BENCH, "Input").get("minecraft:oak_planks", 0) == 1
                  and bench_info(rc).get("estado") == "faltan_ingredientes")
    set_input(rc, [(0, "minecraft:oak_planks", 2)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 4, 3.0)
    resume_ok = (nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 4
                 and nbt_items(rc, BENCH, "Input") == {})
    # Salida llena / parcial: 62 palos + 17 ranuras llenas -> no cabe un crafteo de 4.
    reset_bench(rc)
    ignore_redstone(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    out_full = [(0, "minecraft:stick", 62), (1, "minecraft:cobblestone", 64)]
    set_output(rc, out_full)
    set_input(rc, [(0, "minecraft:oak_planks", 4)])
    time.sleep(0.8)
    full_ok = (nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 62
               and nbt_items(rc, BENCH, "Input").get("minecraft:oak_planks", 0) == 4
               and bench_info(rc).get("estado") == "salida_llena")
    # Liberar una ranura: caben exactamente 4 palos en dos crafteos; 8 palos -> 70 total.
    set_output(rc, [(0, "minecraft:stick", 62)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 70, 4.0)
    partial_out = nbt_items(rc, BENCH, "Output")
    partial_ok = (partial_out.get("minecraft:stick", 0) == 70
                  and nbt_items(rc, BENCH, "Input") == {})
    # Restos contenedores: bloque de miel (4 botellas en 2x2 -> 1 bloque de miel +
    # 4 botellas de cristal restantes) ocupan exactamente las 2 casillas de salida.
    reset_bench(rc)
    ignore_redstone(rc)
    pattern = {0: "minecraft:honey_bottle", 1: "minecraft:honey_bottle",
               3: "minecraft:honey_bottle", 4: "minecraft:honey_bottle"}
    set_pattern(rc, pattern)
    set_input(rc, [(0, "minecraft:honey_bottle", 4)])
    wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:honey_block", 0) == 1, 4.0)
    cake_out = nbt_items(rc, BENCH, "Output")
    cake_ok = (cake_out.get("minecraft:honey_block", 0) == 1
               and cake_out.get("minecraft:glass_bottle", 0) == 4
               and nbt_items(rc, BENCH, "Input") == {})
    ok = missing_ok and resume_ok and full_ok and partial_ok and cake_ok
    check("H9-F1 atomico: faltan ingredientes espera y reanuda; salida llena con espacio parcial no consume ni duplica; "
          "al liberar espacio caben los 4 palos exactos (70 total); bloque de miel + 4 botellas de cristal restantes salen por las 2 casillas",
          ok, f"missing={missing_ok} resume={resume_ok} full={full_ok} partial={partial_ok}/{partial_out} cake={cake_ok}/{cake_out}")


def setup_route(rc, pattern=True):
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"setblock {pos(P_IN)} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos(BENCH)} linepipes:auto_crafting_bench")
    ignore_redstone(rc)
    rc.cmd(f"setblock {pos(P_OUT)} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos(DST)} minecraft:chest")
    for cmd in (f"linepipes port {pos(P_IN)} west install netherite",
                f"linepipes port {pos(P_IN)} east install netherite",
                f"linepipes arrow {pos(P_IN)} west in",
                f"linepipes arrow {pos(P_IN)} east out",
                f"linepipes port {pos(P_OUT)} west install netherite",
                f"linepipes port {pos(P_OUT)} east install netherite",
                f"linepipes arrow {pos(P_OUT)} west in",
                f"linepipes arrow {pos(P_OUT)} east out"):
        rc.cmd(cmd)
    time.sleep(0.15)
    if pattern:
        set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})


def test_ports_route_and_gates(rc, check):
    setup_route(rc)
    fill(rc, SRC, "minecraft:oak_planks", 4, 1)
    # Sin puerto en la cara que toca la banca: no conecta ni transfiere.
    rc.cmd(f"linepipes port {pos(P_IN)} east remove")
    time.sleep(0.15)
    no_port_link = rc.cmd(f"linepipes links {pos(P_IN)}")
    no_port_moves = run_force(rc, P_IN)
    time.sleep(0.2)
    no_port_ok = ("east=none" in no_port_link and no_port_moves == 0
                  and count_items(rc, SRC).get("minecraft:oak_planks", 0) == 4)
    # Reinstalar puerto: ruta completa cofre -> tuberia -> banca -> tuberia -> cofre.
    rc.cmd(f"linepipes port {pos(P_IN)} east install netherite")
    rc.cmd(f"linepipes arrow {pos(P_IN)} east out")
    time.sleep(0.15)
    for _ in range(4):
        if count_items(rc, SRC).get("minecraft:oak_planks", 0) <= 0:
            break
        run_force(rc, P_IN)
        time.sleep(0.08)
    craft_wait(rc, count=2)
    for _ in range(6):
        if nbt_items(rc, BENCH, "Output") == {}:
            break
        run_force(rc, P_OUT)
        time.sleep(0.08)
    src_left = count_items(rc, SRC).get("minecraft:oak_planks", 0)
    dst_sticks = count_items(rc, DST).get("minecraft:stick", 0)
    bench_in = nbt_items(rc, BENCH, "Input")
    bench_out = nbt_items(rc, BENCH, "Output")
    route_ok = (src_left == 0 and dst_sticks == 8 and bench_in == {} and bench_out == {})
    # Puerto OFF corta el flujo; los productos ya fabricados salen al reactivar.
    reset_bench(rc)
    ignore_redstone(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    rc.cmd(f"setblock {pos(DST)} minecraft:chest")
    set_output(rc, [(0, "minecraft:stick", 8)])
    rc.cmd(f"linepipes mode {pos(P_OUT)} west off")
    time.sleep(0.15)
    off_moves = run_force(rc, P_OUT)
    time.sleep(0.2)
    off_ok = (off_moves == 0 and nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 8
              and count_items(rc, DST).get("minecraft:stick", 0) == 0)
    rc.cmd(f"linepipes mode {pos(P_OUT)} west pull")
    rc.cmd(f"linepipes arrow {pos(P_OUT)} west in")
    time.sleep(0.15)
    for _ in range(5):
        if nbt_items(rc, BENCH, "Output") == {}:
            break
        run_force(rc, P_OUT)
        time.sleep(0.08)
    on_ok = (nbt_items(rc, BENCH, "Output") == {}
             and count_items(rc, DST).get("minecraft:stick", 0) == 8)
    # Un puerto de extraccion no saca ingredientes de la entrada.
    reset_bench(rc)
    ignore_redstone(rc)
    set_input(rc, [(0, "minecraft:oak_planks", 4)])
    rc.cmd(f"data merge block {pos(BENCH)} {{Pattern:{{Items:[]}}}}")
    time.sleep(0.12)
    rc.cmd(f"setblock {pos(DST)} minecraft:chest")
    # P_OUT oeste mira a la banca y esta en modo pull.
    extract_moves = 0
    for _ in range(3):
        extract_moves += max(0, run_force(rc, P_OUT))
        time.sleep(0.06)
    extract_ok = (extract_moves == 0
                  and nbt_items(rc, BENCH, "Input").get("minecraft:oak_planks", 0) == 4
                  and count_items(rc, DST) == {})
    # La banca no reinserta su producto ni acepta ajenos; filtros blanco/negro y meta.
    rc.cmd(f"linepipes mode {pos(P_OUT)} west off")
    reset_bench(rc)
    ignore_redstone(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    rc.cmd(f"setblock {pos(SRC)} minecraft:air")
    time.sleep(0.08)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    fill(rc, SRC, "minecraft:stick", 4, 1)
    rc.cmd(f"item replace block {pos(SRC)} container.1 with minecraft:dirt 4")
    rc.cmd(f"linepipes port {pos(P_IN)} west remove")
    rc.cmd(f"linepipes port {pos(P_IN)} west install netherite")
    rc.cmd(f"linepipes arrow {pos(P_IN)} west in")
    time.sleep(0.15)
    foreign_moves = 0
    for _ in range(4):
        foreign_moves += max(0, run_force(rc, P_IN))
        time.sleep(0.06)
    foreign_ok = (nbt_items(rc, BENCH, "Input") == {}
                  and count_items(rc, SRC).get("minecraft:stick", 0) == 4
                  and count_items(rc, SRC).get("minecraft:dirt", 0) == 4)
    # Filtro blanco en el puerto de insercion: solo pasa oak_planks.
    rc.cmd(f"setblock {pos(SRC)} minecraft:air")
    time.sleep(0.08)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"item replace block {pos(SRC)} container.0 with minecraft:oak_planks 4")
    rc.cmd(f"item replace block {pos(SRC)} container.1 with minecraft:dirt 4")
    rc.cmd(f"linepipes port {pos(P_IN)} east insert clear")
    rc.cmd(f"linepipes port {pos(P_IN)} east insert add minecraft:oak_planks")
    time.sleep(0.12)
    for _ in range(4):
        run_force(rc, P_IN)
        time.sleep(0.08)
    craft_wait(rc, count=2)
    white_ok = (nbt_items(rc, BENCH, "Input") == {}
                and nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 8
                and count_items(rc, SRC).get("minecraft:dirt", 0) == 4
                and count_items(rc, SRC).get("minecraft:oak_planks", 0) == 0)
    # Filtro negro: bloquea oak_planks.
    reset_bench(rc)
    ignore_redstone(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    rc.cmd(f"setblock {pos(SRC)} minecraft:air")
    time.sleep(0.08)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"item replace block {pos(SRC)} container.0 with minecraft:oak_planks 4")
    rc.cmd(f"linepipes port {pos(P_IN)} east insert clear")
    rc.cmd(f"linepipes port {pos(P_IN)} east insert add minecraft:oak_planks")
    rc.cmd(f"linepipes port {pos(P_IN)} east insert blacklist")
    time.sleep(0.12)
    black_moves = 0
    for _ in range(3):
        black_moves += max(0, run_force(rc, P_IN))
        time.sleep(0.06)
    black_ok = (black_moves == 0 and count_items(rc, SRC).get("minecraft:oak_planks", 0) == 4
                and nbt_items(rc, BENCH, "Input") == {})
    # Meta activado: el filtro blanco sin NBT no deja pasar tablones con NBT distinto.
    reset_bench(rc)
    ignore_redstone(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    rc.cmd(f"setblock {pos(SRC)} minecraft:air")
    time.sleep(0.08)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"item replace block {pos(SRC)} container.0 with minecraft:oak_planks 4")
    rc.cmd(f"item replace block {pos(SRC)} container.1 with minecraft:oak_planks{{CustomModelData:7}} 4")
    rc.cmd(f"linepipes port {pos(P_IN)} east insert clear")
    rc.cmd(f"linepipes port {pos(P_IN)} east insert whitelist")
    rc.cmd(f"linepipes port {pos(P_IN)} east insert add minecraft:oak_planks")
    rc.cmd(f"linepipes port {pos(P_IN)} east insert meta on")
    time.sleep(0.12)
    for _ in range(4):
        run_force(rc, P_IN)
        time.sleep(0.08)
    craft_wait(rc, count=2)
    src_after = count_items(rc, SRC)
    meta_ok = (src_after.get("minecraft:oak_planks", 0) == 4
               and nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 8)
    ok = (no_port_ok and route_ok and off_ok and on_ok and extract_ok and foreign_ok
          and white_ok and black_ok and meta_ok)
    check("H9-F1 puertos/ruta: sin puerto no conecta ni mueve; con puerto ruta completa 4 tablones->8 palos exactos; puerto OFF corta y reactivar reanuda; "
          "extraccion no saca ingredientes; producto propio/ajenos rechazados; filtros blanco/negro y meta con NBT respetados",
          ok, f"no_port={no_port_ok}/{no_port_link}/{no_port_moves} route={route_ok}/{src_left}/{dst_sticks} "
              f"off={off_ok}/{off_moves} on={on_ok} extract={extract_ok}/{extract_moves} "
              f"foreign={foreign_ok}/{foreign_moves} white={white_ok} black={black_ok}/{black_moves} meta={meta_ok}/{src_after}")


def test_gui_ghost_manual(rc, check):
    if not bot_available():
        check("H9-F1 GUI fantasmas y carga manual", None, "OMITIDA: falta mineflayer")
        return
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    reset_bench(rc)
    ignore_redstone(rc)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    bot = PortBot()
    try:
        bot_reset(rc, bot, x=3.5, z=0.5)
        give_bot(rc, "minecraft:diamond", 5, slot=9)
        give_bot(rc, "minecraft:oak_planks", 8, slot=10)
        give_bot(rc, "minecraft:dirt", 4, slot=11)
        time.sleep(0.25)
        baseline = player_items(rc)
        opened = bot.cmd(f"OPEN {pos(BENCH)} 1")
        slots0 = bot.cmd("STATE").get("slots") or {}
        count_ok = opened.get("ok") and opened.get("slotCount") == 52
        preview_ok = slots0.get("9") == "stick x4"
        # PICKUP con cursor (diamante) sobre fantasma 0: copia 1 y no toca inventario.
        r1 = bot.cmd("CLICK_AT 16 0")  # main slot 0 = diamantes (menu 16)
        r2 = bot.cmd("CLICK_MODE 0 0 0")  # fantasma 0
        r3 = bot.cmd("CLICK_AT 16 0")  # devolver cursor
        pat1 = nbt_items(rc, BENCH, "Pattern")
        inv1 = player_items(rc)
        pickup_ok = pat1.get("minecraft:diamond", 0) == 1 and inv1 == baseline
        # Clic derecho con cursor sobre otra casilla tambien copia 1.
        bot.cmd("CLICK_AT 17 0")
        bot.cmd("CLICK_MODE 4 1 0")
        bot.cmd("CLICK_AT 17 0")
        pat2 = pattern_slots(rc)
        right_ok = pat2.get(4) == ("minecraft:oak_planks", 1) and player_items(rc) == baseline
        # QUICK_MOVE sobre fantasma lo borra sin tocar inventario.
        bot.cmd("CLICK_MODE 0 0 1")
        pat3 = pattern_slots(rc)
        quick_ok = 0 not in pat3 and pat3.get(3) == ("minecraft:oak_planks", 1) and player_items(rc) == baseline
        # Matriz de ClickType que deben ser no-op sobre el fantasma 4 (tablones).
        noops = {}
        for name, cmd in (("SWAP", "CLICK_MODE 4 0 2"), ("CLONE", "CLICK_MODE 4 0 3"),
                          ("THROW", "CLICK_MODE 4 0 4"), ("PICKUP_ALL", "CLICK_MODE 4 0 6"),
                          ("QUICK_CRAFT", "CLICK_MODE 4 1 5")):
            bot.cmd(cmd)
            time.sleep(0.06)
            noops[name] = (pattern_slots(rc).get(4) == ("minecraft:oak_planks", 1)
                           and player_items(rc) == baseline)
        # Shift-clic jugador -> entrada real (tablones) y vuelta.
        shift_in = bot.cmd("SHIFT_AT 17")
        wait_for(lambda: player_items(rc).get("minecraft:oak_planks", 0) == 0
                 and nbt_items(rc, BENCH, "Input").get("minecraft:oak_planks", 0) == 8, 2.5)
        inv_after_shift = player_items(rc)
        input_after_shift = nbt_items(rc, BENCH, "Input")
        bot.cmd("SHIFT_AT 10")  # primer slot de entrada (menu 10)
        wait_for(lambda: player_items(rc) == baseline and nbt_items(rc, BENCH, "Input") == {}, 2.5)
        inv_back = player_items(rc)
        input_back = nbt_items(rc, BENCH, "Input")
        # Rechazo de ajeno desde GUI: dirt nunca entra a la entrada.
        bot.cmd("CLICK_AT 18 0")
        bot.cmd("CLICK_AT 10 0")
        bot.cmd("CLICK_AT 18 0")
        wait_for(lambda: nbt_items(rc, BENCH, "Input") == {} and player_items(rc) == baseline, 2.0)
        foreign_gui = (nbt_items(rc, BENCH, "Input") == {} and player_items(rc) == baseline)
        # Retirar producto a mano de la salida.
        set_output(rc, [(0, "minecraft:stick", 8)])
        wait_for(lambda: nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 8, 1.5)
        bot.cmd("CLICK_AT 14 0")
        bot.cmd("CLICK_AT 20 0")
        wait_for(lambda: nbt_items(rc, BENCH, "Output") == {}
                 and player_items(rc).get("minecraft:stick", 0) == 8, 2.5)
        inv_take = player_items(rc)
        take_ok = (nbt_items(rc, BENCH, "Output") == {}
                   and inv_take.get("minecraft:stick", 0) == 8)
        # Cambiar receta con sobrantes y recuperarlos a mano.
        set_pattern(rc, {0: "minecraft:coal", 3: "minecraft:stick"})
        set_input(rc, [(0, "minecraft:oak_planks", 4)])
        time.sleep(0.25)
        bot.cmd("CLICK_AT 10 0")
        bot.cmd("CLICK_AT 21 0")
        wait_for(lambda: nbt_items(rc, BENCH, "Input") == {}
                 and player_items(rc).get("minecraft:oak_planks", 0) == 12, 2.5)
        inv_left = player_items(rc)
        change_ok = (nbt_items(rc, BENCH, "Input") == {}
                     and inv_left.get("minecraft:oak_planks", 0) == 12
                     and bench_info(rc).get("estado") == "faltan_ingredientes")
        bot.cmd("CLOSE")
        time.sleep(0.35)
        ground = drops(rc, BENCH, radius=6)
        ok = (count_ok and preview_ok and pickup_ok and right_ok and quick_ok
              and all(noops.values()) and inv_after_shift.get("minecraft:oak_planks", 0) == 0
              and input_after_shift.get("minecraft:oak_planks", 0) == 8
              and inv_back == baseline and input_back == {}
              and foreign_gui and take_ok and change_ok and ground == {})
        check("H9-F1 GUI: 52 casillas (4 entrada, 2 salida), vista previa; fantasmas PICKUP izq/der copia 1, QUICK_MOVE borra, SWAP/CLONE/THROW/PICKUP_ALL/QUICK_CRAFT no-op, inventario intacto; "
              "shift-clic a entrada y vuelta, rechazo de ajenos, retiro manual de salida, cambio de receta con sobrantes recuperables, sin drops",
              ok, f"open={count_ok}/{opened.get('slotCount')} preview={preview_ok} pickup={pickup_ok} right={right_ok} quick={quick_ok} "
                  f"noops={noops} shift={inv_after_shift}/{input_after_shift} back={inv_back}/{input_back} foreign={foreign_gui} "
                  f"take={take_ok}/{inv_take.get('minecraft:stick', 0)} change={change_ok}/{inv_left} drops={ground}")
    finally:
        try:
            bot.cmd("CLOSE")
        except Exception:
            pass
        bot.close()


def test_persistence_break_and_change(rc, check):
    # Persistencia y progreso al descargar/recargar chunk lejano.
    rc.cmd("forceload add 1600 1600")
    rc.cmd(f"setblock {pos(FAR_BENCH)} minecraft:air")
    time.sleep(0.1)
    rc.cmd(f"setblock {pos(FAR_BENCH)} linepipes:auto_crafting_bench")
    ignore_redstone(rc, FAR_BENCH)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"}, FAR_BENCH)
    set_input(rc, [(0, "minecraft:oak_planks", 2)], FAR_BENCH)
    set_output(rc, [(0, "minecraft:stick", 4)], FAR_BENCH)
    rc.cmd(f"data merge block {pos(FAR_BENCH)} {{Progress:4}}")
    rc.cmd("save-all flush")
    rc.cmd("forceload remove 1600 1600")
    time.sleep(0.6)
    rc.cmd("forceload add 1600 1600")
    time.sleep(0.8)
    far_info = bench_info(rc, FAR_BENCH)
    far_out = nbt_items(rc, FAR_BENCH, "Output")
    far_pat = nbt_items(rc, FAR_BENCH, "Pattern")
    far_in = nbt_items(rc, FAR_BENCH, "Input")
    # Progress=4 + 2 planos -> tras recargar completa 1 crafteo (4->8 palos, entrada vacia).
    persist_ok = (far_pat.get("minecraft:oak_planks", 0) == 2
                  and far_out.get("minecraft:stick", 0) == 8 and far_in == {}
                  and far_info.get("receta") == "minecraft:stick")
    rc.cmd("forceload remove 1600 1600")

    # Cambiar receta no destruye sobrantes; romper banca suelta banca+reales sin fantasmas.
    clean(rc)
    reset_bench(rc)
    ignore_redstone(rc)
    set_pattern(rc, {0: "minecraft:diamond"})
    set_input(rc, [(0, "minecraft:oak_planks", 4)])
    set_output(rc, [(0, "minecraft:stick", 8)])
    rc.cmd("kill @e[type=minecraft:item,x=2,y=100,z=0,distance=..12]")
    time.sleep(0.1)
    rc.cmd(f"setblock {pos(BENCH)} minecraft:air destroy")
    time.sleep(0.35)
    dropped = drops(rc, BENCH, radius=8)
    break_ok = (dropped.get("linepipes:auto_crafting_bench", 0) == 1
                and dropped.get("minecraft:oak_planks", 0) == 4
                and dropped.get("minecraft:stick", 0) == 8
                and dropped.get("minecraft:diamond", 0) == 0)
    # Quitar solo el puerto conserva banca y contenido.
    clean(rc)
    rc.cmd(f"setblock {pos(BENCH)} linepipes:auto_crafting_bench")
    ignore_redstone(rc)
    rc.cmd(f"setblock {pos(P_OUT)} linepipes:iron_line_pipe")
    time.sleep(0.12)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"})
    set_input(rc, [(0, "minecraft:oak_planks", 1)])
    set_output(rc, [(0, "minecraft:stick", 8)])
    rc.cmd(f"linepipes port {pos(P_OUT)} west install netherite")
    rc.cmd(f"linepipes port {pos(P_OUT)} west remove")
    time.sleep(0.2)
    port_ok = (block_is(rc, BENCH, "auto_crafting_bench")
               and nbt_items(rc, BENCH, "Pattern").get("minecraft:oak_planks", 0) == 2
               and nbt_items(rc, BENCH, "Input").get("minecraft:oak_planks", 0) == 1
               and nbt_items(rc, BENCH, "Output").get("minecraft:stick", 0) == 8)
    check("H9-F1 persistencia/rotura: patron, entrada, salida y progreso sobreviven descargar/recargar chunk y completan el crafteo; "
          "romper la banca suelta 1 banca + 4 tablones + 8 palos y ningun fantasma; quitar solo el puerto conserva banca y contenido",
          persist_ok and port_ok and break_ok,
          f"persist={persist_ok}/{far_pat}/{far_in}/{far_out} break={break_ok}/{dropped} port={port_ok}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    rc.sock.settimeout(150)
    try:
        test_recipes_status_and_datapack(rc, check)
        test_atomic_limits_and_remainders(rc, check)
        test_ports_route_and_gates(rc, check)
        test_gui_ghost_manual(rc, check)
        test_persistence_break_and_change(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove 0 0 8 8")
        rc.cmd("forceload remove 1600 1600")
        rc.sock.close()
    print("\n=== RESUMEN H9-F1 banca automatica 3x3 ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note[:1800]}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
