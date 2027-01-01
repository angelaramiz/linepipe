"""Pruebas de LinePipes 0.7.0: 4 tiers de tuberias y puertos.

Cubre:
  1. Estaticas: check_models.py con los 4 tiers, contrato de PipeTier/PipeBlock/
     PipeBlockEntity/LineNetwork/PortFilter/PortMenu/PipePortRenderer, textos
     de tier y velocidad sin solapes en en_us/es_es/es_mx y documentacion 0.7.0.
  2. Servidor Forge 1.20.1 con RCON (+ bot mineflayer para GUI, llave y roturas):
     - no conexion entre tuberias de tiers distintos y lineas paralelas aisladas;
     - velocidad exacta por ciclo de los 4 tiers (1, 4, 16, 32 items cada 10 ticks)
       y cadencia natural de ticks;
     - combinaciones mixtas puerto/tuberia (restringe el tier mas bajo, fuente o
       destino) y lote repartido entre varios stacks y varios destinos;
     - presupuesto compartido por red y round-robin entre fuentes, incluido un
       fuente de tier menor que consume su limite y deja el resto al otro;
     - slots de filtro por tier (3, 6, 9, 15), allows() solo con slots activos,
       GUI unica por tier, quickMove y rechazo de reemplazo de puerto;
     - drops exactos del item de cada PortTier al retirar (llave agachada o mano
       vacia) y al romper en supervivencia, y sin drops en creativo;
     - migracion NBT desde 0.6.0 (Ports=1 sin PortTiers -> COPPER) y persistencia
       de PortTiers/filtros tras descargar y recargar el chunk.

Uso: python tools/test_v070.py
Requiere el servidor Forge encendido con RCON en 127.0.0.1:25575 y password
prueba123. Las pruebas de GUI/llave/rotura usan tools/bot/ (node + mineflayer);
si no esta disponible se marcan como OMITIDAS.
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
    PortBot, bot_available, bot_reset, clean, filter_items, player_items,
    int_array, port_bytes, drops, kill_drops, pos, give_bot, BOT_NAME,
)
from test_v031 import break_with_bot

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
LANG_DIR = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "lang")
TOOLS_DIR = TOOLS
CHANGELOG_PATH = os.path.join(ROOT, "CHANGELOG.md")
README_PATH = os.path.join(ROOT, "README.md")
DOCS_DIR = os.path.join(ROOT, "docs")

DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)
FAR_CHUNK = "1600 1600"
FAR_PIPE = (1604, 100, 1604)
FAR_INV = (1603, 100, 1604)

TIERS = [
    ("copper", "line_pipe", "port", 1, 3, 2, 0),
    ("iron", "iron_line_pipe", "iron_port", 4, 6, 8, 1),
    ("gold", "gold_line_pipe", "gold_port", 16, 9, 32, 2),
    ("netherite", "netherite_line_pipe", "netherite_port", 32, 15, 64, 3),
]
TIER_BY_ID = {tid: (pipe, port, per_cycle, slots, per_sec, ordinal)
              for tid, pipe, port, per_cycle, slots, per_sec, ordinal in TIERS}
PORT_ITEM = {tid: f"linepipes:{port}" for tid, _, port, *_ in TIERS}
FILTER_ITEMS = [
    "minecraft:iron_ingot", "minecraft:gold_ingot", "minecraft:copper_ingot",
    "minecraft:diamond", "minecraft:emerald", "minecraft:lapis_lazuli",
    "minecraft:coal", "minecraft:redstone", "minecraft:quartz",
    "minecraft:netherite_ingot", "minecraft:amethyst_shard", "minecraft:iron_block",
    "minecraft:gold_block", "minecraft:copper_block", "minecraft:lapis_block",
    "minecraft:redstone_block",
]


def text_width(text):
    total = 0
    for char in text:
        if char == " ":
            total += 4
        elif char in "il.,:;'|!()[]":
            total += 4
        elif char == "·":
            total += 5
        else:
            total += 6
    return total


def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def tier_bytes(rc, pipe):
    body = rc.cmd(f"data get block {pos(pipe)} PortTiers")
    match = re.search(r"\[B;\s*([^\]]*)\]", body)
    if not match:
        return []
    return [int(value) for value in re.findall(r"(-?\d+)", match.group(1))]


def moved_in_run(rc, origin):
    body = rc.cmd(f"linepipes run {pos(origin)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def setup_single(rc, pipe_block, src_tier, sink_tier=None):
    """Tubo unico entre barriles oeste (fuente) y este (destino)."""
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:{pipe_block}")
    rc.cmd(f"setblock {pos((2, 100, 0))} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos((1, 100, 0))} west in")
    rc.cmd(f"linepipes arrow {pos((1, 100, 0))} east out")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install {src_tier}")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} east install {sink_tier or src_tier}")
    time.sleep(0.08)
    return (1, 100, 0)


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def measure_cycles(rc, origin, sources, dst, cycles, refill, item="minecraft:iron_ingot"):
    """Mide `cycles` ciclos forzados seguidos sin contaminacion de ticks naturales.

    Devuelve (moved_list, losses, gain) o None si un tick natural se colo entre
    las lecturas (se detecta porque lo movido no cuadra con lo perdido/ganado).
    """
    for _ in range(12):
        refill()
        before = [count_items(rc, source).get(item, 0) for source in sources]
        before_dst = count_items(rc, dst).get(item, 0)
        moved_list = [moved_in_run(rc, origin) for _ in range(cycles)]
        after = [count_items(rc, source).get(item, 0) for source in sources]
        after_dst = count_items(rc, dst).get(item, 0)
        losses = [before[i] - after[i] for i in range(len(sources))]
        gain = after_dst - before_dst
        if sum(moved_list) == sum(losses) == gain:
            return moved_list, losses, gain
    return None


def setup_parallel_tiers(rc):
    clean(rc)
    # H8-F8: dos lineas de metales distintos comparten conexion directa si se
    # tocan; se deja una fila vacia (z=1) para que sigan siendo paralelas aisladas.
    for z, pipe_block, port, item, amount in (
            (0, "line_pipe", "copper", "minecraft:copper_ingot", 8),
            (2, "iron_line_pipe", "iron", "minecraft:iron_ingot", 16)):
        rc.cmd(f"setblock {pos((0, 100, z))} minecraft:barrel")
        rc.cmd(f"setblock {pos((1, 100, z))} linepipes:{pipe_block}")
        rc.cmd(f"setblock {pos((2, 100, z))} minecraft:barrel")
        rc.cmd(f"linepipes arrow {pos((1, 100, z))} west in")
        rc.cmd(f"linepipes arrow {pos((1, 100, z))} east out")
        rc.cmd(f"linepipes port {pos((1, 100, z))} west install {port}")
        rc.cmd(f"linepipes port {pos((1, 100, z))} east install {port}")
        fill(rc, (0, 100, z), item, amount, 1)
    time.sleep(0.1)


# ---------------------------------------------------------------------------
# 1. Comprobaciones estaticas
# ---------------------------------------------------------------------------

def test_static_contract(check):
    result = subprocess.run([sys.executable, os.path.join(TOOLS_DIR, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=60)
    output = (result.stdout or "") + (result.stderr or "")
    sources = {name: read(os.path.join(JAVA_DIR, name)) for name in (
        "PipeTier.java", "PipeBlock.java", "PipeBlockEntity.java", "LineNetwork.java",
        "PortFilter.java", "PortMenu.java", "PortScreen.java", "PipePortRenderer.java",
        "LinePipes.java", "PortItem.java", "PipeWrenchItem.java", "LooseAdoption.java",
    )}
    tier_java_ok = all(
        re.search(r'%s\("%s",\s*"%s",\s*"%s",\s*%d,\s*%d,\s*%d,\s*%d,' % (
            tid.upper(), tid, pipe, port, per_cycle, slots,
            1 if tid == "copper" else (2 if tid == "iron" else 3),
            3 if tid != "netherite" else 5), sources["PipeTier.java"])
        for tid, pipe, port, per_cycle, slots, _, _ in TIERS)
    contract = (
        "MAX_SIZE = 15" in sources["PortFilter.java"]
        and "portTier.filterSlots()" in sources["PortMenu.java"]
        and "portTier.filterCols()" in sources["PortMenu.java"]
        and "filterGridX()" in sources["PortMenu.java"]
        and "PortTiers" in sources["PipeBlockEntity.java"]
        and "portTier(direction)" in sources["PipePortRenderer.java"]
        and "portOverrides(" in sources["PipePortRenderer.java"]
        and "other.thickness() == ownThickness" in sources["PipeBlock.java"]
        and "effectivePerCycle" in sources["LineNetwork.java"]
        and "itemsPerCycleAtThickness(" in sources["LineNetwork.java"]
        and "itemsPerCycleAtThickness(" in read(os.path.join(JAVA_DIR, "PipeTransit.java"))
        and "pipeItemFor(tier, thickness)" in sources["LinePipes.java"]
        and "portItemFor(tier)" in sources["LinePipes.java"]
        and "portItemFor(loose.portTier(face))" in sources["LooseAdoption.java"]
        and "installPort(face, tier)" in sources["PortItem.java"]
        and "uninstallPort(level, port, player)" in sources["PipeWrenchItem.java"]
    )
    ok = (result.returncode == 0 and "OK:" in output and "4 tiers" in output
          and tier_java_ok and contract)
    check("Estatico 0.7.0: check_models en verde, 4 tiers en PipeTier y contrato de red/puertos/renderer",
          ok, f"rc={result.returncode} salida={output.strip()[:220]!r} "
              f"tiers={tier_java_ok} contrato={contract}")


def test_static_texts_layout_docs(check):
    langs = {name: load_json(os.path.join(LANG_DIR, name + ".json"))
             for name in ("en_us", "es_es", "es_mx")}
    same_keys = set(langs["en_us"]) == set(langs["es_es"]) == set(langs["es_mx"])
    en, es, mx = langs["en_us"], langs["es_es"], langs["es_mx"]
    tier_keys = [f"linepipes.tier.{tid}" for tid, *_ in TIERS]
    translated = all(key in en and key in es and key in mx
                     and es[key] != en[key] and mx[key] != en[key] for key in tier_keys)
    too_wide = []
    for lang_name, lang in langs.items():
        pattern = lang["linepipes.port.tier_line"]
        for key in tier_keys:
            for speed in (2, 8, 32, 64):
                text = pattern % (lang[key], speed)
                if text_width(text) > 200 - 2 * 8:
                    too_wide.append(f"{lang_name}:{key}:{speed}:{text}")
    screen_src = read(os.path.join(JAVA_DIR, "PortScreen.java"))
    menu_src = read(os.path.join(JAVA_DIR, "PortMenu.java"))
    gui_ok = ("linepipes.port.tier_line" in screen_src
              and "menu.portTier().label()" in screen_src
              and "menu.effectiveSpeed()" in screen_src
              and "ellipsize(tierLine" in screen_src
              and "DATA_EFFECTIVE_SPEED" in menu_src
              and "Math.min(" in menu_src
              and "installed.itemsPerCycleAtThickness(thickness.multiplier())" in menu_src
              and "pipeTier.itemsPerCycleAtThickness(thickness.multiplier())" in menu_src)

    props = read(os.path.join(ROOT, "gradle.properties"))
    version_match = re.search(r"^mod_version=(\d+\.\d+\.\d+)\s*$", props, re.M)
    version = version_match.group(1) if version_match else None
    version_ok = version is not None
    changelog = read(CHANGELOG_PATH)
    docs_ok = ("## [0.7.0]" in changelog and "## [0.6.0]" in changelog
               and version is not None and f"## [{version}]" in changelog
               and version in read(README_PATH))
    for name in ("COMPILAR.md", "CONTEXTO.md", "LINE PIPES - DISENO.md", "LINE PIPES - PRUEBA.md"):
        path = os.path.join(DOCS_DIR, name)
        if not os.path.isfile(path) or version is None or version not in read(path):
            docs_ok = False
    compilar = read(os.path.join(DOCS_DIR, "COMPILAR.md"))
    docs_ok = docs_ok and "test_v070.py" in compilar and "<RCON_PASSWORD>" in compilar
    ok = same_keys and translated and not too_wide and gui_ok and version_ok and docs_ok
    check("Textos y docs 0.7.0: tier/velocidad traducidos y sin solapes, GUI con tier efectivo y documentacion al dia",
          ok, f"claves={same_keys} traducidos={translated} anchos={too_wide[:3]} "
              f"gui={gui_ok} version={version_ok} docs={docs_ok}")


# ---------------------------------------------------------------------------
# 2. Pruebas en servidor Forge
# ---------------------------------------------------------------------------

def test_no_connection_between_tiers(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:netherite_line_pipe")
    rc.cmd(f"setblock {pos((2, 100, 0))} linepipes:iron_line_pipe")
    time.sleep(0.15)
    netherite_east = command_ok(rc, f"execute if block {pos((1, 100, 0))} linepipes:netherite_line_pipe[east=true]")
    iron_west = command_ok(rc, f"execute if block {pos((2, 100, 0))} linepipes:iron_line_pipe[west=true]")
    info_d = rc.cmd(f"linepipes info {pos((1, 100, 0))}")
    info_i = rc.cmd(f"linepipes info {pos((2, 100, 0))}")
    mixed = ("Red de 2 tubos" in info_d and "Red de 2 tubos" in info_i
             and "tier iron" in info_d and "tier iron" in info_i
             and "red mixta (cuello de botella iron 1x)" in info_i)

    setup_parallel_tiers(rc)
    time.sleep(0.15)
    p0_south = command_ok(rc, f"execute if block {pos((1, 100, 0))} linepipes:line_pipe[south=true]")
    p1_north = command_ok(rc, f"execute if block {pos((1, 100, 2))} linepipes:iron_line_pipe[north=true]")
    for _ in range(8):
        moved_in_run(rc, (1, 100, 0))
        moved_in_run(rc, (1, 100, 2))
    dst0 = count_items(rc, (2, 100, 0))
    dst1 = count_items(rc, (2, 100, 2))
    info0 = rc.cmd(f"linepipes info {pos((1, 100, 0))}")
    info1 = rc.cmd(f"linepipes info {pos((1, 100, 2))}")
    parallel_ok = (dst0 == {"minecraft:copper_ingot": 8}
                   and dst1 == {"minecraft:iron_ingot": 16}
                   and "tier copper" in info0 and "tier iron" in info1
                   and "Red de 1 tubos" in info0 and "Red de 1 tubos" in info1)
    ok = (netherite_east and iron_west and mixed
          and not p0_south and not p1_north and parallel_ok)
    check("H8-F8 metales distintos del mismo grosor conectan directo (red mixta con cuello de botella); lineas paralelas separadas no se mezclan",
          ok, f"netherite_east={netherite_east} iron_west={iron_west} mixta={mixed} "
              f"paralelas_conectadas={p0_south}/{p1_north} dst={dst0}/{dst1} "
              f"info0={info0.splitlines()[:1]} info1={info1.splitlines()[:1]}")


def test_speed_per_cycle(rc, check):
    problems = []
    details = []
    for tid, pipe, port, per_cycle, slots, per_sec, ordinal in TIERS:
        p = setup_single(rc, pipe, tid, tid)
        src, dst = (0, 100, 0), (2, 100, 0)

        def refill():
            rc.cmd(f"setblock {pos(src)} minecraft:barrel")
            rc.cmd(f"setblock {pos(dst)} minecraft:barrel")
            fill(rc, src, "minecraft:iron_ingot", 64, 1)

        measure = measure_cycles(rc, p, [src], dst, 2, refill)
        info = rc.cmd(f"linepipes info {pos(p)}")
        info_ok = (f"tier {tid}, {per_cycle} items/ciclo, {per_sec} items/s" in info
                   and f"puerto {tid} ({slots} slots)" in info)
        if not (measure is not None and measure[0] == [per_cycle, per_cycle]
                and measure[1] == [2 * per_cycle] and measure[2] == 2 * per_cycle
                and info_ok):
            problems.append(tid)
        details.append(f"{tid}:{measure},info={info_ok}")
    check("Velocidad exacta por ciclo (10 ticks) de los 4 tiers: 1, 4, 16 y 32 items; info reporta tier y velocidad",
          not problems, f"fallos={problems} " + " ".join(details))


def test_natural_tick_cadence(rc, check):
    p = setup_single(rc, "iron_line_pipe", "iron", "iron")
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 64, 1)
    time.sleep(1.15)
    moved = count_items(rc, (2, 100, 0)).get("minecraft:iron_ingot", 0)
    forced = moved_in_run(rc, p)
    interval_ok = "TRANSFER_INTERVAL = 10" in read(os.path.join(JAVA_DIR, "LinePipes.java"))
    ok = interval_ok and moved > 0 and moved % 4 == 0 and moved <= 24 and forced == 4
    check("Cadencia natural: ciclo fijo de 10 ticks (0.5 s); en ~1.15 s el tier hierro movio 1-5 ciclos exactos de 4",
          ok, f"movidos_natural={moved} forzado={forced} intervalo={interval_ok}")


def _sink_with_room_nbt(room):
    """NBT de barril con 26 stacks de piedra y 64-room lingotes de hierro (hueco = room)."""
    stacks = ",".join(
        f'{{Slot:{slot}b,id:"minecraft:cobblestone",Count:64b}}' for slot in range(26))
    stacks += f',{{Slot:26b,id:"minecraft:iron_ingot",Count:{64 - room}b}}'
    return "{Items:[" + stacks + "]}"


def test_batch_multi_stack_and_split_destinations(rc, check):
    # a) Varios stacks pequenos en el cofre fuente suman el lote completo (16 en oro).
    p = setup_single(rc, "gold_line_pipe", "gold", "gold")
    multi_stack = False
    multi_detail = None
    for _ in range(12):
        rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
        rc.cmd(f"setblock {pos((2, 100, 0))} minecraft:barrel")
        for slot in range(4):
            rc.cmd(f"item replace block {pos((0, 100, 0))} container.{slot} with minecraft:iron_ingot 4")
        before_dst = count_items(rc, (2, 100, 0)).get("minecraft:iron_ingot", 0)
        moved = moved_in_run(rc, p)
        src = count_items(rc, (0, 100, 0))
        dst_after = count_items(rc, (2, 100, 0)).get("minecraft:iron_ingot", 0)
        multi_detail = (moved, src, dst_after)
        if moved == 16 and src == {} and dst_after == before_dst + 16:
            multi_stack = True
            break

    # b) Un solo source de oro (16) reparte el lote entre 4 destinos con 4 huecos cada uno.
    clean(rc)
    P = (1, 100, 0)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")   # oeste: fuente
    rc.cmd(f"setblock {pos(P)} linepipes:gold_line_pipe")
    sinks = [(2, 100, 0), (1, 100, -1), (1, 100, 1), (1, 101, 0)]
    faces = ("east", "north", "south", "up")
    for sink in sinks:
        rc.cmd(f"setblock {pos(sink)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(P)} west in")
    for arrow_name in faces:
        rc.cmd(f"linepipes arrow {pos(P)} {arrow_name} out")
    rc.cmd(f"linepipes port {pos(P)} west install gold")
    for face_name in faces:
        rc.cmd(f"linepipes port {pos(P)} {face_name} install gold")
    sink_nbt = _sink_with_room_nbt(4)
    split_ok = False
    split_detail = None
    for _ in range(12):
        rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
        for sink in sinks:
            rc.cmd(f"setblock {pos(sink)} minecraft:barrel")
            rc.cmd(f"data merge block {pos(sink)} {sink_nbt}")
        rc.cmd(f"item replace block {pos((0, 100, 0))} container.0 with minecraft:iron_ingot 16")
        before_dst = [count_items(rc, sink).get("minecraft:iron_ingot", 0) for sink in sinks]
        if before_dst != [60, 60, 60, 60]:
            continue
        moved = moved_in_run(rc, P)
        after_dst = [count_items(rc, sink).get("minecraft:iron_ingot", 0) for sink in sinks]
        src_after = count_items(rc, (0, 100, 0))
        split_detail = (moved, after_dst, src_after)
        if moved == 16 and after_dst == [64, 64, 64, 64] and src_after == {}:
            split_ok = True
            break
    check("Lote de un source >1: mueve hasta su limite desde varios stacks y reparte entre varios destinos en el mismo ciclo",
          multi_stack and split_ok,
          f"multistack={multi_stack} (mov,src,dst={multi_detail}) "
          f"split={split_ok} (mov,sinks,src={split_detail})")


def test_mixed_port_pipe_combinations(rc, check):
    cases = [
        ("netherite_line_pipe", "copper", "copper", 1, "cobre en netherita"),
        ("line_pipe", "netherite", "netherite", 1, "netherita en cobre"),
        ("gold_line_pipe", "iron", "iron", 4, "hierro en oro"),
        ("netherite_line_pipe", "iron", "iron", 4, "hierro en netherita"),
        ("netherite_line_pipe", "copper", "netherite", 1, "source cobre, sink netherita"),
        ("netherite_line_pipe", "netherite", "copper", 1, "source netherita, sink cobre"),
        ("gold_line_pipe", "gold", "copper", 1, "sink cobre en oro"),
    ]
    problems = []
    details = []
    src, dst = (0, 100, 0), (2, 100, 0)
    for pipe, src_tier, sink_tier, expected, label in cases:
        p = setup_single(rc, pipe, src_tier, sink_tier)

        def refill():
            rc.cmd(f"setblock {pos(src)} minecraft:barrel")
            rc.cmd(f"setblock {pos(dst)} minecraft:barrel")
            fill(rc, src, "minecraft:iron_ingot", 64, 1)

        measure = measure_cycles(rc, p, [src], dst, 1, refill)
        info = rc.cmd(f"linepipes info {pos(p)}")
        pipe_tier = "copper" if pipe == "line_pipe" else pipe.split("_")[0]
        src_entry = TIER_BY_ID[src_tier]
        sink_entry = TIER_BY_ID[sink_tier]
        info_ok = (f"tier {pipe_tier}" in info
                   and f"puerto {src_tier} ({src_entry[3]} slots)" in info
                   and f"puerto {sink_tier} ({sink_entry[3]} slots)" in info)
        ok_case = (measure is not None and measure[0] == [expected]
                   and measure[1] == [expected] and measure[2] == expected
                   and info_ok)
        if not ok_case:
            problems.append(label)
        details.append(f"{label}:{measure},info={info_ok}")
    check("Combinaciones mixtas puerto/tuberia: restringe el tier mas bajo (fuente y destino) y respeta tuberia y puertos",
          not problems, f"fallos={problems} " + " ".join(details))


def test_shared_network_budget_round_robin(rc, check):
    # a) Red de oro (16/ciclo) con dos fuentes de oro (16 cada una): comparten 16.
    clean(rc)
    P1, P2 = (1, 100, 0), (2, 100, 0)
    S1, S2, DST = (0, 100, 0), (1, 100, 1), (3, 100, 0)
    for p, block in ((S1, "minecraft:barrel"), (S2, "minecraft:barrel"),
                     (DST, "minecraft:barrel"), (P1, "linepipes:gold_line_pipe"),
                     (P2, "linepipes:gold_line_pipe")):
        rc.cmd(f"setblock {pos(p)} {block}")
    rc.cmd(f"linepipes arrow {pos(P1)} west in")
    rc.cmd(f"linepipes arrow {pos(P1)} south in")
    rc.cmd(f"linepipes arrow {pos(P1)} east out")
    rc.cmd(f"linepipes arrow {pos(P2)} west in")
    rc.cmd(f"linepipes arrow {pos(P2)} east out")
    for pipe, face, tier in ((P1, "west", "gold"), (P1, "south", "gold"), (P2, "east", "gold")):
        rc.cmd(f"linepipes port {pos(pipe)} {face} install {tier}")

    def refill_two_gold():
        for source in (S1, S2, DST):
            rc.cmd(f"setblock {pos(source)} minecraft:barrel")
        fill(rc, S1, "minecraft:iron_ingot", 64, 1)
        fill(rc, S2, "minecraft:iron_ingot", 64, 1)

    gold_measure = measure_cycles(rc, P1, [S1, S2], DST, 4, refill_two_gold)
    shared_ok = (gold_measure is not None
                 and gold_measure[0] == [16, 16, 16, 16]
                 and gold_measure[1] == [32, 32] and gold_measure[2] == 64)

    # b) Red de netherita (32/ciclo): fuente de hierro (4) en cara sur (se descubre
    #    antes que oeste) y fuente de netherita (32) en cara oeste. En dos ciclos
    #    forzados cada fuente arranca una vez: el ciclo que empieza por el hierro
    #    mueve 4 + 28 y el que empieza por el netherita mueve 0 + 32; en total
    #    hierro pierde 4 y netherita 60, con 32 movidos en cada ciclo.
    clean(rc)
    P1, P2 = (1, 100, 0), (2, 100, 0)
    S_iron, S_netherite, DST = (1, 100, 1), (0, 100, 0), (3, 100, 0)
    for p, block in ((S_iron, "minecraft:barrel"), (S_netherite, "minecraft:barrel"),
                     (DST, "minecraft:barrel"), (P1, "linepipes:netherite_line_pipe"),
                     (P2, "linepipes:netherite_line_pipe")):
        rc.cmd(f"setblock {pos(p)} {block}")
    rc.cmd(f"linepipes arrow {pos(P1)} south in")
    rc.cmd(f"linepipes arrow {pos(P1)} west in")
    rc.cmd(f"linepipes arrow {pos(P1)} east out")
    rc.cmd(f"linepipes arrow {pos(P2)} west in")
    rc.cmd(f"linepipes arrow {pos(P2)} east out")
    rc.cmd(f"linepipes port {pos(P1)} south install iron")
    rc.cmd(f"linepipes port {pos(P1)} west install netherite")
    rc.cmd(f"linepipes port {pos(P2)} east install netherite")

    def refill_mixed():
        for source in (S_iron, S_netherite, DST):
            rc.cmd(f"setblock {pos(source)} minecraft:barrel")
        fill(rc, S_iron, "minecraft:iron_ingot", 64, 1)
        fill(rc, S_netherite, "minecraft:iron_ingot", 64, 1)

    mixed_measure = measure_cycles(rc, P1, [S_iron, S_netherite], DST, 2, refill_mixed)
    mixed_ok = (mixed_measure is not None
                and mixed_measure[0] == [32, 32]
                and mixed_measure[1] == [4, 60] and mixed_measure[2] == 64)

    check("Presupuesto compartido por red y round-robin: 2 fuentes oro comparten 16 (32 c/u en 4 ciclos); fuente hierro en red netherita gasta 4 por ciclo y el resto queda para la de netherita",
          shared_ok and mixed_ok,
          f"compartido={shared_ok} {gold_measure} mixto={mixed_ok} {mixed_measure}")


def test_filter_slots_per_tier_and_hidden_slots(rc, check):
    problems = []
    details = []
    for tid, pipe, port, per_cycle, slots, per_sec, ordinal in TIERS:
        p = setup_single(rc, "line_pipe", tid, "copper")
        added = 0
        for index in range(slots):
            reply = rc.cmd(f"linepipes port {pos(p)} west extract add {FILTER_ITEMS[index]}")
            if "anadido" in reply:
                added += 1
        extra = rc.cmd(f"linepipes port {pos(p)} west extract add {FILTER_ITEMS[slots]}")
        listing = rc.cmd(f"linepipes port {pos(p)} west extract list")
        info = rc.cmd(f"linepipes info {pos(p)}")
        cleared = rc.cmd(f"linepipes port {pos(p)} west extract clear")
        after = rc.cmd(f"linepipes port {pos(p)} west extract list")
        ok = (added == slots and "no se pudo anadir" in extra
              and f"{slots}/{slots}" in listing and f"0/{slots}" in after
              and "borrado" in cleared
              and f"puerto {tid} ({slots} slots)" in info
              and tier_bytes(rc, p)[WEST] == ordinal)
        if not ok:
            problems.append(tid)
        details.append(f"{tid}:added={added},extra={extra[-40:]!r},list={listing[:70]!r}")

    # Slots ocultos (indice 3+) ignorados por allows() en un puerto de cobre:
    # lista blanca activa con hierro/oro/cobre; el netherita inyectado en el
    # cuarto slot no debe pasar, y el oro si (el cobre mueve 1 por ciclo).
    p = setup_single(rc, "line_pipe", "copper", "copper")
    nbt = ('{PortFilters:{west:{Extract:{Whitelist:1b,MatchNbt:0b,Items:['
           '{id:"minecraft:iron_ingot",Count:1b},{id:"minecraft:gold_ingot",Count:1b},'
           '{id:"minecraft:copper_ingot",Count:1b},{id:"minecraft:diamond",Count:1b}]}}}}')
    rc.cmd(f"data merge block {pos(p)} {nbt}")
    listing = rc.cmd(f"linepipes port {pos(p)} west extract list")
    rc.cmd(f"item replace block {pos((0, 100, 0))} container.0 with minecraft:gold_ingot 4")
    rc.cmd(f"item replace block {pos((0, 100, 0))} container.1 with minecraft:diamond 2")
    moved_total = sum(max(0, moved_in_run(rc, p)) for _ in range(3))
    dst = count_items(rc, (2, 100, 0))
    src = count_items(rc, (0, 100, 0))
    hidden_ok = (dst.get("minecraft:gold_ingot", 0) >= 2
                 and dst.get("minecraft:diamond", 0) == 0
                 and src.get("minecraft:diamond", 0) == 2
                 and "3/3" in listing and "netherite" not in listing)
    check("Slots de filtro por tier (3/6/9/15), tope al anadir y allows() solo con los slots activos (ignora slots ocultos)",
          not problems and hidden_ok,
          f"fallos={problems} {' '.join(details)} ocultos={hidden_ok} "
          f"(dst={dst},src={src},list={listing[:100]!r})")


def test_info_and_recipes_all_tiers(rc, check):
    clean(rc)
    P = (1, 100, 0)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos(P)} linepipes:netherite_line_pipe")
    for face, posn in (("east", (2, 100, 0)), ("north", (1, 100, -1)),
                       ("south", (1, 100, 1)), ("up", (1, 101, 0))):
        rc.cmd(f"setblock {pos(posn)} minecraft:barrel")
    rc.cmd(f"linepipes port {pos(P)} west install copper")
    rc.cmd(f"linepipes port {pos(P)} east install iron")
    rc.cmd(f"linepipes port {pos(P)} north install gold")
    rc.cmd(f"linepipes port {pos(P)} south install netherite")
    info = rc.cmd(f"linepipes info {pos(P)}")
    info_ok = ("tier netherite, 32 items/ciclo, 64 items/s" in info
               and "puerto copper (3 slots)" in info
               and "puerto iron (6 slots)" in info
               and "puerto gold (9 slots)" in info
               and "puerto netherite (15 slots)" in info
               and "Puertos: 4" in info)
    recipes = rc.cmd("linepipes recipes")
    expected_recipes = [
        "linepipes:line_pipe", "linepipes:iron_line_pipe", "linepipes:gold_line_pipe",
        "linepipes:netherite_line_pipe", "linepipes:port", "linepipes:iron_port",
        "linepipes:gold_port", "linepipes:netherite_port", "linepipes:port_marker",
        "linepipes:pipe_wrench",
    ]
    recipes_ok = all(f"Receta {rid}: cargada" in recipes for rid in expected_recipes)
    check("/linepipes info reporta tier de red, items/ciclo, items/s y tier+slots de cada puerto; las 10 recetas cargan",
          info_ok and recipes_ok, f"info_ok={info_ok} recipes_ok={recipes_ok} info={info!r} recipes={recipes!r}")


def test_install_replacement_rejected(rc, check):
    p = setup_single(rc, "line_pipe", "iron", "iron")
    rc.cmd(f"linepipes port {pos(p)} west extract add minecraft:iron_ingot")
    reply_cmd = rc.cmd(f"linepipes port {pos(p)} west install netherite")
    tiers_after_cmd = tier_bytes(rc, p)
    parity_after_cmd = port_bytes(rc, p)
    filter_after_cmd = filter_items(rc, p, "west", "Extract")
    listing = rc.cmd(f"linepipes port {pos(p)} west extract list")
    ok_cmd = ("ya tiene un puerto instalado" in reply_cmd.lower()
              and tiers_after_cmd[WEST] == 1 and parity_after_cmd[WEST] == "1b"
              and filter_after_cmd == [("minecraft:iron_ingot", 1)]
              and "1/6" in listing)
    ok_bot = None
    if bot_available():
        bot = PortBot()
        try:
            bot_reset(rc, bot)
            rc.cmd(f"item replace entity {BOT_NAME} container.8 with linepipes:netherite_port 1")
            time.sleep(0.15)
            bot.cmd("HAND 8")
            use = bot.cmd(f"USE {pos(p)} {WEST}")
            time.sleep(0.15)
            player = player_items(rc)
            ok_bot = (use.get("ok") and player.get("linepipes:netherite_port") == 1
                      and tier_bytes(rc, p)[WEST] == 1
                      and port_bytes(rc, p)[WEST] == "1b"
                      and filter_items(rc, p, "west", "Extract") == [("minecraft:iron_ingot", 1)])
        finally:
            bot.close()
    ok = ok_cmd and (ok_bot is not False)
    check("Instalar en cara ocupada se rechaza con mensaje claro: conserva tier, filtros y no consume el item nuevo",
          ok, f"cmd={ok_cmd} bot={ok_bot} reply={reply_cmd!r} tiers={tiers_after_cmd} list={listing!r}")


def test_drops_all_port_tiers(rc, check):
    # a) Rotura sin jugador: caen exactamente los 4 items de puerto (uno por tier) y el filtro.
    clean(rc)
    P = (1, 100, 0)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos(P)} linepipes:netherite_line_pipe")
    for face, posn in (("east", (2, 100, 0)), ("north", (1, 100, -1)),
                       ("south", (1, 100, 1))):
        rc.cmd(f"setblock {pos(posn)} minecraft:barrel")
    for face, tier in (("west", "copper"), ("east", "iron"), ("north", "gold"), ("south", "netherite")):
        rc.cmd(f"linepipes port {pos(P)} {face} install {tier}")
    rc.cmd(f"linepipes port {pos(P)} west extract add minecraft:iron_ingot")
    time.sleep(0.1)
    kill_drops(rc, P, radius=6)
    rc.cmd(f"setblock {pos(P)} minecraft:air")
    time.sleep(0.2)
    got_break_pipe = drops(rc, P, radius=6)
    loose_ok = "Test passed" in rc.cmd(f"execute if block {pos(P)} linepipes:loose_attachment")
    loose_ports = rc.cmd(f"data get block {pos(P)} Ports")
    loose_filters = rc.cmd(f"data get block {pos(P)} PortFilters")
    # H8-F6: al romper la tuberia los 4 puertos y filtros quedan en el bloque
    # suelto; al romper el bloque suelto caen los 4 items port con NBT.
    rc.cmd(f"setblock {pos(P)} minecraft:air")
    time.sleep(0.2)
    got_break = drops(rc, P, radius=6)
    expected_break = {"linepipes:port": 1, "linepipes:iron_port": 1,
                      "linepipes:gold_port": 1, "linepipes:netherite_port": 1,
                      "minecraft:iron_ingot": 1}
    loose_drop = rc.cmd(f"execute as @e[type=minecraft:item,x={P[0]},y={P[1]},z={P[2]},distance=..6] run data get entity @s Item")
    break_ok = (got_break_pipe == {} and loose_ok and loose_ports.count("1B") == 4
                and "iron_ingot" in loose_filters
                and got_break == expected_break and "LoosePort" in loose_drop)

    # b) Quitar por comando (sin jugador): cae exactamente el item del tier instalado y el filtro.
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((2, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos(P)} linepipes:gold_line_pipe")
    rc.cmd(f"linepipes port {pos(P)} west install netherite")
    rc.cmd(f"linepipes port {pos(P)} west extract add minecraft:gold_ingot")
    time.sleep(0.1)
    kill_drops(rc, P, radius=6)
    removed = rc.cmd(f"linepipes port {pos(P)} west remove")
    time.sleep(0.15)
    got_remove = drops(rc, P, radius=6)
    remove_ok = (got_remove == {"linepipes:netherite_port": 1}
                 and "Puerto quitado" in removed
                 and port_bytes(rc, P)[WEST] == "0b"
                 and tier_bytes(rc, P)[WEST] == 0
                 and filter_items(rc, P, "west", "Extract") == [])
    check("Drops exactos H8-F6: romper la tuberia deja los 4 puertos (uno por tier) y su filtro en el bloque suelto; romper el bloque suelto suelta los 4 items port con NBT; retirar por comando sigue dando el port y filtro",
          break_ok and remove_ok, f"romper={break_ok} {got_break} quitar={remove_ok} {got_remove} tiers={tier_bytes(rc, P)}")


def test_break_survival_and_creative_bot(rc, check):
    if not bot_available():
        check("Rotura real con jugador: supervivencia dropea tuberia, puerto netherita y filtro; creativo no dropea nada",
              None, "OMITIDA: falta node o tools/bot/node_modules/mineflayer")
        return
    pipe = (2, 100, 0)
    results = {}
    for gamemode in ("survival", "creative"):
        clean(rc)
        rc.cmd("fill 0 99 -3 4 99 3 minecraft:stone")
        rc.cmd(f"setblock {pos((1, 100, 0))} minecraft:barrel")
        rc.cmd(f"setblock {pos(pipe)} linepipes:netherite_line_pipe")
        rc.cmd(f"linepipes arrow {pos(pipe)} west in")
        rc.cmd(f"linepipes port {pos(pipe)} west install netherite")
        rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:iron_ingot")
        time.sleep(0.1)
        kill_drops(rc, pipe, radius=6)
        broke = break_with_bot(rc, pipe, gamemode)
        time.sleep(0.35)
        got = drops(rc, pipe, radius=6)
        results[gamemode] = (broke, got)
    expected_survival = {"linepipes:netherite_line_pipe": 1}
    # El puerto netherita y su filtro quedan en el bloque suelto en ambos modos.
    loose_survival = "Test passed" in rc.cmd(f"execute if block {pos(pipe)} linepipes:loose_attachment")
    ok = (results["survival"][0] is True and results["survival"][1] == expected_survival
          and results["creative"][0] is True and results["creative"][1] == {}
          and loose_survival)
    check("Rotura real con jugador H8-F6: supervivencia solo dropea la tuberia; creativo no dropea nada; el puerto netherita y su filtro quedan en el bloque suelto",
          ok, f"resultados={results}")


def test_wrench_and_empty_hand_removal_bot(rc, bot, check):
    p = setup_single(rc, "netherite_line_pipe", "netherite", "netherite")
    rc.cmd(f"linepipes port {pos(p)} west extract add minecraft:iron_ingot")
    bot_reset(rc, bot, x=4.5, z=0.5)
    rc.cmd(f"item replace entity {BOT_NAME} container.8 with linepipes:pipe_wrench 1")
    kill_drops(rc, p, radius=5)
    time.sleep(0.15)
    bot.cmd("HAND 8")
    removed = bot.cmd(f"REMOVE {pos(p)} {WEST}")
    time.sleep(0.25)
    player_wrench = player_items(rc)
    ground_wrench = drops(rc, p, radius=5)
    iron_total = (player_wrench.get("minecraft:iron_ingot", 0)
                  + ground_wrench.get("minecraft:iron_ingot", 0))
    netherite_total = (player_wrench.get("linepipes:netherite_port", 0)
                     + ground_wrench.get("linepipes:netherite_port", 0))
    wrench_ok = (removed.get("ok") and player_wrench.get("linepipes:netherite_port") == 1
                 and player_wrench.get("linepipes:pipe_wrench") == 1
                 and port_bytes(rc, p)[WEST] == "0b" and tier_bytes(rc, p)[WEST] == 0
                 and filter_items(rc, p, "west", "Extract") == []
                 and iron_total == 0 and netherite_total == 1)

    # Mano vacia agachado con puerto de hierro: devuelve el item de SU tier.
    rc.cmd(f"linepipes port {pos(p)} west install iron")
    bot_reset(rc, bot, x=4.5, z=0.5)
    kill_drops(rc, p, radius=5)
    time.sleep(0.1)
    removed2 = bot.cmd(f"REMOVE {pos(p)} {WEST}")
    time.sleep(0.25)
    player_hand = player_items(rc)
    hand_ok = (removed2.get("ok") and player_hand.get("linepipes:iron_port") == 1
               and "linepipes:netherite_port" not in player_hand
               and port_bytes(rc, p)[WEST] == "0b" and tier_bytes(rc, p)[WEST] == 0)
    check("Retirar puerto con llave agachado (y mano vacia) devuelve exactamente el item de su PortTier al inventario",
          wrench_ok and hand_ok,
          f"llave={wrench_ok} (player={player_wrench}, ground={ground_wrench}) "
          f"mano={hand_ok} (player={player_hand})")


def test_gui_tiers_and_effective_speed(rc, bot, check):
    problems = []
    details = []
    for tid, pipe, port, per_cycle, slots, per_sec, ordinal in TIERS:
        p = setup_single(rc, pipe, tid, tid)
        for item in FILTER_ITEMS[:slots - 1]:
            rc.cmd(f"linepipes port {pos(p)} west extract add {item}")
        bot_reset(rc, bot, x=2.5, z=0.5)
        give_bot(rc, "minecraft:apple", 2, 9)
        time.sleep(0.2)
        opened = bot.cmd(f"OPEN {pos(p)} {WEST}")
        data = opened.get("data", {})
        slots_dict = opened.get("slots", {})
        shifted = bot.cmd("SHIFT minecraft:apple")
        slots_after = shifted.get("slots", {})
        again = bot.cmd("SHIFT minecraft:apple")
        slots_back = again.get("slots", {})
        bot.cmd("CLOSE")
        listing = rc.cmd(f"linepipes port {pos(p)} west extract list")
        entries = filter_items(rc, p, "west", "Extract")
        player = player_items(rc)
        ok = (opened.get("ok") and opened.get("slotCount") == slots + 36
              and data.get("8") == ordinal and data.get("9") == per_sec
              and slots_dict.get(str(slots)) == "apple x2"
              and shifted.get("ok") and shifted.get("changed")
              and slots_after.get(str(slots - 1)) is None
              and slots_after.get(str(slots + 27)) == "apple x2"
              and slots_after.get(str(slots)) is None
              and again.get("ok") and again.get("changed")
              and slots_back.get(str(slots)) == "apple x2"
              and slots_back.get(str(slots + 27)) is None
              and len(entries) == slots - 1
              and ("minecraft:apple", 1) not in entries
              and f"{slots - 1}/{slots}" in listing
              and player.get("minecraft:apple") == 2)
        if not ok:
            problems.append(tid)
        details.append(f"{tid}:slots={opened.get('slotCount')},data=({data.get('8')},{data.get('9')}),"
                       f"shift_hotbar={slots_after.get(str(slots + 27))},back={slots_back.get(str(slots))},"
                       f"entries={len(entries)},player={player.get('minecraft:apple')}")

    # Velocidad efectiva en la GUI: puerto de cobre en tuberia de netherita = 2 items/s.
    p = setup_single(rc, "netherite_line_pipe", "copper", "copper")
    bot_reset(rc, bot, x=2.5, z=0.5)
    opened = bot.cmd(f"OPEN {pos(p)} {WEST}")
    data = opened.get("data", {})
    bot.cmd("CLOSE")
    speed_ok = opened.get("ok") and data.get("8") == 0 and data.get("9") == 2
    check("GUI unica por tier: cuadricula exacta (3/6/9/15 slots + 36 inventario), shift-clic mueve solo inventario<->hotbar, no llena el ultimo slot visible ni usa ocultos y velocidad efectiva min(tuberia,puerto)",
          not problems and speed_ok,
          f"fallos={problems} {' '.join(details)} velocidad_efectiva={speed_ok} data={data}")


def test_nbt_migration_and_persistence(rc, check):
    # a) Migracion en el sitio: puerto de hierro con filtros, se borra PortTiers
    #    (como un NBT 0.6.0 con Ports=1 y sin tier) -> vuelve a COPPER con 3 slots.
    p = setup_single(rc, "line_pipe", "iron", "iron")
    before_tiers = tier_bytes(rc, p)
    rc.cmd(f"linepipes port {pos(p)} west extract add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(p)} west extract add minecraft:gold_ingot")
    rc.cmd(f"linepipes port {pos(p)} west extract add minecraft:copper_ingot")
    rc.cmd(f"data remove block {pos(p)} PortTiers")
    after_tiers = tier_bytes(rc, p)
    info = rc.cmd(f"linepipes info {pos(p)}")
    ports = port_bytes(rc, p)
    fourth = rc.cmd(f"linepipes port {pos(p)} west extract add minecraft:diamond")
    listing = rc.cmd(f"linepipes port {pos(p)} west extract list")
    migrate_ok = (before_tiers[WEST] == 1 and after_tiers[WEST] == 0
                  and ports[WEST] == "1b"
                  and "puerto copper (3 slots)" in info
                  and "puerto iron" not in info
                  and "no se pudo anadir" in fourth and "3/3" in listing)

    # b) Persistencia real en disco (chunk lejano): puerto netherita con 4 filtros
    #    sobrevive a descargar y recargar; luego migracion a cobre tambien persiste.
    rc.cmd(f"forceload add {FAR_CHUNK}")
    rc.cmd("fill 1603 99 1603 1605 102 1605 minecraft:air")
    rc.cmd("fill 1603 99 1603 1605 102 1605 minecraft:air")
    rc.cmd(f"kill @e[type=minecraft:item,x={FAR_PIPE[0]},y={FAR_PIPE[1]},z={FAR_PIPE[2]},distance=..6]")
    rc.cmd(f"setblock {pos(FAR_INV)} minecraft:barrel")
    rc.cmd(f"setblock {pos(FAR_PIPE)} linepipes:netherite_line_pipe")
    rc.cmd(f"linepipes arrow {pos(FAR_PIPE)} west in")
    rc.cmd(f"linepipes port {pos(FAR_PIPE)} west install netherite")
    for item in FILTER_ITEMS[:4]:
        rc.cmd(f"linepipes port {pos(FAR_PIPE)} west extract add {item}")
    rc.cmd("save-all flush")
    time.sleep(0.4)
    saved_tiers = tier_bytes(rc, FAR_PIPE)
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    time.sleep(2.2)
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.6)
    loaded_tiers = tier_bytes(rc, FAR_PIPE)
    info_reload = rc.cmd(f"linepipes info {pos(FAR_PIPE)}")
    listing_reload = rc.cmd(f"linepipes port {pos(FAR_PIPE)} west extract list")
    reload_ok = (saved_tiers[WEST] == 3 and loaded_tiers[WEST] == 3
                 and port_bytes(rc, FAR_PIPE)[WEST] == "1b"
                 and "tier netherite, 32 items/ciclo, 64 items/s" in info_reload
                 and "puerto netherite (15 slots)" in info_reload
                 and "4/15" in listing_reload)

    rc.cmd(f"data remove block {pos(FAR_PIPE)} PortTiers")
    rc.cmd("save-all flush")
    time.sleep(0.4)
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    time.sleep(2.2)
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.6)
    migrated_tiers = tier_bytes(rc, FAR_PIPE)
    info_migrated = rc.cmd(f"linepipes info {pos(FAR_PIPE)}")
    listing_migrated = rc.cmd(f"linepipes port {pos(FAR_PIPE)} west extract list")
    migrated_ok = (migrated_tiers[WEST] == 0
                   and port_bytes(rc, FAR_PIPE)[WEST] == "1b"
                   and "puerto copper (3 slots)" in info_migrated
                   and "4/3" not in listing_migrated and "3/3" in listing_migrated)
    rc.cmd(f"setblock {pos(FAR_PIPE)} minecraft:air")
    rc.cmd(f"setblock {pos(FAR_INV)} minecraft:air")
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    check("Migracion NBT 0.6.0: Ports=1 sin PortTiers carga como COPPER (3 slots); PortTiers y filtros persisten al recargar chunk",
          migrate_ok and reload_ok and migrated_ok,
          f"migracion={migrate_ok} (tiers {before_tiers}->{after_tiers}, list={listing[:90]!r}) "
          f"recarga={reload_ok} (tiers {saved_tiers}->{loaded_tiers}, info={info_reload.splitlines()[0] if info_reload else ''!r}) "
          f"migrada_persistente={migrated_ok} (tiers={migrated_tiers}, list={listing_migrated[:90]!r})")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    # Estaticas primero.
    test_static_contract(check)
    test_static_texts_layout_docs(check)

    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        test_no_connection_between_tiers(rc, check)
        test_speed_per_cycle(rc, check)
        test_natural_tick_cadence(rc, check)
        test_batch_multi_stack_and_split_destinations(rc, check)
        test_mixed_port_pipe_combinations(rc, check)
        test_shared_network_budget_round_robin(rc, check)
        test_filter_slots_per_tier_and_hidden_slots(rc, check)
        test_info_and_recipes_all_tiers(rc, check)
        test_install_replacement_rejected(rc, check)
        test_drops_all_port_tiers(rc, check)
        test_break_survival_and_creative_bot(rc, check)
        test_nbt_migration_and_persistence(rc, check)
        if bot_available():
            bot = PortBot()
            try:
                test_wrench_and_empty_hand_removal_bot(rc, bot, check)
                test_gui_tiers_and_effective_speed(rc, bot, check)
            finally:
                bot.close()
        else:
            check("Retirar puerto con llave agachado (y mano vacia) devuelve exactamente el item de su PortTier al inventario",
                  None, "OMITIDA: falta node o tools/bot/node_modules/mineflayer")
            check("GUI unica por tier: cuadricula exacta (3/6/9/15 slots + 36 inventario), shift-clic mueve solo inventario<->hotbar, no llena el ultimo slot visible ni usa ocultos y velocidad efectiva min(tuberia,puerto)",
                  None, "OMITIDA: falta node o tools/bot/node_modules/mineflayer")
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN v0.7.0 ===")
    failed = 0
    skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag = "OMITIDA"
            skipped += 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}" + (f" {note}" if note and not ok else ""))
        if not ok and note:
            print(f"    detalle: {note}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
