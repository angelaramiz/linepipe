"""Pruebas nuevas H8-F4: recetas, idiomas, Jade de acoples, bot y documentacion.

Cubre:
  1. Recetas: una cadena de 3 para acoples de items (T1 base con hierro/redstone/
     cristal; T2 mejora T1 con oro; T3 mejora T2 con diamante) y una cadena de
     4 para liquidos (T1 base con hierro/redstone/slime ball; T2/T3/T4 mejoran
     el anterior con oro/diamante/netherita y slime ball), sin mezclar familias.
  2. Nombres y tooltips en en_us, es_es y es_mx para los 7 items; claves Jade de
     acoples traducidas y con unidades.
  3. Jade de acoples: PipeDisplayData.build anade Couplings (dos lados metal y
     grosor, tier, limite efectivo, y en liquidos canales abiertos) y
     PipeJadeProvider pinta las lineas en el tooltip de tuberia normal, Ender y
     liquidos; /linepipes jade <pos> lo muestra.
  4. Bot mineflayer: instalar/quitar/transferir con acople de items T2 Cobre 1x
     <-> Oro 4x (Jade: Coupling T2: Copper 1x <-> Gold 4x · limit 2 items/s) y
     con acople de liquidos T1 Cobre 2x <-> Hierro 1x (Jade: Coupling T1:
     Copper 2x <-> Iron 1x · limit 1000 mB/s y open channels 1/2).
  5. Documentacion: CHANGELOG/README/DISENO contienen H8-F1..F4 y el modelo de
     acoples.

Uso: python tools/test_h8f4.py
"""

import json
import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items, fill
from test_v050 import PortBot, bot_available, bot_reset, clean, moved_in_run, pos
from test_h8f1 import coupling_bytes, give, item_count, run_force
from test_h8f2 import tank_count, tank_fill, run_force as liquid_force

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
DATA = os.path.join(RES, "data", "linepipes")


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def load(path):
    return json.loads(read(path))


def test_static_recipes_lang(check):
    problems = []
    item_chain = [
        ("item_coupling_t1", "minecraft:iron_ingot", "minecraft:glass", None),
        ("item_coupling_t2", "minecraft:gold_ingot", None, "linepipes:item_coupling_t1"),
        ("item_coupling_t3", "minecraft:diamond", None, "linepipes:item_coupling_t2"),
    ]
    liquid_chain = [
        ("liquid_coupling_t1", "minecraft:iron_ingot", "minecraft:slime_ball", None),
        ("liquid_coupling_t2", "minecraft:gold_ingot", "minecraft:slime_ball", "linepipes:liquid_coupling_t1"),
        ("liquid_coupling_t3", "minecraft:diamond", "minecraft:slime_ball", "linepipes:liquid_coupling_t2"),
        ("liquid_coupling_t4", "minecraft:netherite_ingot", "minecraft:slime_ball", "linepipes:liquid_coupling_t3"),
    ]
    for group, liquid in ((item_chain, False), (liquid_chain, True)):
        for name, main_ing, extra_ing, prev in group:
            path = os.path.join(DATA, "recipes", name + ".json")
            if not os.path.isfile(path):
                problems.append(f"falta receta {name}")
                continue
            recipe = load(path)
            if recipe.get("result", {}).get("item") != f"linepipes:{name}":
                problems.append(f"resultado inesperado {name}")
            if recipe.get("type") != "minecraft:crafting_shaped":
                problems.append(f"{name} no es crafting_shaped")
            ingredients = [v.get("item") for v in recipe.get("key", {}).values()]
            if main_ing not in ingredients:
                problems.append(f"{name} sin {main_ing}")
            if extra_ing and extra_ing not in ingredients:
                problems.append(f"{name} sin {extra_ing}")
            if prev:
                if recipe.get("key", {}).get("W", {}).get("item") != prev:
                    problems.append(f"{name} no encadena desde {prev}")
            elif "W" in recipe.get("key", {}):
                problems.append(f"{name} base no debe tener W")
            if liquid and "minecraft:slime_ball" not in ingredients:
                problems.append(f"{name} liquido sin slime ball")
            if not liquid and "minecraft:slime_ball" in ingredients:
                problems.append(f"{name} item no debe usar slime ball")
            if liquid and any(i in ("linepipes:item_coupling_t1", "linepipes:item_coupling_t2",
                                    "linepipes:item_coupling_t3") for i in ingredients):
                problems.append(f"{name} mezcla familia item")
    names_en = {
        "item_coupling_t1": "Item Coupling T1 (up to 2x)",
        "item_coupling_t2": "Item Coupling T2 (up to 4x)",
        "item_coupling_t3": "Item Coupling T3 (up to 8x)",
        "liquid_coupling_t1": "Liquid Coupling T1 (up to 2x)",
        "liquid_coupling_t2": "Liquid Coupling T2 (up to 4x)",
        "liquid_coupling_t3": "Liquid Coupling T3 (up to 8x)",
        "liquid_coupling_t4": "Liquid Coupling T4 (up to 16x)",
    }
    langs = {name: load(os.path.join(ASSETS, "lang", name + ".json"))
             for name in ("en_us", "es_es", "es_mx")}
    for name, en in names_en.items():
        key = f"item.linepipes.{name}"
        for lang, data in langs.items():
            if not str(data.get(key, "")).strip():
                problems.append(f"{lang}: falta {key}")
            if lang == "en_us" and data.get(key) != en:
                problems.append(f"en_us {key}={data.get(key)!r}")
            if lang != "en_us" and data.get(key) == en:
                problems.append(f"{lang}: {key} sin traducir")
    lang_keys = ("linepipes.tooltip.item_coupling", "linepipes.tooltip.liquid_coupling",
                 "linepipes.tooltip.coupling_stats", "linepipes.jade.coupling",
                 "linepipes.jade.coupling_liquid_channels",
                 "linepipes.jade.coupling.unit.items", "linepipes.jade.coupling.unit.fluid",
                 "linepipes.jade.coupling_liquid_channels", "linepipes.message.coupling_installed" if False else
                 "linepipes.message.item_coupling_installed",
                 "linepipes.message.liquid_coupling_installed", "linepipes.message.coupling_removed",
                 "linepipes.message.coupling_duplicate", "linepipes.message.coupling_tier_too_small",
                 "linepipes.message.coupling_needs_neighbor", "linepipes.message.coupling_face_has_port",
                 "linepipes.message.port_face_has_coupling")
    for key in lang_keys:
        for lang, data in langs.items():
            if not str(data.get(key, "")).strip():
                problems.append(f"{lang}: falta {key}")
        if langs["es_mx"].get(key) == langs["en_us"].get(key):
            problems.append(f"es_mx sin traducir {key}")
    check("H8-F4 recetas e idiomas: cadena de 3 recetas de items y cadena de 4 de liquidos (T1 base, cada tier mejora el anterior, liquidos con slime ball), nombres exactos y tooltips/claves Jade en en_us/es_es/es_mx",
          not problems, "; ".join(problems[:8]))


def test_static_jade_and_docs(check):
    problems = []
    disp = read(os.path.join(JAVA_DIR, "PipeDisplayData.java"))
    for needle in ('COUPLINGS = "Couplings"', "appendCouplings(", "couplingLines(CompoundTag",
                   "EffectiveLimit", "OpenChannels", "MaxChannels", "SideAMetal",
                   "SideBMetal", "linepipes.jade.coupling", "linepipes.jade.coupling_liquid_channels"):
        if needle not in disp:
            problems.append(f"PipeDisplayData sin {needle}")
    provider = read(os.path.join(JAVA_DIR, "PipeJadeProvider.java"))
    if provider.count("PipeDisplayData.couplingLines(data)") < 3:
        problems.append("PipeJadeProvider no pinta acoples en items, Ender y liquidos")
    for path, needles in (
        (os.path.join(ROOT, "CHANGELOG.md"), ("H8-F1", "H8-F2", "H8-F3", "H8-F4")),
        (os.path.join(ROOT, "README.md"), ("acople", "Acople", "H8-F1")),
        (os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md"), ("acople", "Acople", "H8-F1")),
    ):
        text = read(path)
        for needle in needles:
            if needle not in text:
                problems.append(f"{os.path.basename(path)} sin {needle}")
    check("H8-F4 Jade y docs: PipeDisplayData envia Couplings con dos lados (metal/grosor), tier, limite efectivo y canales abiertos; PipeJadeProvider las muestra en items/Ender/liquidos; CHANGELOG/README/DISENO documentan H8-F1..F4",
          not problems, "; ".join(problems[:8]))


def test_jade_and_bot(rc, bot, check):
    # --- Items: Cobre 1x <-> Oro 4x con acople T2.
    clean(rc)
    SRC, A, B, DST = (0, 100, 0), (1, 100, 0), (2, 100, 0), (3, 100, 0)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(A)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(B)} linepipes:gold_line_pipe_4x")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes port {pos(A)} west install netherite")
    rc.cmd(f"linepipes port {pos(B)} east install netherite")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:item_coupling_t2", 1)
    bot.cmd(f"USE {pos(A)} 5")  # EAST
    time.sleep(0.3)
    for p in (A, B):
        rc.cmd(f"linepipes arrow {pos(p)} west in")
        rc.cmd(f"linepipes arrow {pos(p)} east out")
    time.sleep(0.1)
    jade_item = rc.cmd(f"linepipes jade {pos(A)}")
    item_jade_ok = ("Coupling T2: Copper 1x <-> Gold 4x · limit 2 items/s" in jade_item)
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.03)
    moved = run_force(rc, A)
    dst = count_items(rc, DST).get("minecraft:iron_ingot", 0)
    item_flow_ok = moved <= 1 and dst <= 1
    for _ in range(4):
        run_force(rc, A)
        time.sleep(0.02)
    item_flow_ok = item_flow_ok and count_items(rc, DST).get("minecraft:iron_ingot", 0) >= 2
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:pipe_wrench", 1)
    bot.cmd(f"REMOVE {pos(B)} 4")  # WEST
    time.sleep(0.3)
    item_removed = (coupling_bytes(rc, A) == [0] * 6
                    and item_count(rc, "linepipes:item_coupling_t2") == 1)

    # --- Liquidos: Cobre 2x <-> Hierro 1x con acople T1.
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(A)} linepipes:liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos(B)} linepipes:iron_liquid_line_pipe")
    rc.cmd(f"setblock {pos(DST)} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(A)} west install netherite")
    rc.cmd(f"linepipes port {pos(B)} east install netherite")
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:liquid_coupling_t1", 1)
    bot.cmd(f"USE {pos(A)} 5")
    time.sleep(0.3)
    for p in (A, B):
        rc.cmd(f"linepipes arrow {pos(p)} west in")
        rc.cmd(f"linepipes arrow {pos(p)} east out")
    time.sleep(0.1)
    jade_liquid = rc.cmd(f"linepipes jade {pos(A)}")
    liquid_jade_ok = ("Coupling T1: Copper 2x <-> Iron 1x · limit 1000 mB/s" in jade_liquid
                      and "open channels 1/2" in jade_liquid)
    tank_fill(rc, SRC, "minecraft:water", 2000)
    time.sleep(0.03)
    l_moved = liquid_force(rc, A)
    l_dst = tank_count(rc, DST, "minecraft:water")
    liquid_flow_ok = l_moved == 500 and l_dst >= 500
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:pipe_wrench", 1)
    bot.cmd(f"REMOVE {pos(B)} 4")
    time.sleep(0.3)
    liquid_removed = (coupling_bytes(rc, A) == [0] * 6
                      and item_count(rc, "linepipes:liquid_coupling_t1") == 1)
    check("H8-F4 Jade y bot: items T2 Cobre1x<->Oro4x muestra 'Coupling T2: Copper 1x <-> Gold 4x · limit 2 items/s', transfiere limitado a 2/s y se quita con Shift+llave devolviendo el tier; liquidos T1 Cobre2x<->Hierro1x muestra 'Coupling T1: Copper 2x <-> Iron 1x · limit 1000 mB/s' y 'open channels 1/2', transfiere 500 mB/ciclo y se quita devolviendo el tier",
          item_jade_ok and item_flow_ok and item_removed
          and liquid_jade_ok and liquid_flow_ok and liquid_removed,
          f"itemJade={item_jade_ok} itemFlow={item_flow_ok}/{moved}/{dst} itemRem={item_removed} liquidJade={liquid_jade_ok} liquidFlow={liquid_flow_ok}/{l_moved}/{l_dst} liquidRem={liquid_removed} jadeItem={jade_item!r} jadeLiquid={jade_liquid!r}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_recipes_lang(check)
    test_static_jade_and_docs(check)
    rc = Rcon()
    try:
        if bot_available():
            bot = PortBot()
            try:
                test_jade_and_bot(rc, bot, check)
            finally:
                bot.close()
        else:
            check("H8-F4 Jade y bot", None, "OMITIDA: falta node o mineflayer")
    finally:
        clean(rc)
        rc.sock.close()

    print("\n=== RESUMEN H8-F4 ===")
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
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
