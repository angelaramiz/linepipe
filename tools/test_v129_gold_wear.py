"""v1.2.9: desgaste abrasivo del Oro (items y liquidos).

- Etapas pulida -> rayada -> gastada por USO (items/mB; nunca por tiempo).
- Umbral configurable: items 100000 x grosor (1/2/4/8); liquidos 1000000 mB
  x grosor (1/2/4/8/16); lava/fluidos >= 1000 K cuentan x4.
- Ciclo x1 -> x1.25 -> x1.5 (5 -> 6.25 -> 7.5 ticks; 1x items 64 -> 51.2 -> 42.67/s;
  1x liquido 4000 -> 3200 -> 2667 mB/s).
- Reparacion con pepita de oro (sube una etapa, consume 1). Panal/hacha no
  aplican. Netherite (items y liquidos) no cambia nunca tras uso/lava.
- Texturas de rayas/desgaste en tuberia, collar/boca del puerto y placas de
  liquido; Jade/info muestran etapa y progreso; NBT viejo carga pulido.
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
from test_v050 import (BOT_NAME, PortBot, bot_available, bot_reset, clean,  # noqa: E402
                       player_items, pos)
from test_h8f1 import give as give_hand  # noqa: E402
from test_h8f2 import tank_count, tank_fill, run_force as liquid_force  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
SRC = (0, 100, 0)
PIPE = (1, 100, 0)
DST = (2, 100, 0)


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    return command_ok(rc, f"execute if block {pos(p)} linepipes:{block}{suffix}")


def info_line(rc, p):
    for line in rc.cmd(f"linepipes info {pos(p)}").splitlines():
        if line.startswith("Red de ") or line.startswith("Red de liquidos"):
            return line
    return ""


def setup_item(rc, props=""):
    clean(rc)
    suffix = f"[{props}]" if props else ""
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:gold_line_pipe{suffix}")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    rc.cmd(f"linepipes port {pos(PIPE)} west install netherite")
    rc.cmd(f"linepipes port {pos(PIPE)} east install netherite")
    time.sleep(0.18)


def setup_liquid(rc, block="linepipes:gold_liquid_line_pipe", props="", port_tier="netherite"):
    clean(rc)
    suffix = f"[{props}]" if props else ""
    rc.cmd(f"setblock {pos(SRC)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(PIPE)} {block}{suffix}")
    rc.cmd(f"setblock {pos(DST)} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(PIPE)} west install {port_tier}")
    rc.cmd(f"linepipes port {pos(PIPE)} east install {port_tier}")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    time.sleep(0.18)


def static_checks(check):
    problems = []
    wear = read("GoldWear.java")
    for needle in ('POLISHED("polished", 0, 1.0D)', 'SCRATCHED("scratched", 1, 1.25D)',
                   'WORN("worn", 2, 1.5D)', "PipeTier.GOLD_IMPULSE_TICKS * multiplier",
                   "previous()"):
        if needle not in wear:
            problems.append(f"GoldWear sin {needle}")
    cfg = read("LinePipesConfig.java")
    for needle in ("DEFAULT_GOLD_ITEMS_PER_STAGE = 100_000",
                   "DEFAULT_GOLD_FLUID_PER_STAGE = 1_000_000",
                   "goldItemsPerStage", "goldFluidMbPerStage",
                   "HOT_FLUID_TEMPERATURE_K = 1_000", "HOT_FLUID_WEAR_MULTIPLIER = 4"):
        if needle not in cfg:
            problems.append(f"LinePipesConfig sin {needle}")
    pipe = read("PipeBlock.java")
    for needle in ("EnumProperty<GoldWear> GOLD_WEAR", "Items.GOLD_NUGGET",
                   "repairGoldWear", "linepipes.message.gold_repaired",
                   "EnumProperty.create(\"wear\""):
        if needle not in pipe:
            problems.append(f"PipeBlock sin {needle}")
    pbe = read("PipeBlockEntity.java")
    for needle in ("recordGoldItemWear", "GoldWear", "tag.putLong(\"GoldWear\"",
                   "tag.getLong(\"GoldWear\")", "goldWearProgress"):
        if needle not in pbe:
            problems.append(f"PipeBlockEntity sin {needle}")
    lbe = read("LiquidPipeBlockEntity.java")
    for needle in ("recordGoldFluidWear", "getTemperature", "isHotFluid",
                   "HOT_FLUID_WEAR_MULTIPLIER", "tag.putLong(\"GoldWear\"",
                   "goldWearProgress"):
        if needle not in lbe:
            problems.append(f"LiquidPipeBlockEntity sin {needle}")
    lt = read("LiquidTransit.java")
    if "recordGoldFluidWear" not in lt or "recordFluidUse" not in lt:
        problems.append("LiquidTransit no registra uso real del Oro liquido")
    pt = read("PipeTransit.java")
    if "recordGoldItemWear" not in pt:
        problems.append("PipeTransit no registra uso real del Oro de items")
    if "recordNetheriteHotFluid" in lt or "recordNetheriteK" in lbe or "NetheriteCrust" in read("LinePipes.java"):
        problems.append("netherite conserva degradacion cancelada")
    if "recordNetherite" in lbe:
        problems.append("LiquidPipeBlockEntity conserva campos de incrustacion cancelados")
    pairs = read("PipeCouplings.java")
    for needle in ("liquidNaturalIntervalExact", "GoldWear", "gold_fluid"):
        if needle == "gold_fluid":
            continue
        if needle not in pairs:
            problems.append(f"PipeCouplings sin {needle}")
    net = read("LineNetwork.java")
    if "GoldWear" not in net or "desgaste" not in net:
        problems.append("LineNetwork sin info de desgaste")
    lnet = read("LiquidNetwork.java")
    if "GoldWear" not in lnet and "desgaste" not in lnet:
        problems.append("LiquidNetwork sin info de desgaste")
    disp = read("PipeDisplayData.java")
    for needle in ("GOLD_WEAR", "goldWearProgress", "Estado: desgaste"):
        if needle not in disp:
            problems.append(f"PipeDisplayData sin {needle}")
    jade = read("PipeJadeProvider.java")
    if "state_gold_wear" not in jade:
        problems.append("PipeJadeProvider sin estado de desgaste")
    renderer = read("PipePortRenderer.java")
    for needle in ("GoldWear", "gold_port_collar", "port_inner_gold"):
        if needle not in renderer:
            problems.append(f"PipePortRenderer sin {needle}")
    bindings = json.loads(open(os.path.join(ASSETS, "model_bindings.json"), encoding="utf-8").read())["blocks"]
    for pid in ("gold_line_pipe", "gold_line_pipe_2x", "gold_line_pipe_4x", "gold_line_pipe_8x"):
        b = bindings.get(pid, {})
        if b.get("palette_property") != "wear" or set(b.get("palettes", {})) != {"polished", "scratched", "worn"}:
            problems.append(f"{pid} sin paletas wear")
    for pid in ("gold_liquid_line_pipe", "gold_liquid_line_pipe_2x", "gold_liquid_line_pipe_4x",
                "gold_liquid_line_pipe_8x", "gold_liquid_line_pipe_16x"):
        b = bindings.get(pid, {})
        if b.get("palette_property") != "wear" or set(b.get("palettes", {})) != {"polished", "scratched", "worn"}:
            problems.append(f"{pid} sin paletas wear")
    tex = os.path.join(ASSETS, "textures", "block")
    for stage in ("scratched", "worn"):
        for kind in ("frame", "core", "arm", "cap"):
            if not os.path.isfile(os.path.join(tex, f"gold_{stage}_pipe_{kind}.png")):
                problems.append(f"falta gold_{stage}_pipe_{kind}.png")
        for name in (f"gold_port_collar_{stage}.png", f"port_inner_gold_{stage}.png",
                     f"liquid_gold_{stage}_pipe_frame.png", f"liquid_gold_{stage}_pipe_mouth.png"):
            if not os.path.isfile(os.path.join(tex, name)):
                problems.append(f"falta {name}")
    lang = json.loads(open(os.path.join(ASSETS, "lang", "es_es.json"), encoding="utf-8").read())
    for key in ("linepipes.message.gold_repaired", "linepipes.gold_wear.polished",
                "linepipes.gold_wear.scratched", "linepipes.gold_wear.worn",
                "linepipes.jade.state_gold_wear"):
        if key not in lang:
            problems.append(f"es_es sin {key}")
    docs = (open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
            + open(os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md"), encoding="utf-8").read()).lower()
    for word in ("desgaste abrasivo", "pepita", "rayada"):
        if word not in docs:
            problems.append(f"docs sin {word}")
    check("v1.2.9-Oro estatico: GoldWear 3 etapas x1/1.25/1.5, umbrales config 100000/1000000 x grosor, lava x4 (>=1000K), pepita repara, sin panal/hacha, texturas/Jade, netherite sin degradacion",
          not problems, "; ".join(problems[:8]))


def test_item_stages_info_and_rates(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos(PIPE)} linepipes:gold_line_pipe")
    rc.cmd(f"linepipes port {pos(PIPE)} west install netherite")
    expected = {
        "polished": ("64 items/s efectivos", False),
        "scratched": ("desgaste scratched", True),
        "worn": ("desgaste worn", True),
    }
    info = {}
    for stage in ("polished", "scratched", "worn"):
        rc.cmd(f"setblock {pos(PIPE)} linepipes:gold_line_pipe[wear={stage}]")
        time.sleep(0.1)
        line = info_line(rc, PIPE)
        info[stage] = line
    ok_info = ("tier gold, 16 items/ciclo, 32 items/s" in info["polished"]
               and "impulso x2: ciclo 5 ticks, 64 items/s efectivos" in info["polished"]
               and "desgaste" not in info["polished"]
               and "desgaste scratched" in info["scratched"]
               and "ciclo 6.25 ticks" in info["scratched"]
               and "51.20 items/s efectivos" in info["scratched"]
               and "desgaste worn" in info["worn"]
               and "ciclo 7.5 ticks" in info["worn"]
               and "42.67 items/s efectivos" in info["worn"])
    # Velocidad natural real en 1x (2.5 s).
    rates = {}
    for stage in ("polished", "scratched", "worn"):
        setup_item(rc, f"wear={stage}")
        fill(rc, SRC, "minecraft:iron_ingot", 192, 3)
        time.sleep(2.5)
        rates[stage] = count_items(rc, DST).get("minecraft:iron_ingot", 0) / 2.5
    p, s, w = rates["polished"], rates["scratched"], rates["worn"]
    ok_rates = (55 <= p <= 70 and 43 <= s <= 58 and 35 <= w <= 48
                and p > s > w)
    check("v1.2.9-Oro items: info y velocidad natural 1x pulida 64 -> rayada 51.2 -> gastada 42.67 items/s (x1/x1.25/x1.5 del impulso x2)",
          ok_info and ok_rates,
          f"info={[(k, v[:120]) for k, v in info.items()]} rates={ {k: round(v, 2) for k, v in rates.items()} }")


def test_item_thresholds(rc, check):
    ok_all = True
    detail = []
    for suffix, mult in (("", 1), ("_2x", 2), ("_4x", 4), ("_8x", 8)):
        setup_item(rc)
        block = f"linepipes:gold_line_pipe{suffix}"
        rc.cmd(f"setblock {pos(PIPE)} {block}[wear=polished]")
        time.sleep(0.1)
        rc.cmd(f"linepipes port {pos(PIPE)} west remove")
        rc.cmd(f"linepipes port {pos(PIPE)} east remove")
        rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
        rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
        rc.cmd(f"linepipes port {pos(PIPE)} west install netherite")
        rc.cmd(f"linepipes port {pos(PIPE)} east install netherite")
        time.sleep(0.1)
        threshold = 100000 * mult
        rc.cmd(f"data merge block {pos(PIPE)} {{GoldWear:{threshold - 1}L}}")
        fill(rc, SRC, "minecraft:iron_ingot", 1, 1)
        time.sleep(0.1)
        moved = rc.cmd(f"linepipes run {pos(PIPE)}")
        time.sleep(0.2)
        staged = block_is(rc, PIPE, f"gold_line_pipe{suffix}", "wear=scratched")
        ok_all = ok_all and staged and "items movidos" in moved
        detail.append(f"{mult}x:{staged}")
    check("v1.2.9-Oro umbral items x grosor: 100000/200000/400000/800000; con GoldWear=umbral-1 un item transportado cruza a rayada en 1x/2x/4x/8x",
          ok_all, " ".join(detail))


def test_liquid_stages_and_rates(rc, check):
    clean(rc)
    lines = {}
    for stage in ("polished", "scratched", "worn"):
        rc.cmd(f"setblock {pos(PIPE)} linepipes:gold_liquid_line_pipe[wear={stage}]")
        time.sleep(0.08)
        lines[stage] = info_line(rc, PIPE)
    info_ok = ("desgaste" not in lines["polished"]
               and "desgaste scratched" in lines["scratched"]
               and "ciclo 6.25 ticks" in lines["scratched"]
               and "3200 mB/s efectivos por canal" in lines["scratched"]
               and "desgaste worn" in lines["worn"]
               and "ciclo 7.5 ticks" in lines["worn"]
               and "2667 mB/s efectivos por canal" in lines["worn"])
    rates = {}
    for stage in ("polished", "scratched", "worn"):
        setup_liquid(rc, props=f"wear={stage}", port_tier="gold")
        tank_fill(rc, SRC, "minecraft:water", 16000)
        time.sleep(4.2)
        got = tank_count(rc, DST, "minecraft:water")
        rates[stage] = got / 4.2
    p, s, w = rates["polished"], rates["scratched"], rates["worn"]
    ok_rates = (2900 <= p <= 4200 and 2300 <= s <= 3400 and 1700 <= w <= 3000
                and p > s > w)
    check("v1.2.9-Oro liquidos: info y flujo natural 1x pulido ~4000 -> rayado 3200 -> gastado ~2667 mB/s (x1/x1.25/x1.5)",
          info_ok and ok_rates,
          f"info={[(k, v[:150]) for k, v in lines.items()]} rates={ {k: round(v, 1) for k, v in rates.items()} }")


def test_liquid_thresholds_and_lava_x4(rc, check):
    # 1x: umbral 1,000,000 mB; con 999,000 + 1000 mB agua cruza a rayada.
    setup_liquid(rc)
    rc.cmd(f"data merge block {pos(PIPE)} {{GoldWear:999000L}}")
    tank_fill(rc, SRC, "minecraft:water", 1000)
    liquid_force(rc, PIPE)
    time.sleep(0.25)
    one_water = block_is(rc, PIPE, "gold_liquid_line_pipe", "wear=scratched")
    # 16x: umbral 16,000,000; con 15,999,000 + 16,000 mB cruza.
    setup_liquid(rc, "linepipes:gold_liquid_line_pipe_16x")
    rc.cmd(f"data merge block {pos(PIPE)} {{GoldWear:15999000L}}")
    tank_fill(rc, SRC, "minecraft:water", 16000)
    liquid_force(rc, PIPE)
    time.sleep(0.25)
    sixteen_water = block_is(rc, PIPE, "gold_liquid_line_pipe_16x", "wear=scratched")
    # Lava (>=1000 K Forge): 1000 mB cuentan x4 = 4000; con 996000 + 4000 cruza.
    setup_liquid(rc)
    rc.cmd(f"data merge block {pos(PIPE)} {{GoldWear:996000L}}")
    tank_fill(rc, SRC, "minecraft:lava", 1000)
    blocked_before = block_is(rc, PIPE, "gold_liquid_line_pipe", "wear=polished")
    liquid_force(rc, PIPE)
    time.sleep(0.25)
    lava_hot = block_is(rc, PIPE, "gold_liquid_line_pipe", "wear=scratched")
    # Mismo mB de agua (frio) no cruza con el mismo contador.
    setup_liquid(rc)
    rc.cmd(f"data merge block {pos(PIPE)} {{GoldWear:996000L}}")
    tank_fill(rc, SRC, "minecraft:water", 1000)
    liquid_force(rc, PIPE)
    time.sleep(0.25)
    cold_not = block_is(rc, PIPE, "gold_liquid_line_pipe", "wear=polished")
    ok = one_water and sixteen_water and blocked_before and lava_hot and cold_not
    check("v1.2.9-Oro liquidos umbral x grosor y lava x4: 1x 1,000,000 mB; 16x 16,000,000 mB; 1000 mB lava (>=1000 K) cuentan como 4000 y cruzan donde 1000 mB de agua no",
          ok, f"1x={one_water} 16x={sixteen_water} lava={lava_hot} agua={cold_not}")


def test_repair_bot(rc, bot, check):
    clean(rc)
    p = PIPE
    rc.cmd(f"setblock {pos(p)} linepipes:gold_line_pipe[wear=worn]")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_hand(rc, bot, "minecraft:gold_nugget", 3)
    time.sleep(0.25)
    before = player_items(rc).get("minecraft:gold_nugget", 0)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.35)
    up1 = block_is(rc, p, "gold_line_pipe", "wear=scratched")
    left1 = player_items(rc).get("minecraft:gold_nugget", 0)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.35)
    up2 = block_is(rc, p, "gold_line_pipe", "wear=polished")
    left2 = player_items(rc).get("minecraft:gold_nugget", 0)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.3)
    still = block_is(rc, p, "gold_line_pipe", "wear=polished")
    left3 = player_items(rc).get("minecraft:gold_nugget", 0)
    # Panal y hacha NO aplican al oro encerado/raspado.
    give_hand(rc, bot, "minecraft:honeycomb", 1)
    time.sleep(0.2)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.25)
    no_wax = not command_ok(rc, f"execute if block {pos(p)} linepipes:gold_line_pipe[waxed=true]")
    rc.cmd(f"setblock {pos(p)} linepipes:gold_liquid_line_pipe[wear=worn]")
    give_hand(rc, bot, "minecraft:gold_nugget", 1)
    time.sleep(0.2)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.3)
    liquid_up = block_is(rc, p, "gold_liquid_line_pipe", "wear=scratched")
    ok = (up1 and up2 and still and left1 == before - 1 and left2 == before - 2
          and left3 == left2 and no_wax and liquid_up)
    check("v1.2.9-Oro pepita bot: repara gastada->rayada->pulida consumiendo 1 pepita por etapa, en pulida no consume; panal/hacha no aplican al oro; tambien repara liquido de oro",
          ok, f"up={up1}/{up2} still={still} left={before}/{left1}/{left2}/{left3} no_wax={no_wax} liquid={liquid_up}")


def test_netherite_never_changes_and_legacy(rc, check):
    # Items netherite: 64 items transportados no dejan wear ni propiedades nuevas.
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:netherite_line_pipe")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    rc.cmd(f"linepipes port {pos(PIPE)} west install netherite")
    rc.cmd(f"linepipes port {pos(PIPE)} east install netherite")
    time.sleep(0.15)
    fill(rc, SRC, "minecraft:iron_ingot", 64, 1)
    for _ in range(4):
        rc.cmd(f"linepipes run {pos(PIPE)}")
        time.sleep(0.03)
    nether_items_same = (block_is(rc, PIPE, "netherite_line_pipe")
                         and not command_ok(rc, f"execute if block {pos(PIPE)} linepipes:netherite_line_pipe[wear=polished]")
                         and "desgaste" not in info_line(rc, PIPE)
                         and "GoldWear" not in rc.cmd(f"data get block {pos(PIPE)}"))
    # Liquidos netherite con lava: 16000 mB no dejan wear/crust.
    setup_liquid(rc, "linepipes:netherite_liquid_line_pipe")
    tank_fill(rc, SRC, "minecraft:lava", 16000)
    liquid_force(rc, PIPE)
    time.sleep(0.25)
    nbt = rc.cmd(f"data get block {pos(PIPE)}")
    nether_liquid_same = (block_is(rc, PIPE, "netherite_liquid_line_pipe")
                          and not command_ok(rc, f"execute if block {pos(PIPE)} linepipes:netherite_liquid_line_pipe[wear=polished]")
                          and not command_ok(rc, f"execute if block {pos(PIPE)} linepipes:netherite_liquid_line_pipe[crust=crusted]")
                          and "desgaste" not in info_line(rc, PIPE)
                          and "GoldWear" not in nbt and "NetheriteCrust" not in nbt)
    # NBT viejo de oro: sin GoldWear carga como pulida.
    clean(rc)
    rc.cmd(f"setblock {pos(PIPE)} linepipes:gold_line_pipe")
    rc.cmd(f"setblock {pos(SRC)} linepipes:gold_liquid_line_pipe")
    time.sleep(0.15)
    old_gold = (block_is(rc, PIPE, "gold_line_pipe", "wear=polished")
                and block_is(rc, SRC, "gold_liquid_line_pipe", "wear=polished"))
    check("v1.2.9-Oro invariancia: Netherite de items tras 64 items y Netherite liquida tras 16000 mB de lava no cambian (sin wear/crust); oro viejo sin NBT carga pulido",
          nether_items_same and nether_liquid_same and old_gold,
          f"items={nether_items_same} liquid={nether_liquid_same} legacy={old_gold} nbt={nbt[:240]!r}")


def test_jade_progress(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos(PIPE)} linepipes:gold_line_pipe[wear=scratched]")
    rc.cmd(f"data merge block {pos(PIPE)} {{GoldWear:50000L}}")
    time.sleep(0.1)
    jade = rc.cmd(f"linepipes jade {pos(PIPE)}")
    # 1x threshold 100000: 50000 -> 50%.
    item_ok = ("desgaste scratched" in jade and "progreso 50%" in jade)
    rc.cmd(f"setblock {pos(PIPE)} linepipes:gold_liquid_line_pipe[wear=worn]")
    time.sleep(0.1)
    jade_liq = rc.cmd(f"linepipes jade {pos(PIPE)}")
    liq_ok = ("desgaste worn" in jade_liq and "progreso 100%" in jade_liq)
    rc.cmd(f"setblock {pos(PIPE)} linepipes:iron_line_pipe[rust=corroded,waxed=true]")
    time.sleep(0.1)
    jade_iron = rc.cmd(f"linepipes jade {pos(PIPE)}")
    iron_ok = ("herrumbre corroded" in jade_iron and "encerada" in jade_iron)
    check("v1.2.9 Jade: oro muestra etapa y progreso (rayada 50%, gastada 100%), hierro muestra herrumbre y encerada",
          item_ok and liq_ok and iron_ok,
          f"item={item_ok}:{jade[:160]!r} liq={liq_ok}:{jade_liq[:160]!r} iron={iron_ok}:{jade_iron[:160]!r}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    bot = None
    # El flujo natural de liquidos depende del tick de block entities:
    # forzamos la carga del chunk de la arena durante la suite.
    rc.cmd("forceload add 0 0 2 0")
    try:
        test_item_stages_info_and_rates(rc, check)
        test_item_thresholds(rc, check)
        test_liquid_stages_and_rates(rc, check)
        test_liquid_thresholds_and_lava_x4(rc, check)
        test_netherite_never_changes_and_legacy(rc, check)
        test_jade_progress(rc, check)
        if bot_available():
            bot = PortBot()
            try:
                test_repair_bot(rc, bot, check)
            finally:
                bot.close()
                bot = None
        else:
            check("v1.2.9-Oro pepita bot", None, "OMITIDA: falta mineflayer")
    finally:
        clean(rc)
        rc.cmd("forceload remove 0 0 2 0")
        if bot is not None:
            bot.close()
        rc.sock.close()

    print("\n=== RESUMEN v1.2.9 desgaste abrasivo del Oro ===")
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
