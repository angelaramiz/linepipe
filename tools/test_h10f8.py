"""H10-F8: tuberia autocrafter en 4 tiers.

Cubre:
- Estatico: AutoCrafterTier (Cobre 1 receta/1 item ciclo; Hierro 3/4; Oro 6/16;
  Netherita 9/32), bloque orientado (ATRAS controlador obligatorio en
  getStateForPlacement, FRENTE=FACING, 4 laterales configurables), BE con
  lados OFF/INPUT/OUTPUT/BOTH, buffers de 9, recetas limitadas por tier, NBT;
  renderer de icono en nucleo de vidrio; GUI adaptativa (3x3, horno, custom);
  recursos 16x16 propios (glass, frame/front/back por tier), modelos cutout en
  models/h10, blockstates 8 variantes por tier, recetas, loot, tags, idiomas y
  check_models.py en verde.
- Integracion: info de tiers/limites; rechazo de receta fuera del limite;
  lados configurables y rechazo en frente/atras; entrada por lateral con tolva
  real; configuracion de receta con horno (auto-resuelta raw_iron+coal),
  sincronizacion con banca (4 tablones -> mesa de trabajo) y modo custom;
  colocacion con el item sobre el controlador con bot; GUI real con bot.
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


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    reply = rc.cmd(f"execute if block {pos(p)} {block}{suffix}").lower()
    return "passed" in reply and "failed" not in reply


def auto_info(rc, p):
    return rc.cmd(f"linepipes autocrafter {pos(p)} info")


def static_checks(check):
    problems = []
    tier = read("AutoCrafterTier.java")
    for needle in ('COPPER("copper", 1, 1, 1, 1)', 'IRON("iron", 4, 2, 3, 3)',
                   'GOLD("gold", 16, 3, 6, 4)', 'NETHERITE("netherite", 32, 4, 9, 4)',
                   "recipeLimit()", "throughputPerCycle()"):
        if needle not in tier:
            problems.append(f"AutoCrafterTier sin {needle}")
    block = read("AutoCrafterPipeBlock.java")
    for needle in ("FACING", "ACTIVE", "RecipeControllerBlock", "getStateForPlacement",
                   "getTicker", "state.getValue(ACTIVE)", "be.dropContents", "openScreen"):
        if needle not in block:
            problems.append(f"AutoCrafterPipeBlock sin {needle}")
    be = read("AutoCrafterPipeBlockEntity.java")
    for needle in ("SideRole", "INPUT", "OUTPUT", "BOTH", "isLateral", "sideRole",
                   "controllerPos()", "recipeLimit()", "getCapability",
                   "side == facing()", "side == facing().getOpposite()", "frontCap",
                   "insertInput", "extractOutput", 'tag.put("Recipes"', '"SideRoles"',
                   "displayRecipeStack", "sleep", "wake"):
        if needle not in be:
            problems.append(f"AutoCrafterPipeBlockEntity sin {needle}")
    menu = read("AutoCrafterMenu.java")
    for needle in ("Snapshot", "controllerMode", "pattern", "ingredients", "writeSnapshot",
                   "clicked(int slotId", "quickMoveStack(Player player, int index)"):
        if needle not in menu:
            problems.append(f"AutoCrafterMenu sin {needle}")
    screen = read("AutoCrafterScreen.java")
    for needle in ('"bench"', '"furnace"', "pattern_3x3", "furnace_layout", "custom_layout",
                   "renderItem", "statusLine"):
        if needle not in screen:
            problems.append(f"AutoCrafterScreen sin {needle}")
    renderer = read("AutoCrafterRenderer.java")
    for needle in ("BlockEntityRenderer", "displayRecipeStack", "ItemRenderer", "renderStatic"):
        if needle not in renderer:
            problems.append(f"AutoCrafterRenderer sin {needle}")
    cmd = read("LinePipesCommand.java")
    for needle in ('literal("autocrafter")', "autocrafterSide", "autocrafterRecipeSync",
                   "autocrafterRecipeResult", "autocrafterRecipeIngredient", "autocrafterRecipeFuel"):
        if needle not in cmd:
            problems.append(f"Command sin {needle}")
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=180)
    if result.returncode != 0 or "OK:" not in (result.stdout or ""):
        problems.append("check_models fallo: " + (result.stdout or result.stderr)[-160:])
    check("H10-F8 estatico: 4 tiers trafico+recetas, orientacion atras=controlador/frente canal/lados configurables, BE/buffers/NBT, renderer de icono, GUI adaptativa, comando y check_models OK",
          not problems, "; ".join(problems[:8]))

    asset_problems = []
    png_names = ["autocrafter_glass.png"]
    for tier_id in ("copper", "iron", "gold", "netherite"):
        png_names += [f"autocrafter_{tier_id}_frame.png", f"autocrafter_{tier_id}_front.png",
                      f"autocrafter_{tier_id}_back.png"]
    for name in png_names:
        path = os.path.join(ASSETS, "textures", "block", name)
        if not os.path.isfile(path):
            asset_problems.append(f"falta textura {name}")
        else:
            try:
                w, h, _ = decode_png(path)
                if (w, h) != (16, 16):
                    asset_problems.append(f"{name} mide {w}x{h}")
            except Exception as exc:
                asset_problems.append(f"{name} invalido: {exc}")
    for tier_id in ("copper", "iron", "gold", "netherite"):
        model_path = os.path.join(ASSETS, "models", "h10", f"autocrafter_{tier_id}.json")
        if not os.path.isfile(model_path):
            asset_problems.append(f"falta modelo h10/autocrafter_{tier_id}.json")
        else:
            model = json.load(open(model_path, encoding="utf-8"))
            if model.get("render_type") != "minecraft:cutout" or len(model.get("elements", [])) != 15:
                asset_problems.append(f"modelo autocrafter_{tier_id} sin cutout o sin 15 elementos")
            tex = model.get("textures", {})
            if "autocrafter_glass" not in tex.get("glass", "") or "_front" not in tex.get("front", "") \
                    or "_back" not in tex.get("back", ""):
                asset_problems.append(f"texturas del modelo autocrafter_{tier_id} incompletas")
        state_path = os.path.join(ASSETS, "blockstates", f"{tier_id}_autocrafter_pipe.json")
        state = json.load(open(state_path, encoding="utf-8")) if os.path.isfile(state_path) else {}
        if len(state.get("variants", {})) != 8:
            asset_problems.append(f"blockstate {tier_id}_autocrafter_pipe sin 8 variantes")
        if not os.path.isfile(os.path.join(ASSETS, "models", "item", f"{tier_id}_autocrafter_pipe.json")):
            asset_problems.append(f"falta modelo item {tier_id}_autocrafter_pipe")
        recipe = os.path.join(DATA, "recipes", f"{tier_id}_autocrafter_pipe.json")
        if not os.path.isfile(recipe) or json.load(open(recipe, encoding="utf-8")).get("result", {}).get("item") != f"linepipes:{tier_id}_autocrafter_pipe":
            asset_problems.append(f"receta {tier_id}_autocrafter_pipe ausente o inesperada")
        if not os.path.isfile(os.path.join(DATA, "loot_tables", "blocks", f"{tier_id}_autocrafter_pipe.json")):
            asset_problems.append(f"falta loot {tier_id}_autocrafter_pipe")
    langs = {name: json.load(open(os.path.join(LANG_DIR, name + ".json"), encoding="utf-8"))
             for name in ("en_us", "es_es", "es_mx")}
    for key in ("linepipes.autocrafter.title", "linepipes.autocrafter.status.crafting",
                "linepipes.autocrafter.status.missing_ingredient",
                "linepipes.autocrafter.status.no_space_result",
                "linepipes.autocrafter.status.waiting_delivery",
                "linepipes.controller.slot.input", "block.linepipes.iron_autocrafter_pipe"):
        for lang_name, data in langs.items():
            if not data.get(key):
                asset_problems.append(f"{lang_name} sin {key}")
    check("H10-F8 recursos: 13 texturas 16x16 propias, 4 modelos cutout de 15 elementos con vidrio e icono/flechas, 4 blockstates x8, items, recetas, loot y traducciones",
          not asset_problems, "; ".join(asset_problems[:8]))


def setup_line(rc, machine_block, auto_block, y=10, x_off=0):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 24 104 24 minecraft:air")
    machine = (10 + x_off, 100, y)
    controller = (11 + x_off, 100, y)
    auto = (12 + x_off, 100, y)
    rc.cmd(f"setblock {pos(machine)} {machine_block}")
    rc.cmd(f"setblock {pos(controller)} linepipes:recipe_controller[facing=west]")
    rc.cmd(f"setblock {pos(auto)} linepipes:{auto_block}[facing=east,active=false]")
    time.sleep(0.25)
    return machine, controller, auto


def test_tiers_limits_and_sides(rc, check):
    configs = [("copper_autocrafter_pipe", 1, 1), ("iron_autocrafter_pipe", 3, 4),
               ("gold_autocrafter_pipe", 6, 16), ("netherite_autocrafter_pipe", 9, 32)]
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 24 104 24 minecraft:air")
    ok = True
    details = []
    for i, (block_id, limit, throughput) in enumerate(configs):
        z = 10 + i * 3
        machine, controller, auto = (10, 100, z), (11, 100, z), (12, 100, z)
        rc.cmd(f"setblock {pos(machine)} minecraft:furnace")
        rc.cmd(f"setblock {pos(controller)} linepipes:recipe_controller[facing=west]")
        rc.cmd(f"setblock {pos(auto)} linepipes:{block_id}[facing=east,active=false]")
        time.sleep(0.2)
        info = auto_info(rc, auto)
        good = (f"tier={block_id.split('_')[0]}" in info
                and f"throughput={throughput}" in info
                and f"recipes=0/{limit}" in info
                and "controller=furnace:minecraft:smelting" in info
                and "facing=east" in info)
        # indice valido (limit-1) aceptado; indice=limit rechazado
        rc.cmd(f"linepipes autocrafter {pos(auto)} recipe {limit - 1} result minecraft:iron_ingot")
        time.sleep(0.1)
        accepted_info = auto_info(rc, auto)
        reply = rc.cmd(f"linepipes autocrafter {pos(auto)} recipe {limit} result minecraft:iron_ingot")
        good = good and f"recipes=1/{limit}" in accepted_info and ("fuera del limite" in reply.lower())
        ok = ok and good
        details.append(f"{block_id}:lim={limit}:thr={throughput}:{good}")
    check("H10-F8 cuatro tiers con trafico y limite de recetas propio (1/3/6/9 y 1/4/16/32) y rechazo fuera de limite",
          ok, " ".join(details))

    # Lados configurables y rechazo en frente/atras.
    machine, controller, auto = setup_line(rc, "minecraft:furnace", "iron_autocrafter_pipe", y=23)
    r_n = rc.cmd(f"linepipes autocrafter {pos(auto)} side north input")
    r_s = rc.cmd(f"linepipes autocrafter {pos(auto)} side south output")
    r_u = rc.cmd(f"linepipes autocrafter {pos(auto)} side up off")
    r_d = rc.cmd(f"linepipes autocrafter {pos(auto)} side down both")
    r_front = rc.cmd(f"linepipes autocrafter {pos(auto)} side east input")
    r_back = rc.cmd(f"linepipes autocrafter {pos(auto)} side west output")
    info = auto_info(rc, auto)
    ok = (all(x in info for x in ("north=input", "south=output", "up=off", "down=both"))
          and "403" not in r_n and ("argumento invalido" in r_front.lower() or "invalid" in r_front.lower())
          and ("argumento invalido" in r_back.lower() or "invalid" in r_back.lower()))
    check("H10-F8 cuatro lados laterales configurables input/output/both/off; frente y atras rechazados",
          ok, f"info={info[:300]} front={r_front[:80]} back={r_back[:80]}")

    # Entrada real por lateral con tolva: up=INPUT, tolva encima con 3 lingotes.
    rc.cmd(f"linepipes autocrafter {pos(auto)} side up input")
    rc.cmd(f"setblock {pos((12, 101, 23))} minecraft:hopper[enabled=true,facing=down]")
    rc.cmd(f"item replace block 12 101 23 container.0 with minecraft:iron_ingot 3")
    time.sleep(1.6)
    hopper = rc.cmd(f"data get block 12 101 23 Items")
    info = auto_info(rc, auto)
    received = ("minecraft:iron_ingot x3" in info
                and "minecraft:iron_ingot" not in hopper)
    check("H10-F8 lateral INPUT recibe items reales de una tolva en el buffer de entrada (3 lingotes)",
          received and "minecraft:iron_ingot x3" in info,
          f"hopper={hopper[:160]} info={info[:260]}")


def test_recipes_controller_and_gui(rc, check):
    # Horno: receta auto-resuelta raw_iron -> iron_ingot, fuel coal.
    machine, controller, auto = setup_line(rc, "minecraft:furnace", "iron_autocrafter_pipe", y=10)
    reply = rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 result minecraft:iron_ingot")
    rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 fuel minecraft:coal")
    rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 priority 2")
    info = auto_info(rc, auto)
    furnace_recipe_ok = ("result=1xminecraft:iron_ingot" in info
                         and "1xminecraft:raw_iron" in info
                         and "fuel=minecraft:coal" in info
                         and "priority=2" in info
                         and "recipes=1/3" in info)
    check("H10-F8 receta de horno se resuelve automaticamente (raw_iron -> iron_ingot) con combustible y prioridad",
          furnace_recipe_ok, f"reply={reply[:150]} info={info[:420]}")

    # Banca: sincronizar patron 2x2 tablones -> mesa de trabajo; 3 recetas en Hierro.
    machine, controller, auto = setup_line(rc, "linepipes:auto_crafting_bench", "iron_autocrafter_pipe", y=14)
    set_pattern(rc, {0: "minecraft:oak_planks", 1: "minecraft:oak_planks",
                     3: "minecraft:oak_planks", 4: "minecraft:oak_planks"}, p=machine)
    time.sleep(1.3)
    rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 sync")
    rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 1 sync")
    rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 2 sync")
    info = auto_info(rc, auto)
    bench_ok = ("controller=bench:minecraft:crafting" in info
                and info.count("result=1xminecraft:crafting_table") == 3
                and "4xminecraft:oak_planks" in info
                and "recipes=3/3" in info)
    check("H10-F8 receta de banca se sincroniza desde el patron 3x3 (4 tablones -> 1 mesa) y Hierro guarda 3 recetas",
          bench_ok, f"info={info[:520]}")

    # Custom: barril como maquina -> modo custom, receta con ingrediente explicito.
    machine, controller, auto = setup_line(rc, "minecraft:barrel", "copper_autocrafter_pipe", y=18)
    rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 result minecraft:diamond")
    rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 ingredient minecraft:coal 2")
    info = auto_info(rc, auto)
    custom_ok = ("controller=custom:linepipes:custom" in info
                 and "result=1xminecraft:diamond" in info
                 and "1xminecraft:coal" not in info
                 and "2xminecraft:coal" in info and "recipes=1/1" in info)
    check("H10-F8 controlador custom (barril) guarda receta explicita con ingrediente y limite Cobre 1/1",
          custom_ok, f"info={info[:420]}")

    # GUI real con bot: abrir autocrafter de banca -> snapshot adaptativo sin casillas.
    if not bot_available():
        check("H10-F8 GUI real del autocrafter con bot", False, "sin bot")
        return
    machine, controller, auto = setup_line(rc, "linepipes:auto_crafting_bench", "iron_autocrafter_pipe", y=21)
    set_pattern(rc, {0: "minecraft:oak_planks", 1: "minecraft:oak_planks",
                     3: "minecraft:oak_planks", 4: "minecraft:oak_planks"}, p=machine)
    time.sleep(1.3)
    rc.cmd(f"linepipes autocrafter {pos(auto)} recipe 0 sync")
    bot = PortBot()
    try:
        bot_reset(rc, bot, x=12.5, z=23.5)
        bot.cmd("HAND 8")
        opened = bot.cmd(f"OPEN {pos(auto)} 3")
        time.sleep(0.25)
        slots = opened.get("slots")
        slot_count = len(slots) if isinstance(slots, list) else 0
        bot.cmd("CLOSE")
        check("H10-F8 GUI real del autocrafter se abre (snapshot adaptativo) sin casillas de inventario",
              opened.get("ok") and slot_count == 0,
              f"opened={str(opened)[:220]} slots={slot_count}")
    finally:
        bot.close()


def test_item_placement_bot(rc, check):
    if not bot_available():
        check("H10-F8 colocacion con el item sobre el controlador con bot", False, "sin bot")
        return
    clean(rc)
    rc.cmd("forceload add 0 0 16 16")
    rc.cmd("fill 0 99 0 10 104 10 minecraft:air")
    furnace, controller, auto = (1, 100, 0), (2, 100, 0), (3, 100, 0)
    rc.cmd(f"setblock {pos(furnace)} minecraft:furnace")
    rc.cmd(f"setblock {pos(controller)} linepipes:recipe_controller[facing=west]")
    time.sleep(0.2)
    bot = PortBot()
    try:
        bot_reset(rc, bot, x=4.5, z=2.5)
        give_bot(rc, "linepipes:iron_autocrafter_pipe", 2, slot=8)
        time.sleep(0.2)
        bot.cmd("HAND 8")
        bot.cmd(f"REMOVE {pos(controller)} 5")  # sneak-use on EAST face of controller
        time.sleep(0.35)
        placed = block_is(rc, auto, "linepipes:iron_autocrafter_pipe", "facing=east,active=false")
        inv = player_items(rc)
        info = auto_info(rc, auto)
        check("H10-F8 item autocrafter sobre el controlador queda pegado por detras (facing=east, back=controller) y gasta 1",
              placed and inv.get("linepipes:iron_autocrafter_pipe", 0) == 1
              and "controller=furnace:minecraft:smelting" in info,
              f"placed={placed} inv={inv} info={info[:240]}")
    finally:
        bot.close()


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, bool(ok)))
        print(("[OK] " if ok else "[FALLO] ") + name + (f" :: {note}" if (note and not ok) else ""), flush=True)

    static_checks(check)
    test_tiers_limits_and_sides(rc, check)
    test_recipes_controller_and_gui(rc, check)
    test_item_placement_bot(rc, check)
    ok = sum(1 for _, passed in results if passed)
    print(f"Total: {ok}/{len(results)} comprobaciones OK, {len(results) - ok} fallidas")
    rc.cmd("forceload remove 0 0 32 32")
    rc.sock.close()
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
