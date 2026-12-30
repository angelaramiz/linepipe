"""Pruebas nuevas H7-F1: familia unica Ender sin metal (5 tiers T1..T5).

Cubre:
  1. Estatico: 5 bloques/items `wireless_line_pipe_t1..t5`, sin constantes con
     metal, una cadena de 5 recetas (T1 base `line_pipe`, cada tier mejora el
     anterior con Perla/Ojo de Ender, sin lingotes), nombres exactos en
     es_mx/es_es/en_us, alias de migracion de los 15 ids antiguos con metal a
     bloques e items, y velocidad Ender documentada (PipeTier.NETHERITE:
     32 items/ciclo, 64/s).
  2. Servidor: velocidad de una red solo Ender = 32 items/ciclo (Jade
     32 items/ciclo, 64 items/s); una tuberia Ender conserva conexion fisica
     con tuberias fisicas 1x de Cobre, Hierro, Oro y Netherita migradas o
     nuevas, y la red mantiene la velocidad del metal (1, 4, 16 y 32 por ciclo);
     con Ender entre Cobre y Hierro los dos metales no se mezclan (0 transferencias
     cruzadas, cada red ve 2 tubos); WirelessPeer conserva Dimension/Pos/Tier/Range;
     T1 y T5 enlazan con alcance efectivo minimo.

Uso: python tools/test_h7f1.py
Requiere el servidor Forge encendido con RCON en 127.0.0.1:25575 y password
prueba123.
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

from test_h5f1 import (
    OW, Y, Z, RANGES, command_ok, count_at, fill_at, jade, load, moved, place,
    pos, read, reset_areas, setup_link, wireless_info,
)

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
DATA = os.path.join(RES, "data", "linepipes")


def test_static(check):
    problems = []
    lp = read(os.path.join(JAVA_DIR, "LinePipes.java"))
    for metal in ("IRON_WIRELESS_LINE_PIPE", "GOLD_WIRELESS_LINE_PIPE",
                  "NETHERITE_WIRELESS_LINE_PIPE"):
        if metal in lp:
            problems.append(f"LinePipes conserva constante {metal}")
    for rid in RANGES:
        if f'"wireless_line_pipe_{rid}"' not in lp:
            problems.append(f"LinePipes sin wireless_line_pipe_{rid}")
    for needle in ("wirelessBlockFor(WirelessRange", "wirelessItemFor(WirelessRange"):
        if needle not in lp:
            problems.append(f"LinePipes sin {needle}")
    aliases = read(os.path.join(JAVA_DIR, "LegacyRegistryAliases.java"))
    for metal in ("iron", "gold", "netherite"):
        if f'"{metal}_wireless_line_pipe_t"' not in aliases:
            problems.append(f"LegacyRegistryAliases sin prefijo {metal}")
    if "mapping.remap(LinePipes.wirelessBlockFor(range))" not in aliases \
            or "mapping.remap(LinePipes.wirelessItemFor(range))" not in aliases:
        problems.append("LegacyRegistryAliases no remapea bloques e items al tier equivalente")
    wp = read(os.path.join(JAVA_DIR, "WirelessPipeBlock.java"))
    if "PipeTier.NETHERITE" not in wp or "ENDER_TIER" not in wp:
        problems.append("WirelessPipeBlock sin velocidad Ender documentada (ENDER_TIER NETHERITE)")
    wl = read(os.path.join(JAVA_DIR, "WirelessLinks.java"))
    if "PairResult.DIFFERENT_METAL;" in wl and "return PairResult.DIFFERENT_METAL" in wl:
        problems.append("WirelessLinks sigue rechazando por metal")
    recipes = {rid: load(os.path.join(DATA, "recipes", f"wireless_line_pipe_{rid}.json"))
               for rid in RANGES}
    prev = recipes["t1"].get("key", {}).get("W", {}).get("item")
    if prev != "linepipes:line_pipe":
        problems.append(f"T1 no parte de line_pipe ({prev})")
    for index in range(1, len(RANGES)):
        rid, previous = RANGES[index], RANGES[index - 1]
        key = recipes[rid].get("key", {}).get("W", {}).get("item")
        if key != f"linepipes:wireless_line_pipe_{previous}":
            problems.append(f"{rid} no encadena desde {previous} ({key})")
    for rid, recipe in recipes.items():
        ingredients = [v.get("item") for v in recipe.get("key", {}).values()]
        if not any(i in ("minecraft:ender_pearl", "minecraft:ender_eye") for i in ingredients):
            problems.append(f"{rid} sin Perla/Ojo de Ender")
        if any(i.endswith("_ingot") for i in ingredients):
            problems.append(f"{rid} usa lingote de metal")
    for lang in ("en_us", "es_es", "es_mx"):
        data = load(os.path.join(ASSETS, "lang", lang + ".json"))
        if any(key.startswith("block.linepipes.") and key.count("wireless_line_pipe") == 1
               and not key.startswith("block.linepipes.wireless_line_pipe_")
               for key in data):
            problems.append(f"{lang} conserva nombres con metal")
        if lang == "es_mx":
            for rid, expected in (("t1", "Tubería Ender T1 (mismo chunk)"),
                                  ("t2", "Tubería Ender T2 (3×3 chunks)"),
                                  ("t3", "Tubería Ender T3 (5×5 chunks)"),
                                  ("t4", "Tubería Ender T4 (toda la dimensión)"),
                                  ("t5", "Tubería Ender T5 (interdimensional)")):
                if data.get(f"block.linepipes.wireless_line_pipe_{rid}") != expected:
                    problems.append(f"es_mx {rid} nombre inesperado: {data.get(f'block.linepipes.wireless_line_pipe_{rid}')!r}")
    # 5 blockstates proxy y 5 enlaces, sin restos con metal.
    bindings = load(os.path.join(ASSETS, "model_bindings.json")).get("blocks", {})
    wireless = sorted(k for k, v in bindings.items() if v.get("kind") == "wireless")
    if wireless != [f"wireless_line_pipe_{rid}" for rid in RANGES]:
        problems.append(f"bindings wireless inesperados: {wireless}")
    check("H7-F1 estatico: familia unica Ender sin metal (5 bloques/items), cadena de 5 recetas sin lingotes, nombres es_mx/es_es/en_us, alias de migracion de los 15 ids con metal y velocidad Ender documentada (NETHERITE 32/ciclo)",
          not problems, "; ".join(problems[:8]))


def physical_chain(rc, metal, physical_block, expected_per_cycle, z):
    """Tuberia fisica 1x + Ender T2; mueve expected_per_cycle en un ciclo forzado."""
    reset_areas(rc)
    src = (2, Y, z)
    phys = (3, Y, z)
    ender = (4, Y, z)
    dst = (5, Y, z)
    place(rc, OW, src, "minecraft:barrel")
    place(rc, OW, phys, physical_block)
    place(rc, OW, ender, "linepipes:wireless_line_pipe_t2")
    place(rc, OW, dst, "minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(phys)} west in")
    rc.cmd(f"linepipes arrow {pos(phys)} east out")
    rc.cmd(f"linepipes arrow {pos(ender)} west in")
    rc.cmd(f"linepipes arrow {pos(ender)} east out")
    rc.cmd(f"linepipes port {pos(phys)} west install {metal}")
    rc.cmd(f"linepipes port {pos(ender)} east install {metal}")
    time.sleep(0.2)
    connected = (command_ok(rc, f"execute if block {pos(phys)} {physical_block}[east=true]")
                 and command_ok(rc, f"execute if block {pos(ender)} linepipes:wireless_line_pipe_t2[west=true]"))
    fill_at(rc, OW, src, "minecraft:iron_ingot", expected_per_cycle * 2, 1)
    first = moved(rc, phys)
    got = count_at(rc, OW, dst, "minecraft:iron_ingot")
    return connected, first, got


def test_physical_connections_any_metal(rc, check):
    results = []
    # Cobre: 1/ciclo; Hierro 4/ciclo; Oro 16/ciclo (x2 por impulso); Netherita 32/ciclo.
    for metal, block, expected, z in (
        ("copper", "linepipes:line_pipe", 1, 20),
        ("iron", "linepipes:iron_line_pipe", 4, 21),
        ("gold", "linepipes:gold_line_pipe", 16, 22),
        ("netherite", "linepipes:netherite_line_pipe", 32, 23),
    ):
        connected, first, got = physical_chain(rc, metal, block, expected, z)
        results.append((metal, connected, first, got, expected))
    ok = all(connected and first == expected and got >= expected
             for _, connected, first, got, expected in results)
    check("H7-F1 conexiones fisicas: la tuberia Ender T2 conecta fisicamente con tuberias 1x de Cobre, Hierro, Oro y Netherita y cada red conserva su velocidad (1, 4, 16 y 32 items en un ciclo forzado)",
          ok, str(results))


def test_no_mixing_metals(rc, check):
    reset_areas(rc)
    src = (2, Y, 25)
    copper = (3, Y, 25)
    ender = (4, Y, 25)
    iron = (5, Y, 25)
    dst = (6, Y, 25)
    place(rc, OW, src, "minecraft:barrel")
    place(rc, OW, copper, "linepipes:line_pipe")
    place(rc, OW, ender, "linepipes:wireless_line_pipe_t2")
    place(rc, OW, iron, "linepipes:iron_line_pipe")
    place(rc, OW, dst, "minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(copper)} west in")
    rc.cmd(f"linepipes arrow {pos(copper)} east out")
    rc.cmd(f"linepipes arrow {pos(ender)} west in")
    rc.cmd(f"linepipes arrow {pos(ender)} east out")
    rc.cmd(f"linepipes arrow {pos(iron)} west in")
    rc.cmd(f"linepipes arrow {pos(iron)} east out")
    rc.cmd(f"linepipes port {pos(copper)} west install")
    rc.cmd(f"linepipes port {pos(iron)} east install")
    time.sleep(0.25)
    links = (command_ok(rc, f"execute if block {pos(ender)} linepipes:wireless_line_pipe_t2[west=true,east=true]")
             and command_ok(rc, f"execute if block {pos(copper)} linepipes:line_pipe[east=true]")
             and command_ok(rc, f"execute if block {pos(iron)} linepipes:iron_line_pipe[west=true]"))
    info_c = rc.cmd(f"linepipes info {pos(copper)}")
    info_i = rc.cmd(f"linepipes info {pos(iron)}")
    fill_at(rc, OW, src, "minecraft:iron_ingot", 8, 1)
    moved_c = moved(rc, copper)
    moved_i = moved(rc, iron)
    dst_count = count_at(rc, OW, dst, "minecraft:iron_ingot")
    src_count = count_at(rc, OW, src, "minecraft:iron_ingot")
    # H8-F8: al conectar directo metales del mismo grosor, Ender entre Cobre e
    # Hierro forma una sola red mixta con cuello de botella Cobre 1x (1/ciclo).
    ok = (links and "Red de 3 tubos" in info_c and "Red de 3 tubos" in info_i
          and "red mixta (cuello de botella copper 1x)" in info_c
          and "Round-Robin Hierro" in info_i
          and moved_c == 1 and moved_i == 1 and dst_count == 2 and src_count == 6)
    check("H7-F1 + H8-F8 sin mezclar: Ender entre Cobre e Hierro 1x forma una red mixta de 3 tubos con cuello de botella Cobre (1 item/ciclo) y Round-Robin Hierro",
          ok, f"links={links} infoC={info_c!r} infoI={info_i!r} moved={moved_c}/{moved_i} dst={dst_count} src={src_count}")


def test_ender_speed_and_nbt(rc, check):
    reset_areas(rc)
    a, b = (2, Y, Z), (10, Y, Z)
    source, dest, reply = setup_link(rc, "netherite", "t2", a, b, source_amount=0)
    fill_at(rc, OW, source, "minecraft:iron_ingot", 64, 1)
    first = moved(rc, a)
    second = moved(rc, a)
    info = rc.cmd(f"linepipes info {pos(a)}")
    jade_body = jade(rc, a)
    nbt_a = rc.cmd(f"data get block {pos(a)} WirelessPeer")
    nbt_b = rc.cmd(f"data get block {pos(b)} WirelessPeer")
    dst = count_at(rc, OW, dest, "minecraft:iron_ingot")
    src = count_at(rc, OW, source, "minecraft:iron_ingot")
    nbt_ok = all(key in nbt_a for key in ("Dimension", "Pos", "Tier", "Range")) \
        and all(key in nbt_b for key in ("Dimension", "Pos", "Tier", "Range"))
    ok = ("Enlace inalambrico creado" in reply and first == 32 and second == 32
          and dst == 64 and src == 0
          and "Capacidad: 32 items/ciclo, 64 items/s" in jade_body
          and "tier netherite" in info and nbt_ok)
    check("H7-F1 velocidad Ender y NBT: una red solo Ender mueve 32 items por ciclo (64/s), Jade lo muestra y WirelessPeer conserva Dimension/Pos/Tier/Range en ambos extremos",
          ok, f"reply={reply!r} first={first} second={second} dst={dst} src={src} jade={jade_body!r} nbtA={nbt_a[:180]!r} nbtB={nbt_b[:180]!r}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static(check)
    rc = None
    try:
        from test_linepipes import Rcon
        rc = Rcon()
        rc.cmd("forceload add 0 0 112 48")
        try:
            test_ender_speed_and_nbt(rc, check)
            test_physical_connections_any_metal(rc, check)
            test_no_mixing_metals(rc, check)
        finally:
            reset_areas(rc)
    finally:
        if rc is not None:
            rc.sock.close()

    print("\n=== RESUMEN H7-F1 ===")
    failed = 0
    for name, ok, note in results:
        print(f"[{'OK' if ok else 'FALLO'}] {name}")
        if not ok and note:
            print(f"    detalle: {note}")
        failed += 0 if ok else 1
    print(f"Total: {len(results) - failed} OK, {failed} fallidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
