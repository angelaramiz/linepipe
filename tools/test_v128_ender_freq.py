"""v1.2.8 parte 2 punto 1: Ender por frecuencia, GUI y Jade.

Auto-enlace por frecuencia publica T1..T5 (mismo chunk, chunks distintos y
otra dimension), motivos fuera de alcance, frecuencia privada por dueno,
GUI Ender (canal y visibilidad) y Jade con frecuencia/enlazada/motivo.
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
from test_v050 import PortBot, bot_available, bot_reset, pos  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
LANG_DIR = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "lang")
Y, Z = 120, 80
OW, NETHER = "minecraft:overworld", "minecraft:the_nether"
AREA = "fill 0 119 64 72 123 96 minecraft:air"
NAREA = "fill 0 119 64 40 123 96 minecraft:air"


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def dim_cmd(rc, dim, command):
    return rc.cmd(command) if dim == OW else rc.cmd(f"execute in {dim} run {command}")


def place(rc, dim, p, block):
    return dim_cmd(rc, dim, f"setblock {pos(p)} {block}")


def fill_dim(rc, dim, p, item, amount):
    if dim == OW:
        fill(rc, p, item, amount, 1)
    else:
        dim_cmd(rc, dim, f"item replace block {pos(p)} container.0 with {item} {amount}")


def count_dim(rc, dim, p, item):
    if dim == OW:
        return count_items(rc, p).get(item, 0)
    body = dim_cmd(rc, dim, f"data get block {pos(p)} Items")
    return sum(int(m.group(2)) for m in re.finditer(r'id:\s*"([^"]+)"[^}]*?Count:\s*(\d+)b', body)
               if m.group(1) == item)


def moved(rc, p):
    body = rc.cmd(f"linepipes run {pos(p)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def wireless_info(rc, p, dim=OW):
    return dim_cmd(rc, dim, f"linepipes wireless info {pos(p)}")


def jade(rc, p, dim=OW):
    return dim_cmd(rc, dim, f"linepipes jade {pos(p)}")


def clean_far(rc):
    for _ in range(3):
        rc.cmd(AREA)
        rc.cmd(f"execute in {NETHER} run {NAREA}")
        rc.cmd("kill @e[type=minecraft:item,x=10,y=120,z=80,distance=..80]")
        time.sleep(0.12)


def setup_auto(rc, tier, a, b, color="blue", dim_b=OW, amount=8, third=None):
    block = f"linepipes:wireless_line_pipe_{tier}"
    src = (a[0] - 1, a[1], a[2])
    dst = (b[0] + 1, b[1], b[2])
    place(rc, OW, src, "minecraft:barrel")
    place(rc, OW, a, block)
    place(rc, dim_b, b, block)
    place(rc, dim_b, dst, "minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(a)} west in")
    dim_cmd(rc, dim_b, f"linepipes arrow {pos(b)} east out")
    rc.cmd(f"linepipes port {pos(a)} west install netherite")
    dim_cmd(rc, dim_b, f"linepipes port {pos(b)} east install netherite")
    rc.cmd(f"linepipes wireless channel {pos(a)} {color} public")
    dim_cmd(rc, dim_b, f"linepipes wireless channel {pos(b)} {color} public")
    if third is not None:
        place(rc, OW, third, block)
        rc.cmd(f"linepipes wireless channel {pos(third)} {color} public")
    time.sleep(0.3)
    fill_dim(rc, OW, src, "minecraft:iron_ingot", amount)
    return src, dst


def test_static(check):
    problems = []
    for name in ("EnderMenu.java", "EnderScreen.java", "WirelessLinks.java", "PipeBlockEntity.java"):
        if not os.path.isfile(os.path.join(JAVA_DIR, name)):
            problems.append(f"falta {name}")
    lp = read("LinePipes.java")
    if 'MENUS.register("ender"' not in lp or "ENDER_MENU.get(), EnderScreen::new" not in read("ClientSetup.java"):
        problems.append("menu/pantalla Ender sin registrar")
    wl = read("WirelessLinks.java")
    for needle in ("frequencyKey", "frequencyReport", "LinkReport report", "REASON_NO_PARTNER",
                   "REASON_OUT_T1", "REASON_OUT_T2", "REASON_OUT_T3", "REASON_OUT_DIM",
                   "activePeers", "registerEndpoint"):
        if needle not in wl:
            problems.append(f"WirelessLinks sin {needle}")
    disp = read("PipeDisplayData.java")
    jade_src = read("PipeJadeProvider.java")
    for needle in ("WirelessChannel", "WirelessPublic", "PEERS_LINKED", "REASON_CODE"):
        if needle not in disp:
            problems.append(f"PipeDisplayData sin {needle}")
    for needle in ("linepipes.jade.wireless_frequency", "linepipes.jade.wireless_linked_yes",
                   "linepipes.jade.wireless_reason_prefix"):
        if needle not in jade_src:
            problems.append(f"PipeJadeProvider sin {needle}")
    for lang in ("en_us", "es_es", "es_mx"):
        data = json.load(open(os.path.join(LANG_DIR, lang + ".json"), encoding="utf-8"))
        for key in ("linepipes.jade.wireless_frequency", "linepipes.wireless.reason.no_partner",
                    "linepipes.wireless.reason.out_of_range_t1",
                    "linepipes.wireless.reason.out_of_range_t2",
                    "linepipes.wireless.reason.out_of_range_t3",
                    "linepipes.wireless.reason.out_of_range_dim",
                    "linepipes.ender.gui.title", "linepipes.ender.gui.channel",
                    "linepipes.ender.gui.scope"):
            if key not in data:
                problems.append(f"{lang} sin {key}")
    check("v1.2.8 Ender estatico: EnderMenu/EnderScreen registrados, WirelessLinks.report/frecuencia/motivos, Jade y textos en 3 idiomas",
          not problems, "; ".join(problems[:8]))


def test_same_chunk(rc, check):
    problems, notes = [], []
    for tier in ("t1", "t2", "t3", "t4", "t5"):
        clean_far(rc)
        a, b = (2, Y, Z), (8, Y, Z)
        src, dst = setup_auto(rc, tier, a, b, third=(12, Y, Z))
        info, body = wireless_info(rc, a), jade(rc, a)
        m = moved(rc, a)
        got = count_dim(rc, OW, dst, "minecraft:iron_ingot")
        ok = ("Estado del enlace: linked" in info
              and "Frecuencia: blue (publica)" in info
              and "Parejas en la frecuencia: 2 enlazadas, 0 fuera de alcance, 2 en total" in info
              and "Enlazada: sí (2 parejas en la frecuencia)" in body
              and "Motivo:" not in body and m > 0 and got >= 1)
        if not ok:
            problems.append(tier)
            notes.append(f"{tier}:info={info[:240]!r} jade={body[:240]!r} m={m} got={got}")
    check("Ender frecuencia publica mismo chunk (~6 bloques): T1..T5 enlazan solas, 2 parejas con 3 tuberias, Jade muestra frecuencia/enlazada si y transfieren items",
          not problems, "; ".join(notes))


def test_different_chunks(rc, check):
    results = {}
    for tier in ("t1", "t2", "t3", "t4", "t5"):
        clean_far(rc)
        a, b = (14, Y, Z), (20, Y, Z)
        src, dst = setup_auto(rc, tier, a, b)
        info, body = wireless_info(rc, a), jade(rc, a)
        m = moved(rc, a)
        got = count_dim(rc, OW, dst, "minecraft:iron_ingot")
        if tier == "t1":
            results[tier] = ("Estado del enlace: out_of_range" in info
                             and "Motivo: fuera de alcance T1: chunk distinto" in info
                             and "[linepipes.wireless.reason.out_of_range_t1]" in info
                             and "Enlazada: no" in body and "fuera de alcance T1: chunk distinto" in body
                             and m == 0 and got == 0)
        else:
            results[tier] = ("Estado del enlace: linked" in info
                             and "Enlazada: sí (1 parejas en la frecuencia)" in body
                             and m > 0 and got >= 1)
    check("Ender frecuencia chunks distintos (~6 bloques cruzando frontera): T1 fuera de alcance con motivo 'chunk distinto' y sin mover; T2-T5 enlazan y transfieren",
          all(results.values()), str(results))


def test_reasons_and_dim(rc, check):
    a = (2, Y, Z)
    cases = [("t2", (36, Y, Z), "red", OW, "T2", "out_of_range_t2"),
             ("t3", (52, Y, Z), "green", OW, "T3", "out_of_range_t3"),
             ("t4", (8, Y, Z), "purple", NETHER, "T4", "out_of_range_dim")]
    results = {}
    for tier, b, color, dim_b, label, key in cases:
        clean_far(rc)
        setup_auto(rc, tier, a, b, color=color, dim_b=dim_b, amount=4)
        info, body = wireless_info(rc, a), jade(rc, a)
        results[tier] = ("Estado del enlace: out_of_range" in info
                         and f"fuera de alcance {label}" in info and key in info
                         and "Enlazada: no" in body and "Motivo:" in body
                         and moved(rc, a) == 0)
    clean_far(rc)
    src, dst = setup_auto(rc, "t5", a, (8, Y, Z), color="cyan", dim_b=NETHER)
    info5, jade5 = wireless_info(rc, a), jade(rc, a)
    m5 = moved(rc, a)
    got5 = count_dim(rc, NETHER, dst, "minecraft:iron_ingot")
    results["t5"] = ("Estado del enlace: linked" in info5
                     and "Enlazada: sí (1 parejas en la frecuencia)" in jade5
                     and m5 > 0 and got5 >= 1)
    check("Ender frecuencia T2/T3 fuera de su cuadro y T4 en otra dimension dan fuera de alcance con motivo; T5 Overworld-Nether enlaza por frecuencia y transfiere",
          all(results.values()), str(results))


def test_private_owner(rc, check):
    clean_far(rc)
    a, b = (2, Y, Z), (8, Y, Z)
    owner_a = "11111111-1111-1111-1111-111111111111"
    owner_b = "22222222-2222-2222-2222-222222222222"
    for p in (a, b):
        rc.cmd(f"setblock {pos(p)} linepipes:wireless_line_pipe_t1")
        rc.cmd(f'data merge block {pos(p)} {{WirelessOwner:"{owner_a}",WirelessChannel:"green",WirelessPublic:0b}}')
    time.sleep(0.25)
    same = wireless_info(rc, a)
    rc.cmd(f'data merge block {pos(b)} {{WirelessOwner:"{owner_b}"}}')
    time.sleep(0.2)
    diff = wireless_info(rc, a)
    body = jade(rc, a)
    rc.cmd(f"linepipes wireless channel {pos(a)} green public")
    rc.cmd(f"linepipes wireless channel {pos(b)} green public")
    time.sleep(0.25)
    public_diff = wireless_info(rc, a)
    ok = ("Frecuencia: green (privada)" in same and "Estado del enlace: linked" in same
          and "Frecuencia: green (privada)" in diff and "Estado del enlace: no_peer" in diff
          and "linepipes.wireless.reason.no_partner" in diff
          and "Enlazada: no" in body and "sin pareja en la frecuencia" in body
          and "Frecuencia: green (publica)" in public_diff
          and "Estado del enlace: linked" in public_diff)
    check("Ender frecuencia privada por dueno: mismo dueno+canal enlaza; otro dueno no enlaza ('sin pareja en la frecuencia'); al hacerse publica vuelve a enlazar",
          ok, f"same={same!r} diff={diff!r} public={public_diff!r} jade={body!r}")


def test_gui_buttons(rc, bot, check):
    clean_far(rc)
    p = (4, Y, Z)
    rc.cmd(f"setblock {pos(p)} linepipes:wireless_line_pipe_t2")
    time.sleep(0.2)
    rc.cmd("gamemode survival LpGuiBot")
    rc.cmd(f"tp LpGuiBot 4.5 {Y} {Z + 2} 180 0")
    time.sleep(0.3)
    bot.cmd(f"OPEN {pos(p)} 2")  # cara norte sin puerto -> GUI Ender
    win = bot.cmd("WINDOW")
    title = json.dumps(win.get("openInfo", {}).get("title") if win.get("openInfo") else {})
    before = win.get("data") or {}
    bot.cmd("BUTTON 1")
    time.sleep(0.2)
    after_next = bot.cmd("STATE").get("data") or {}
    bot.cmd("BUTTON 0")
    time.sleep(0.2)
    back = bot.cmd("STATE").get("data") or {}
    bot.cmd("BUTTON 2")
    time.sleep(0.2)
    after_pub = bot.cmd("STATE").get("data") or {}
    bot.cmd("CLOSE")
    nbt = rc.cmd(f"data get block {pos(p)} WirelessChannel")
    pub = rc.cmd(f"data get block {pos(p)} WirelessPublic")
    ok = (win.get("ok") and "linepipes.ender.gui.title" in title
          and str(before.get("0")) == "0" and str(after_next.get("0")) == "1"
          and str(back.get("0")) == "0" and str(after_pub.get("1")) == "1"
          and '"white"' in nbt and "1b" in pub)
    check("Ender GUI: clic derecho en la tuberia abre EnderMenu; botones cambian frecuencia (white->orange->white) y visibilidad privada->publica en NBT",
          ok, f"win={win} title={title} data={before}->{after_next}->{back}->{after_pub} nbt={nbt},{pub}")


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    rc.cmd("forceload add 0 64 72 96")
    rc.cmd(f"execute in {NETHER} run forceload add 0 64 48 96")
    try:
        test_static(check)
        test_same_chunk(rc, check)
        test_different_chunks(rc, check)
        test_reasons_and_dim(rc, check)
        test_private_owner(rc, check)
        if bot_available():
            bot = PortBot()
            try:
                test_gui_buttons(rc, bot, check)
            finally:
                bot.close()
        else:
            check("Ender GUI", None, "OMITIDA: falta mineflayer")
    finally:
        clean_far(rc)
        rc.cmd("forceload remove 0 64 72 96")
        rc.cmd(f"execute in {NETHER} run forceload remove 0 64 48 96")
        rc.sock.close()

    print("\n=== RESUMEN v1.2.8 Ender frecuencia/GUI ===")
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
