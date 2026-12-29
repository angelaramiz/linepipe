"""Pruebas del parche v1.2.5: Jade muestra la informacion del PUERTO apuntado.

Cubre:
  1. Estatico: PipeJadeProvider usa accessor.getHitResult() + PipeHitTest.test,
     envia/lee PipeDisplayData.buildPort y muestra titulo/modo/cara/bloque/
     filtros/limite/canal/pie con Components normales (pie gris); reemplaza el
     titulo CORE_OBJECT_NAME de Jade y registra registerBlockIcon para items,
     liquidos y Ender (hereda de PipeBlock); getIcon devuelve el item del
     puerto; claves nuevas en en_us, es_es y es_mx.
  2. Servidor: el comando /linepipes jade <pos> <x> <y> <z> <cara> usa el mismo
     buildPort + hit-test que el proveedor de Jade:
     - puerto de items apuntado: titulo "Iron Port (Tier 2)", "▲ Extraction",
       "Face: west · Block: Chest", "Filters: 1/6 · whitelist · Iron Ingot",
       "Effective limit: 4 items/cycle", pie "in Iron Pipe (1x)";
     - al girar la flecha a insercion cambia a "▼ Insertion" y ensena el filtro
       de insercion (sin filtros);
     - apuntando al nucleo o a un brazo (aunque haya puerto en otra cara) sigue
       el tooltip normal de tuberia ("Metal: iron", sin "Port (Tier");
     - los 4 tiers de puerto ensenan slots 3/6/9/15 y limites 1/4/16/32;
     - liquidos: puerto de oro en tuberia de cobre 1x -> "Gold Port (Tier 3)",
       "Effective limit: 250 mB/cycle", "Assigned channel: 1", filtro de agua,
       pie "in Copper Liquid Pipe (1x)"; en 16x limite 4000 mB/cycle y pie
       "(16x)"; dos puertos -> canal asignado 2 en la segunda cara;
     - Ender: puerto de oro en wireless_line_pipe_t2 -> pie "in Ender Pipe (1x)".

Uso: python tools/test_v125_jade_puerto.py
"""

import json
import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
LANG_DIR = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "lang")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def jade_hit(rc, p, local, face):
    x, y, z = local
    return rc.cmd(f"linepipes jade {pos(p)} {p[0] + x} {p[1] + y} {p[2] + z} {face}")


def static_checks(check):
    problems = []
    provider = read("PipeJadeProvider.java")
    for needle in ("accessor.getHitResult()", "PipeHitTest.test(accessor.getBlockState()",
                   "PipeDisplayData.buildPort(liquid", "PipeDisplayData.buildPort(pipe",
                   "PORT_POINTED", "PipeDisplayData.portTooltip(data)",
                   "tooltip.remove(Identifiers.CORE_OBJECT_NAME)",
                   "tooltip.add(0, lines.get(0), Identifiers.CORE_OBJECT_NAME)",
                   "for (int i = 1; i < lines.size(); i++)",
                   "getIcon(BlockAccessor", "IElementHelper.get().item(new ItemStack(LinePipes.portItemFor(tier)))"):
        if needle not in provider:
            problems.append(f"PipeJadeProvider sin {needle}")
    for bad in ("SubTextElement", "new SubTextElement"):
        if bad in provider:
            problems.append(f"PipeJadeProvider no debe usar {bad}: en Jade 11 mide (0,0)")
    plugin = read("JadePlugin.java")
    for needle in ("registerBlockIcon(PipeJadeProvider.INSTANCE, PipeBlock.class)",
                   "registerBlockIcon(PipeJadeProvider.INSTANCE, LiquidPipeBlock.class)",
                   "registerBlockComponent(PipeJadeProvider.INSTANCE, PipeBlock.class)",
                   "registerBlockComponent(PipeJadeProvider.INSTANCE, LiquidPipeBlock.class)"):
        if needle not in plugin:
            problems.append(f"JadePlugin sin {needle}")
    wireless = read("WirelessPipeBlock.java")
    if "class WirelessPipeBlock extends PipeBlock" not in wireless:
        problems.append("WirelessPipeBlock no hereda de PipeBlock: falta registro de icono propio")
    disp = read("PipeDisplayData.java")
    for needle in ("lines.add(footer.copy().withStyle(ChatFormatting.GRAY));",
                   "portFooter(CompoundTag"):
        if needle not in disp:
            problems.append(f"PipeDisplayData sin {needle}")
    disp = read("PipeDisplayData.java")
    for needle in ("PORT_POINTED", "PORT_TIER", "PORT_MODE", "PORT_FACE", "PORT_BLOCK",
                   "PORT_SLOTS_USED", "PORT_SLOTS_TOTAL", "PORT_FILTER_ENTRIES",
                   "PORT_LIMIT_PER_CYCLE", "PORT_CHANNEL", "PORT_PIPE_KIND",
                   "buildPort(PipeBlockEntity", "buildPort(LiquidPipeBlockEntity",
                   "portTooltip(CompoundTag", "summaryAt(PipeBlockEntity",
                   "linepipes.jade.port.title", "linepipes.jade.port.mode.extract",
                   "linepipes.jade.port.mode.insert", "linepipes.jade.port.footer.item",
                   "linepipes.jade.port.footer.ender", "linepipes.jade.port.footer.liquid",
                   "linepipes.jade.port.channel", "linepipes.jade.port.limit.fluid",
                   "linepipes.jade.port.filters.whitelist"):
        if needle not in disp:
            problems.append(f"PipeDisplayData sin {needle}")
    cmd = read("LinePipesCommand.java")
    if "PipeDisplayData.summaryAt(" not in cmd or "DoubleArgumentType.getDouble(context, \"x\")" not in cmd:
        problems.append("LinePipesCommand sin jade con punto de impacto")
    langs = {name: json.loads(open(os.path.join(LANG_DIR, name + ".json"), encoding="utf-8").read())
             for name in ("en_us", "es_es", "es_mx")}
    keys = ("linepipes.jade.port.title", "linepipes.jade.port.destination",
            "linepipes.jade.port.mode.extract", "linepipes.jade.port.mode.insert",
            "linepipes.jade.port.mode.off", "linepipes.jade.port.filters",
            "linepipes.jade.port.filters.none", "linepipes.jade.port.filters.whitelist",
            "linepipes.jade.port.filters.blacklist", "linepipes.jade.port.limit.items",
            "linepipes.jade.port.limit.fluid", "linepipes.jade.port.channel",
            "linepipes.jade.port.footer.item", "linepipes.jade.port.footer.ender",
            "linepipes.jade.port.footer.liquid",
            "linepipes.jade.port.metal.copper", "linepipes.jade.port.metal.iron",
            "linepipes.jade.port.metal.gold", "linepipes.jade.port.metal.netherite",
            "linepipes.jade.port.metal.liquid.copper", "linepipes.jade.port.metal.liquid.iron",
            "linepipes.jade.port.metal.liquid.gold", "linepipes.jade.port.metal.liquid.netherite")
    for key in keys:
        for lang, data in langs.items():
            if not str(data.get(key, "")).strip():
                problems.append(f"{lang}: falta {key}")
        if langs["es_mx"].get(key) == langs["en_us"].get(key):
            problems.append(f"es_mx sin traducir {key}")
    if "Puerto de %s (Tier %s)" != langs["es_mx"].get("linepipes.jade.port.title"):
        problems.append(f"titulo es_mx inesperado: {langs['es_mx'].get('linepipes.jade.port.title')!r}")
    if "en Tubería de %s (%s)" != langs["es_mx"].get("linepipes.jade.port.footer.item"):
        problems.append(f"pie es_mx inesperado: {langs['es_mx'].get('linepipes.jade.port.footer.item')!r}")
    check("v1.2.5 estatico: Jade usa accessor.getHitResult()+PipeHitTest para enviar datos del PUERTO via PipeDisplayData.buildPort, reemplaza el titulo CORE_OBJECT_NAME y usa pie Component gris normal (sin SubTextElement), registra registerBlockIcon para PipeBlock/LiquidPipeBlock (Ender hereda) y devuelve el icono del item puerto; claves en 3 idiomas",
          not problems, "; ".join(problems[:8]))


def test_items(rc, check):
    rc.cmd("forceload add 0 0 112 48")
    rc.cmd("fill 0 119 0 112 122 32 minecraft:air")
    p = (10, 120, 10)
    src = (9, 120, 10)
    rc.cmd(f"setblock {pos(src)} minecraft:chest")
    rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe")
    rc.cmd(f"linepipes port {pos(p)} west install iron")
    rc.cmd(f"linepipes arrow {pos(p)} west in")
    rc.cmd(f"linepipes port {pos(p)} west extract add minecraft:iron_ingot")
    time.sleep(0.15)
    hit = jade_hit(rc, p, (0.02, 0.5, 0.5), "west")
    expect = ("Iron Port (Tier 2)", "▲ Extraction", "Face: west · Block: Chest",
              "Filters: 1/6 · whitelist · Iron Ingot", "Effective limit: 4 items/cycle",
              "in Iron Pipe (1x)")
    port_ok = all(bit in hit for bit in expect)
    core = jade_hit(rc, p, (0.5, 0.5, 0.5), "up")
    core_ok = ("Metal: iron" in core and "Grosor: 1x" in core
               and "Capacidad: 4 items/ciclo, 8 items/s" in core
               and "Port (Tier" not in core and "Effective limit" not in core)
    # Brazo conectado en otra cara (este, hacia otra tuberia) sin puerto: tooltip normal.
    east = (11, 120, 10)
    rc.cmd(f"setblock {pos(east)} linepipes:iron_line_pipe")
    time.sleep(0.15)
    arm = jade_hit(rc, p, (0.72, 0.5, 0.5), "east")
    arm_ok = "Metal: iron" in arm and "Port (Tier" not in arm and "Effective limit" not in arm
    # Insercion: flecha out -> filtro de insercion vacio y triangulo/azul.
    rc.cmd(f"linepipes port {pos(p)} west insert add minecraft:gold_ingot")
    rc.cmd(f"linepipes arrow {pos(p)} west out")
    time.sleep(0.15)
    ins = jade_hit(rc, p, (0.02, 0.5, 0.5), "west")
    ins_ok = ("▼ Insertion" in ins and "Filters: 1/6 · whitelist · Gold Ingot" in ins
              and "▲ Extraction" not in ins)
    # 4 tiers: slots 3/6/9/15 and limits 1/4/16/32; blacklist text.
    tier_expect = (("copper", "3", "1", "Copper", "linepipes:line_pipe"),
                   ("iron", "6", "4", "Iron", "linepipes:iron_line_pipe"),
                   ("gold", "9", "16", "Gold", "linepipes:gold_line_pipe"),
                   ("netherite", "15", "32", "Netherite", "linepipes:netherite_line_pipe"))
    tier_problems = []
    for i, (tier, slots, limit, label, pipe_id) in enumerate(tier_expect):
        tp = (20 + i * 2, 120, 10)
        rc.cmd(f"setblock {pos((tp[0] - 1, 120, 10))} minecraft:chest")
        rc.cmd(f"setblock {pos(tp)} {pipe_id}")
        rc.cmd(f"linepipes port {pos(tp)} west install {tier}")
        rc.cmd(f"linepipes arrow {pos(tp)} west in")
        time.sleep(0.08)
        text = jade_hit(rc, tp, (0.02, 0.5, 0.5), "west")
        bits = (f"{label} Port (Tier {i + 1})", f"Filters: 0/{slots} · ",
                f"Effective limit: {limit} items/cycle", "in Copper Pipe (1x)" if i == 0 else f"in {label} Pipe (1x)")
        missing = [b for b in bits if b not in text]
        if missing:
            tier_problems.append(f"{tier}: missing {missing} text={text!r}")
    # Multiples filtros listados.
    mp = (30, 120, 10)
    rc.cmd(f"setblock {pos((mp[0] - 1, 120, 10))} minecraft:chest")
    rc.cmd(f"setblock {pos(mp)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(mp)} west install iron")
    rc.cmd(f"linepipes arrow {pos(mp)} west in")
    rc.cmd(f"linepipes port {pos(mp)} west extract add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(mp)} west extract add minecraft:gold_ingot")
    time.sleep(0.1)
    multi = jade_hit(rc, mp, (0.02, 0.5, 0.5), "west")
    multi_ok = "Filters: 2/6 · whitelist · Iron Ingot, Gold Ingot" in multi
    rc.cmd("fill 0 119 0 112 122 32 minecraft:air")
    check("v1.2.5 items: puerto apuntado muestra titulo Iron Port (Tier 2), ▲ Extraction, cara/oeste/Chest, filtros 1/6 whitelist Iron Ingot, limite 4 items/ciclo y pie in Iron Pipe (1x); apuntar nucleo o brazo conserva el tooltip de tuberia; insercion cambia a ▼ Insertion con filtro de insercion; 4 tiers dan 3/6/9/15 slots y 1/4/16/32 items/ciclo; varios filtros se listan",
          port_ok and core_ok and arm_ok and ins_ok and not tier_problems and multi_ok,
          f"port={port_ok} core={core_ok} arm={arm_ok} ins={ins_ok} tiers={tier_problems[:2]} multi={multi_ok} hit={hit!r}")


def test_liquids_and_ender(rc, check):
    rc.cmd("forceload add 0 0 112 48")
    rc.cmd("fill 0 119 0 112 122 32 minecraft:air")
    p = (10, 120, 10)
    src = (9, 120, 10)
    rc.cmd(f"setblock {pos(src)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(p)} linepipes:liquid_line_pipe")
    rc.cmd(f"linepipes port {pos(p)} west install gold")
    rc.cmd(f"linepipes arrow {pos(p)} west in")
    rc.cmd(f"linepipes fluidfilter {pos(p)} west extract add minecraft:water")
    time.sleep(0.15)
    hit = jade_hit(rc, p, (0.02, 0.5, 0.5), "west")
    expect = ("Gold Port (Tier 3)", "▲ Extraction", "Face: west · Block: Test Tank",
              "Filters: 1/9 · whitelist · Water", "Effective limit: 250 mB/cycle",
              "Assigned channel: 1", "in Copper Liquid Pipe (1x)")
    liquid_ok = all(bit in hit for bit in expect)
    # Segundo puerto al este con tanque: canal asignado 2 (orden de caras).
    rc.cmd(f"setblock {pos((11, 120, 10))} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(p)} east install copper")
    rc.cmd(f"linepipes arrow {pos(p)} east out")
    time.sleep(0.12)
    east_text = jade_hit(rc, p, (0.98, 0.5, 0.5), "east")
    channel2_ok = ("Copper Port (Tier 1)" in east_text and "▼ Insertion" in east_text
                   and "Assigned channel: 2" in east_text
                   and "Effective limit: 250 mB/cycle" in east_text
                   and "Filters: 0/3 · no filters" in east_text
                   and "in Copper Liquid Pipe (1x)" in east_text)
    # 16x: limite 250*16 = 4000 mB/ciclo minimo (cobre 16x vs puerto oro 16000).
    p16 = (20, 120, 10)
    rc.cmd(f"setblock {pos((19, 120, 10))} linepipes:test_tank")
    rc.cmd(f"setblock {pos(p16)} linepipes:liquid_line_pipe_16x")
    rc.cmd(f"linepipes port {pos(p16)} west install gold")
    rc.cmd(f"linepipes arrow {pos(p16)} west in")
    time.sleep(0.15)
    hit16 = jade_hit(rc, p16, (0.02, 0.5, 0.5), "west")
    ok16 = ("Effective limit: 4000 mB/cycle" in hit16
            and "Assigned channel: 1" in hit16
            and "in Copper Liquid Pipe (16x)" in hit16)
    core16 = jade_hit(rc, p16, (0.5, 0.5, 0.5), "up")
    core16_ok = ("Liquido: tuberia multi-canal" in core16 and "Metal: copper" in core16
                 and "Grosor: 16x" in core16 and "Port (Tier" not in core16)
    # Ender con puerto oro.
    pe = (30, 120, 10)
    rc.cmd(f"setblock {pos((29, 120, 10))} minecraft:chest")
    rc.cmd(f"setblock {pos(pe)} linepipes:wireless_line_pipe_t2")
    rc.cmd(f"linepipes port {pos(pe)} west install gold")
    rc.cmd(f"linepipes arrow {pos(pe)} west in")
    time.sleep(0.15)
    ende = jade_hit(rc, pe, (0.02, 0.5, 0.5), "west")
    ender_ok = ("Gold Port (Tier 3)" in ende and "▲ Extraction" in ende
                and "Face: west · Block: Chest" in ende
                and "Effective limit: 16 items/cycle" in ende
                and "in Ender Pipe (1x)" in ende)
    rc.cmd("fill 0 119 0 112 122 32 minecraft:air")
    check("v1.2.5 liquidos y Ender: puerto oro en cobre 1x muestra Gold Port (Tier 3), 250 mB/ciclo, canal 1, filtro Water y pie in Copper Liquid Pipe (1x); segundo puerto al este da canal 2 e insercion; 16x da limite 4000 mB/ciclo y pie (16x); nucleo sigue tooltip de liquido; Ender da Gold Port (Tier 3), 16 items/ciclo y pie in Ender Pipe (1x)",
          liquid_ok and channel2_ok and ok16 and core16_ok and ender_ok,
          f"liquid={liquid_ok} ch2={channel2_ok} 16={ok16} core16={core16_ok} ender={ender_ok} hit={hit!r}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    try:
        test_items(rc, check)
        test_liquids_and_ender(rc, check)
    finally:
        rc.cmd("fill 0 119 0 112 122 32 minecraft:air")
        rc.sock.close()

    print("\n=== RESUMEN v1.2.5 ===")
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
