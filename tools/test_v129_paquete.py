"""v1.2.9 punto 3: paquete grande que entra a una tuberia mas delgada.

Comportamiento definido y documentado:
- Un paquete que cruza un acople o un Adaptador hacia una tuberia de menor
  grosor se parte segun la capacidad interna del tubo destino
  (PipeThickness.bufferCapacity: 1x=4, 2x=8, 4x=16, 8x=32 items).
- El trozo que cabe (<= capacidad destino) continua con el id original; el
  resto queda retenido (HELD) en la tuberia origen y se reintenta en el tick
  siguiente, partiendo otro trozo. Suma conservada: ni perdida ni duplicado.

Pruebas en vivo:
  A) Acople T3 Netherita 8x -> Netherita 1x: 32 items se extraen como un
     paquete de 32 (presupuesto 32/ciclo); el primer pulso entrega 4 y retiene
     28 en origen; 8 pulsos entregan 32/32.
  B) Adaptador Netherita 8x -> Netherita 1x: mismo resultado.
"""

import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items, fill  # noqa: E402
from test_v050 import (BOT_NAME, PortBot, bot_available, bot_reset, clean,  # noqa: E402
                       give_bot, moved_in_run, pos)
from test_h8f1 import coupling_bytes, give, run_force  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
README = os.path.join(ROOT, "README.md")
DISENO = os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md")
CHANGELOG = os.path.join(ROOT, "CHANGELOG.md")
SRC = (0, 100, 0)
A = (1, 100, 0)
B = (2, 100, 0)
DST = (3, 100, 0)
WEST, EAST = 4, 5


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def test_static_docs(check):
    trans = read(os.path.join(JAVA_DIR, "PipeTransit.java"))
    problems = []
    for needle in ("splitForThinnerPipe", "bufferCapacity()", "TransitCargo remainder",
                   "remainder.retryTick = now + 1L", "copyWithCount(count - limit)",
                   "countable.add(remainder.id)"):
        if needle not in trans:
            problems.append(f"PipeTransit sin {needle}")
    docs = read(README) + read(DISENO) + read(CHANGELOG)
    low = docs.lower()
    if "parte" not in low or "buffer" not in low or "4/8/16/32" not in docs:
        problems.append("documentacion sin regla de particion por capacidad destino (4/8/16/32)")
    if "sin perder ni duplicar" not in low and "sin perdida ni duplicado" not in low:
        problems.append("documentacion sin garantia sin perder ni duplicar")
    check("v1.2.9-3 estatico/docs: paquete mayor que la capacidad del tubo destino se parte en trozos <= bufferCapacity (4/8/16/32) con resto HELD y sin perdida ni duplicado",
          not problems, "; ".join(problems[:6]))


def setup_line(rc, middle_block=None):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(A)} linepipes:netherite_line_pipe_8x")
    if middle_block:
        # SRC(0) - A 8x(1) - Adaptador(2) - B 1x(3) - barril(4)
        rc.cmd(f"setblock {pos(B)} {middle_block}")
        b_pipe = (3, 100, 0)
        rc.cmd(f"setblock {pos(b_pipe)} linepipes:netherite_line_pipe")
        final_dst = (4, 100, 0)
    else:
        # SRC(0) - A 8x(1) - B 1x(2) con acople - barril(3)
        rc.cmd(f"setblock {pos(B)} linepipes:netherite_line_pipe")
        b_pipe = B
        final_dst = DST
    rc.cmd(f"setblock {pos(final_dst)} minecraft:barrel")
    time.sleep(0.15)
    rc.cmd(f"linepipes arrow {pos(A)} west in")
    rc.cmd(f"linepipes arrow {pos(A)} east out")
    rc.cmd(f"linepipes arrow {pos(b_pipe)} west in")
    rc.cmd(f"linepipes arrow {pos(b_pipe)} east out")
    rc.cmd(f"linepipes port {pos(A)} west install netherite")
    rc.cmd(f"linepipes port {pos(b_pipe)} east install netherite")
    time.sleep(0.2)
    return b_pipe, final_dst


def transit_summary(rc, p):
    body = rc.cmd(f"data get block {pos(p)} Transit")
    total = sum(int(x) for x in re.findall(r'Count:\s*(\d+)b', body))
    held = total if '"held"' in body else 0
    return body, held, total


def test_adapter_flow(rc, check):
    b_pipe, dst = setup_line(rc, middle_block="linepipes:adapter")
    info = rc.cmd(f"linepipes info {pos(A)}")
    net_ok = ("Red de 2 tubos" in info and "grosor 1x" in info
              and "tier netherite, 32 items/ciclo, 64 items/s" in info)
    fill(rc, SRC, "minecraft:iron_ingot", 32, 1)
    time.sleep(0.12)
    first = run_force(rc, A)
    time.sleep(0.1)
    dst1 = count_items(rc, dst).get("minecraft:iron_ingot", 0)
    body1, held1, total1 = transit_summary(rc, A)
    src1 = count_items(rc, SRC).get("minecraft:iron_ingot", 0)
    split_ok = (src1 == 0 and dst1 == 4 and total1 == 28 and held1 == 28
                and "held" in body1 and "Count: 28b" in body1)
    seq = [first]
    for _ in range(7):
        seq.append(run_force(rc, A))
        time.sleep(0.06)
    dst_final = count_items(rc, dst).get("minecraft:iron_ingot", 0)
    src_final = count_items(rc, SRC).get("minecraft:iron_ingot", 0)
    body_end, held_end, total_end = transit_summary(rc, A)
    # No debe quedar nada retenido ni duplicado en A/B; 4+4*7=32 entregados.
    ok = (net_ok and split_ok and seq[0] == 4 and all(x == 4 for x in seq)
          and dst_final == 32 and src_final == 0 and total_end == 0
          and count_items(rc, (2, 100, 0)).get("minecraft:iron_ingot", 0) == 0
          and count_items(rc, b_pipe).get("minecraft:iron_ingot", 0) == 0)
    check("v1.2.9-3 Adaptador Netherita 8x -> 1x: paquete de 32 se parte en trozos de 4 (buffer 1x); 1er pulso entrega 4 y retiene 28 HELD en origen; 8 pulsos entregan 32/32 sin perder ni duplicar",
          ok, f"net={net_ok} info={info.splitlines()[:2]} first={first} dst1={dst1} src1={src1} "
              f"A1=held{held1}/total{total1} seq={seq} final={dst_final} src={src_final} "
              f"Afin=held{held_end}/total{total_end} body={body1[:240]!r}")


def test_coupling_flow(rc, bot, check):
    b_pipe, dst = setup_line(rc)
    bot_reset(rc, bot, x=3.5, z=0.5)
    give(rc, bot, "linepipes:item_coupling_t3", 1)
    bot.cmd(f"USE {pos(A)} {EAST}")
    time.sleep(0.35)
    coupl = (coupling_bytes(rc, A) == [0, 0, 0, 0, 0, 3]
             and coupling_bytes(rc, b_pipe) == [0] * 6)
    info = rc.cmd(f"linepipes info {pos(A)}")
    net_ok = coupl and "Red de 2 tubos" in info and "Acople item T3" in info and "grosor 1x" in info
    fill(rc, SRC, "minecraft:iron_ingot", 32, 1)
    time.sleep(0.12)
    first = run_force(rc, A)
    time.sleep(0.1)
    dst1 = count_items(rc, dst).get("minecraft:iron_ingot", 0)
    body1, held1, total1 = transit_summary(rc, A)
    src1 = count_items(rc, SRC).get("minecraft:iron_ingot", 0)
    split_ok = (src1 == 0 and dst1 == 4 and total1 == 28 and held1 == 28
                and "held" in body1 and "Count: 28b" in body1)
    seq = [first]
    for _ in range(7):
        seq.append(run_force(rc, A))
        time.sleep(0.06)
    dst_final = count_items(rc, dst).get("minecraft:iron_ingot", 0)
    src_final = count_items(rc, SRC).get("minecraft:iron_ingot", 0)
    body_end, held_end, total_end = transit_summary(rc, A)
    ok = (net_ok and split_ok and seq[0] == 4 and all(x == 4 for x in seq)
          and dst_final == 32 and src_final == 0 and total_end == 0)
    check("v1.2.9-3 Acople T3 Netherita 8x -> Netherita 1x: paquete de 32 se parte en trozos de 4; 1er pulso entrega 4 y retiene 28 HELD; 8 pulsos entregan 32/32 sin perder ni duplicar",
          ok, f"net={net_ok} coupl={coupling_bytes(rc, A)}/{coupling_bytes(rc, b_pipe)} "
              f"info={info.splitlines()[:2]} first={first} dst1={dst1} src1={src1} "
              f"A1=held{held1}/total{total1} seq={seq} final={dst_final} src={src_final} "
              f"Afin=held{held_end}/total{total_end} body={body1[:240]!r}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_docs(check)
    rc = Rcon()
    try:
        test_adapter_flow(rc, check)
        if bot_available():
            bot = PortBot()
            try:
                test_coupling_flow(rc, bot, check)
            finally:
                bot.close()
        else:
            check("v1.2.9-3 acople T3 8x->1x", None, "OMITIDA: falta mineflayer")
    finally:
        clean(rc)
        rc.sock.close()

    print("\n=== RESUMEN v1.2.9 punto 3 (paquete a tubo mas delgado) ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note[:1800]}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
