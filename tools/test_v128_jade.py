"""Pruebas del parche v1.2.8, punto 2: Jade de acople suelto sin "unknown ?".

Cubre:
  1. Estatico: PipeDisplayData usa couplingSide()/linepipes.jade.coupling.no_pipe
     y deja los lados vacios como cadena vacia (no "unknown"/"?"); las claves
     en_us ("no pipe"), es_es y es_mx ("sin tubería") existen y la plantilla de
     linea conserva el formato de dos lados.
  2. Servidor/bot: tras romper las dos tuberias que sostenian un acople de
     items T2 (Cobre 1x <-> Hierro 1x), el acople queda en el bloque suelto y
     Jade muestra "no pipe" en el extremo libre, sin "unknown" ni " ?"; al
     colocar la tuberia nueva el extremo muestra el metal/grosor adoptado.
  3. Igual con un acople de liquidos T1 (canales abiertos solo cuando hay
     vecino; sin "open channels 0/0" en el bloque suelto).
"""

import json
import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon  # noqa: E402
from test_v050 import PortBot, bot_available, clean  # noqa: E402
from test_h8f1 import give, coupling_bytes  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
LANG_DIR = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "lang")
EAST, WEST = 5, 4


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def static_checks(check):
    problems = []
    disp = read("PipeDisplayData.java")
    for needle in ("private static Component couplingSide(", "linepipes.jade.coupling.no_pipe",
                   "linepipes.jade.coupling.side", "couplingSide(entry.getString(\"SideAMetal\")",
                   "entry.getInt(\"MaxChannels\") > 0"):
        if needle not in disp:
            problems.append(f"PipeDisplayData sin {needle}")
    if 'String metalB = "unknown"' in disp or 'String thicknessB = "?"' in disp:
        problems.append("PipeDisplayData sigue poniendo unknown/? como valor por defecto")
    langs = {name: json.loads(open(os.path.join(LANG_DIR, name + ".json"), encoding="utf-8").read())
             for name in ("en_us", "es_es", "es_mx")}
    expected_lines = {
        "en_us": "Coupling T%s: %s <-> %s · limit %s %s",
        "es_es": "Acople T%s: %s <-> %s · límite %s %s",
        "es_mx": "Acople T%s: %s <-> %s · límite %s %s",
    }
    no_pipe = {"en_us": "no pipe", "es_es": "sin tubería", "es_mx": "sin tubería"}
    for lang, data in langs.items():
        if data.get("linepipes.jade.coupling") != expected_lines[lang]:
            problems.append(f"{lang}: plantilla coupling inesperada {data.get('linepipes.jade.coupling')!r}")
        if data.get("linepipes.jade.coupling.no_pipe") != no_pipe[lang]:
            problems.append(f"{lang}: no_pipe inesperado {data.get('linepipes.jade.coupling.no_pipe')!r}")
        if data.get("linepipes.jade.coupling.side") != "%s %s":
            problems.append(f"{lang}: coupling.side inesperado")
        for key in ("linepipes.jade.coupling", "linepipes.jade.coupling.side",
                    "linepipes.jade.coupling.no_pipe"):
            value = str(data.get(key, ""))
            if not value.strip() or "unknown" in value.lower() or "?" in value:
                problems.append(f"{lang}: valor invalido en {key}: {value!r}")
    provider = read("PipeJadeProvider.java")
    if "PipeDisplayData.couplingLines(data)" not in provider:
        problems.append("PipeJadeProvider no pinta couplingLines")
    check("v1.2.8 Jade estatico: couplingSide() muestra linepipes.jade.coupling.no_pipe cuando falta vecino (en: no pipe; es: sin tubería), defaults vacios sin unknown/?, formato de dos lados intacto en 3 idiomas y canales solo con vecino",
          not problems, "; ".join(problems[:8]))


def break_pair_to_loose(rc, bot, a, b, coupling_item, use_face, tier):
    clean(rc)
    liquid = "liquid_coupling" in coupling_item
    rc.cmd(f"setblock {pos(a)} " + ("linepipes:liquid_line_pipe" if liquid else "linepipes:line_pipe"))
    rc.cmd(f"setblock {pos(b)} " + ("linepipes:iron_liquid_line_pipe" if liquid else "linepipes:iron_line_pipe"))
    time.sleep(0.15)
    from test_v050 import bot_reset
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, coupling_item, 1)
    bot.cmd(f"USE {pos(a)} {use_face}")
    time.sleep(0.35)
    bot.cmd("CLOSE")
    c_a = coupling_bytes(rc, a)
    c_b = coupling_bytes(rc, b)
    installed = c_a[EAST] == tier or c_b[WEST] == tier
    holder = a if c_a[EAST] == tier else b
    other = b if holder == a else a
    other_face = WEST if holder == a else EAST
    # Romper la tuberia que sostiene el acople: pasa a la vecina.
    rc.cmd(f"setblock {pos(holder)} minecraft:air")
    time.sleep(0.35)
    transferred = coupling_bytes(rc, other)[other_face] == tier
    # Romper la vecina: ya no hay tuberia al otro lado, queda bloque suelto.
    rc.cmd(f"setblock {pos(other)} minecraft:air")
    time.sleep(0.5)
    loose_pos = other
    hit_face = "west" if other_face == WEST else "east"
    hit_x = loose_pos[0] + (0.05 if hit_face == "west" else 0.95)
    return installed, transferred, loose_pos, hit_face, hit_x, holder


def jade_coupling(rc, p, face, x):
    return rc.cmd(f"linepipes jade {pos(p)} {x} {p[1] + 0.5} {p[2] + 0.5} {face}")


def test_item(rc, bot, check):
    a, b = (1, 100, 0), (2, 100, 0)
    installed, transferred, loose, face, hx, holder = break_pair_to_loose(
        rc, bot, a, b, "linepipes:item_coupling_t2", EAST, 2)
    block_loose = "passed" in rc.cmd(f"execute if block {pos(loose)} linepipes:loose_attachment").lower()
    loose_jade = jade_coupling(rc, loose, face, hx)
    loose_ok = ("Coupling T2:" in loose_jade and "no pipe" in loose_jade
                and "unknown" not in loose_jade and "?" not in loose_jade
                and "Iron 1x <-> no pipe" in loose_jade)
    rc.cmd(f"setblock {pos(holder)} linepipes:line_pipe")
    time.sleep(0.5)
    adopted_jade = jade_coupling(rc, loose, face, hx)
    adopted_ok = ("no pipe" not in adopted_jade and "unknown" not in adopted_jade
                  and "Copper 1x" in adopted_jade and "Iron 1x" in adopted_jade)
    check("v1.2.8 Jade acople items suelto: tras romper ambas tuberias el acople T2 queda en loose_attachment; Jade muestra 'Coupling T2: Iron 1x <-> no pipe · limit ...' sin unknown/?; al colocar la tuberia nueva muestra Cobre 1x <-> Hierro 1x",
          installed and transferred and block_loose and loose_ok and adopted_ok,
          f"installed={installed} transferred={transferred} loose={block_loose} looseOk={loose_ok} adopted={adopted_ok} jade={loose_jade!r} adoptedJade={adopted_jade!r}")


def test_liquid(rc, bot, check):
    a, b = (1, 100, 0), (2, 100, 0)
    installed, transferred, loose, face, hx, holder = break_pair_to_loose(
        rc, bot, a, b, "linepipes:liquid_coupling_t1", EAST, 1)
    block_loose = "passed" in rc.cmd(f"execute if block {pos(loose)} linepipes:loose_attachment").lower()
    loose_jade = jade_coupling(rc, loose, face, hx)
    loose_ok = ("Coupling T1:" in loose_jade and "no pipe" in loose_jade
                and "unknown" not in loose_jade and "?" not in loose_jade
                and "mB/s" in loose_jade and "open channels 0/0" not in loose_jade)
    rc.cmd(f"setblock {pos(holder)} linepipes:liquid_line_pipe")
    time.sleep(0.5)
    adopted_jade = jade_coupling(rc, loose, face, hx)
    adopted_ok = ("no pipe" not in adopted_jade and "unknown" not in adopted_jade
                  and "open channels 1/1" in adopted_jade)
    check("v1.2.8 Jade acople liquidos suelto: tras romper ambas tuberias el acople T1 queda en loose_attachment; Jade muestra '... <-> no pipe' con limite mB/s y sin 'open channels 0/0'; al colocar la tuberia nueva muestra el vecino y open channels 1/1",
          installed and transferred and block_loose and loose_ok and adopted_ok,
          f"installed={installed} transferred={transferred} loose={block_loose} looseOk={loose_ok} adopted={adopted_ok} jade={loose_jade!r} adoptedJade={adopted_jade!r}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    rc.cmd("forceload add -2 -2 12 8")
    try:
        if bot_available():
            bot = PortBot()
            try:
                test_item(rc, bot, check)
                test_liquid(rc, bot, check)
            finally:
                bot.close()
        else:
            check("v1.2.8 Jade acople items suelto", None, "OMITIDA: falta node o mineflayer")
            check("v1.2.8 Jade acople liquidos suelto", None, "OMITIDA: falta node o mineflayer")
    finally:
        clean(rc)
        rc.sock.close()

    print("\n=== RESUMEN v1.2.8 Jade ===")
    failed = skipped = 0
    for name, ok in ((r[0], r[1]) for r in results):
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
    for name, ok, note in results:
        if not ok and note:
            print(f"    detalle: {note[:1600]}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
