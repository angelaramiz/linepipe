"""H10-F7: puerto controlador de recetas.

Cubre:
- Estatico: RecipeControllerBlock/Entity/Item, deteccion de banca automatica
  (crafteo), horno/alto horno/ahumador (smelting/blasting/smoking),
  cortapiedras (stonecutting), herreria (smithing), RecipeType de otros mods
  (ForgeRegistries.RECIPE_TYPES + tipo manual) y modo personalizado; casillas
  reales del horno con caras input=UP, fuel=lado, output=DOWN; recursos,
  blockstate de 6 caras, receta, loot, idiomas y check_models.py en verde.
- Integracion: deteccion real de cada bloque; el horno expone sus casillas
  reales (leer raw_iron/coal/iron_ingot puestos en el horno); banca expone
  4 entradas, 2 salidas, patron 3x3 y resultado; bloque desconocido (barril)
  cae a modo personalizado; tipo manual de otro mod pasa a modo other y se
  limpia; colocacion con el item sobre una cara de horno con bot mineflayer
  (facing al horno, gasta 1); controlador sin maquina queda invalid.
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

from check_models import decode_png
from test_linepipes import Rcon
from test_v050 import (BOT_NAME, PortBot, bot_available, bot_reset, clean, give_bot,
                       player_items, pos)
from test_h9f1 import set_pattern

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
DATA = os.path.join(ROOT, "src", "main", "resources", "data", "linepipes")
LANG_DIR = os.path.join(ASSETS, "lang")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def controller_info(rc, p):
    return rc.cmd(f"linepipes controller {pos(p)} info")


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    reply = rc.cmd(f"execute if block {pos(p)} {block}{suffix}").lower()
    return "passed" in reply and "failed" not in reply


def static_checks(check):
    problems = []
    be = read("RecipeControllerBlockEntity.java")
    for needle in ("AutoCraftingBenchBlockEntity", "AbstractFurnaceBlock", "BlastFurnaceBlock",
                   "SmokerBlock", "StonecutterBlock", "SmithingTableBlock",
                   "ForgeRegistries.RECIPE_TYPES", "minecraft:smelting", "minecraft:blasting",
                   "minecraft:smoking", "minecraft:stonecutting", "minecraft:smithing",
                   "minecraft:crafting", "linepipes:custom", "Mode.CUSTOM", "Mode.INVALID",
                   "Direction.UP", "Direction.DOWN", "Direction.NORTH",
                   "ControllerSlot.Role.INPUT", "ControllerSlot.Role.FUEL",
                   "ControllerSlot.Role.OUTPUT", "pattern()", "previewResult()",
                   "saveAdditional", "load(CompoundTag"):
        if needle not in be:
            problems.append(f"RecipeControllerBlockEntity sin {needle}")
    block = read("RecipeControllerBlock.java")
    for needle in ("FACING", "getStateForPlacement", "neighborChanged", "refreshDetection()"):
        if needle not in block:
            problems.append(f"RecipeControllerBlock sin {needle}")
    item = read("RecipeControllerItem.java")
    for needle in ("extends BlockItem", "isMachineCandidate", "clickedFace.getOpposite()",
                   "getAbilities().instabuild", "refreshDetection()"):
        if needle not in item:
            problems.append(f"RecipeControllerItem sin {needle}")
    slot = read("ControllerSlot.java")
    for needle in ("enum Role", "INPUT", "FUEL", "OUTPUT", "CUSTOM", "machineSide", "handlerSlot"):
        if needle not in slot:
            problems.append(f"ControllerSlot sin {needle}")
    cmd = read("LinePipesCommand.java")
    for needle in ('literal("controller")', "controllerInfo", "controllerSetType", "controllerClearType"):
        if needle not in cmd:
            problems.append(f"Command sin {needle}")
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=180)
    if result.returncode != 0 or "OK:" not in (result.stdout or ""):
        problems.append("check_models fallo: " + (result.stdout or result.stderr)[-160:])
    check("H10-F7 estatico: deteccion de banca/horno/alto horno/ahumador/cortapiedras/herreria/otros mods/custom, caras y casillas reales, item, comando y check_models OK",
          not problems, "; ".join(problems[:8]))

    asset_problems = []
    for name in ("recipe_controller_top", "recipe_controller_side", "recipe_controller_front"):
        path = os.path.join(ASSETS, "textures", "block", name + ".png")
        if not os.path.isfile(path):
            asset_problems.append(f"falta textura {name}")
        else:
            try:
                w, h, _ = decode_png(path)
                if (w, h) != (16, 16):
                    asset_problems.append(f"{name} mide {w}x{h}")
            except Exception as exc:
                asset_problems.append(f"{name} invalido: {exc}")
    model = os.path.join(ASSETS, "models", "h10", "recipe_controller.json")
    if not os.path.isfile(model) or "minecraft:block/cube" != json.load(open(model, encoding="utf-8")).get("parent"):
        asset_problems.append("modelo h10/recipe_controller.json ausente o inesperado")
    state_path = os.path.join(ASSETS, "blockstates", "recipe_controller.json")
    state = json.load(open(state_path, encoding="utf-8")) if os.path.isfile(state_path) else {}
    if len(state.get("variants", {})) != 6:
        asset_problems.append("blockstate recipe_controller sin 6 variantes de facing")
    if not os.path.isfile(os.path.join(ASSETS, "models", "item", "recipe_controller.json")):
        asset_problems.append("falta modelo item recipe_controller")
    recipe = os.path.join(DATA, "recipes", "recipe_controller.json")
    if not os.path.isfile(recipe) or json.load(open(recipe, encoding="utf-8")).get("result", {}).get("item") != "linepipes:recipe_controller":
        asset_problems.append("receta recipe_controller ausente o inesperada")
    if not os.path.isfile(os.path.join(DATA, "loot_tables", "blocks", "recipe_controller.json")):
        asset_problems.append("falta loot table recipe_controller")
    langs = {name: json.load(open(os.path.join(LANG_DIR, name + ".json"), encoding="utf-8"))
             for name in ("en_us", "es_es", "es_mx")}
    for key in ("block.linepipes.recipe_controller", "item.linepipes.recipe_controller",
                "linepipes.message.controller_placed"):
        for lang_name, data in langs.items():
            if not data.get(key):
                asset_problems.append(f"{lang_name} sin {key}")
    if langs["es_es"].get("block.linepipes.recipe_controller") == langs["en_us"].get("block.linepipes.recipe_controller"):
        asset_problems.append("recipe_controller sin traducir en es_es")
    check("H10-F7 recursos: 3 texturas 16x16, modelo, blockstate 6 caras, item, receta, loot y traducciones",
          not asset_problems, "; ".join(asset_problems[:8]))


def place_machine(rc, machine, ctrl, machine_block, ctrl_facing="west"):
    rc.cmd(f"setblock {pos(machine)} {machine_block}")
    rc.cmd(f"setblock {pos(ctrl)} linepipes:recipe_controller[facing={ctrl_facing}]")
    time.sleep(0.2)


def test_detection_all_vanilla(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 24 104 24 minecraft:air")
    # Horno real con sus 3 casillas por cara: entrada arriba, combustible al lado, salida abajo.
    furnace, ctrl = (10, 100, 10), (11, 100, 10)
    place_machine(rc, furnace, ctrl, "minecraft:furnace")
    info = controller_info(rc, ctrl)
    rc.cmd(f"item replace block {pos(furnace)} container.0 with minecraft:raw_iron 1")
    rc.cmd(f"item replace block {pos(furnace)} container.1 with minecraft:diamond 1")
    rc.cmd(f"item replace block {pos(furnace)} container.2 with minecraft:iron_ingot 1")
    time.sleep(0.15)
    info_items = controller_info(rc, ctrl)
    furnace_ok = ("mode=furnace" in info and "block=minecraft:furnace" in info
                  and "recipeType=minecraft:smelting" in info
                  and "role=input face=up handlerSlot=0" in info
                  and "role=fuel face=north handlerSlot=0" in info
                  and "role=output face=down handlerSlot=0" in info
                  and "item=minecraft:raw_iron x1" in info_items
                  and "item=minecraft:diamond x1" in info_items
                  and "item=minecraft:iron_ingot x1" in info_items)
    check("H10-F7 horno: detecta bloque y smelting, expone casillas reales (entrada UP, combustible lado, salida DOWN) con sus items",
          furnace_ok, f"info={info[:360]} items={info_items[:420]}")

    # Alto horno / ahumador.
    blast, ctrl_b = (10, 100, 13), (11, 100, 13)
    smoke, ctrl_s = (10, 100, 16), (11, 100, 16)
    place_machine(rc, blast, ctrl_b, "minecraft:blast_furnace")
    place_machine(rc, smoke, ctrl_s, "minecraft:smoker")
    b_info = controller_info(rc, ctrl_b)
    s_info = controller_info(rc, ctrl_s)
    check("H10-F7 alto horno detecta blasting y ahumador detecta smoking",
          "mode=furnace" in b_info and "recipeType=minecraft:blasting" in b_info
          and "mode=furnace" in s_info and "recipeType=minecraft:smoking" in s_info,
          f"blast={b_info[:180]} smoker={s_info[:180]}")

    # Cortapiedras y herreria.
    stone, ctrl_st = (10, 100, 19), (11, 100, 19)
    smith, ctrl_sm = (10, 100, 21), (11, 100, 21)
    place_machine(rc, stone, ctrl_st, "minecraft:stonecutter")
    place_machine(rc, smith, ctrl_sm, "minecraft:smithing_table")
    st_info = controller_info(rc, ctrl_st)
    sm_info = controller_info(rc, ctrl_sm)
    check("H10-F7 cortapiedras detecta stonecutting y mesa de herreria detecta smithing (modo con casillas virtuales)",
          "mode=stonecutter" in st_info and "recipeType=minecraft:stonecutting" in st_info
          and "mode=smithing" in sm_info and "recipeType=minecraft:smithing" in sm_info,
          f"stone={st_info[:180]} smith={sm_info[:180]}")


def test_bench_and_custom_other(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 24 104 24 minecraft:air")
    bench, ctrl = (10, 100, 10), (11, 100, 10)
    place_machine(rc, bench, ctrl, "linepipes:auto_crafting_bench")
    set_pattern(rc, {0: "minecraft:oak_planks", 1: "minecraft:oak_planks",
                     3: "minecraft:oak_planks", 4: "minecraft:oak_planks"}, p=bench)
    time.sleep(1.3)
    info = controller_info(rc, ctrl)
    bench_ok = ("mode=bench" in info and "recipeType=minecraft:crafting" in info
                and info.count("role=input") == 4 and info.count("role=output") == 2
                and "pattern=minecraft:oak_planks,minecraft:oak_planks,-,minecraft:oak_planks,minecraft:oak_planks,-,-,-,-"
                in info and "result=minecraft:crafting_table x1" in info)
    check("H10-F7 banca automatica: modo bench, receta crafting, 4 entradas, 2 salidas, patron 3x3 y resultado",
          bench_ok, f"counts=in{info.count('role=input')}/out{info.count('role=output')} "
                    f"checks={('mode=bench' in info, 'recipeType=minecraft:crafting' in info, 'pattern=minecraft:oak_planks,minecraft:oak_planks,-,minecraft:oak_planks,minecraft:oak_planks,-,-,-,-' in info, 'result=minecraft:crafting_table x1' in info)} info={info[:700]}")

    # Bloque desconocido (barril) => modo personalizado.
    barrel, ctrl_c = (10, 100, 13), (11, 100, 13)
    place_machine(rc, barrel, ctrl_c, "minecraft:barrel")
    c_info = controller_info(rc, ctrl_c)
    custom_ok = ("mode=custom" in c_info and "recipeType=linepipes:custom" in c_info
                 and c_info.count("role=input") == 3 and c_info.count("role=output") == 1)
    check("H10-F7 bloque no reconocido cae a modo personalizado con casillas custom",
          custom_ok, f"info={c_info[:400]}")

    # Tipo manual de otro mod => modo other; limpiar vuelve a custom.
    rc.cmd(f"linepipes controller {pos(ctrl_c)} settype farmersdelight:cooking")
    time.sleep(0.15)
    o_info = controller_info(rc, ctrl_c)
    rc.cmd(f"linepipes controller {pos(ctrl_c)} cleartype")
    time.sleep(0.15)
    back_info = controller_info(rc, ctrl_c)
    other_ok = ("mode=other" in o_info and "recipeType=farmersdelight:cooking" in o_info
                and "mode=custom" in back_info)
    check("H10-F7 RecipeType de otro mod por tipo manual pasa a modo other y al limpiar vuelve a custom",
          other_ok, f"other={o_info[:260]} back={back_info[:200]}")

    # Controlador sin maquina delante => invalid; con type manual explicito aun puede ser other.
    rc.cmd("setblock 10 100 20 minecraft:air")
    rc.cmd("setblock 11 100 20 linepipes:recipe_controller[facing=west]")
    time.sleep(0.2)
    inv_info = controller_info(rc, (11, 100, 20))
    check("H10-F7 controlador sin maquina delante queda invalido",
          "mode=invalid" in inv_info, f"info={inv_info[:200]}")


def test_controller_item_bot(rc, check):
    if not bot_available():
        check("H10-F7 bot mineflayer disponible para colocar el controlador con el item", False, "sin bot")
        return
    clean(rc)
    rc.cmd("forceload add 0 0 16 16")
    rc.cmd("fill 0 99 0 10 104 10 minecraft:air")
    furnace = (1, 100, 0)
    ctrl = (2, 100, 0)
    rc.cmd(f"setblock {pos(furnace)} minecraft:furnace")
    time.sleep(0.1)
    bot = PortBot()
    try:
        bot_reset(rc, bot, x=3.5, z=2.5)
        give_bot(rc, "linepipes:recipe_controller", 2, slot=8)
        time.sleep(0.2)
        bot.cmd("HAND 8")
        used = bot.cmd(f"REMOVE {pos(furnace)} 5")  # sneak-use on EAST face of furnace
        time.sleep(0.3)
        placed = block_is(rc, ctrl, "linepipes:recipe_controller", "facing=west")
        inv = player_items(rc)
        info = controller_info(rc, ctrl)
        check("H10-F7 colocar el item sobre una cara del horno pega el controlador con facing al horno y gasta 1 item",
              placed and inv.get("linepipes:recipe_controller", 0) == 1
              and "mode=furnace" in info and "recipeType=minecraft:smelting" in info,
              f"placed={placed} inv={inv} used={used} info={info[:220]}")
    finally:
        bot.close()


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, bool(ok)))
        print(("[OK] " if ok else "[FALLO] ") + name + (f" :: {note}" if (note and not ok) else ""), flush=True)

    static_checks(check)
    test_detection_all_vanilla(rc, check)
    test_bench_and_custom_other(rc, check)
    test_controller_item_bot(rc, check)
    ok = sum(1 for _, passed in results if passed)
    print(f"Total: {ok}/{len(results)} comprobaciones OK, {len(results) - ok} fallidas")
    rc.cmd("forceload remove 0 0 32 32")
    rc.sock.close()
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
