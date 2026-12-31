"""Pruebas H4-F3 (LinePipes 1.0.0): Adaptador universal entre grosores.

Cubre:
  1. Estaticas: bloque/item Adaptador registrados, textura/icono, 7 modelos,
     blockstate de 6 caras, receta, loot, tag, nombres en 3 idiomas, sin GUI ni
     entidad de bloque, y contrato de LineNetwork para atravesar Adaptadores
     solo dentro del mismo metal y aplicar el grosor del tramo mas lento.
  2. Servidor: Adaptador conecta 1x-2x y 2x-4x-8x del mismo metal; info y
     caudal real quedan limitados por el tramo mas lento; sin Adaptador dos
     grosores distintos no conectan; no mezcla metales; sin puerto no hay
     conexion a contenedores aunque haya Adaptador.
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
from test_v050 import clean, moved_in_run, pos

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
DATA = os.path.join(RES, "data", "linepipes")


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


def info_line(rc, origin):
    body = rc.cmd(f"linepipes info {pos(origin)}")
    for line in body.splitlines():
        if line.startswith("Red de "):
            return line
    return body


def setup_chain(rc, blocks, arrows, ports):
    """blocks/arrows/ports: listas de (pos, valor)."""
    clean(rc)
    for p, block in blocks:
        rc.cmd(f"setblock {pos(p)} {block}")
    for p, face, direction in arrows:
        rc.cmd(f"linepipes arrow {pos(p)} {face} {direction}")
    for p, face, tier in ports:
        rc.cmd(f"linepipes port {pos(p)} {face} install {tier}")
    time.sleep(0.15)


def test_static_contract(check):
    problems = []
    # Recursos del Adaptador.
    geo_dir = os.path.join(ASSETS, "models", "block", "geo")
    for rel in ("blockstates/adapter.json", "models/item/adapter.json",
                "textures/block/adapter.png", "textures/item/adapter.png"):
        if not os.path.isfile(os.path.join(ASSETS, rel)):
            problems.append(f"falta {rel}")
    if not os.path.isfile(os.path.join(geo_dir, "adapter_core.json")):
        problems.append("falta plantilla geo/adapter_core.json")
    for side in ("north", "south", "east", "west", "up", "down"):
        if not os.path.isfile(os.path.join(geo_dir, f"adapter_arm_{side}.json")):
            problems.append(f"falta plantilla geo/adapter_arm_{side}.json")
    state = load(os.path.join(ASSETS, "blockstates", "adapter.json"))
    if state != {"variants": {"": {"model": "linepipes:block/geo/proxy"}}}:
        problems.append("blockstate adapter no es la variante proxy unica")
    entry = load(os.path.join(ASSETS, "model_bindings.json")).get("blocks", {}).get("adapter", {})
    if entry.get("kind") != "adapter" or entry.get("geom") != "adapter":
        problems.append("enlace de adapter ausente o inesperado")
    recipe = load(os.path.join(DATA, "recipes", "adapter.json"))
    if recipe.get("result", {}).get("item") != "linepipes:adapter":
        problems.append("receta adapter sin resultado linepipes:adapter")
    ingredients = [v.get("item") for v in recipe.get("key", {}).values()]
    if "minecraft:iron_ingot" not in ingredients or "minecraft:glass" not in ingredients:
        problems.append(f"receta adapter con ingredientes inesperados {ingredients}")
    loot = load(os.path.join(DATA, "loot_tables", "blocks", "adapter.json"))
    entries = [e.get("name") for pool in loot.get("pools", []) for e in pool.get("entries", [])]
    if "linepipes:adapter" not in entries:
        problems.append("loot adapter no suelta adapter")
    tag = load(os.path.join(RES, "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json"))
    if "linepipes:adapter" not in tag.get("values", []):
        problems.append("tag pickaxe sin adapter")
    for lang in ("en_us", "es_es", "es_mx"):
        data = load(os.path.join(ASSETS, "lang", lang + ".json"))
        if "block.linepipes.adapter" not in data or not data["block.linepipes.adapter"].strip():
            problems.append(f"{lang}: falta nombre de adapter")
        if "linepipes.tooltip.adapter" not in data:
            problems.append(f"{lang}: falta tooltip de adapter")
    # Java y contrato de red.
    adapter_src = read(os.path.join(JAVA_DIR, "AdapterBlock.java"))
    network_src = read(os.path.join(JAVA_DIR, "LineNetwork.java"))
    pipe_src = read(os.path.join(JAVA_DIR, "PipeBlock.java"))
    linepipes_src = read(os.path.join(JAVA_DIR, "LinePipes.java"))
    for needle in ("class AdapterBlock extends Block", "public static final Map<Direction, BooleanProperty> CONNECTIONS",
                   "computeConnections", "instanceof AdapterBlock"):
        if needle not in adapter_src:
            problems.append(f"AdapterBlock sin {needle}")
    if "extends BaseEntityBlock" in adapter_src or "extends BlockEntity" in adapter_src:
        problems.append("AdapterBlock no debe tener entidad de bloque")
    for needle in ("AdapterExit", "collectAdapterExits", "adapterExits", "undirectedPipeNeighbors",
                   "instanceof AdapterBlock", "bottleneck"):
        if needle not in network_src:
            problems.append(f"LineNetwork sin {needle}")
    transit_src = read(os.path.join(JAVA_DIR, "PipeTransit.java"))
    if "effectiveBudget(level, origin)" not in transit_src \
            or "effectivePerCycle" not in network_src:
        problems.append("el transito local no aplica la capacidad efectiva del tramo mas lento")
    for needle in ("neighbourBlock instanceof AdapterBlock", "other.thickness() == ownThickness"):
        if needle not in pipe_src:
            problems.append(f"PipeBlock sin {needle}")
    for needle in ('register("adapter"', "ADAPTER_ITEM", "new AdapterBlock"):
        if needle not in linepipes_src:
            problems.append(f"LinePipes sin {needle}")
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=120)
    out = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0 or "OK:" not in out:
        problems.append("check_models fallo: " + out[-200:])
    readme = read(os.path.join(ROOT, "README.md")).lower()
    diseno = read(os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md")).lower()
    for label, text in (("README", readme), ("DISENO", diseno)):
        for needle in ("adaptador", "tramo más lento", "mismo metal", "sin adaptador"):
            if needle not in text:
                problems.append(f"{label} sin '{needle}'")
    check("H4-F3 estatico: Adaptador universal registrado (bloque+item), 7 modelos, blockstate de caras, receta, loot, tag, 3 idiomas, sin GUI/BE y LineNetwork atraviesa Adaptadores del mismo metal con tope del tramo mas lento",
          not problems, "; ".join(problems[:8]))


def test_adapter_connects_1x_2x_bottleneck(rc, check):
    # Hierro 1x -> Adaptador -> Hierro 2x -> destino. El tramo mas lento es 1x:
    # 4 items/ciclo (8/s), no los 8/ciclo del 2x.
    blocks = [((0, 100, 0), "minecraft:barrel"), ((1, 100, 0), "linepipes:iron_line_pipe"),
              ((2, 100, 0), "linepipes:adapter"), ((3, 100, 0), "linepipes:iron_line_pipe_2x"),
              ((4, 100, 0), "minecraft:barrel")]
    arrows = [((1, 100, 0), "west", "in"), ((1, 100, 0), "east", "out"),
              ((3, 100, 0), "west", "in"), ((3, 100, 0), "east", "out")]
    ports = [((1, 100, 0), "west", "iron"), ((3, 100, 0), "east", "iron")]
    setup_chain(rc, blocks, arrows, ports)
    connected = (block_is(rc, (1, 100, 0), "iron_line_pipe", "east=true")
                 and block_is(rc, (3, 100, 0), "iron_line_pipe_2x", "west=true")
                 and block_is(rc, (2, 100, 0), "adapter", "west=true,east=true"))
    info = info_line(rc, (1, 100, 0))
    info_ok = ("Red de 2 tubos" in info and "tier iron, 4 items/ciclo, 8 items/s" in info
               and "grosor 1x" in info)
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 64, 1)
    moves = [moved_in_run(rc, (1, 100, 0)) for _ in range(3)]
    dest = count_items(rc, (4, 100, 0)).get("minecraft:iron_ingot", 0)
    source = count_items(rc, (0, 100, 0)).get("minecraft:iron_ingot", 0)
    ok = connected and info_ok and moves == [4, 4, 4] and dest == 12 and source == 52
    check("H4-F3 C1/C2 1x-2x: Adaptador conecta Hierro 1x con 2x (sin conexion directa), red de 2 tubos con grosor 1x y caudal limitado a 4 items/ciclo (3 ciclos -> 12, fuente 52)",
          ok, f"conectado={connected} info={info!r} moves={moves} dst={dest} src={source}")


def test_adapter_slowest_segment_4x_8x(rc, check):
    # Netherita 4x -> Adaptador -> Netherita 8x: el tramo lento es 4x (128/ciclo, 256/s).
    blocks = [((0, 100, 0), "minecraft:barrel"), ((1, 100, 0), "linepipes:netherite_line_pipe_4x"),
              ((2, 100, 0), "linepipes:adapter"), ((3, 100, 0), "linepipes:netherite_line_pipe_8x"),
              ((4, 100, 0), "minecraft:barrel")]
    arrows = [((1, 100, 0), "west", "in"), ((1, 100, 0), "east", "out"),
              ((3, 100, 0), "west", "in"), ((3, 100, 0), "east", "out")]
    ports = [((1, 100, 0), "west", "netherite"), ((3, 100, 0), "east", "netherite")]
    setup_chain(rc, blocks, arrows, ports)
    info = info_line(rc, (1, 100, 0))
    info_ok = ("Red de 2 tubos" in info and "tier netherite, 128 items/ciclo, 256 items/s" in info
               and "grosor 4x" in info)
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 256, 4)
    moved = moved_in_run(rc, (1, 100, 0))
    dest = count_items(rc, (4, 100, 0)).get("minecraft:iron_ingot", 0)
    ok = info_ok and moved == 128 and dest in (128, 256)
    check("H4-F3 C2 tramo mas lento: Netherita 4x -> Adaptador -> Netherita 8x forma una red de grosor 4x con 128 items/ciclo (256/s) y el ciclo forzado mueve 128, no 256",
          ok, f"info={info!r} moved={moved} dst={dest}")


def test_direct_different_thickness_does_not_connect(rc, check):
    blocks = [((0, 100, 0), "minecraft:barrel"), ((1, 100, 0), "linepipes:iron_line_pipe"),
              ((2, 100, 0), "linepipes:iron_line_pipe_2x"), ((3, 100, 0), "minecraft:barrel")]
    arrows = [((1, 100, 0), "west", "in"), ((1, 100, 0), "east", "out"),
              ((2, 100, 0), "west", "in"), ((2, 100, 0), "east", "out")]
    ports = [((1, 100, 0), "west", "iron"), ((2, 100, 0), "east", "iron")]
    setup_chain(rc, blocks, arrows, ports)
    no_direct = (block_is(rc, (1, 100, 0), "iron_line_pipe", "east=false")
                 and block_is(rc, (2, 100, 0), "iron_line_pipe_2x", "west=false"))
    info1 = info_line(rc, (1, 100, 0))
    info2 = info_line(rc, (2, 100, 0))
    isolated = ("Red de 1 tubos" in info1 and "Red de 1 tubos" in info2)
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 16, 1)
    moves = [moved_in_run(rc, (1, 100, 0)), moved_in_run(rc, (2, 100, 0))]
    dest = count_items(rc, (3, 100, 0))
    source = count_items(rc, (0, 100, 0)).get("minecraft:iron_ingot", 0)
    ok = no_direct and isolated and moves == [0, 0] and not dest and source == 16
    check("H4-F3 sin Adaptador: Hierro 1x junto a Hierro 2x no conecta (east/west=false), cada uno es una red de 1 tubo y no se mueve ningun objeto",
          ok, f"sin_conexion={no_direct} info1={info1!r} info2={info2!r} moves={moves} dst={dest} src={source}")


def test_no_metal_mixing_and_no_port_no_container(rc, check):
    # Caso A: Cobre 1x -> Adaptador -> Hierro 1x. El Adaptador no mezcla metales.
    blocks = [((0, 100, 0), "minecraft:barrel"), ((1, 100, 0), "linepipes:line_pipe"),
              ((2, 100, 0), "linepipes:adapter"), ((3, 100, 0), "linepipes:iron_line_pipe"),
              ((4, 100, 0), "minecraft:barrel")]
    arrows = [((1, 100, 0), "west", "in"), ((1, 100, 0), "east", "out"),
              ((3, 100, 0), "west", "in"), ((3, 100, 0), "east", "out")]
    ports = [((1, 100, 0), "west", "copper"), ((3, 100, 0), "east", "iron")]
    setup_chain(rc, blocks, arrows, ports)
    info_c = info_line(rc, (1, 100, 0))
    info_i = info_line(rc, (3, 100, 0))
    separate = ("Red de 1 tubos" in info_c and "tier copper" in info_c
                and "Red de 1 tubos" in info_i and "tier iron" in info_i)
    fill(rc, (0, 100, 0), "minecraft:copper_ingot", 8, 1)
    moved_mix = moved_in_run(rc, (1, 100, 0))
    dest_mix = count_items(rc, (4, 100, 0))
    mix_ok = separate and moved_mix == 0 and not dest_mix

    # Caso B: mismo metal y distinto grosor funcionan, pero sin puerto en la
    # cara de la segunda tuberia al cofre no hay conexion a contenedor.
    blocks = [((0, 100, 0), "minecraft:barrel"), ((1, 100, 0), "linepipes:line_pipe"),
              ((2, 100, 0), "linepipes:adapter"), ((3, 100, 0), "linepipes:line_pipe_2x"),
              ((4, 100, 0), "minecraft:barrel")]
    arrows = [((1, 100, 0), "west", "in"), ((1, 100, 0), "east", "out"),
              ((3, 100, 0), "west", "in"), ((3, 100, 0), "east", "out")]
    ports = [((1, 100, 0), "west", "copper")]
    setup_chain(rc, blocks, arrows, ports)
    no_port_ok = (block_is(rc, (3, 100, 0), "line_pipe_2x", "east=false")
                  and block_is(rc, (3, 100, 0), "line_pipe_2x", "west=true"))
    fill(rc, (0, 100, 0), "minecraft:copper_ingot", 8, 1)
    moved_no_port = moved_in_run(rc, (1, 100, 0))
    dest_no_port = count_items(rc, (4, 100, 0))
    adapter_port_reply = rc.cmd("linepipes port 2 100 0 east install copper").lower()
    adapter_no_port_cmd = "no tiene una tuberia" in adapter_port_reply or "failed" in adapter_port_reply or "error" in adapter_port_reply
    # Al instalar el puerto en la cara este de la segunda tuberia, el flujo pasa.
    rc.cmd("linepipes port 3 100 0 east install copper")
    time.sleep(0.1)
    after_port_connected = block_is(rc, (3, 100, 0), "line_pipe_2x", "east=true")
    moves_after = [moved_in_run(rc, (1, 100, 0)) for _ in range(4)]
    dest_after = count_items(rc, (4, 100, 0)).get("minecraft:copper_ingot", 0)
    # Puede colarse algun ciclo natural de Cobre durante la espera; los 4
    # ciclos forzados deben mover 1 cada uno y el destino recibir al menos 4.
    no_port_rule = (no_port_ok and moved_no_port == 0 and not dest_no_port
                    and adapter_no_port_cmd and after_port_connected
                    and moves_after == [1, 1, 1, 1] and dest_after >= 4)
    check("H4-F3 C1/reglas: el Adaptador no mezcla metales (Cobre 1x - Adaptador - Hierro 1x no transfiere), no acepta puertos y sin puerto la tuberia no conecta al cofre; al instalar el puerto fluye a 1 item/ciclo (tramo 1x)",
          mix_ok and no_port_rule,
          f"mix={mix_ok}/{separate}/{moved_mix}/{dest_mix} no_port={no_port_rule}/"
          f"({no_port_ok},{moved_no_port},{dest_no_port},{adapter_port_reply!r},{after_port_connected},{moves_after},{dest_after})")


def test_adapter_shared_same_metal(rc, check):
    # Un Adaptador tocado por Cobre 1x (oeste), Cobre 2x (este) y Hierro 1x
    # (norte): la red de Cobre atraviesa el Adaptador (1x->2x) y la de Hierro
    # queda aislada; no hay mezcla.
    blocks = [((0, 100, 0), "minecraft:barrel"), ((1, 100, 0), "linepipes:line_pipe"),
              ((2, 100, 0), "linepipes:adapter"), ((3, 100, 0), "linepipes:line_pipe_2x"),
              ((4, 100, 0), "minecraft:barrel"), ((2, 100, -1), "linepipes:iron_line_pipe")]
    arrows = [((1, 100, 0), "west", "in"), ((1, 100, 0), "east", "out"),
              ((3, 100, 0), "west", "in"), ((3, 100, 0), "east", "out")]
    ports = [((1, 100, 0), "west", "copper"), ((3, 100, 0), "east", "copper")]
    setup_chain(rc, blocks, arrows, ports)
    adapter = block_is(rc, (2, 100, 0), "adapter", "west=true,east=true,north=true")
    info_c = info_line(rc, (1, 100, 0))
    info_i = info_line(rc, (2, 100, -1))
    topo = ("Red de 2 tubos" in info_c and "tier copper" in info_c and "grosor 1x" in info_c
            and "Red de 1 tubos" in info_i and "tier iron" in info_i)
    fill(rc, (0, 100, 0), "minecraft:copper_ingot", 8, 1)
    moves = [moved_in_run(rc, (1, 100, 0)) for _ in range(4)]
    dest = count_items(rc, (4, 100, 0)).get("minecraft:copper_ingot", 0)
    src_left = count_items(rc, (0, 100, 0)).get("minecraft:copper_ingot", 0)
    ok = (adapter and topo and moves == [1, 1, 1, 1]
          and dest >= 4 and dest + src_left == 8)
    check("H4-F3 Adaptador compartido: con Cobre 1x y Cobre 2x al oeste/este y un Hierro 1x al norte, solo la red de Cobre atraviesa el Adaptador (1 item/ciclo, 4 en 4 ciclos) y el Hierro queda aislado",
          ok, f"adapter={adapter} topo={topo} info_c={info_c!r} info_i={info_i!r} moves={moves} dst={dest}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_contract(check)

    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        test_adapter_connects_1x_2x_bottleneck(rc, check)
        test_adapter_slowest_segment_4x_8x(rc, check)
        test_direct_different_thickness_does_not_connect(rc, check)
        test_no_metal_mixing_and_no_port_no_container(rc, check)
        test_adapter_shared_same_metal(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN H4-F3 ===")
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
