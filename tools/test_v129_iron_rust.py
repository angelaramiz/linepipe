"""v1.2.9: herrumbre del Hierro (3 etapas) + raspado con hacha (cobre/hierro).

Cubre:
- Estatico: IronOxidation (new/oxidized/corroded, 24000 ticks, ciclo 10/15/20),
  propiedad rust solo en IronPipeBlock, encerado con panal y raspado con hacha
  (AXE_SCRAPE/AXE_WAX_OFF/particulas vanilla, durabilidad, sin romper/GUI),
  config ironOxidationTicksPerStage, texturas/moradas de Hierro, Jade/info,
  LineNetwork/PipeCouplings usan el intervalo de herrumbre.
- Servidor: info de iteraciones y ciclo 10/15/20; avance real por ticks con
  comando de prueba; encerar congela; bot encera Hierro; bot raspa cobre/hierro
  (baja una etapa, quita cera, gasta 1 de durabilidad, no rompe ni abre GUI);
  velocidad natural decreciente (8 -> ~5.33 -> 4 items/s en 1x); round-robin
  local 4/4/4 con el cruce corroido; oro/netherite no tienen herrumbre; NBT
  viejo carga como nueva.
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
                       give_bot, moved_in_run, player_items, pos)
from test_h8f1 import give as give_hand  # noqa: E402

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
        if line.startswith("Red de "):
            return line
    return ""


def setup_line(rc, props=""):
    clean(rc)
    suffix = f"[{props}]" if props else ""
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:iron_line_pipe{suffix}")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    rc.cmd(f"linepipes port {pos(PIPE)} west install netherite")
    rc.cmd(f"linepipes port {pos(PIPE)} east install netherite")
    time.sleep(0.15)


def selected_damage(rc):
    body = rc.cmd(f"data get entity {BOT_NAME} SelectedItem")
    m = re.search(r"Damage:\s*(\d+)", body)
    return int(m.group(1)) if m else 0


def static_checks(check):
    problems = []
    iron = read("IronOxidation.java")
    for needle in ('NEW("new", 0)', 'OXIDIZED("oxidized", 1)', 'CORRODED("corroded", 2)',
                   "TICKS_PER_STAGE = 24_000", "(LinePipes.TRANSFER_INTERVAL * 3) / 2",
                   "LinePipes.TRANSFER_INTERVAL * 2", "previous()"):
        if needle not in iron:
            problems.append(f"IronOxidation sin {needle}")
    pipe = read("PipeBlock.java")
    for needle in ("EnumProperty<IronOxidation> RUST", "ItemTags.AXES", "Items.HONEYCOMB",
                   "SoundEvents.AXE_SCRAPE", "SoundEvents.AXE_WAX_OFF",
                   "ParticleTypes.SCRAPE", "ParticleTypes.WAX_OFF",
                   "hurtAndBreak(1, player", "scrapeOxidation",
                   "linepipes.message.waxed_iron", "linepipes.message.scraped"):
        if needle not in pipe:
            problems.append(f"PipeBlock sin {needle}")
    if "CopperOxidation.previous()" in pipe:
        pass
    copper = read("CopperOxidation.java")
    if "previous()" not in copper:
        problems.append("CopperOxidation sin previous()")
    iron_block = read("IronPipeBlock.java")
    if "builder.add(RUST)" not in iron_block or "builder.add(WAXED)" not in iron_block:
        problems.append("IronPipeBlock sin rust/waxed")
    base_pipe = pipe[pipe.find("protected void createBlockStateDefinition"):
                     pipe.find("protected void createBlockStateDefinition") + 400]
    if "builder.add(OXIDATION)" in base_pipe or "builder.add(RUST)" in base_pipe:
        problems.append("PipeBlock base anade oxidacion a todos los metales (estado inflado)")
    pbe = read("PipeBlockEntity.java")
    for needle in ("IronOxidation", "LinePipesConfig.ironOxidationTicksPerStage()",
                   "state.setValue(PipeBlock.RUST, stage.next())",
                   "pipe.tier() == PipeTier.IRON", "setOxidationTicks"):
        if needle not in pbe:
            problems.append(f"PipeBlockEntity sin {needle}")
    cfg = read("LinePipesConfig.java")
    for needle in ("ironOxidationTicksPerStage", "DEFAULT_IRON_OXIDATION_TICKS",
                   "IronOxidation.TICKS_PER_STAGE"):
        if needle not in cfg:
            problems.append(f"LinePipesConfig sin {needle}")
    pairs = read("PipeCouplings.java")
    if "IronOxidation" not in pairs or "naturalIntervalExact" not in pairs:
        problems.append("PipeCouplings no usa intervalo exacto de herrumbre")
    ln = read("LineNetwork.java")
    if "maxIronOxidation" not in ln or "IronOxidation.byStage" not in ln:
        problems.append("LineNetwork sin info de herrumbre")
    display = read("PipeDisplayData.java")
    for needle in ("herrumbre", "GOLD_WEAR"):
        if needle not in display:
            problems.append(f"PipeDisplayData sin {needle}")
    jade = read("PipeJadeProvider.java")
    if "linepipes.jade.state_iron" not in jade and "state_iron" not in jade:
        problems.append("PipeJadeProvider sin estado de hierro")
    renderer = read("PipePortRenderer.java")
    for needle in ("IronOxidation", "GoldWear", "iron_port_collar", "gold_port_collar"):
        if needle not in renderer:
            problems.append(f"PipePortRenderer sin {needle}")
    bindings = json.loads(open(os.path.join(ASSETS, "model_bindings.json"), encoding="utf-8").read())["blocks"]
    for pid in ("iron_line_pipe", "iron_line_pipe_2x", "iron_line_pipe_4x", "iron_line_pipe_8x"):
        b = bindings.get(pid, {})
        if b.get("palette_property") != "rust" or set(b.get("palettes", {})) != {"new", "oxidized", "corroded"}:
            problems.append(f"{pid} sin paletas rust")
    tex = os.path.join(ASSETS, "textures", "block")
    for stage in ("oxidized", "corroded"):
        for kind in ("frame", "core", "arm", "cap"):
            if not os.path.isfile(os.path.join(tex, f"iron_{stage}_pipe_{kind}.png")):
                problems.append(f"falta textura iron_{stage}_pipe_{kind}.png")
        for name in (f"iron_port_collar_{stage}.png", f"port_inner_iron_{stage}.png"):
            if not os.path.isfile(os.path.join(tex, name)):
                problems.append(f"falta textura {name}")
    lang = json.loads(open(os.path.join(ASSETS, "lang", "es_es.json"), encoding="utf-8").read())
    for key in ("linepipes.message.waxed_iron", "linepipes.message.scraped",
                "linepipes.iron_oxidation.new", "linepipes.iron_oxidation.oxidized",
                "linepipes.iron_oxidation.corroded", "linepipes.jade.state_iron",
                "linepipes.jade.state_iron_waxed"):
        if key not in lang:
            problems.append(f"es_es sin {key}")
    docs = (open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
            + open(os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md"), encoding="utf-8").read()).lower()
    for word in ("herrumbre", "raspado", "hacha"):
        if word not in docs:
            problems.append(f"docs sin {word}")
    check("v1.2.9 estatico hierro: IronOxidation 3 etapas 24000 ticks, ciclo 10/15/20, rust/waxed solo en Hierro, panal+hacha (raspado/cera/durabilidad/particulas), config, texturas, Jade e info",
          not problems, "; ".join(problems[:8]))


def test_stages_info(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos(PIPE)} linepipes:iron_line_pipe")
    rc.cmd(f"linepipes port {pos(PIPE)} west install iron")
    expected = {
        "new": ("10 ticks", "8 items/s efectivos"),
        "oxidized": ("15 ticks", "5.33 items/s efectivos"),
        "corroded": ("20 ticks", "4 items/s efectivos"),
    }
    good = True
    detail = []
    for stage, (cycle, speed) in expected.items():
        rc.cmd(f"setblock {pos(PIPE)} linepipes:iron_line_pipe[rust={stage},waxed=false]")
        time.sleep(0.08)
        line = info_line(rc, PIPE)
        ok = (f"herrumbre {stage}" in line and f"ciclo {cycle}" in line
              and speed in line and "tier iron, 4 items/ciclo, 8 items/s" in line)
        state = block_is(rc, PIPE, "iron_line_pipe", f"rust={stage}")
        good = good and ok and state
        detail.append(f"{stage}:{ok}/{state}:{line[:90]}")
    # Oro y Netherite no tienen la propiedad rust.
    clean(rc)
    rc.cmd(f"setblock {pos(PIPE)} linepipes:gold_line_pipe")
    gold_no_rust = not command_ok(rc, f"execute if block {pos(PIPE)} linepipes:gold_line_pipe[rust=new]")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:netherite_line_pipe")
    nether_no_rust = not command_ok(rc, f"execute if block {pos(PIPE)} linepipes:netherite_line_pipe[rust=new]")
    check("v1.2.9-Hierro etapas: info muestra herrumbre new/oxidized/corroded con ciclo 10/15/20 ticks y 8/5.33/4 items/s efectivos en 1x; Oro y Netherite no tienen rust",
          good and gold_no_rust and nether_no_rust, " | ".join(detail) + f" oro={gold_no_rust} netherite={nether_no_rust}")


def test_ticks_and_wax_bot(rc, bot, check):
    clean(rc)
    p = PIPE
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe[rust=new,waxed=false]")
    rc.cmd(f"linepipes port {pos(p)} west install iron")
    time.sleep(0.1)
    # Nuevo con contador casi al umbral avanza a oxidada y luego a corroida.
    rc.cmd(f"linepipes oxidation {pos(p)} 23995")
    time.sleep(0.65)
    ox = block_is(rc, p, "iron_line_pipe", "rust=oxidized")
    rc.cmd(f"linepipes oxidation {pos(p)} 23995")
    time.sleep(0.65)
    corr = block_is(rc, p, "iron_line_pipe", "rust=corroded")
    # Encerada: congela la etapa aunque el contador este al limite.
    rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe[rust=oxidized,waxed=true]")
    time.sleep(0.1)
    rc.cmd(f"linepipes oxidation {pos(p)} 23995")
    time.sleep(0.65)
    frozen = block_is(rc, p, "iron_line_pipe", "rust=oxidized,waxed=true")
    # Bot: panal sobre Hierro lo encierra y consume 1.
    bot_reset(rc, bot, x=3.5, z=0.5)
    rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe[rust=new,waxed=false]")
    give_hand(rc, bot, "minecraft:honeycomb", 2)
    time.sleep(0.2)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.35)
    waxed = block_is(rc, p, "iron_line_pipe", "waxed=true")
    honey_left = player_items(rc).get("minecraft:honeycomb", 0)
    # La propiedad oxidation ya no existe en Hierro (estado ligero).
    no_legacy_prop = not command_ok(rc, f"execute if block {pos(p)} linepipes:iron_line_pipe[oxidation=none]")
    check("v1.2.9-Hierro avance y panal: OxidationTicks avanza new->oxidized->corroded a los 24000 ticks (config); encerado con panal (bot) congela y consume 1 panal",
          ox and corr and frozen and waxed and honey_left == 1 and no_legacy_prop,
          f"ox={ox} corr={corr} frozen={frozen} waxed={waxed} honey={honey_left} no_legacy={no_legacy_prop}")


def test_axe_scraping_bot(rc, bot, check):
    clean(rc)
    p = PIPE
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe[rust=corroded,waxed=false]")
    rc.cmd(f"linepipes port {pos(p)} west install iron")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give_hand(rc, bot, "minecraft:iron_axe", 1)
    time.sleep(0.25)
    d0 = selected_damage(rc)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.35)
    iron_down = block_is(rc, p, "iron_line_pipe", "rust=oxidized")
    iron_port_kept = command_ok(rc, f"execute if block {pos(p)} linepipes:iron_line_pipe[west=true]")
    d1 = selected_damage(rc)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.35)
    iron_new = block_is(rc, p, "iron_line_pipe", "rust=new")
    d2 = selected_damage(rc)
    # En etapa nueva el hacha no hace nada (ni durabilidad ni rompe).
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.3)
    still_new = block_is(rc, p, "iron_line_pipe", "rust=new")
    d3 = selected_damage(rc)
    # Hierro encerado: el hacha quita la cera primero sin bajar etapa.
    rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe[rust=oxidized,waxed=true]")
    time.sleep(0.15)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.35)
    wax_off = block_is(rc, p, "iron_line_pipe", "rust=oxidized,waxed=false")
    d4 = selected_damage(rc)
    # Cobre: raspar oxidado baja a weathered y encerado quita cera.
    rc.cmd(f"setblock {pos(p)} linepipes:line_pipe[oxidation=oxidized,waxed=false]")
    time.sleep(0.15)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.35)
    copper_down = block_is(rc, p, "line_pipe", "oxidation=weathered")
    rc.cmd(f"setblock {pos(p)} linepipes:line_pipe[oxidation=exposed,waxed=true]")
    time.sleep(0.15)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.35)
    copper_wax_off = block_is(rc, p, "line_pipe", "oxidation=exposed,waxed=false")
    # Cobre nuevo: sin efecto.
    rc.cmd(f"setblock {pos(p)} linepipes:line_pipe[oxidation=none,waxed=false]")
    time.sleep(0.15)
    d_before = selected_damage(rc)
    bot.cmd(f"USE {pos(p)} 4")
    time.sleep(0.3)
    copper_new_same = (block_is(rc, p, "line_pipe", "oxidation=none")
                       and selected_damage(rc) == d_before)
    ok = (iron_down and iron_port_kept and iron_new and still_new
          and d1 == d0 + 1 and d2 == d1 + 1 and d3 == d2
          and wax_off and d4 == d3 + 1
          and copper_down and copper_wax_off and copper_new_same)
    check("v1.2.9-hacha bot: raspa Hierro corroido->oxidado->nuevo y Cobre oxidado->desgastado; en nueva no hace nada; en encerada quita cera sin bajar etapa; gasta 1 de durabilidad por uso y conserva tuberia/puerto",
          ok, f"iron_down={iron_down} port={iron_port_kept} new={iron_new} still={still_new} "
              f"damage={d0}->{d1}->{d2}->{d3}->{d4} wax_off={wax_off} "
              f"copper_down={copper_down} copper_wax={copper_wax_off} copper_new={copper_new_same}")


def test_natural_speeds(rc, check):
    measured = {}
    for stage in ("new", "oxidized", "corroded"):
        setup_line(rc, f"rust={stage},waxed=false")
        fill(rc, SRC, "minecraft:iron_ingot", 64, 1)
        time.sleep(4.2)
        measured[stage] = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    new, ox, corr = measured["new"], measured["oxidized"], measured["corroded"]
    ok = new >= 28 and 16 <= ox < new and 8 <= corr < ox and new > corr * 1.4
    check("v1.2.9-Hierro velocidad natural medida en 1x: nueva ~8 items/s > oxidada ~5.33 > corroida ~4 (4.2 s reales)",
          ok, f"items_4.2s={measured} rates~{new/4.2:.2f}/{ox/4.2:.2f}/{corr/4.2:.2f}")


def test_round_robin_rusted(rc, check):
    clean(rc)
    p = (1, 100, 0)
    src = (0, 100, 0)
    outs = [(2, 100, 0), (1, 100, -1), (1, 100, 1)]
    rc.cmd(f"setblock {pos(src)} minecraft:barrel")
    rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe[rust=corroded,waxed=false]")
    rc.cmd(f"linepipes arrow {pos(p)} west in")
    rc.cmd(f"linepipes port {pos(p)} west install iron")
    for i, (face, c) in enumerate(zip(("east", "north", "south"), outs)):
        rc.cmd(f"setblock {pos(c)} minecraft:barrel")
        rc.cmd(f"linepipes arrow {pos(p)} {face} out")
        rc.cmd(f"linepipes port {pos(p)} {face} install iron")
        rc.cmd(f"linepipes order {pos(p)} {face} {i}")
    time.sleep(0.25)
    fill(rc, src, "minecraft:iron_ingot", 12, 1)
    seq = []
    for _ in range(12):
        if count_items(rc, src) == {} and sum(count_items(rc, c).get("minecraft:iron_ingot", 0) for c in outs) >= 12:
            break
        seq.append(moved_in_run(rc, p))
        time.sleep(0.04)
    time.sleep(0.2)
    counts = [count_items(rc, c).get("minecraft:iron_ingot", 0) for c in outs]
    line = info_line(rc, p)
    ok = counts == [4, 4, 4] and "herrumbre corroded" in line
    check("v1.2.9-Hierro corroido conserva el round-robin local: 12 items en 3 salidas dan 4/4/4 (la herrumbre solo baja velocidad, no cambia el reparto)",
          ok, f"counts={counts} seq={seq} line={line}")


def test_legacy_iron(rc, check):
    clean(rc)
    # Tuberia de Hierro de mundo viejo: sin NBT de contador ni propiedad rust.
    rc.cmd(f"setblock {pos(PIPE)} linepipes:iron_line_pipe")
    time.sleep(0.1)
    new_state = block_is(rc, PIPE, "iron_line_pipe", "rust=new,waxed=false")
    wear_zero = "0" in rc.cmd(f"data get block {pos(PIPE)} OxidationTicks") or "Found no" in rc.cmd(f"data get block {pos(PIPE)} OxidationTicks")
    # NBT sin OxidationTicks ni GoldWear: carga sin crash.
    rc.cmd(f"data merge block {pos(PIPE)} {{OxidationTicks:0}}")
    time.sleep(0.1)
    alive = command_ok(rc, f"execute if block {pos(PIPE)} linepipes:iron_line_pipe")
    check("v1.2.9-Hierro NBT viejo: tuberia de Hierro sin rust/contador carga como new sin encerar y sin crashear",
          new_state and more_true(wear_zero) and alive,
          f"new={new_state} zero={wear_zero} alive={alive}")


def more_true(v):
    return v is not False


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    bot = None
    try:
        test_stages_info(rc, check)
        test_natural_speeds(rc, check)
        test_round_robin_rusted(rc, check)
        test_legacy_iron(rc, check)
        if bot_available():
            bot = PortBot()
            try:
                test_ticks_and_wax_bot(rc, bot, check)
                test_axe_scraping_bot(rc, bot, check)
            finally:
                bot.close()
                bot = None
        else:
            check("v1.2.9-Hierro bot panal", None, "OMITIDA: falta mineflayer")
            check("v1.2.9-hacha bot", None, "OMITIDA: falta mineflayer")
    finally:
        clean(rc)
        if bot is not None:
            bot.close()
        rc.sock.close()

    print("\n=== RESUMEN v1.2.9 herrumbre Hierro y raspado ===")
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
