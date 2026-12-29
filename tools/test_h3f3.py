"""Pruebas H3-F3 (LinePipes 0.9.0): propiedades de Cobre, Oro y Netherite.

Cubre:
  1. Estaticas: oxidacion/encerado del Cobre (etapas, blockstate, 39 modelos y
     texturas), impulso del Oro (ciclo 5 ticks), capacidad de Netherite por
     grosor (64/128/256/512), ausencia de tope fijo de 64 en freeSpaceFor,
     check_models y documentacion.
  2. Servidor: etapas de oxidacion y alargamiento del ciclo 10/20/40/80 ticks,
     avance real por ticks, encerado con panal (bot) que congela la oxidacion,
     ralentizacion natural del Cobre, impulso natural del Oro (64 items/s),
     capacidad de Netherite 1x/2x/4x/8x y transferencia con handler de slots de
     limite 1024 (mod auxiliar tools/h3f3_testmod) sin tope fijo de 64.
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
from test_v050 import (
    PortBot, bot_available, bot_reset, clean, give_bot, player_items,
    pos, BOT_NAME,
)

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
SRC = (0, 100, 0)
PIPE = (1, 100, 0)
DST = (2, 100, 0)


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    return command_ok(rc, f"execute if block {pos(p)} linepipes:{block}{suffix}")


def moved_once(rc, origin):
    body = rc.cmd(f"linepipes run {pos(origin)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def info_line(rc, origin):
    body = rc.cmd(f"linepipes info {pos(origin)}")
    for line in body.splitlines():
        if line.startswith("Red de "):
            return line
    return body


def setup_single(rc, pipe_block, port_tier, item, amount=20, props=""):
    clean(rc)
    suffix = f"[{props}]" if props else ""
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:{pipe_block}{suffix}")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    rc.cmd(f"linepipes port {pos(PIPE)} west install {port_tier}")
    rc.cmd(f"linepipes port {pos(PIPE)} east install {port_tier}")
    fill(rc, SRC, item, amount, 1 if amount <= 64 else (amount + 63) // 64)
    time.sleep(0.12)


def test_static_contract(check):
    problems = []
    oxidation = read(os.path.join(JAVA_DIR, "CopperOxidation.java"))
    pipe = read(os.path.join(JAVA_DIR, "PipeBlock.java"))
    entity = read(os.path.join(JAVA_DIR, "PipeBlockEntity.java"))
    tier = read(os.path.join(JAVA_DIR, "PipeTier.java"))
    network = read(os.path.join(JAVA_DIR, "LineNetwork.java"))
    for needle in ('NONE("none", 0)', 'EXPOSED("exposed", 1)', 'WEATHERED("weathered", 2)',
                   'OXIDIZED("oxidized", 3)', 'TICKS_PER_STAGE = 12_000',
                   'LinePipes.TRANSFER_INTERVAL << stage'):
        if needle not in oxidation:
            problems.append(f"CopperOxidation sin {needle}")
    for needle in ('EnumProperty<CopperOxidation> OXIDATION', 'BooleanProperty WAXED',
                   'Items.HONEYCOMB', 'SoundEvents.HONEYCOMB_WAX_ON',
                   'state.setValue(WAXED, Boolean.TRUE)'):
        if needle not in pipe:
            problems.append(f"PipeBlock sin {needle}")
    for needle in ('tickOxidation', 'oxidationTicks++', 'OxidationTicks',
                   'state.setValue(PipeBlock.OXIDATION, stage.next())'):
        if needle not in entity:
            problems.append(f"PipeBlockEntity sin {needle}")
    for needle in ('GOLD_IMPULSE_TICKS = 5', 'COPPER_CAP_PER_SECOND = 32',
                   'itemsPerCycleAtThickness', 'itemsPerSecondAtThickness',
                   'case NETHERITE -> itemsPerCycle * factor'):
        if needle not in tier:
            problems.append(f"PipeTier sin {needle}")
    if 'Math.min(stack.getMaxStackSize(), 64)' in network or ', 64)' in network:
        problems.append("LineNetwork conserva tope fijo 64")
    for needle in ('int stackLimit = stack.getMaxStackSize();',
                   'handler.getSlotLimit(slot)', 'component.naturalIntervalTicks()',
                   'CopperOxidation.byStage(oxidationStage).cycleTicks()'):
        if needle not in network:
            problems.append(f"LineNetwork sin {needle}")
    # 39 modelos y 12 texturas nuevas de oxidacion del Cobre.
    models = os.path.join(ASSETS, "models", "block")
    tex = os.path.join(ASSETS, "textures", "block")
    for stage in ("exposed", "weathered", "oxidized"):
        prefix = f"copper_{stage}_"
        for kind in ("core", "arm", "cap", "frame"):
            if not os.path.isfile(os.path.join(tex, f"{prefix}pipe_{kind}.png")):
                problems.append(f"falta textura {prefix}pipe_{kind}.png")
    bindings = json.loads(read(os.path.join(ASSETS, "model_bindings.json"))).get("blocks", {})
    blockstate = json.loads(read(os.path.join(ASSETS, "blockstates", "line_pipe.json")))
    if blockstate != {"variants": {"": {"model": "linepipes:block/geo/proxy"}}}:
        problems.append("blockstate cobre no es la variante proxy unica")
    for pid in ("line_pipe", "line_pipe_2x", "line_pipe_4x", "line_pipe_8x"):
        entry = bindings.get(pid, {})
        stages_seen = set(entry.get("palettes", {}).keys())
        if entry.get("palette_property") != "oxidation" or stages_seen != {"none", "exposed", "weathered", "oxidized"}:
            problems.append(f"enlace {pid}: etapas de oxidacion inesperadas {sorted(stages_seen)}")
        elif entry["palettes"]["exposed"].get("frame") != "linepipes:block/copper_exposed_pipe_frame":
            problems.append(f"paleta exposed de {pid} no usa copper_exposed_pipe_frame")
    if not os.path.isfile(os.path.join(models, "geo", "item_1x_core.json")):
        problems.append("falta plantilla geo/item_1x_core")
    check_models = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                                  cwd=ROOT, capture_output=True, text=True, timeout=90)
    models_out = (check_models.stdout or "") + (check_models.stderr or "")
    if check_models.returncode != 0 or "OK:" not in models_out:
        problems.append("check_models fallo: " + models_out[-200:])
    lang = json.loads(read(os.path.join(ASSETS, "lang", "es_es.json")))
    for key in ("linepipes.message.waxed", "linepipes.message.already_waxed"):
        if key not in lang:
            problems.append(f"es_es sin {key}")
    readme = read(os.path.join(ROOT, "README.md")).lower()
    diseno = read(os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md")).lower()
    for label, text in (("README", readme), ("DISENO", diseno)):
        for needle in ("oxidaci",
                       "panal", "5 ticks", "512", "getslotlimit" if label == "README" else "getslotlimit(slot)"):
            if needle not in text:
                problems.append(f"{label} sin {needle}")
    check("H3-F3 estatico: etapas/modelos de oxidacion del Cobre, encerado con panal, impulso Oro 5 ticks, capacidad Netherite 64/128/256/512 y freeSpaceFor sin tope fijo de 64",
          not problems, "; ".join(problems))


def test_copper_oxidation_stages_and_info(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    rc.cmd(f"linepipes port {pos(PIPE)} west install copper")
    rc.cmd(f"linepipes port {pos(PIPE)} east install copper")
    expected = {
        "exposed": ("20 ticks", "1 items/s efectivos"),
        "weathered": ("40 ticks", "0.50 items/s efectivos"),
        "oxidized": ("80 ticks", "0.25 items/s efectivos"),
    }
    good = True
    detail = []
    for stage, (cycle, speed) in expected.items():
        rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe[oxidation={stage},waxed=false]")
        time.sleep(0.08)
        line = info_line(rc, PIPE)
        info_ok = (f"oxidacion {stage}" in line and f"ciclo {cycle}" in line
                   and speed in line and "tier copper, 1 items/ciclo, 2 items/s" in line)
        state_ok = block_is(rc, PIPE, "line_pipe", f"oxidation={stage}")
        ports_ok = command_ok(rc, f"execute if block {pos(PIPE)} linepipes:line_pipe[west=true,east=true]")
        if not (info_ok and state_ok and ports_ok):
            good = False
        detail.append(f"{stage}:{info_ok}/{state_ok}/{ports_ok}")
    check("H3-F3 Cobre etapas: oxidation none/exposed/weathered/oxidized existe en blockstate, conserva puertos y /linepipes info reporta ciclo 10/20/40/80 ticks y velocidad efectiva 2/1/0.50/0.25",
          good, " ".join(detail))


def test_copper_ages_and_wax_freezes(rc, check):
    # 1) Sin encerar: con 11995 ticks acumulados, en ~0.6 s (12 ticks) pasa a exposed.
    setup_single(rc, "line_pipe", "copper", "minecraft:copper_ingot", 1)
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe[oxidation=none,waxed=false]")
    time.sleep(0.08)
    rc.cmd(f"data merge block {pos(PIPE)} {{OxidationTicks:11995}}")
    time.sleep(0.7)
    aged = block_is(rc, PIPE, "line_pipe", "oxidation=exposed")
    # 2) Encerada: el mismo contador no avanza y la etapa queda congelada.
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe[oxidation=none,waxed=true]")
    time.sleep(0.08)
    rc.cmd(f"data merge block {pos(PIPE)} {{OxidationTicks:11995}}")
    time.sleep(0.7)
    frozen = block_is(rc, PIPE, "line_pipe", "oxidation=none,waxed=true")
    # 3) Encerado real con panal usando el bot (si mineflayer esta disponible).
    wax_bot = None
    if bot_available():
        clean(rc)
        rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
        time.sleep(0.08)
        bot = PortBot()
        try:
            bot_reset(rc, bot, x=3.5, z=0.5)
            give_bot(rc, "minecraft:honeycomb", 2, 8)
            time.sleep(0.15)
            bot.cmd("HAND 8")
            use = bot.cmd(f"USE {pos(PIPE)} 4")
            time.sleep(0.3)
            inv = player_items(rc)
            wax_bot = (use.get("ok") and block_is(rc, PIPE, "line_pipe", "waxed=true")
                       and inv.get("minecraft:honeycomb", 0) == 1)
        finally:
            bot.close()
    else:
        wax_bot = None
    ok = aged and frozen and (wax_bot is not False)
    check("H3-F3 Cobre oxidacion y panal: el contador OxidationTicks avanza de etapa en 12000 ticks sin encerar; encerado (waxed=true) congela la etapa; clic derecho con panal encierra y consume 1 panal",
          ok, f"aged={aged} frozen={frozen} wax_bot={wax_bot}")


def test_copper_slows_naturally(rc, check):
    # Unoxidized (10 ticks/ciclo = 2/s) vs oxidado (80 ticks/ciclo = 0.25/s) en ~2.3 s.
    setup_single(rc, "line_pipe", "copper", "minecraft:copper_ingot", 20)
    time.sleep(2.3)
    fresh = count_items(rc, DST).get("minecraft:copper_ingot", 0)
    setup_single(rc, "line_pipe", "copper", "minecraft:copper_ingot", 20, "oxidation=oxidized")
    time.sleep(2.3)
    oxidized = count_items(rc, DST).get("minecraft:copper_ingot", 0)
    ok = fresh >= 3 and oxidized <= 1 and fresh > oxidized * 2
    check("H3-F3 Cobre ralentiza: en ~2.3 s el cobre sin oxidar mueve varios objetos (>=3) y el oxidado casi ninguno (<=1)",
          ok, f"sin_oxidar={fresh} oxidado={oxidized}")


def test_gold_impulse(rc, check):
    # Info y comando capacity.
    setup_single(rc, "gold_line_pipe", "gold", "minecraft:iron_ingot", 192)
    gold_line = info_line(rc, PIPE)
    gold_info_ok = ("tier gold, 16 items/ciclo, 32 items/s" in gold_line
                    and "impulso x2: ciclo 5 ticks, 64 items/s efectivos" in gold_line)
    cap_gold = rc.cmd("linepipes capacity gold 1")
    cap_ok = "16 items/ciclo, 64 items/s efectivos" in cap_gold
    # Natural: en ~1.3 s el Oro mueve >= 64 (4 ciclos x 16) y bastante mas que Hierro.
    time.sleep(1.3)
    gold_moved = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    setup_single(rc, "iron_line_pipe", "iron", "minecraft:iron_ingot", 192)
    time.sleep(1.3)
    iron_moved = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    natural_ok = gold_moved >= 64 and gold_moved > iron_moved * 3
    check("H3-F3 Oro impulso: presupuesto 16/ciclo con cadencia natural de 5 ticks (64 items/s, x2); en ~1.3 s mueve >=64 frente a ~8-16 del Hierro",
          gold_info_ok and cap_ok and natural_ok,
          f"gold_line={gold_line!r} cap={cap_gold!r} gold={gold_moved} iron={iron_moved}")


def test_netherite_capacity_scaling(rc, check):
    got = {}
    for thickness, expected in ((1, 64), (2, 128), (4, 256), (8, 512)):
        reply = rc.cmd(f"linepipes capacity netherite {thickness}")
        got[thickness] = reply
        per_cycle = expected // 2
        if f"{per_cycle} items/ciclo, {expected} items/s efectivos" not in reply:
            got["bad"] = reply
    copper8 = rc.cmd("linepipes capacity copper 8")
    copper_ok = "16 items/ciclo, 32 items/s efectivos" in copper8
    # Transferencia real 1x: 32 items/ciclo.
    setup_single(rc, "netherite_line_pipe", "netherite", "minecraft:iron_ingot", 128)
    moved = moved_once(rc, PIPE)
    ok = "bad" not in got and copper_ok and moved == 32
    check("H3-F3 Netherite capacidad: comando capacity da 1x=64, 2x=128, 4x=256 y 8x=512 items/s (32/64/128/256 por ciclo); Cobre 8x topa en 32 items/s; 1x mueve 32 por ciclo",
          ok, f"got={got} copper8={copper8!r} moved={moved}")


def test_big_stack_handler_no_64_cap(rc, check):
    if not bot_available():
        pass
    # Detectar si el mod auxiliar h3test esta cargado en el servidor.
    probe = rc.cmd(f"setblock 6 100 0 h3test:big_barrel")
    available = "changed" in probe.lower() or "test passed" in probe.lower()
    if not available:
        rc.cmd("setblock 6 100 0 minecraft:air")
        check("H3-F3 Bigger Stacks: handler de prueba con limite de slot 1024 y stack maximo 1024 (mod auxiliar tools/h3f3_testmod)",
              None, "OMITIDA: el servidor no tiene instalado el mod de prueba h3test")
        return
    # A) Destino con stack grande preexistente (100 big_stack): el viejo tope 64 lo
    #    habria visto lleno (limite 64 < 100); ahora tiene 924 de hueco y acepta 32.
    clean(rc)
    src, pipe, dst = (0, 100, 0), PIPE, (2, 100, 0)
    rc.cmd(f"setblock {pos(src)} h3test:big_barrel")
    rc.cmd(f"setblock {pos(pipe)} linepipes:netherite_line_pipe")
    rc.cmd(f"setblock {pos(dst)} h3test:big_barrel")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    rc.cmd(f"linepipes port {pos(pipe)} west install netherite")
    rc.cmd(f"linepipes port {pos(pipe)} east install netherite")
    time.sleep(0.12)
    rc.cmd(f"h3test fill {pos(src)} 1024")
    rc.cmd(f"h3test fill {pos(dst)} 100")
    time.sleep(0.1)
    moved1 = moved_once(rc, pipe)
    src_after = int(re.search(r"count=(\d+)", rc.cmd(f"h3test count {pos(src)}")).group(1))
    dst_after = int(re.search(r"count=(\d+)", rc.cmd(f"h3test count {pos(dst)}")).group(1))
    # Pueden colarse ciclos naturales entre comandos; se exige que el forzado
    # mueva 32 y que el balance origen/destino sea exacto (el viejo tope 64
    # habria visto lleno el destino con 100 y habria movido 0).
    big_ok = (moved1 == 32 and (1024 - src_after) == (dst_after - 100)
              and src_after <= 992 and dst_after >= 132)
    # B) Destino limitado a 64 (barril vanilla): aunque el stack sea 1024, solo caben 64.
    clean(rc)
    rc.cmd(f"setblock {pos(src)} h3test:big_barrel")
    rc.cmd(f"setblock {pos(pipe)} linepipes:netherite_line_pipe")
    rc.cmd(f"setblock {pos(dst)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    rc.cmd(f"linepipes port {pos(pipe)} west install netherite")
    rc.cmd(f"linepipes port {pos(pipe)} east install netherite")
    time.sleep(0.12)
    rc.cmd(f"h3test fill {pos(src)} 1024")
    time.sleep(0.1)
    moved_cycles = [moved_once(rc, pipe) for _ in range(2)]
    time.sleep(0.05)
    barrel = count_items(rc, dst).get("h3test:big_stack", 0)
    raw = rc.cmd(f"data get block {pos(dst)} Items")
    slot_counts = [int(value) for value in re.findall(r"Count:\s*(\d+)b", raw)]
    slot_ok = (sum(moved_cycles) >= 64 and barrel >= 64 and slot_counts
               and max(slot_counts) == 64 and all(value <= 64 for value in slot_counts))
    check("H3-F3 Bigger Stacks: handler de slots con limite 1024 acepta 32/objeto con stack previo de 100 (sin tope 64) y el barril vanilla limita a 64 aunque el stack maximo sea 1024",
          big_ok and slot_ok,
          f"A:moved={moved1} src={src_after} dst={dst_after} B:cycles={moved_cycles} barrel={barrel} slots={slot_counts[:6]}")
    rc.cmd("setblock 6 100 0 minecraft:air")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_contract(check)

    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        test_copper_oxidation_stages_and_info(rc, check)
        test_copper_ages_and_wax_freezes(rc, check)
        test_copper_slows_naturally(rc, check)
        test_gold_impulse(rc, check)
        test_netherite_capacity_scaling(rc, check)
        test_big_stack_handler_no_64_cap(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN H3-F3 ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
