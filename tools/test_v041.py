"""Pruebas de la version 0.4.1 en el servidor Forge de prueba (RCON).

Cubre:
  1. Desempate real por distancia desde el tubo de la fuente: el controlador
     (tubo de menor coordenada) NO esta junto a la fuente; el destino cercano
     a la fuente gana al que esta junto al controlador.
  2. Invalidacion inmediata de la cache de red: romper/colocar tubos, girar
     flechas, quitar/instalar puertos y romper/colocar el inventario vecino
     se reflejan en el mismo ciclo siguiente y en /linepipes info.
  3. Red con bucle, ramas y varios destinos: los objetos llegan a su rama,
     el bucle no duplica ni pierde objetos y el controlador sigue siendo el
     tubo de menor coordenada.
  4. Resiliencia con chunks descargados: un tubo controlador en un chunk
     descargado no detiene la parte cargada de la red; al recargar el chunk
     la red se une de nuevo.

Uso: python tools/test_v041.py  (servidor encendido, RCON 127.0.0.1:25575).
"""

import re
import time

from test_linepipes import Rcon, count_items, fill

ARENA_CLEAR = ("fill -2 99 -4 10 101 5 minecraft:air")
FAR = (1560, 99, 1598, 1625, 101, 1603)


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def clean(rc):
    rc.cmd(ARENA_CLEAR)
    rc.cmd("kill @e[type=minecraft:item,x=4,y=100,z=0,distance=..40]")
    time.sleep(0.15)


def moved_in_run(rc, origin):
    body = rc.cmd(f"linepipes run {pos(origin)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def iron(rc, p):
    return count_items(rc, p).get("minecraft:iron_ingot", 0)


def info_has(rc, origin, *needles):
    body = rc.cmd(f"linepipes info {pos(origin)}")
    return all(needle in body for needle in needles), body


def setup_line(rc, with_controller=True):
    """Linea P1-P2-P3 con fuente al norte de P2 y destino al sur de P3.

    P1 es solo un ramal muerto de menor coordenada: es el controlador.
    """
    clean(rc)
    rc.cmd("setblock 2 100 -1 minecraft:barrel")
    rc.cmd("setblock 3 100 1 minecraft:barrel")
    xs = (1, 2, 3) if with_controller else (2, 3)
    for x in xs:
        rc.cmd(f"setblock {x} 100 0 linepipes:line_pipe")
    for x in xs:
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
    rc.cmd("linepipes arrow 2 100 0 north in")
    rc.cmd("linepipes arrow 3 100 0 south out")
    rc.cmd(f"linepipes port {pos((2, 100, 0))} north install")
    rc.cmd(f"linepipes port {pos((3, 100, 0))} south install")
    time.sleep(0.1)


def test_distance_from_source(rc, check):
    # --- 1: controlador en x=1, fuente en x=6, destinos en x=4 (cerca) y x=1 (lejos)
    clean(rc)
    src = (6, 100, 0)
    near = (4, 100, -1)
    far = (1, 100, 1)
    rc.cmd(f"setblock {pos(src)} minecraft:barrel")
    rc.cmd(f"setblock {pos(near)} minecraft:barrel")
    rc.cmd(f"setblock {pos(far)} minecraft:barrel")
    for x in range(1, 6):
        rc.cmd(f"setblock {x} 100 0 linepipes:line_pipe")
    # Flujo hacia el oeste: cada brazo oeste sale (out), cada este entra (in).
    for x in range(1, 6):
        rc.cmd(f"linepipes arrow {x} 100 0 west out")
        rc.cmd(f"linepipes arrow {x} 100 0 east in")
    rc.cmd("linepipes arrow 4 100 0 north out")
    rc.cmd("linepipes arrow 1 100 0 south out")
    rc.cmd("linepipes port 5 100 0 east install")
    rc.cmd("linepipes port 4 100 0 north install")
    rc.cmd("linepipes port 1 100 0 south install")
    time.sleep(0.15)
    ok_info, info = info_has(rc, (5, 100, 0),
                             "Red de 5 tubos, controlador en 1, 100, 0")
    fill(rc, src, "minecraft:iron_ingot", 2, 1)
    moves = [moved_in_run(rc, (5, 100, 0)) for _ in range(3)]
    near_count = iron(rc, near)
    far_count = iron(rc, far)
    check("Distancia desde la fuente: gana el destino cercano a la fuente, no al controlador",
          ok_info and near_count == 2 and far_count == 0,
          f"controlador_ok={ok_info} cerca={near_count} lejos={far_count} movidos={moves}")


def test_cache_invalidation(rc, check):
    # --- 2a: romper el controlador y volver a colocarlo (reaccion inmediata)
    setup_line(rc, with_controller=True)
    fill(rc, (2, 100, -1), "minecraft:iron_ingot", 6, 1)
    ok_info, _ = info_has(rc, (2, 100, 0),
                          "Red de 3 tubos, controlador en 1, 100, 0")
    first = moved_in_run(rc, (2, 100, 0))
    before = iron(rc, (3, 100, 1))
    rc.cmd("setblock 1 100 0 minecraft:air")
    ok_info2, info2 = info_has(rc, (2, 100, 0),
                               "Red de 2 tubos, controlador en 2, 100, 0")
    after_break = moved_in_run(rc, (2, 100, 0))
    after = iron(rc, (3, 100, 1))
    # Colocar de nuevo P1: vuelve a ser el controlador al instante.
    rc.cmd("setblock 1 100 0 linepipes:line_pipe")
    ok_info3, info3 = info_has(rc, (2, 100, 0),
                               "Red de 3 tubos, controlador en 1, 100, 0")
    after_place = moved_in_run(rc, (2, 100, 0))
    final = iron(rc, (3, 100, 1))
    check("Cache: romper/colocar el tubo controlador cambia controlador y flujo en el acto",
          ok_info and ok_info2 and ok_info3 and first == 1 and after_break == 1
          and after_place == 1 and after > before and final > after,
          f"info={ok_info}/{ok_info2}/{ok_info3} movidos={first},{after_break},{after_place} "
          f"destino={before}->{after}->{final}")

    # --- 2b: quitar el tubo del destino, que corta el camino, y devolverlo
    setup_line(rc, with_controller=True)
    fill(rc, (2, 100, -1), "minecraft:iron_ingot", 6, 1)
    moved_in_run(rc, (2, 100, 0))
    rc.cmd("setblock 3 100 0 minecraft:air")
    before_blocked = iron(rc, (3, 100, 1))
    blocked = moved_in_run(rc, (2, 100, 0))
    after_blocked = iron(rc, (3, 100, 1))
    rc.cmd("setblock 3 100 0 linepipes:line_pipe")
    rc.cmd("linepipes arrow 3 100 0 west in")
    rc.cmd("linepipes arrow 3 100 0 south out")
    rc.cmd("linepipes port 3 100 0 south install")
    reopened = moved_in_run(rc, (2, 100, 0))
    reopened_dest = iron(rc, (3, 100, 1))
    check("Cache: romper el tubo del destino corta el flujo y recolocarlo lo reanuda al instante",
          blocked == 0 and after_blocked == before_blocked and reopened == 1
          and reopened_dest > after_blocked,
          f"cortado={blocked} reabierto={reopened} "
          f"destino={before_blocked}->{after_blocked}->{reopened_dest}")

    # --- 2c: girar la flecha que alimenta el tramo corta y reanuda al instante
    setup_line(rc, with_controller=True)
    fill(rc, (2, 100, -1), "minecraft:iron_ingot", 6, 1)
    rc.cmd("linepipes arrow 2 100 0 east out")
    first = moved_in_run(rc, (2, 100, 0))
    before = iron(rc, (3, 100, 1))
    rc.cmd("linepipes arrow 2 100 0 east in")
    cut = moved_in_run(rc, (2, 100, 0))
    during = iron(rc, (3, 100, 1))
    rc.cmd("linepipes arrow 2 100 0 east out")
    restored = moved_in_run(rc, (2, 100, 0))
    after = iron(rc, (3, 100, 1))
    check("Cache: girar una flecha bloquea o reanuda el despacho en el ciclo siguiente",
          first == 1 and cut == 0 and during == before and restored == 1 and after > during,
          f"movidos={first},{cut},{restored} destino={before}->{during}->{after}")

    # --- 2d: quitar/instalar puertos (destino y fuente) reacciona al instante
    setup_line(rc, with_controller=True)
    fill(rc, (2, 100, -1), "minecraft:iron_ingot", 8, 1)
    rc.cmd("linepipes port 3 100 0 south remove")
    before = iron(rc, (3, 100, 1))
    no_port = moved_in_run(rc, (2, 100, 0))
    during = iron(rc, (3, 100, 1))
    rc.cmd("linepipes port 3 100 0 south install")
    with_port = moved_in_run(rc, (2, 100, 0))
    after = iron(rc, (3, 100, 1))
    rc.cmd("linepipes port 2 100 0 north remove")
    no_source = moved_in_run(rc, (2, 100, 0))
    rc.cmd("linepipes port 2 100 0 north install")
    with_source = moved_in_run(rc, (2, 100, 0))
    final = iron(rc, (3, 100, 1))
    check("Cache: quitar o instalar puertos de destino y fuente reacciona en el ciclo siguiente",
          no_port == 0 and during == before and with_port == 1 and after > during
          and no_source == 0 and with_source == 1 and final > after,
          f"puerto={no_port},{with_port} fuente={no_source},{with_source} "
          f"destino={before}->{during}->{after}->{final}")

    # --- 2e: romper/colocar el inventario vecino recalcula la conexion al instante
    setup_line(rc, with_controller=True)
    fill(rc, (2, 100, -1), "minecraft:iron_ingot", 6, 1)
    moved_in_run(rc, (2, 100, 0))
    source_before = iron(rc, (2, 100, -1))
    rc.cmd("setblock 3 100 1 minecraft:air")
    no_inventory = moved_in_run(rc, (2, 100, 0))
    source_after = iron(rc, (2, 100, -1))
    rc.cmd("setblock 3 100 1 minecraft:barrel")
    with_inventory = moved_in_run(rc, (2, 100, 0))
    source_final = iron(rc, (2, 100, -1))
    check("Cache: romper o colocar el inventario vecino reacciona en el ciclo siguiente",
          no_inventory == 0 and source_after == source_before
          and with_inventory == 1 and source_final < source_after,
          f"sin_inventario={no_inventory} con_inventario={with_inventory} "
          f"fuente={source_before}->{source_after}->{source_final}")


def test_loop_branches(rc, check):
    clean(rc)
    src = (1, 100, 0)
    a = (2, 100, 0)
    b = (3, 100, 0)
    c = (3, 100, 1)
    d = (2, 100, 1)
    dest_b = (3, 100, -1)
    dest_c = (4, 100, 1)
    dest_d = (2, 100, 2)
    for p, block in ((src, "minecraft:barrel"), (dest_b, "minecraft:barrel"),
                     (dest_c, "minecraft:barrel"), (dest_d, "minecraft:barrel"),
                     (a, "linepipes:line_pipe"), (b, "linepipes:line_pipe"),
                     (c, "linepipes:line_pipe"), (d, "linepipes:line_pipe")):
        rc.cmd(f"setblock {pos(p)} {block}")
    # Bucle dirigido A -> B -> C -> D -> A, con ramas de salida en B, C y D.
    rc.cmd(f"linepipes arrow {pos(a)} west in")
    rc.cmd(f"linepipes arrow {pos(a)} east out")
    rc.cmd(f"linepipes arrow {pos(a)} south in")
    rc.cmd(f"linepipes arrow {pos(b)} west in")
    rc.cmd(f"linepipes arrow {pos(b)} south out")
    rc.cmd(f"linepipes arrow {pos(b)} north out")
    rc.cmd(f"linepipes arrow {pos(c)} north in")
    rc.cmd(f"linepipes arrow {pos(c)} west out")
    rc.cmd(f"linepipes arrow {pos(c)} east out")
    rc.cmd(f"linepipes arrow {pos(d)} east in")
    rc.cmd(f"linepipes arrow {pos(d)} north out")
    rc.cmd(f"linepipes arrow {pos(d)} south out")
    rc.cmd(f"linepipes port {pos(a)} west install")
    rc.cmd(f"linepipes port {pos(b)} north install")
    rc.cmd(f"linepipes port {pos(c)} east install")
    rc.cmd(f"linepipes port {pos(d)} south install")
    rc.cmd(f"linepipes port {pos(b)} north insert whitelist")
    rc.cmd(f"linepipes port {pos(b)} north insert add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(c)} east insert whitelist")
    rc.cmd(f"linepipes port {pos(c)} east insert add minecraft:copper_ingot")
    rc.cmd(f"linepipes order {pos(b)} north 0")
    rc.cmd(f"linepipes order {pos(c)} east 0")
    rc.cmd(f"linepipes order {pos(d)} south 9")
    time.sleep(0.15)
    ok_info, _ = info_has(rc, a, "Red de 4 tubos, controlador en 2, 100, 0")
    fill(rc, src, "minecraft:iron_ingot", 4, 1, 0)
    fill(rc, src, "minecraft:copper_ingot", 4, 1, 1)
    moves = 0
    for _ in range(14):
        moves += moved_in_run(rc, a)
    got_b = count_items(rc, dest_b)
    got_c = count_items(rc, dest_c)
    got_d = count_items(rc, dest_d)
    got_src = count_items(rc, src)
    # El despacho natural del servidor puede adelantar parte del trabajo antes
    # de los ciclos forzados; el inventario final demuestra que salieron los 8.
    ok = (ok_info and got_b == {"minecraft:iron_ingot": 4}
          and got_c == {"minecraft:copper_ingot": 4} and got_d == {}
          and got_src == {} and moves >= 0)
    check("Bucle y ramas: el hierro va a B y el cobre cruza el bucle hasta C sin perdidas",
          ok, f"info={ok_info} movidos={moves} fuente={got_src} B={got_b} C={got_c} D={got_d}")


def test_cursor_rotation(rc, check):
    clean(rc)
    pipe = (1, 100, 0)
    dest = (2, 100, 0)
    sources = [(1, 100, -1), (1, 100, 1), (0, 100, 0)]
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(dest)} minecraft:barrel")
    for src in sources:
        rc.cmd(f"setblock {pos(src)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(pipe)} north in")
    rc.cmd(f"linepipes arrow {pos(pipe)} south in")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    for face in ("north", "south", "west", "east"):
        rc.cmd(f"linepipes port {pos(pipe)} {face} install")
    for src in sources:
        fill(rc, src, "minecraft:iron_ingot", 1, 1)
    for _ in range(5):
        moved_in_run(rc, pipe)
    got_dest = iron(rc, dest)
    got_sources = [iron(rc, src) for src in sources]
    for _ in range(20):
        moved_in_run(rc, pipe)
    body = rc.cmd(f"data get block {pos(pipe)} Cursor")
    match = re.search(r"(\d+)\s*$", body.strip())
    cursor = int(match.group(1)) if match else -1
    check("Cursor de fuentes: rota 0..fuentes-1 sin reinicios arbitrarios a 1000",
          got_dest == 3 and got_sources == [0, 0, 0] and 0 <= cursor < 3,
          f"destino={got_dest} fuentes={got_sources} cursor={cursor} ({body})")


def test_unloaded_chunk(rc, check):
    x1, y1, z1, x2, y2, z2 = FAR
    # Tuberia larga x=1583..1620 en chunks 98..101. Solo el chunk 101 (x>=1616)
    # queda forceloaded; el chunk 98 (x<=1583) se descarga de verdad (esta a 3
    # chunks del forceloaded). P0 en 1583 es el controlador mientras esta cargado.
    rc.cmd("forceload add 1568 1600 1620 1600")
    rc.cmd(f"fill {x1} {y1} {z1} {x2} {y2} {z2} minecraft:air")
    rc.cmd("kill @e[type=minecraft:item,x=1601,y=100,z=1600,distance=..40]")
    p0 = (1583, 100, 1600)
    first_loaded = (1584, 100, 1600)
    p_first_ticking = (1600, 100, 1600)
    src_pipe = (1620, 100, 1600)
    dest_pipe = (1616, 100, 1600)
    src = (1620, 100, 1601)
    dest = (1616, 100, 1601)
    rc.cmd(f"setblock {pos(src)} minecraft:barrel")
    rc.cmd(f"setblock {pos(dest)} minecraft:barrel")
    for x in range(1583, 1621):
        rc.cmd(f"setblock {x} 100 1600 linepipes:line_pipe")
    # Flujo hacia el oeste: oeste out, este in en toda la linea.
    for x in range(1583, 1621):
        rc.cmd(f"linepipes arrow {x} 100 1600 west out")
        rc.cmd(f"linepipes arrow {x} 100 1600 east in")
    rc.cmd(f"linepipes arrow {pos(src_pipe)} south in")
    rc.cmd(f"linepipes arrow {pos(dest_pipe)} south out")
    rc.cmd(f"linepipes port {pos(src_pipe)} south install")
    rc.cmd(f"linepipes port {pos(dest_pipe)} south install")
    time.sleep(0.3)
    ok_before, _ = info_has(rc, src_pipe,
                            "Red de 38 tubos, controlador en 1583, 100, 1600")
    # Quitar el forceload de los chunks 98, 99 y 100; solo queda el 101 (x>=1616).
    # El chunk 98 (P0 en 1583) queda a 3 chunks y se descarga de verdad.
    rc.cmd("forceload remove 1568 1600 1615 1600")
    ok_after = False
    deadline = time.time() + 15
    while time.time() < deadline:
        ok_after, _ = info_has(rc, src_pipe,
                               "Red de 37 tubos, controlador en 1584, 100, 1600")
        if ok_after:
            break
        time.sleep(0.25)
    fill(rc, src, "minecraft:iron_ingot", 10, 1)
    # Ciclo manual y ciclo natural (el controlador efectivo carga con la parte cargada).
    before_dest = iron(rc, dest)
    manual = moved_in_run(rc, src_pipe)
    after_manual = iron(rc, dest)
    time.sleep(2.0)
    after_natural = iron(rc, dest)
    # Recargar el chunk 98 (y los intermedios): P0 vuelve a ser el controlador.
    rc.cmd("forceload add 1568 1600 1615 1600")
    ok_reload = False
    deadline = time.time() + 15
    while time.time() < deadline:
        ok_reload, _ = info_has(rc, src_pipe,
                                "Red de 38 tubos, controlador en 1583, 100, 1600")
        if ok_reload:
            break
        time.sleep(0.25)
    before_third = iron(rc, dest)
    third = moved_in_run(rc, src_pipe)
    final_dest = iron(rc, dest)
    # Limpieza de la zona lejana.
    rc.cmd("forceload remove 1568 1600 1620 1600")
    rc.cmd(f"fill {x1} {y1} {z1} {x2} {y2} {z2} minecraft:air")
    rc.cmd("kill @e[type=minecraft:item,x=1601,y=100,z=1600,distance=..40]")
    check("Chunks descargados: sin el controlador cargado, la parte cargada sigue despachando",
          ok_before and ok_after and manual == 1 and after_manual > before_dest
          and after_natural > after_manual,
          f"antes={ok_before} despues={ok_after} manual={manual} "
          f"destino={before_dest}->{after_manual}->{after_natural}")
    check("Chunks descargados: al recargar el chunk, el controlador vuelve y la red sigue",
          ok_reload and third == 1 and final_dest > before_third,
          f"recargado={ok_reload} movido={third} destino={before_third}->{final_dest}")
    _ = (p0, first_loaded, p_first_ticking)


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    rc.cmd("forceload add -2 -2 10 8")
    try:
        test_distance_from_source(rc, check)
        test_cache_invalidation(rc, check)
        test_loop_branches(rc, check)
        test_cursor_rotation(rc, check)
        test_unloaded_chunk(rc, check)
    finally:
        rc.cmd(ARENA_CLEAR)
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN v0.4.1 ===")
    failed = 0
    for name, ok, note in results:
        print(f"[{'OK' if ok else 'FALLO'}] {name}" + (f" {note}" if note and not ok else ""))
        if not ok:
            print(f"    detalle: {note}")
        failed += 0 if ok else 1
    print(f"Total: {len(results) - failed} OK, {failed} fallidas")
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
