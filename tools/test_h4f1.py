"""Pruebas H4-F1 (LinePipes 1.0.0): grosores exponenciales y buffer interno.

Cubre:
  1. Estaticas: 4 grosores x 4 metales (16 bloques/items, 364 modelos, 16
     blockstates, recetas con mas material, loot, iconos), nombres distintos
     por grosor en los 3 idiomas, capacidades por grosor de los 4 metales,
     buffer 4/8/16/32 items por bloque, NBT y drops en PipeBlockEntity, sin GUI.
  2. Servidor: tabla de capacidad, info por grosor, caudal real forzado de los
     16 bloques, buffer que retiene el sobrante y lo entrega despues, cambia
     de tamano con el grosor, persiste al descargar/recargar el chunk y suelta
     su contenido exacto al romper la tuberia.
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
from test_v050 import bot_available, clean, drops, kill_drops, moved_in_run, pos
from test_v031 import break_with_bot

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
DATA = os.path.join(RES, "data", "linepipes")
SRC = (0, 100, 0)
PIPE = (1, 100, 0)
DST = (2, 100, 0)
FAR_CHUNK = "1600 1600"
FSRC = (1603, 100, 1604)
FPIPE = (1604, 100, 1604)
FDST = (1605, 100, 1604)

TIERS = (
    ("copper", "line_pipe", "copper"),
    ("iron", "iron_line_pipe", "iron"),
    ("gold", "gold_line_pipe", "gold"),
    ("netherite", "netherite_line_pipe", "netherite"),
)
THICKNESSES = (
    ("1x", "", 1, 4, 1, 2, 8, 4, 4),
    ("2x", "_2x", 2, 8, 4, 8, 16, 8, 8),
    ("4x", "_4x", 4, 16, 16, 32, 32, 16, 16),
    ("8x", "_8x", 8, 32, 16, 32, 64, 32, 32),
)
# (id, suffix, mult, buffer, copper_cycle, copper_s, iron_cycle, iron_s,
#  gold_cycle, gold_s, netherite_cycle, netherite_s)
CAPACITY = {
    "copper": {"1x": (1, 2), "2x": (4, 8), "4x": (16, 32), "8x": (16, 32)},
    "iron": {"1x": (4, 8), "2x": (8, 16), "4x": (16, 32), "8x": (32, 64)},
    "gold": {"1x": (16, 64), "2x": (32, 128), "4x": (64, 256), "8x": (128, 512)},
    "netherite": {"1x": (32, 64), "2x": (64, 128), "4x": (128, 256), "8x": (256, 512)},
}


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def load(path):
    return json.loads(read(path))


def pipe_id(tier, suffix):
    return tier + suffix


def buffer_items(rc, p):
    body = rc.cmd(f"data get block {pos(p)} Buffer")
    return sum(int(value) for value in re.findall(r"Count:\s*(\d+)b", body))


def info_line(rc, origin):
    body = rc.cmd(f"linepipes info {pos(origin)}")
    for line in body.splitlines():
        if line.startswith("Red de "):
            return line
    return body


def setup_single(rc, pipe_block, port_tier, item, amount, source=SRC, pipe=PIPE, dest=DST):
    rc.cmd(f"setblock {pos(source)} minecraft:barrel")
    rc.cmd(f"setblock {pos(pipe)} linepipes:{pipe_block}")
    rc.cmd(f"setblock {pos(dest)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    rc.cmd(f"linepipes port {pos(pipe)} west install {port_tier}")
    rc.cmd(f"linepipes port {pos(pipe)} east install {port_tier}")
    fill(rc, source, item, amount, (amount + 63) // 64)


def setup_partial_dest(rc, source, pipe, dest, pipe_block, port_tier):
    """Destino con 26 stacks de piedra y 63 lingotes: solo 1 hueco real."""
    rc.cmd(f"setblock {pos(source)} minecraft:barrel")
    rc.cmd(f"setblock {pos(pipe)} linepipes:{pipe_block}")
    rc.cmd(f"setblock {pos(dest)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    rc.cmd(f"linepipes port {pos(pipe)} west install {port_tier}")
    rc.cmd(f"linepipes port {pos(pipe)} east install {port_tier}")
    for slot in range(26):
        rc.cmd(f"item replace block {pos(dest)} container.{slot} with minecraft:cobblestone 64")
    rc.cmd(f"item replace block {pos(dest)} container.26 with minecraft:iron_ingot 63")
    fill(rc, source, "minecraft:iron_ingot", 64, 1)


def test_static_contract(check):
    problems = []
    # Recursos: 28 plantillas de tuberias fisicas, 16 blockstates proxy, 16 items, recetas y loot.
    geo_dir = os.path.join(ASSETS, "models", "block", "geo")
    item_templates = sorted(name for name in os.listdir(geo_dir)
                            if name.startswith("item_") and name.endswith(".json"))
    if len(item_templates) != 28:
        problems.append(f"plantillas de tuberias fisicas={len(item_templates)} (esperadas 28)")
    bindings = load(os.path.join(ASSETS, "model_bindings.json")).get("blocks", {})
    for tier, base_pipe, _ in TIERS:
        for tag, suffix, mult, buffer_cap, *_ in THICKNESSES:
            pid = base_pipe + suffix
            for rel in (
                f"blockstates/{pid}.json",
                f"models/item/{pid}.json",
                f"textures/item/{pid}.png",
                f"data/linepipes/recipes/{pid}.json",
                f"data/linepipes/loot_tables/blocks/{pid}.json",
            ):
                full = os.path.join(ASSETS, rel) if not rel.startswith("data/") else os.path.join(RES, rel)
                if not os.path.isfile(full):
                    problems.append(f"falta {rel}")
            entry = bindings.get(pid, {})
            if entry.get("kind") != "pipe" or entry.get("geom") != f"item_{tag}":
                problems.append(f"enlace {pid} inesperado: {entry.get('kind')}/{entry.get('geom')}")
            state = load(os.path.join(ASSETS, "blockstates", pid + ".json"))
            if state != {"variants": {"": {"model": "linepipes:block/geo/proxy"}}}:
                problems.append(f"blockstate {pid} no es la variante proxy unica")
            recipe = load(os.path.join(DATA, "recipes", pid + ".json"))
            if recipe.get("result", {}).get("item") != f"linepipes:{pid}":
                problems.append(f"receta {pid}: resultado inesperado")
            loot = load(os.path.join(DATA, "loot_tables", "blocks", pid + ".json"))
            entries = [e.get("name") for pool in loot.get("pools", []) for e in pool.get("entries", [])]
            if f"linepipes:{pid}" not in entries:
                problems.append(f"loot {pid}: no suelta su item")
    # Nombres distinguibles por grosor en los 3 idiomas.
    for lang in ("en_us", "es_es", "es_mx"):
        data = load(os.path.join(ASSETS, "lang", lang + ".json"))
        for key in ("linepipes.thickness.1x", "linepipes.thickness.2x",
                    "linepipes.thickness.4x", "linepipes.thickness.8x"):
            if key not in data:
                problems.append(f"{lang}: falta {key}")
        if len({data.get(f"linepipes.thickness.{t}") for t in ("1x", "2x", "4x", "8x")}) != 4:
            problems.append(f"{lang}: nombres de grosor repetidos")
        for _, base_pipe, _ in TIERS:
            names = {data.get(f"block.linepipes.{base_pipe}{s}") for _, s, *_ in THICKNESSES}
            if None in names or len(names) != 4:
                problems.append(f"{lang}: {base_pipe} sin 4 nombres distinguibles")
    # Recetas: 1x usa 4 materiales -> 2 unidades; 2x/4x/8x usan 8 materiales
    # alrededor del grosor anterior; 4x y 8x rinden 1. Coste equivalente crece.
    cost = {"copper": 2.0, "iron": 2.0, "gold": 2.0, "netherite": 2.0}
    for tier, base_pipe, _ in TIERS:
        material = load(os.path.join(DATA, "recipes", base_pipe + ".json"))
        base_material = [v.get("item") for v in material.get("key", {}).values()
                         if str(v.get("item", "")).startswith("minecraft:") and "glass" not in v.get("item", "")]
        # material principal del tier
        mat_item = {"copper": "minecraft:copper_ingot", "iron": "minecraft:iron_ingot",
                    "gold": "minecraft:gold_ingot", "netherite": "minecraft:netherite_ingot"}[tier]
        if mat_item not in [v.get("item") for v in material.get("key", {}).values()]:
            problems.append(f"receta 1x {tier} sin {mat_item}")
        previous_cost = 2.0
        previous_pid = base_pipe
        for tag, suffix, mult, buffer_cap in [(t[0], t[1], t[2], t[3]) for t in THICKNESSES[1:]]:
            pid = base_pipe + suffix
            recipe = load(os.path.join(DATA, "recipes", pid + ".json"))
            key_items = {name: value.get("item") for name, value in recipe.get("key", {}).items()}
            counts = {}
            for row in recipe.get("pattern", []):
                for ch in row:
                    counts[ch] = counts.get(ch, 0) + 1
            mat_letter = next((k for k, v in key_items.items() if v == mat_item), None)
            prev_letter = next((k for k, v in key_items.items() if v == f"linepipes:{previous_pid}"), None)
            if mat_letter is None or prev_letter is None or counts.get(mat_letter) != 8 or counts.get(prev_letter) != 1:
                problems.append(f"receta {pid}: no usa 8x {mat_item} + 1x {previous_pid}")
            expected_count = 2 if tag == "2x" else 1
            if recipe.get("result", {}).get("count") != expected_count:
                problems.append(f"receta {pid}: count {recipe.get('result', {}).get('count')} != {expected_count}")
            this_cost = (8.0 + previous_cost) / expected_count
            if not (this_cost > previous_cost):
                problems.append(f"receta {pid}: coste {this_cost} no crece sobre {previous_cost}")
            previous_cost = this_cost
            previous_pid = pid
        cost[tier] = previous_cost
    # Java: contrato de grosores, buffer y sin tope fijo 64.
    thickness_src = read(os.path.join(JAVA_DIR, "PipeThickness.java"))
    for needle in ('NORMAL("1x", 1, 4', 'WIDE("2x", 2, 8', 'HUGE("4x", 4, 16',
                   'COLOSSAL("8x", 8, 32'):
        if needle not in thickness_src:
            problems.append(f"PipeThickness sin {needle}")
    block_src = read(os.path.join(JAVA_DIR, "PipeBlock.java"))
    for needle in ("PipeThickness thickness",
                   "other.thickness() == ownThickness",
                   "PipeCouplings.itemCoupled(level, pos, direction)",
                   "pipe.dropBuffer(level, pos)"):
        if needle not in block_src:
            problems.append(f"PipeBlock sin {needle}")
    entity_src = read(os.path.join(JAVA_DIR, "PipeBlockEntity.java"))
    for needle in ("private final PipeBuffer buffer", "bufferCapacity()", "public int insertBuffer",
                   "public ItemStack extractBuffer", "public void dropBuffer",
                   'tag.put("Buffer", buffer.save())', 'tag.getList("Buffer"'):
        if needle not in entity_src:
            problems.append(f"PipeBlockEntity sin {needle}")
    network_src = read(os.path.join(JAVA_DIR, "LineNetwork.java"))
    transit_src = read(os.path.join(JAVA_DIR, "PipeTransit.java"))
    for needle in ("effectiveBudget", "PipeTransit.force"):
        if needle not in network_src:
            problems.append(f"LineNetwork sin {needle}")
    for needle in ("itemsPerCycleAtThickness(thicknessMult)", "retryHeldAll", "settle",
                   "extractFromPort", "int stackLimit = stack.getMaxStackSize();"):
        if needle not in transit_src:
            problems.append(f"PipeTransit sin {needle}")
    if "Math.min(stack.getMaxStackSize(), 64)" in network_src or ", 64)" in network_src \
            or "Math.min(stack.getMaxStackSize(), 64)" in transit_src or ", 64)" in transit_src:
        problems.append("transito conserva tope fijo 64")
    # Sin GUI de buffer: no se registra menu nuevo y use() no abre pantalla por buffer.
    use_ok = "openPortScreen" in block_src and "buffer" not in block_src.split("public InteractionResult use")[1].split("private static InteractionResult waxCopper")[0].lower()
    if not use_ok:
        problems.append("PipeBlock.use no debe abrir GUI de buffer")
    # check_models en verde.
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=120)
    out = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0 or "OK:" not in out:
        problems.append("check_models fallo: " + out[-200:])
    # Documentacion H4-F1.
    readme = read(os.path.join(ROOT, "README.md")).lower()
    diseno = read(os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md")).lower()
    for label, text in (("README", readme), ("DISENO", diseno)):
        for needle in ("1x", "2x", "4x", "8x", "buffer", "4 / 8 / 16 / 32", "adaptador"):
            if needle not in text and needle != "adaptador":
                problems.append(f"{label} sin '{needle}'")
        if "buffer" not in text or "4 / 8 / 16 / 32" not in text:
            problems.append(f"{label} sin tabla de buffer")
    check("H4-F1 estatico: 16 bloques (4 metales x 4 grosores), 364 modelos, recetas con mas material, nombres por grosor en 3 idiomas, capacidades, buffer 4/8/16/32 persistente y sin GUI, check_models OK",
          not problems, "; ".join(problems[:8]))


def test_capacity_and_info(rc, check):
    problems = []
    for tier, base_pipe, _ in TIERS:
        for tag, suffix, mult, buffer_cap, *_ in THICKNESSES:
            per_cycle, per_second = CAPACITY[tier][tag]
            reply = rc.cmd(f"linepipes capacity {tier} {mult}")
            if f"{per_cycle} items/ciclo, {per_second} items/s efectivos" not in reply:
                problems.append(f"capacity {tier} {tag}: {reply!r}")
            info = info_line(rc, PIPE)
            # La linea de info se comprueba tras colocar el bloque en el test siguiente.
    check("H4-F1 capacidades: Cobre 1/4/16/16 por ciclo (2/8/32/32/s), Hierro 4/8/16/32 (8/16/32/64/s), Oro 16/32/64/128 (64/128/256/512/s) y Netherita 32/64/128/256 (64/128/256/512/s)",
          not problems, "; ".join(problems))


def test_info_and_throughput_all(rc, check):
    problems = []
    clean(rc)
    for tier, base_pipe, _ in TIERS:
        for tag, suffix, mult, buffer_cap, *_ in THICKNESSES:
            per_cycle, per_second = CAPACITY[tier][tag]
            pid = base_pipe + suffix
            clean(rc)
            setup_single(rc, pid, tier, "minecraft:iron_ingot", 512)
            info = info_line(rc, PIPE)
            base_ok = (f"tier {tier}, {per_cycle} items/ciclo, " in info
                       and f"grosor {tag}" in info and f"buffer 0/{buffer_cap}" in info)
            moved = moved_in_run(rc, PIPE)
            if not base_ok or moved != per_cycle:
                problems.append(f"{pid}: info_ok={base_ok} moved={moved} esperado={per_cycle} info={info!r}")
    check("H4-F1 servidor: los 16 bloques existen con su grosor y buffer en /linepipes info y mueven por ciclo 1/4/16/16 (Cobre), 4/8/16/32 (Hierro), 16/32/64/128 (Oro) y 32/64/128/256 (Netherita)",
          not problems, "; ".join(problems[:6]))


def test_buffer_overflow_and_flush(rc, check):
    clean(rc)
    # Cobre 8x oxidado y encerado: ciclo natural 80 ticks (4 s), allowance 16,
    # buffer 32. Fuente 64, destino con 1 hueco: el primer ciclo extrae 16,
    # entrega 1 y retiene 15 en el buffer.
    setup_partial_dest(rc, SRC, PIPE, DST,
        "line_pipe_8x[oxidation=oxidized,waxed=true]", "copper")
    before = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    moved1 = moved_in_run(rc, PIPE)
    buffered = buffer_items(rc, PIPE)
    src1 = count_items(rc, SRC).get("minecraft:iron_ingot", 0)
    dst1 = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    info1 = info_line(rc, PIPE)
    first_ok = (moved1 == 1 and buffered == 15 and src1 == 48 and dst1 == before + 1
                and "buffer 15/32" in info1)
    # Liberar una casilla del destino: el buffer sale antes de extraer nueva carga.
    rc.cmd(f"item replace block {pos(DST)} container.0 with minecraft:air")
    moved2 = moved_in_run(rc, PIPE)
    buffered2 = buffer_items(rc, PIPE)
    src2 = count_items(rc, SRC).get("minecraft:iron_ingot", 0)
    dst2 = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    second_ok = (moved2 == 16 and buffered2 == 0 and src2 == 47 and dst2 == dst1 + 16
                 and (src2 + dst2) == 127)
    check("H4-F1 buffer interno: Cobre 8x (buffer 32) con destino de 1 hueco extrae 16, entrega 1 y retiene 15; al liberar hueco el buffer sale primero, se vacia y se conservan los 64 de la fuente + 63 preexistentes",
          first_ok and second_ok,
          f"primero=({moved1},{buffered},{src1},{dst1},info={info1!r}) segundo=({moved2},{buffered2},{src2},{dst2})")


def test_buffer_persists_unload_and_drops(rc, check):
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.3)
    for _ in range(2):
        rc.cmd(f"setblock {pos(FPIPE)} minecraft:air")
        time.sleep(0.15)
    kill_drops(rc, FPIPE, radius=8)
    rc.cmd(f"setblock {pos(FSRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(FPIPE)} linepipes:line_pipe_8x[oxidation=oxidized,waxed=true]")
    rc.cmd(f"setblock {pos(FDST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(FPIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(FPIPE)} east out")
    rc.cmd(f"linepipes port {pos(FPIPE)} west install copper")
    rc.cmd(f"linepipes port {pos(FPIPE)} east install copper")
    for slot in range(26):
        rc.cmd(f"item replace block {pos(FDST)} container.{slot} with minecraft:cobblestone 64")
    rc.cmd(f"item replace block {pos(FDST)} container.26 with minecraft:iron_ingot 63")
    fill(rc, FSRC, "minecraft:iron_ingot", 64, 1)
    moved1 = moved_in_run(rc, FPIPE)
    held_before = buffer_items(rc, FPIPE)
    rc.cmd("save-all flush")
    time.sleep(0.3)
    # Descargar y recargar el chunk lejano.
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    time.sleep(2.4)
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(1.2)
    held_after = buffer_items(rc, FPIPE)
    info = info_line(rc, FPIPE)
    persist_ok = (moved1 == 1 and held_before == 15 and held_after == 15
                  and "buffer 15/32" in info)
    # Rotura (setblock): H8-F6 deja los 2 puertos en loose_attachment (no caen);
    # solo caen los 15 lingotes del buffer, sin duplicar.
    kill_drops(rc, FPIPE, radius=8)
    rc.cmd(f"setblock {FPIPE[0]} {FPIPE[1] - 1} {FPIPE[2]} minecraft:stone")
    rc.cmd(f"setblock {pos(FPIPE)} minecraft:air")
    time.sleep(0.25)
    dropped = drops(rc, FPIPE, radius=6)
    loose = "passed" in rc.cmd(f"execute if block {pos(FPIPE)} linepipes:loose_attachment").lower()
    drop_ok = (dropped.get("minecraft:iron_ingot", 0) == held_after
               and dropped.get("linepipes:port", 0) == 0 and loose)
    # Un bloque nuevo en la misma posicion arranca con buffer vacio (sin duplicar).
    # El bloque en si lo suelta la loot table (verificada en el contrato estatico).
    rc.cmd(f"setblock {pos(FPIPE)} minecraft:air")
    time.sleep(0.15)
    rc.cmd(f"setblock {pos(FPIPE)} linepipes:line_pipe_8x")
    time.sleep(0.1)
    fresh_empty = buffer_items(rc, FPIPE) == 0
    rc.cmd(f"setblock {pos(FPIPE)} minecraft:air")
    rc.cmd(f"setblock {FPIPE[0]} {FPIPE[1] - 1} {FPIPE[2]} minecraft:air")
    rc.cmd(f"setblock {pos(FSRC)} minecraft:air")
    rc.cmd(f"setblock {pos(FDST)} minecraft:air")
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    check("H4-F1 buffer persistente y drops (H8-F6): 15 lingotes sobreviven a save-all + descarga/recarga del chunk (15/32); al romper la tuberia caen exactamente 15 lingotes, los 2 puertos quedan en loose_attachment y una tuberia nueva arranca vacia",
          persist_ok and drop_ok and fresh_empty,
          f"persist=({moved1},{held_before},{held_after},info={info!r}) drops={dropped} fresh={fresh_empty}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_contract(check)

    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        test_capacity_and_info(rc, check)
        test_info_and_throughput_all(rc, check)
        test_buffer_overflow_and_flush(rc, check)
        test_buffer_persists_unload_and_drops(rc, check)
    finally:
        clean(rc)
        rc.cmd(f"forceload remove {FAR_CHUNK}")
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN H4-F1 ===")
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
