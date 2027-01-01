"""v1.2.9 punto 4: pruebas en vivo del Round-Robin de Hierro.

  a) 4 salidas con 32 items -> 8/8/8/8.
  b) 5 salidas con 20 -> 4/4/4/4/4 y con 23 -> 5/5/5/4/4.
  c) rama que se abre en 3 puertos con cruce de COBRE: la rama recibe 1 de
     cada N y todo su contenido va a su mejor destino.
  d) lo mismo con cruce de HIERRO: la rama se vuelve a repartir parejo.
  e) una salida llena se salta y el reparto sigue entre las demas.
  f) prioridades distintas en Hierro: solo cambian el orden; el reparto igual.
  g) salidas de tier bajo (rama de tuberia de Cobre): baja la velocidad pero
     el reparto sigue parejo.
"""

import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items, fill  # noqa: E402
from test_v050 import clean, moved_in_run, pos  # noqa: E402

ITEM = "minecraft:iron_ingot"


def n(rc, p):
    return count_items(rc, p).get(ITEM, 0)


def setup_cross(rc, pipe_block, pipe_pos, outputs, source_pos=(0, 101, 0)):
    """outputs: [(face, barrel_pos, port_tier)]"""
    clean(rc)
    rc.cmd(f"setblock {pos(source_pos)} minecraft:barrel")
    rc.cmd(f"setblock {pos(pipe_pos)} {pipe_block}")
    rc.cmd(f"linepipes arrow {pos(pipe_pos)} west in")
    rc.cmd(f"linepipes port {pos(pipe_pos)} west install iron")
    for index, (face, coord, tier) in enumerate(outputs):
        rc.cmd(f"setblock {pos(coord)} minecraft:barrel")
        rc.cmd(f"linepipes arrow {pos(pipe_pos)} {face} out")
        rc.cmd(f"linepipes port {pos(pipe_pos)} {face} install {tier}")
        rc.cmd(f"linepipes order {pos(pipe_pos)} {face} {index}")
    time.sleep(0.2)


def deliver(rc, pipe_pos, source_pos, sinks, total, max_runs=180):
    seq = []
    for _ in range(max_runs):
        got = sum(n(rc, c) for c in sinks)
        src = n(rc, source_pos)
        if src == 0 and got >= total:
            break
        seq.append(moved_in_run(rc, pipe_pos))
        time.sleep(0.025)
    time.sleep(0.15)
    for _ in range(8):
        if sum(n(rc, c) for c in sinks) >= total:
            break
        seq.append(moved_in_run(rc, pipe_pos))
        time.sleep(0.06)
    return seq


def test_a_4_salidas(rc, check):
    p = (1, 101, 0)
    src = (0, 101, 0)
    outs = [("east", (2, 101, 0), "iron"), ("north", (1, 101, -1), "iron"),
            ("south", (1, 101, 1), "iron"), ("up", (1, 102, 0), "iron")]
    setup_cross(rc, "linepipes:iron_line_pipe", p, outs, src)
    fill(rc, src, ITEM, 32, 1)
    seq = deliver(rc, p, src, [c for _, c, _ in outs], 32)
    counts = [n(rc, c) for _, c, _ in outs]
    ok = counts == [8, 8, 8, 8] and n(rc, src) == 0
    check("v1.2.9-4a 4 salidas de Hierro con 32 items: 8/8/8/8",
          ok, f"counts={counts} src={n(rc, src)} seq={seq[:20]}")


def test_b_5_salidas(rc, check):
    p = (1, 101, 0)
    src = (0, 101, 0)
    outs = [("east", (2, 101, 0), "iron"), ("north", (1, 101, -1), "iron"),
            ("south", (1, 101, 1), "iron"), ("up", (1, 102, 0), "iron"),
            ("down", (1, 100, 0), "iron")]
    setup_cross(rc, "linepipes:iron_line_pipe", p, outs, src)
    fill(rc, src, ITEM, 20, 1)
    seq20 = deliver(rc, p, src, [c for _, c, _ in outs], 20)
    c20 = [n(rc, c) for _, c, _ in outs]
    ok20 = c20 == [4, 4, 4, 4, 4] and n(rc, src) == 0

    setup_cross(rc, "linepipes:iron_line_pipe", p, outs, src)
    fill(rc, src, ITEM, 23, 1)
    seq23 = deliver(rc, p, src, [c for _, c, _ in outs], 23)
    c23 = [n(rc, c) for _, c, _ in outs]
    ok23 = sorted(c23) == [4, 4, 5, 5, 5] and sum(c23) == 23 and n(rc, src) == 0
    check("v1.2.9-4b 5 salidas de Hierro: con 20 items 4/4/4/4/4; con 23 items 5/5/5/4/4",
          ok20 and ok23,
          f"20={c20} seq20={seq20[:12]} | 23={c23} seq23={seq23[:12]}")


def setup_branch(rc, branch_block, total_branch_name):
    """Cruce principal Hierro en P con 2 salidas directas y rama al este (B)."""
    clean(rc)
    src = (0, 100, 0)
    p = (1, 100, 0)
    b = (2, 100, 0)
    direct = [(1, 100, -1), (1, 100, 1)]
    branch_sinks = [(3, 100, 0), (2, 100, -1), (2, 100, 1)]
    rc.cmd(f"setblock {pos(src)} minecraft:barrel")
    rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos(b)} {branch_block}")
    rc.cmd(f"setblock {pos(direct[0])} minecraft:barrel")
    rc.cmd(f"setblock {pos(direct[1])} minecraft:barrel")
    for c in branch_sinks:
        rc.cmd(f"setblock {pos(c)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(p)} west in")
    for face in ("north", "south", "east"):
        rc.cmd(f"linepipes arrow {pos(p)} {face} out")
    rc.cmd(f"linepipes arrow {pos(b)} west in")
    for face in ("east", "north", "south"):
        rc.cmd(f"linepipes arrow {pos(b)} {face} out")
    rc.cmd(f"linepipes port {pos(p)} west install iron")
    rc.cmd(f"linepipes port {pos(p)} north install iron")
    rc.cmd(f"linepipes port {pos(p)} south install iron")
    for face in ("east", "north", "south"):
        rc.cmd(f"linepipes port {pos(b)} {face} install iron")
    rc.cmd(f"linepipes order {pos(p)} north 0")
    rc.cmd(f"linepipes order {pos(p)} south 1")
    rc.cmd(f"linepipes order {pos(p)} east 2")
    # Mejor destino de la rama: east con prioridad 5.
    rc.cmd(f"linepipes order {pos(b)} east 0")
    rc.cmd(f"linepipes order {pos(b)} north 1")
    rc.cmd(f"linepipes order {pos(b)} south 2")
    rc.cmd(f"linepipes priority {pos(b)} east 5")
    time.sleep(0.25)
    return src, p, b, direct, branch_sinks


def test_c_rama_cobre(rc, check):
    src, p, b, direct, branch = setup_branch(rc, "linepipes:line_pipe", "copper")
    fill(rc, src, ITEM, 12, 1)
    seq = deliver(rc, p, src, direct + branch, 12)
    d0, d1 = n(rc, direct[0]), n(rc, direct[1])
    br = [n(rc, c) for c in branch]
    ok = (d0 == 4 and d1 == 4 and br == [4, 0, 0] and n(rc, src) == 0)
    check("v1.2.9-4c rama con cruce de COBRE: el cruce Hierro reparte 1 de cada 3 (12 -> 4/4/4); la rama de cobre recibe 4 y cada paquete completo va a su mejor destino (prioridad 5: 4/0/0)",
          ok, f"direct={d0}/{d1} rama={br} src={n(rc, src)} seq={seq[:16]}")


def test_d_rama_hierro(rc, check):
    src, p, b, direct, branch = setup_branch(rc, "linepipes:iron_line_pipe", "iron")
    fill(rc, src, ITEM, 12, 1)
    seq = deliver(rc, p, src, direct + branch, 12)
    d0, d1 = n(rc, direct[0]), n(rc, direct[1])
    br = [n(rc, c) for c in branch]
    ok = (d0 == 4 and d1 == 4 and sorted(br) == [1, 1, 2] and br[0] == 2
          and n(rc, src) == 0)
    check("v1.2.9-4d la misma rama con cruce de HIERRO: el cruce Hierro reparte 4 a la rama (1/3) y la rama lo vuelve a repartir parejo 2/1/1 con su propio turno (total 4/4/2/1/1)",
          ok, f"direct={d0}/{d1} rama={br} src={n(rc, src)} seq={seq[:20]}")


def test_e_salida_llena(rc, check):
    p = (1, 101, 0)
    src = (0, 101, 0)
    outs = [("east", (2, 101, 0), "iron"), ("north", (1, 101, -1), "iron"),
            ("south", (1, 101, 1), "iron"), ("up", (1, 102, 0), "iron")]
    setup_cross(rc, "linepipes:iron_line_pipe", p, outs, src)
    full = (1, 101, -1)
    fill(rc, full, "minecraft:cobblestone", 64 * 27, 27)
    time.sleep(0.12)
    fill(rc, src, ITEM, 30, 1)
    seq = deliver(rc, p, src, [c for _, c, _ in outs], 30)
    counts = [n(rc, c) for _, c, _ in outs]
    # full recibe 0 de hierro y las otras 3 reciben 10 cada una.
    ok = counts[1] == 0 and counts[0] == 10 and counts[2] == 10 and counts[3] == 10
    check("v1.2.9-4e salida llena (norte con 27 stacks de adoquin) se salta: 30 items se reparten 10/10/10 entre las otras 3 salidas y la llena recibe 0",
          ok, f"counts={counts} src={n(rc, src)} seq={seq[:16]}")


def test_f_prioridades(rc, check):
    p = (1, 101, 0)
    src = (0, 101, 0)
    outs = [("east", (2, 101, 0), "iron"), ("north", (1, 101, -1), "iron"),
            ("south", (1, 101, 1), "iron")]
    # Base: mismas prioridades; primer item va a la de orden 0 (east).
    setup_cross(rc, "linepipes:iron_line_pipe", p, outs, src)
    fill(rc, src, ITEM, 1, 1)
    deliver(rc, p, src, [c for _, c, _ in outs], 1)
    first_base = [n(rc, c) for _, c, _ in outs]
    fill(rc, src, ITEM, 11, 1)
    deliver(rc, p, src, [c for _, c, _ in outs], 12)
    total_base = [n(rc, c) for _, c, _ in outs]

    # Prioridades distintas: north 9, south 5, east 0; el primer item va a north.
    setup_cross(rc, "linepipes:iron_line_pipe", p, outs, src)
    rc.cmd(f"linepipes priority {pos(p)} north 9")
    rc.cmd(f"linepipes priority {pos(p)} south 5")
    time.sleep(0.15)
    fill(rc, src, ITEM, 1, 1)
    deliver(rc, p, src, [c for _, c, _ in outs], 1)
    first_prio = [n(rc, c) for _, c, _ in outs]
    fill(rc, src, ITEM, 11, 1)
    deliver(rc, p, src, [c for _, c, _ in outs], 12)
    total_prio = [n(rc, c) for _, c, _ in outs]
    ok = (first_base == [1, 0, 0] and total_base == [4, 4, 4]
          and first_prio == [0, 1, 0] and total_prio == [4, 4, 4])
    check("v1.2.9-4f prioridades distintas en Hierro (norte 9, sur 5, este 0): solo cambia el orden del anillo (primer item este -> norte); el reparto total sigue 4/4/4",
          ok, f"base_first={first_base} base_total={total_base} "
              f"prio_first={first_prio} prio_total={total_prio}")


def test_g_tier_bajo(rc, check):
    # Control todo Hierro: 3 salidas, presupuesto 4/ciclo.
    p = (1, 101, 0)
    src = (0, 101, 0)
    outs_iron = [("east", (2, 101, 0), "iron"), ("north", (1, 101, -1), "iron"),
                 ("south", (1, 101, 1), "iron")]
    setup_cross(rc, "linepipes:iron_line_pipe", p, outs_iron, src)
    fill(rc, src, ITEM, 12, 1)
    seq_iron = deliver(rc, p, src, [c for _, c, _ in outs_iron], 12)
    c_iron = [n(rc, c) for _, c, _ in outs_iron]

    # Rama este de COBRE (1x) con su salida: cuello de botella baja a 1/ciclo.
    clean(rc)
    b = (2, 101, 0)
    dst_b = (3, 101, 0)
    rc.cmd(f"setblock {pos(src)} minecraft:barrel")
    rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos((1, 101, -1))} minecraft:barrel")
    rc.cmd(f"setblock {pos((1, 101, 1))} minecraft:barrel")
    rc.cmd(f"setblock {pos(b)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(dst_b)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(p)} west in")
    for face in ("north", "south", "east"):
        rc.cmd(f"linepipes arrow {pos(p)} {face} out")
    rc.cmd(f"linepipes arrow {pos(b)} west in")
    rc.cmd(f"linepipes arrow {pos(b)} east out")
    rc.cmd(f"linepipes port {pos(p)} west install iron")
    rc.cmd(f"linepipes port {pos(p)} north install iron")
    rc.cmd(f"linepipes port {pos(p)} south install iron")
    rc.cmd(f"linepipes port {pos(b)} east install copper")
    rc.cmd(f"linepipes order {pos(p)} north 0")
    rc.cmd(f"linepipes order {pos(p)} south 1")
    rc.cmd(f"linepipes order {pos(p)} east 2")
    time.sleep(0.25)
    info = rc.cmd(f"linepipes info {pos(p)}")
    fill(rc, src, ITEM, 12, 1)
    seq_copper = deliver(rc, p, src, [dst_b, (1, 101, -1), (1, 101, 1)], 12)
    c_copper = [n(rc, c) for c in [(1, 101, -1), (1, 101, 1), dst_b]]
    iron_moves = [x for x in seq_iron if x > 0]
    copper_moves = [x for x in seq_copper if x > 0]
    ok = (c_iron == [4, 4, 4] and c_copper == [4, 4, 4]
          and max(iron_moves) == 4 and max(copper_moves) == 1
          and "tier copper, 1 items/ciclo" in info and "red mixta" in info)
    check("v1.2.9-4g salida de tier bajo (rama de tuberia de Cobre 1x): la velocidad baja de 4 items/pulso a 1 item/pulso (red mixta, cuello Cobre 1/ciclo) pero el reparto sigue parejo 4/4/4",
          ok, f"iron={c_iron} seq_iron={iron_moves[:8]} copper={c_copper} "
              f"seq_copper={copper_moves[:14]} info={info.splitlines()[:1]}")




def test_h_migracion_cursor(rc, check):
    """Cursor viejo RoundRobinTurn en el controlador de la red: carga sin crash y se ignora."""
    clean(rc)
    src = (0, 100, 0)
    controller = (1, 100, 0)
    cross = (2, 100, 0)
    rc.cmd(f"setblock {pos(src)} minecraft:barrel")
    rc.cmd(f"setblock {pos(controller)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(cross)} linepipes:iron_line_pipe")
    sinks = [(3, 100, 0), (2, 100, -1), (2, 100, 1)]
    for c in sinks:
        rc.cmd(f"setblock {pos(c)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(controller)} west in")
    rc.cmd(f"linepipes arrow {pos(controller)} east out")
    rc.cmd(f"linepipes arrow {pos(cross)} west in")
    for face in ("east", "north", "south"):
        rc.cmd(f"linepipes arrow {pos(cross)} {face} out")
    rc.cmd(f"linepipes port {pos(controller)} west install iron")
    for face in ("east", "north", "south"):
        rc.cmd(f"linepipes port {pos(cross)} {face} install iron")
    rc.cmd(f"linepipes order {pos(cross)} east 0")
    rc.cmd(f"linepipes order {pos(cross)} north 1")
    rc.cmd(f"linepipes order {pos(cross)} south 2")
    # NBT heredado: cursor viejo guardado en la tuberia controladora (no en el cruce de Hierro).
    rc.cmd(f"data merge block {pos(controller)} {{RoundRobinTurn:37}}")
    time.sleep(0.2)
    old_turn = rc.cmd(f"data get block {pos(controller)} RoundRobinTurn")
    fill(rc, src, ITEM, 12, 1)
    seq = deliver(rc, controller, src, sinks, 12, max_runs=80)
    counts = [n(rc, c) for c in sinks]
    cross_turn = rc.cmd(f"data get block {pos(cross)} RoundRobinTurn")
    controller_turn = rc.cmd(f"data get block {pos(controller)} RoundRobinTurn")
    ok = ("37" in old_turn and counts == [4, 4, 4] and n(rc, src) == 0
          and "12" in cross_turn and "37" in controller_turn)
    check("v1.2.9-4 migracion: RoundRobinTurn viejo en el controlador (37) carga sin crash y se ignora; el cruce de Hierro usa su propio turno (12) y reparte 4/4/4",
          ok, f"old={old_turn!r} counts={counts} src={n(rc, src)} "
              f"cross_turn={cross_turn!r} ctrl_turn={controller_turn!r} seq={seq[:16]}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    rc = Rcon()
    try:
        test_a_4_salidas(rc, check)
        test_b_5_salidas(rc, check)
        test_c_rama_cobre(rc, check)
        test_d_rama_hierro(rc, check)
        test_e_salida_llena(rc, check)
        test_f_prioridades(rc, check)
        test_g_tier_bajo(rc, check)
        test_h_migracion_cursor(rc, check)
    finally:
        clean(rc)
        rc.sock.close()

    print("\n=== RESUMEN v1.2.9 punto 4 (round-robin Hierro) ===")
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
