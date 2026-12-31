"""Pruebas v1.2.8 parte 2: Ender por frecuencia, GUI, Jade y puerto/tuberia separados.

Cubre:
  1. Estatico: GUI Ender (menu/pantalla registrados), WirelessLinks.report y
     frequencyKey, claves de idioma en los 3 idiomas, PortBreak registrado,
     separacion de clic derecho puerto vs cuerpo en PipeBlock/WirelessPipeBlock.
  2. Servidor: auto-enlace por frecuencia publica para T1..T5 en el mismo chunk
     (~6 bloques) y en chunks distintos; motivos fuera de alcance T1/T2/T3 y
     otra dimension; T5 interdimensional; conteo de parejas en la frecuencia.
  3. Jade: frecuencia, enlazada si/no y motivo.
  4. Bot real: clic derecho en el cuerpo de la Ender abre EnderMenu (botones de
     frecuencia/visibilidad); clic en el collar del puerto abre PortMenu; el
     cuerpo de una tuberia normal no abre nada; clic izquierdo en el puerto lo
     desinstala sin romper la tuberia, suelta su item y deja intacto el otro
     puerto; romper la tuberia despues deja el puerto suelto.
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

from test_linepipes import Rcon, count_items, fill
from test_v050 import (BOT_NAME, PortBot, bot_available, bot_reset, clean, drops,
                       moved_in_run, player_items, port_bytes, pos)

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
LANG_DIR = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "lang")
Y = 120
Z = 80
OW = "minecraft:overworld"
NETHER = "minecraft:the_nether"
AREA = "fill 0 119 64 72 123 96 minecraft:air"
NAREA = "fill 0 119 64 40 123 96 minecraft:air"


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def dim_cmd(rc, dim, command):
    if dim == OW:
        return rc.cmd(command)
    return rc.cmd(f"execute in {dim} run {command}")


def place(rc, dim, p, block):
    return dim_cmd(rc, dim, f"setblock {pos(p)} {block}")


def fill_dim(rc, dim, p, item, amount):
    if dim == OW:
        fill(rc, p, item, amount, 1)
        return
    dim_cmd(rc, dim, f"item replace block {pos(p)} container.0 with {item} {amount}")


def count_dim(rc, dim, p, item):
    if dim == OW:
        return count_items(rc, p).get(item, 0)
    body = dim_cmd(rc, dim, f"data get block {pos(p)} Items")
    total = 0
    for match in re.finditer(r'id:\s*"([^"]+)"[^}]*?Count:\s*(\d+)b', body):
        if match.group(1) == item:
            total += int(match.group(2))
    return total


def moved(rc, p, dim=OW):
    body = dim_cmd(rc, dim, f"linepipes run {pos(p)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def wireless_info(rc, p, dim=OW):
    return dim_cmd(rc, dim, f"linepipes wireless info {pos(p)}")


def jade(rc, p, dim=OW):
    return dim_cmd(rc, dim, f"linepipes jade {pos(p)}")


def block_is(rc, p, block):
    reply = rc.cmd(f"execute if block {pos(p)} {block}").lower()
    return "passed" in reply and "failed" not in reply


def clean_far(rc):
    # LooseAdoption aplica la rotura en el tick siguiente: varias pasadas con
    # espera suficiente para que no quede ningun loose_attachment ni adopcion
    # pendiente sobre las tuberias nuevas.
    for _ in range(4):
        rc.cmd(AREA)
        rc.cmd(f"execute in {NETHER} run {NAREA}")
        rc.cmd("kill @e[type=minecraft:item,x=10,y=120,z=80,distance=..80]")
        time.sleep(0.32)
    rc.cmd(AREA)
    rc.cmd(f"execute in {NETHER} run {NAREA}")
    time.sleep(0.35)


def setup_auto(rc, tier, a, b, color="blue", dim_b=OW, amount=8,
               item="minecraft:iron_ingot", third=None):
    block = f"linepipes:wireless_line_pipe_{tier}"
    src = (a[0] - 1, a[1], a[2])
    dst = (b[0] + 1, b[1], b[2])
    place(rc, OW, src, "minecraft:barrel")
    place(rc, OW, a, block)
    place(rc, dim_b, b, block)
    place(rc, dim_b, dst, "minecraft:barrel")
    dim_cmd(rc, OW, f"linepipes arrow {pos(a)} west in")
    dim_cmd(rc, dim_b, f"linepipes arrow {pos(b)} east out")
    dim_cmd(rc, OW, f"linepipes port {pos(a)} west install netherite")
    dim_cmd(rc, dim_b, f"linepipes port {pos(b)} east install netherite")
    dim_cmd(rc, OW, f"linepipes wireless channel {pos(a)} {color} public")
    dim_cmd(rc, dim_b, f"linepipes wireless channel {pos(b)} {color} public")
    if third is not None:
        place(rc, OW, third, block)
        rc.cmd(f"linepipes wireless channel {pos(third)} {color} public")
    time.sleep(0.3)
    fill_dim(rc, OW, src, item, amount)
    return src, dst


def static_checks(check):
    problems = []
    for name in ("EnderMenu.java", "EnderScreen.java", "PortBreak.java", "PortBreakClient.java"):
        if not os.path.isfile(os.path.join(JAVA_DIR, name)):
            problems.append(f"falta {name}")
    lp = read("LinePipes.java")
    if 'MENUS.register("ender"' not in lp or "PortBreak::onLeftClick" not in lp:
        problems.append("LinePipes sin ENDER_MENU o PortBreak")
    wl = read("WirelessLinks.java")
    for needle in ("frequencyKey", "frequencyReport", "LinkReport report", "REASON_NO_PARTNER",
                   "REASON_OUT_T1", "REASON_OUT_T2", "REASON_OUT_T3", "REASON_OUT_DIM",
                   "registerEndpoint", "unregisterEndpoint"):
        if needle not in wl:
            problems.append(f"WirelessLinks sin {needle}")
    pb = read("PipeBlock.java")
    if "pointed.isPort() ? pointed.direction() : null" not in pb:
        problems.append("PipeBlock.use no separa puerto de cuerpo")
    if "openEnderScreen" not in pb or "ender.gui.title" not in pb:
        problems.append("PipeBlock sin openEnderScreen")
    wp = read("WirelessPipeBlock.java")
    if "!pointed.isPort()" not in wp or "openEnderScreen" not in wp:
        problems.append("WirelessPipeBlock.use no abre Ender en el cuerpo")
    pbk = read("PortBreak.java")
    for needle in ("LeftClickBlock", "hit.isPort()", "uninstallPort"):
        if needle not in pbk:
            problems.append(f"PortBreak sin {needle}")
    for lang in ("en_us", "es_es", "es_mx"):
        data = json.load(open(os.path.join(LANG_DIR, lang + ".json"), encoding="utf-8"))
        for key in ("linepipes.jade.wireless_frequency", "linepipes.jade.wireless_linked_yes",
                    "linepipes.jade.wireless_linked_no", "linepipes.jade.wireless_reason_prefix",
                    "linepipes.wireless.reason.no_partner",
                    "linepipes.wireless.reason.out_of_range_t1",
                    "linepipes.wireless.reason.out_of_range_t2",
                    "linepipes.wireless.reason.out_of_range_t3",
                    "linepipes.wireless.reason.out_of_range_dim",
                    "linepipes.ender.gui.title", "linepipes.ender.gui.channel",
                    "linepipes.ender.gui.scope", "linepipes.ender.gui.tier",
                    "linepipes.ender.gui.effective", "linepipes.ender.gui.status",
                    "linepipes.ender.gui.peers", "linepipes.ender.gui.clear_manual"):
            if key not in data:
                problems.append(f"{lang} sin {key}")
    check("v1.2.8-2 estatico: EnderMenu/EnderScreen registrados, report/frequencyKey, PortBreak y clic derecho separado puerto vs cuerpo, textos en 3 idiomas",
          not problems, "; ".join(problems[:8]))


def test_same_chunk(rc, check):
    problems = []
    notes = []
    for tier in ("t1", "t2", "t3", "t4", "t5"):
        clean_far(rc)
        a, b = (2, Y, Z), (8, Y, Z)  # ~6 bloques, mismo chunk (0,0)
        src, dst = setup_auto(rc, tier, a, b, third=(12, Y, Z))
        info = wireless_info(rc, a)
        jade_out = jade(rc, a)
        m = moved(rc, a)
        got = count_dim(rc, OW, dst, "minecraft:iron_ingot")
        ok = ("Estado del enlace: linked" in info
              and "Frecuencia: blue (publica)" in info
              and "Parejas en la frecuencia: 2 enlazadas, 0 fuera de alcance, 2 en total" in info
              and "Enlazada: sí (2 parejas en la frecuencia)" in jade_out
              and "Motivo:" not in jade_out
              and m > 0 and got >= 1)
        if not ok:
            problems.append(tier)
        notes.append(f"{tier}:m={m},dst={got}")
        if not ok:
            notes.append(f"info={info[:260]!r} jade={jade_out[:260]!r}")
    check("v1.2.8-2 Ender misma frecuencia y mismo chunk (~6 bloques): T1..T5 se enlazan solas, cuentan 2 parejas (3 tuberias), Jade muestra frecuencia y enlazada si, y transfieren items",
          not problems, "; ".join(notes))


def test_different_chunks(rc, check):
    # ~6 bloques pero cruzando frontera de chunk: a=14 (chunk 0), b=20 (chunk 1)
    results = {}
    for tier in ("t1", "t2", "t3", "t4", "t5"):
        clean_far(rc)
        a, b = (14, Y, Z), (20, Y, Z)
        src, dst = setup_auto(rc, tier, a, b)
        info = wireless_info(rc, a)
        jade_out = jade(rc, a)
        m = moved(rc, a)
        got = count_dim(rc, OW, dst, "minecraft:iron_ingot")
        if tier == "t1":
            results[tier] = ("Estado del enlace: out_of_range" in info
                             and "Motivo: fuera de alcance T1: chunk distinto" in info
                             and "[linepipes.wireless.reason.out_of_range_t1]" in info
                             and "Enlazada: no" in jade_out
                             and "fuera de alcance T1: chunk distinto" in jade_out
                             and m == 0 and got == 0)
        else:
            results[tier] = ("Estado del enlace: linked" in info
                             and "Parejas en la frecuencia: 1 enlazadas, 0 fuera de alcance, 1 en total" in info
                             and "Enlazada: sí (1 parejas en la frecuencia)" in jade_out
                             and m > 0 and got >= 1)
    check("v1.2.8-2 Ender en chunks distintos (~6 bloques, frontera de chunk): T1 queda fuera de alcance con motivo 'chunk distinto' y no mueve; T2, T3, T4 y T5 se enlazan y transfieren",
          all(results.values()), str(results))


def reason_out(rc, tier, a, b, color, dim_b=OW):
    clean_far(rc)
    setup_auto(rc, tier, a, b, color=color, dim_b=dim_b, amount=4)
    info = wireless_info(rc, a)
    jade_out = jade(rc, a)
    m = moved(rc, a, OW)
    return ("Estado del enlace: out_of_range" in info and m == 0 and "Motivo:" in info
            and "Motivo:" in jade_out), info, jade_out, m


def test_reasons_and_cross_dim(rc, check):
    # T2 a 2 chunks (dx=32) fuera de 3x3; T3 a 3 chunks (dx=48) fuera de 5x5;
    # T4 cruzando al Nether; T5 cruzando al Nether si enlaza y transfiere.
    ok_t2, i2, j2, m2 = reason_out(rc, "t2", (2, Y, Z), (34, Y, Z), "red")
    t2_ok = ok_t2 and "fuera de alcance T2" in i2 and "out_of_range_t2" in i2
    ok_t3, i3, j3, m3 = reason_out(rc, "t3", (2, Y, Z), (50, Y, Z), "green")
    t3_ok = ok_t3 and "fuera de alcance T3" in i3 and "out_of_range_t3" in i3
    ok_t4, i4, j4, m4 = reason_out(rc, "t4", (2, Y, Z), (8, Y, Z), "purple", dim_b=NETHER)
    t4_ok = (ok_t4 and "otra dimensión" in i4 and "out_of_range_dim" in i4
             and "Enlazada: no" in j4)
    clean_far(rc)
    a, b = (2, Y, Z), (8, Y, Z)
    src, dst = setup_auto(rc, "t5", a, b, color="cyan", dim_b=NETHER)
    info5 = wireless_info(rc, a)
    jade5 = jade(rc, a)
    m5 = moved(rc, a)
    got5 = count_dim(rc, NETHER, dst, "minecraft:iron_ingot")
    t5_ok = ("Estado del enlace: linked" in info5 and "Enlazada: sí (1 parejas en la frecuencia)" in jade5
             and m5 > 0 and got5 >= 1)
    check("v1.2.8-2 motivos y dimensiones: T2/T3 fuera de su cuadro y T4 en otra dimension dan fuera de alcance con su motivo; T5 entre Overworld y Nether enlaza por frecuencia y transfiere",
          t2_ok and t3_ok and t4_ok and t5_ok,
          f"t2={t2_ok}/{i2[:200]!r} t3={t3_ok}/{i3[:200]!r} t4={t4_ok}/{i4[:200]!r} t5={t5_ok}/m={m5},got={got5},info={info5[:200]!r}")


def test_bot_gui_and_break(rc, bot, check):
    # --- Clic derecho separado en Ender y en tuberia normal ---
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:chest")
    rc.cmd(f"setblock {pos((2, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:wireless_line_pipe_t2")
    rc.cmd(f"linepipes arrow {pos((1, 100, 0))} west in")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install iron")
    time.sleep(0.25)
    bot_reset(rc, bot, x=3.5, z=0.5)
    port_open = bot.cmd(f"OPEN {pos((1, 100, 0))} 4")
    port_title = json.dumps(port_open.get("title") or {})
    bot.cmd("CLOSE")
    ender_open = bot.cmd(f"OPEN {pos((1, 100, 0))} 0")
    ender_title = json.dumps(ender_open.get("title") or {})
    ender_before = ender_open.get("data") or {}
    next_btn = bot.cmd("BUTTON 1")
    after_next = next_btn.get("data") or {}
    pub_btn = bot.cmd("BUTTON 2")
    after_pub = pub_btn.get("data") or {}
    bot.cmd("CLOSE")
    time.sleep(0.2)
    channel_nbt = rc.cmd(f"data get block {pos((1, 100, 0))} WirelessChannel")
    public_nbt = rc.cmd(f"data get block {pos((1, 100, 0))} WirelessPublic")
    gui_ok = ("container.linepipes.port" in port_title
              and "linepipes.ender.gui.title" in ender_title
              and str(ender_before.get("0", "0")) in ("0", "None")
              and str(after_next.get("0")) == "1"
              and str(after_pub.get("1")) == "1"
              and '"orange"' in channel_nbt and "1b" in public_nbt)

    # Tuberia normal: cuerpo no abre nada; puerto si abre PortMenu.
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:chest")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install iron")
    time.sleep(0.25)
    bot_reset(rc, bot, x=3.5, z=0.5)
    body_open = bot.cmd(f"OPEN {pos((1, 100, 0))} 0")
    port_open2 = bot.cmd(f"OPEN {pos((1, 100, 0))} 4")
    bot.cmd("CLOSE")
    sep_ok = (not body_open.get("ok") and port_open2.get("ok")
              and "container.linepipes.port" in json.dumps(port_open2.get("title") or {}))

    # Romper solo el puerto oeste con clic izquierdo real; el este queda y la tuberia sigue.
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:chest")
    rc.cmd(f"setblock {pos((2, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install iron")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} east install gold")
    time.sleep(0.25)
    # El cofre tapa la cara oeste del tubo; tras instalar el puerto se retira
    # para poder apuntar al collar desde el oeste como haria un jugador.
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:air")
    time.sleep(0.2)
    bot_reset(rc, bot, x=-0.5, z=0.5)
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..8]")
    left = bot.cmd(f"LEFT_AT 1 100 0 0.08 0.5 0.5")
    time.sleep(0.45)
    stays = block_is(rc, (1, 100, 0), "linepipes:line_pipe")
    ports_after = port_bytes(rc, (1, 100, 0))
    drops_port = drops(rc, (1, 100, 0), radius=6)
    inv_after = player_items(rc)
    iron_total = (drops_port.get("linepipes:iron_port", 0)
                  + inv_after.get("linepipes:iron_port", 0))
    break_port_ok = (stays and ports_after[4] == "0b" and ports_after[5] == "1b"
                     and iron_total == 1
                     and drops_port.get("linepipes:gold_port", 0) == 0
                     and inv_after.get("linepipes:gold_port", 0) == 0)
    # Romper la tuberia restante deja el puerto este como bloque suelto.
    rc.cmd(f"setblock {pos((1, 100, 0))} minecraft:air")
    time.sleep(0.5)
    loose_ok = block_is(rc, (1, 100, 0), "linepipes:loose_attachment")
    loose_bytes = port_bytes(rc, (1, 100, 0))
    check("v1.2.8-2 bot: clic derecho en cuerpo Ender abre su GUI (canal siguiente y publica cambian NBT); clic en puerto abre PortMenu; cuerpo de tuberia normal no abre nada; clic izquierdo real en el puerto oeste lo desinstala y suelta su item sin romper la tuberia ni tocar el puerto este; romper la tuberia deja el puerto suelto",
          gui_ok and sep_ok and break_port_ok and loose_ok,
          f"gui={gui_ok}/port={port_title}/ender={ender_title}/data={ender_before}->{after_next}->{after_pub}/nbt={channel_nbt},{public_nbt}; sep={sep_ok}/body={body_open.get('ok')},port={port_open2.get('ok')}; break={break_port_ok}/stays={stays},ports={ports_after},drops={drops_port},left={left}; loose={loose_ok}/{loose_bytes}")


def test_bot_liquid_port_break(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} linepipes:test_tank")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:liquid_line_pipe_2x")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install netherite")
    time.sleep(0.25)
    # El tanque se conserva (retirarlo hace que la tuberia de liquidos
    # desconecte y suelte el puerto solo). Se apunta desde el norte al costado
    # del collar oeste, que queda accesible aunque el tanque tape la cara oeste.
    bot_reset(rc, bot, x=1.5, z=-1.2)
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..8]")
    bot.cmd(f"LEFT_AT 1 100 0 0.094 0.5 0.30")
    time.sleep(0.45)
    stays = block_is(rc, (1, 100, 0), "linepipes:liquid_line_pipe_2x")
    ports_after = port_bytes(rc, (1, 100, 0))
    drop_count = drops(rc, (1, 100, 0), radius=6).get("linepipes:netherite_port", 0)
    inv_after = player_items(rc)
    dump = (f"drop={drop_count} inv={inv_after.get('linepipes:netherite_port', 0)} "
            + rc.cmd("execute as @e[type=minecraft:item,x=1,y=100,z=0,distance=..6] run data get entity @s Item"))
    ok = (stays and ports_after[4] == "0b"
          and drop_count + inv_after.get("linepipes:netherite_port", 0) == 1)
    check("v1.2.8-2 bot: clic izquierdo en el puerto de una tuberia de liquidos lo desinstala y suelta su item sin romper la tuberia",
          ok, f"stays={stays} ports={ports_after} dump={dump[:200]!r}")


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    rc.cmd("forceload add 0 64 72 96")
    rc.cmd(f"execute in {NETHER} run forceload add 0 64 48 96")
    bot = None
    try:
        static_checks(check)
        test_same_chunk(rc, check)
        test_different_chunks(rc, check)
        test_reasons_and_cross_dim(rc, check)
        if bot_available():
            bot = PortBot()
            try:
                test_bot_gui_and_break(rc, bot, check)
            finally:
                bot.close()
            time.sleep(0.4)
            bot = PortBot()
            try:
                test_bot_liquid_port_break(rc, bot, check)
            finally:
                bot.close()
                bot = None
        else:
            check("v1.2.8-2 bot GUI y romper puerto", None, "OMITIDA: falta mineflayer")
    finally:
        if bot is not None:
            bot.close()
        clean_far(rc)
        clean(rc)
        rc.cmd("forceload remove 0 64 72 96")
        rc.cmd(f"execute in {NETHER} run forceload remove 0 64 48 96")

    print("\n=== RESUMEN v1.2.8 parte 2 (Ender / separacion) ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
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
