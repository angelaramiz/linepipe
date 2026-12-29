"""Pruebas H3-F1 (LinePipes 0.9.0): Netherite reemplaza a Diamante.

Cubre:
  1. Estaticas: recursos/recetas/loot/tags/idiomas de Netherite, ausencia de
     recursos Diamond, PipeTier.NETHERITE (32/ciclo, 15 slots, 3x5), alias de
     comando netherite/netherita y migracion de registros LegacyRegistryAliases.
  2. Servidor Forge: bloque/item netherite registrados, aliases de comando,
     recetas cargadas, velocidad 32 items/ciclo, migracion NBT del ordinal 3 de
     PortTiers, explosion de TNT (Netherite sobrevive, Cobre no) y rotura por
     jugador con bot (si mineflayer esta disponible).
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
    PortBot, bot_available, bot_reset, clean, drops, kill_drops, pos,
    run_cycles, BOT_NAME,
)
from test_v031 import break_with_bot

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
LANG = os.path.join(ASSETS, "lang")
DATA = os.path.join(RES, "data")
PIPE = (1, 100, 0)
SRC = (0, 100, 0)
DST = (2, 100, 0)


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def load(path):
    return json.loads(read(path))


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    return command_ok(rc, f"execute if block {pos(p)} linepipes:{block}{suffix}")


def port_tiers(rc, p):
    body = rc.cmd(f"data get block {pos(p)} PortTiers")
    match = re.search(r"\[B;\s*([^\]]*)\]", body)
    return [int(v) for v in re.findall(r"(-?\d+)", match.group(1))] if match else []


def run_cycles_origin(rc, origin, times):
    total = 0
    for _ in range(times):
        body = rc.cmd(f"linepipes run {pos(origin)}")
        match = re.search(r"(\d+) items", body)
        total += max(0, int(match.group(1))) if match else 0
    return total


def test_static_assets(check):
    problems = []
    # No quedan recursos ni claves de idioma de Diamante.
    for folder, _, files in os.walk(os.path.join(ROOT, "src", "main", "resources")):
        for name in files:
            if "diamond" in name.lower():
                problems.append(f"recurso diamond residual: {name}")
    for lang in ("en_us", "es_es", "es_mx"):
        data = load(os.path.join(LANG, lang + ".json"))
        if "block.linepipes.netherite_line_pipe" not in data:
            problems.append(f"{lang}: falta nombre de tubería netherite")
        if "item.linepipes.netherite_port" not in data:
            problems.append(f"{lang}: falta nombre de puerto netherite")
        if "linepipes.tier.netherite" not in data:
            problems.append(f"{lang}: falta tier netherite")
        if any("diamond_line_pipe" in key or "diamond_port" in key or "tier.diamond" in key for key in data):
            problems.append(f"{lang}: quedan claves diamond")
        if lang != "en_us" and data.get("linepipes.tier.netherite") == "Netherite":
            problems.append(f"{lang}: tier netherite sin traducir")
    geo_dir = os.path.join(ASSETS, "models", "block", "geo")
    for rel in ("item_1x_core.json", "item_1x_arm_north.json"):
        if not os.path.isfile(os.path.join(geo_dir, rel)):
            problems.append(f"falta plantilla geo/{rel}")
    bindings = load(os.path.join(ASSETS, "model_bindings.json")).get("blocks", {})
    netherite_entry = bindings.get("netherite_line_pipe", {})
    if netherite_entry.get("kind") != "pipe" or netherite_entry.get("geom") != "item_1x":
        problems.append("enlace de netherite_line_pipe ausente o inesperado")
    elif netherite_entry.get("palettes", {}).get("default", {}).get("frame") != "linepipes:block/netherite_pipe_frame":
        problems.append("paleta de netherite_line_pipe no usa netherite_pipe_frame")
    for rel in (
        "models/item/netherite_line_pipe.json",
        "models/item/netherite_port.json",
        "blockstates/netherite_line_pipe.json",
        "textures/block/netherite_pipe_core.png",
        "textures/block/netherite_pipe_arm.png",
        "textures/block/netherite_pipe_cap.png",
        "textures/block/netherite_pipe_frame.png",
        "textures/block/netherite_pipe_socket.png",
        "textures/block/netherite_port_collar.png",
        "textures/item/netherite_line_pipe.png",
        "textures/item/netherite_port.png",
    ):
        if not os.path.isfile(os.path.join(ASSETS, rel)):
            problems.append(f"falta {rel}")
    for rel in ("loot_tables/blocks/netherite_line_pipe.json", "recipes/netherite_line_pipe.json",
                "recipes/netherite_port.json"):
        if not os.path.isfile(os.path.join(DATA, "linepipes", rel)):
            problems.append(f"falta data {rel}")
    for name in ("netherite_line_pipe.json", "netherite_port.json"):
        recipe = load(os.path.join(DATA, "linepipes", "recipes", name))
        ingredients = [v.get("item") for v in recipe.get("key", {}).values()]
        if "minecraft:netherite_ingot" not in ingredients:
            problems.append(f"receta {name} sin netherite_ingot")
        if any(i == "minecraft:diamond" for i in ingredients):
            problems.append(f"receta {name} sigue usando diamond")
    tags_path = os.path.join(DATA, "minecraft", "tags", "blocks", "mineable", "pickaxe.json")
    tags = load(tags_path) if os.path.isfile(tags_path) else {}
    if "linepipes:netherite_line_pipe" not in tags.get("values", []):
        problems.append("tag mineable/pickaxe sin netherite_line_pipe")
    if "linepipes:diamond_line_pipe" in tags.get("values", []):
        problems.append("tag mineable/pickaxe con diamond_line_pipe")

    tier_src = read(os.path.join(JAVA_DIR, "PipeTier.java"))
    pipe_src = read(os.path.join(JAVA_DIR, "LinePipes.java"))
    cmd_src = read(os.path.join(JAVA_DIR, "LinePipesCommand.java"))
    if not re.search(r'NETHERITE\("netherite",\s*"netherite_line_pipe",\s*"netherite_port",\s*32,\s*15,\s*3,\s*5,', tier_src):
        problems.append("PipeTier.NETHERITE no declara 32/15/3x5")
    if re.search(r'\bDIAMOND\s*\(', tier_src):
        problems.append("PipeTier conserva DIAMOND")
    if 'case "netherita" -> NETHERITE;' not in tier_src or 'tier.id.equals(value)' not in tier_src:
        problems.append("PipeTier.byName no acepta netherita/netherite")
    if 'pipeBlock("netherite_line_pipe"' not in pipe_src or 'ITEMS.register("netherite_port"' not in pipe_src:
        problems.append("LinePipes no registra netherite")
    if 'MapColor.COLOR_BLACK' not in pipe_src or '1200.0F' not in pipe_src:
        problems.append("Netherite sin alta resistencia a explosión")
    if '"netherite"' not in cmd_src or '"diamond"' in cmd_src:
        problems.append("comando de tiers sin netherite o con diamond")
    if '"linepipes:netherite_line_pipe"' not in cmd_src or '"linepipes:netherite_port"' not in cmd_src:
        problems.append("/linepipes recipes no lista netherite")
    check("H3-F1 recursos y registro: Netherite en modelos, texturas, loot, recetas con netherite_ingot, tag pickaxe, 3 idiomas, PipeTier y comandos; sin recursos Diamond",
          not problems, "; ".join(problems))


def test_static_migration(check):
    path = os.path.join(JAVA_DIR, "LegacyRegistryAliases.java")
    pipe_src = read(os.path.join(JAVA_DIR, "LinePipes.java"))
    problems = []
    if not os.path.isfile(path):
        problems.append("falta LegacyRegistryAliases.java")
    else:
        src = read(path)
        for needle in ("diamond_line_pipe", "diamond_port", "MissingMappingsEvent",
                       "ForgeRegistries.Keys.BLOCKS", "ForgeRegistries.Keys.ITEMS",
                       "mapping.remap(LinePipes.NETHERITE_LINE_PIPE.get())",
                       "mapping.remap(LinePipes.NETHERITE_LINE_PIPE_ITEM.get())",
                       "mapping.remap(LinePipes.NETHERITE_PORT.get())"):
            if needle not in src:
                problems.append(f"migracion sin {needle}")
    if "LegacyRegistryAliases::onMissingMappings" not in pipe_src:
        problems.append("LinePipes no suscribe MissingMappingsEvent")
    check("H3-F1 migracion: MissingMappingsEvent reasigna diamond_line_pipe y diamond_port a Netherite (bloque, item y puerto) y queda suscrito",
          not problems, "; ".join(problems))


def test_static_check_models(check):
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=90)
    output = (result.stdout or "") + (result.stderr or "")
    check("H3-F1 check_models.py valida los 4 tiers (Cobre, Hierro, Oro, Netherite) en verde",
          result.returncode == 0 and "OK:" in output and "4 tiers" in output,
          output.strip()[-300:])


def test_server_registry_and_recipes(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:netherite_line_pipe")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    rc.cmd(f"linepipes port {pos(PIPE)} west install netherite")
    rc.cmd(f"linepipes port {pos(PIPE)} east install netherita")
    time.sleep(0.15)
    info = rc.cmd(f"linepipes info {pos(PIPE)}")
    recipes = rc.cmd("linepipes recipes")
    fill(rc, SRC, "minecraft:iron_ingot", 96, 2)
    moved = run_cycles_origin(rc, PIPE, 2)
    dst = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    ok = (block_is(rc, PIPE, "netherite_line_pipe")
          and "tier netherite, 32 items/ciclo, 64 items/s" in info
          and "puerto netherite (15 slots)" in info
          and "Receta linepipes:netherite_line_pipe: cargada" in recipes
          and "Receta linepipes:netherite_port: cargada" in recipes
          and "linepipes:diamond_line_pipe" not in recipes
          and "linepipes:diamond_port" not in recipes
          and moved == 64 and dst == 64)
    check("H3-F1 servidor: netherite_line_pipe y netherite_port registrados, alias netherite/netherita, 32 items/ciclo (64/s), 15 filtros y recetas cargadas",
          ok, f"info={info!r} recipes_netherite={'netherite_line_pipe: cargada' in recipes} "
              f"moved={moved} dst={dst}")


def test_server_ordinal_migration(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:netherite_line_pipe")
    rc.cmd(f"linepipes port {pos(PIPE)} west install netherite")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract add minecraft:gold_ingot")
    time.sleep(0.1)
    before = port_tiers(rc, PIPE)
    # Simula un NBT de 0.8.4: mismo ordinal 3 (Diamante antiguo) sin cambiar el id.
    rc.cmd(f"data merge block {pos(PIPE)} {{PortTiers:[B;0b,0b,0b,0b,3b,0b]}}")
    time.sleep(0.1)
    info = rc.cmd(f"linepipes info {pos(PIPE)}")
    kill_drops(rc, PIPE)
    removed = rc.cmd(f"linepipes port {pos(PIPE)} west remove")
    time.sleep(0.15)
    got = drops(rc, PIPE)
    ok = (before[4] == 3 and "puerto netherite (15 slots)" in info
          and "Puerto quitado" in removed
          and got == {"linepipes:netherite_port": 1, "minecraft:gold_ingot": 1})
    check("H3-F1 migracion NBT: el ordinal 3 de PortTiers (Diamante en 0.8.4) carga como Netherite y devuelve netherite_port + filtro",
          ok, f"before={before} info={info!r} removed={removed!r} drops={got}")


def test_server_explosion(rc, check):
    clean(rc)
    rc.cmd(f"setblock 1 100 0 linepipes:netherite_line_pipe")
    rc.cmd(f"setblock 3 100 0 linepipes:line_pipe")
    time.sleep(0.1)
    out = rc.cmd("summon minecraft:tnt 2 100 0 {fuse:10s}")
    time.sleep(1.6)
    netherite = block_is(rc, (1, 100, 0), "netherite_line_pipe")
    copper = block_is(rc, (3, 100, 0), "line_pipe")
    ok = netherite and not copper
    check("H3-F1 explosiones: una TNT adyacente destruye la tuberia de Cobre pero la de Netherite sobrevive",
          ok, f"summon={out!r} netherite={netherite} cobre_sigue={copper}")


def test_server_player_pickaxe(rc, check):
    if not bot_available():
        check("H3-F1 jugador: un jugador en supervivencia rompe la tuberia de Netherite (bot)", None,
              "OMITIDA: falta mineflayer")
        return
    clean(rc)
    p = (2, 100, 0)
    rc.cmd("fill 0 99 -3 5 99 3 minecraft:stone")
    rc.cmd(f"setblock {pos(p)} linepipes:netherite_line_pipe")
    time.sleep(0.15)
    broke = break_with_bot(rc, p, "survival")
    still = rc.cmd(f"execute if block {pos(p)} linepipes:netherite_line_pipe")
    ok = broke is True and "Test passed" not in still
    check("H3-F1 jugador: la tuberia de Netherite se rompe en supervivencia (el jugador puede retirarla)",
          ok, f"broke={broke} still={still!r}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_assets(check)
    test_static_migration(check)
    test_static_check_models(check)

    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        test_server_registry_and_recipes(rc, check)
        test_server_ordinal_migration(rc, check)
        test_server_explosion(rc, check)
        test_server_player_pickaxe(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN H3-F1 ===")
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
