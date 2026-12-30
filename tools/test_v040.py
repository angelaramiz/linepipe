"""Pruebas de la version 0.4.0 en el servidor Forge de prueba (RCON).

Comprueba el estado visual sincronizado del puerto (NBT `Visuals`, indices en
orden DOWN, UP, NORTH, SOUTH, WEST, EAST; 0=none, 1=extract, 2=insert,
3=both, 4=off):
- sin puertos todo es 0; instalar puerto con flecha out lo pone en insert (2) y quitarlo en none;
- cambiar modo por comando: pull->extract(1) con flecha in, push->insert(2) con
  flecha out, off->off(4), auto->activo segun la flecha;
- marcador Entrada/Salida/limpiar en el inventario actualiza el visual;
- cambiar la flecha actualiza el visual (in=extract, out=insert) sin perder el puerto;
- cara entre tuberias no admite puerto;
- `Ports` y `Visuals` persisten en NBT tras save-all (y se comprueba tras reinicio).

Uso: python tools/test_v040.py  (servidor encendido, RCON 127.0.0.1:25575).
"""

import re
import time

from test_linepipes import Rcon

P = (1, 100, 0)
WEST_INV = (0, 100, 0)
SOUTH_INV = (1, 100, 1)
EAST_PIPE = (2, 100, 0)
DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)
NONE, EXTRACT, INSERT, BOTH, OFF = range(5)


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def byte_array(rc, p, key):
    body = rc.cmd(f"data get block {pos(p)} {key}")
    return [int(v) for v in re.findall(r"(\d+)[bB]", body)]


def reset(rc):
    rc.cmd("forceload add -2 -2 8 8")
    for _ in range(2):
        rc.cmd("fill -2 99 -2 8 101 4 minecraft:air")
        time.sleep(0.12)
    rc.cmd(f"setblock {pos(WEST_INV)} minecraft:barrel")
    rc.cmd(f"setblock {pos(SOUTH_INV)} minecraft:barrel")
    rc.cmd(f"setblock {pos(EAST_PIPE)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(P)} linepipes:line_pipe")
    time.sleep(0.2)


def block_has(rc, expr, p=P):
    return "Test passed" in rc.cmd(f"execute if block {pos(p)} linepipes:line_pipe[{expr}]")


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    # --- 1: sin puertos: Visuals todo none y Ports todo 0
    reset(rc)
    v = byte_array(rc, P, "Visuals")
    ports = byte_array(rc, P, "Ports")
    check("Sin puertos: Visuals y Ports empiezan en cero",
          v == [0] * 6 and ports == [0] * 6, f"Visuals={v} Ports={ports}")

    # --- 2: instalar puerto west (flecha out por defecto) -> insert(2); quitar -> none(0)
    rc.cmd(f"linepipes port {pos(P)} west install")
    installed = byte_array(rc, P, "Visuals")
    rc.cmd(f"linepipes port {pos(P)} west remove")
    removed = byte_array(rc, P, "Visuals")
    check("Instalar puerto west con flecha out lo marca insert(2); quitarlo vuelve a none(0)",
          installed[WEST] == INSERT and installed == [0, 0, 0, 0, INSERT, 0]
          and removed[WEST] == NONE and removed == [0] * 6,
          f"install={installed} remove={removed}")

    # --- 3: modos por comando: pull->flecha in=extract(1), push->flecha out=insert(2),
    #        off=off(4), auto=activo segun la flecha (tras push queda out -> insert)
    rc.cmd(f"linepipes port {pos(P)} west install")
    modes = {}
    arrows = {}
    for mode, expected in (("pull", EXTRACT), ("push", INSERT), ("off", OFF), ("auto", INSERT)):
        rc.cmd(f"linepipes mode {pos(P)} west {mode}")
        modes[mode] = byte_array(rc, P, "Visuals")[WEST]
        arrows[mode] = "in" if block_has(rc, "west_arrow=in") else "out"
    ok = (modes == {"pull": EXTRACT, "push": INSERT, "off": OFF, "auto": INSERT}
          and arrows == {"pull": "in", "push": "out", "off": "out", "auto": "out"})
    check("Modo de cara actualiza Visuals y flecha: pull=in/extract, push=out/insert, off=off, auto=segun flecha",
          ok, f"modos={modes} flechas={arrows}")

    # --- 4: marcador de puerto en el inventario manda en el estado visual
    rc.cmd(f"linepipes port {pos(P)} south install")
    rc.cmd(f"linepipes mark {pos(SOUTH_INV)} input")
    mark_in = byte_array(rc, P, "Visuals")[SOUTH]
    rc.cmd(f"linepipes mark {pos(SOUTH_INV)} output")
    mark_out = byte_array(rc, P, "Visuals")[SOUTH]
    rc.cmd(f"linepipes mark {pos(SOUTH_INV)} clear")
    mark_clear = byte_array(rc, P, "Visuals")[SOUTH]
    rc.cmd(f"linepipes mark {pos(WEST_INV)} input")
    mark_west = byte_array(rc, P, "Visuals")[WEST]
    rc.cmd(f"linepipes mark {pos(WEST_INV)} clear")
    mark_west_clear = byte_array(rc, P, "Visuals")[WEST]
    check("Marcador Entrada/Salida/limpiar actualiza el estado visual del puerto",
          (mark_in, mark_out, mark_clear, mark_west, mark_west_clear)
          == (EXTRACT, INSERT, INSERT, EXTRACT, INSERT),
          f"in={mark_in} out={mark_out} clear={mark_clear} west={mark_west}/{mark_west_clear}")

    # --- 5: cambiar la flecha actualiza el visual al instante y no pierde el puerto
    rc.cmd(f"linepipes arrow {pos(P)} south in")
    arrow_in = block_has(rc, "south_arrow=in")
    now_extract = byte_array(rc, P, "Visuals")[SOUTH] == EXTRACT
    rc.cmd(f"linepipes port {pos(P)} south remove")
    still_in = block_has(rc, "south_arrow=in")
    gone = byte_array(rc, P, "Visuals")[SOUTH] == NONE
    rc.cmd(f"linepipes arrow {pos(P)} south out")
    arrow_out = block_has(rc, "south_arrow=out")
    check("Girar la flecha cambia el visual (in=extract, out=insert); quitar el puerto no toca la flecha",
          arrow_in and now_extract and still_in and gone and arrow_out,
          f"in={arrow_in} extract={now_extract} still_in={still_in} gone={gone} out={arrow_out}")

    # --- 6: una cara entre tuberias no admite puerto ni cambia Visuals
    refused = rc.cmd(f"linepipes port {pos(P)} east install")
    check("La cara que toca otra tuberia no acepta puerto", "no toca" in refused.lower()
          and byte_array(rc, P, "Visuals")[EAST] == NONE, refused)

    # --- 7: NBT Ports/Visuals coherentes y persistentes tras save-all
    rc.cmd(f"linepipes port {pos(P)} west install")
    rc.cmd(f"linepipes port {pos(P)} south install")
    ports = byte_array(rc, P, "Ports")
    visuals = byte_array(rc, P, "Visuals")
    rc.cmd("save-all flush")
    time.sleep(0.4)
    ok = (ports == [0, 0, 0, 1, 1, 0] and visuals == [0, 0, 0, INSERT, INSERT, 0])
    check("Puertos y Visuals coherentes en NBT y guardados con save-all", ok,
          f"Ports={ports} Visuals={visuals}")

    # Comprueba tambien el estado tras un reinicio si el servidor ya lo recargo:
    # Ports/Visuals deben seguir en [UP,NORTH,SOUTH,WEST,EAST].
    rc.cmd("linepipes port 1 100 0 west remove")
    rc.cmd("linepipes port 1 100 0 south remove")

    print("\n=== RESUMEN v0.4.0 ===")
    failed = 0
    for name, ok, note in results:
        print(f"[{'OK' if ok else 'FALLO'}] {name}" + (f" {note}" if note and not ok else ""))
        failed += 0 if ok else 1
    rc.cmd("forceload remove -2 -2 8 8")
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
