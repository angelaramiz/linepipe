"""Pruebas nuevas H7-F5: formas compuestas en direcciones reales y hit-test completo.

Cubre:
  1. Estatico: PipeBlock indexa parts[1 + Direction.X.ordinal()] (no parts[1..6]
     secuenciales); LiquidPipeBlock.bundleParts indexa por Direction.ordinal();
     getShape/getCollisionShape de ambos unen la base y los puertos; use() de
     PipeBlock/WirelessPipeBlock/LiquidPipeBlock y las heuristicas
     installedPortFor/inventoryFaceFor/fluidFaceFor consultan PipeHitTest cuando
     hay parte apuntada.
  2. Servidor: para cada grosor (items 1x-8x y Ender, liquidos 1x-16x) y cada
     una de las 6 direcciones, con un unico brazo conectado en esa direccion:
       - la forma de seleccion y colision coinciden y contienen la caja del
         nucleo y SOLO el brazo de esa direccion (muestra dentro del brazo
         correcto si, muestras de las otras 5 direcciones no);
       - hit-test /linepipes hit en la muestra del brazo devuelve ARM <dir>;
         en el centro del nucleo devuelve CORE con la cara pulsada.
  3. Con todos los brazos y puertos: seleccion == colision, incluye las cajas de
     brazo y de puerto; hit-test devuelve ARM/PORT/CORE.
  4. Bot mineflayer: tuberia con 6 brazos conectados; clic con llave sobre cada
     cara/brazo gira solo la flecha de ese brazo; Shift+llave sobre cada brazo
     desconecta esa cara y la opuesta del vecino; Shift+llave sobre la misma cara
     del nucleo (sin brazo) las reconecta. Demuestra que se puede configurar,
     conectar y desconectar apuntando a cualquier brazo.

Uso: python tools/test_h7f5.py
Requiere el servidor Forge encendido con RCON en 127.0.0.1:25575 y password
prueba123, y node + tools/bot/node_modules/mineflayer.
"""

import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon
from test_v050 import PortBot, bot_available, bot_reset, clean, pos, BOT_NAME

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
BOX_RE = re.compile(r"\[(-?[0-9.]+),(-?[0-9.]+),(-?[0-9.]+)\.\.(-?[0-9.]+),(-?[0-9.]+),(-?[0-9.]+)\]")
DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)
DIRS = ("DOWN", "UP", "NORTH", "SOUTH", "WEST", "EAST")
VEC = {"DOWN": (0, -1, 0), "UP": (0, 1, 0), "NORTH": (0, 0, -1),
       "SOUTH": (0, 0, 1), "WEST": (-1, 0, 0), "EAST": (1, 0, 0)}
ARROW_PROP = {"DOWN": "down_arrow", "UP": "up_arrow", "NORTH": "north_arrow",
              "SOUTH": "south_arrow", "WEST": "west_arrow", "EAST": "east_arrow"}
FACE_DIR = {"DOWN": 0, "UP": 1, "NORTH": 2, "SOUTH": 3, "WEST": 4, "EAST": 5}

ITEM_CASES = (
    ("linepipes:line_pipe", 5.45, 10.55, False),
    ("linepipes:line_pipe_2x", 4.40, 11.60, False),
    ("linepipes:line_pipe_4x", 3.20, 12.80, False),
    ("linepipes:line_pipe_8x", 1.70, 14.30, False),
    ("linepipes:wireless_line_pipe_t2", 5.45, 10.55, False),
)
LIQUID_CASES = (
    ("linepipes:liquid_line_pipe", 5.45, 10.55, False),
    ("linepipes:liquid_line_pipe_2x", 4.40, 11.60, False),
    ("linepipes:liquid_line_pipe_4x", 3.20, 12.80, False),
    ("linepipes:liquid_line_pipe_8x", 1.70, 14.30, False),
)


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    return command_ok(rc, f"execute if block {pos(p)} linepipes:{block}{suffix}")


def parse_shape(line):
    parts = line.split("|")
    forma = parts[0].split("Forma:", 1)[1].strip()
    colision = parts[1].split("Colision:", 1)[1].strip()
    puertos = int(re.search(r"Puertos:\s*(\d+)", line).group(1))
    dynamic = "dynamicShape: true" in line
    return parse_boxes(forma), parse_boxes(colision), puertos, dynamic


def parse_boxes(text):
    return [tuple(float(v) for v in m.groups()) for m in BOX_RE.finditer(text)]


def contains(boxes, x, y, z):
    return any(b[0] - 1e-4 <= x <= b[3] + 1e-4 and b[1] - 1e-4 <= y <= b[4] + 1e-4
               and b[2] - 1e-4 <= z <= b[5] + 1e-4 for b in boxes)


def bundle_dims(block_id):
    if block_id.endswith("_2x"):
        cols, rows = 2, 1
    elif block_id.endswith("_4x"):
        cols, rows = 2, 2
    elif block_id.endswith("_8x"):
        cols, rows = 3, 2
    else:
        cols, rows = 3, 3
    wx = cols * 4.2 + (cols - 1) * 1.0
    hy = rows * 4.2 + (rows - 1) * 1.0
    return (8 - wx / 2, 8 + wx / 2, 8 - hy / 2, 8 + hy / 2,
            8 - wx / 2, 8 + wx / 2, 8 - hy / 2, 8 + hy / 2)


def arm_sample(direction, low, high, bundle, block_id):
    if not bundle:
        along = (high + 16.0) / 2.0 if direction in ("UP", "SOUTH", "EAST") else low / 2.0
        d = {"UP": (8, along, 8), "DOWN": (8, along, 8),
             "SOUTH": (8, 8, along), "NORTH": (8, 8, along),
             "EAST": (along, 8, 8), "WEST": (along, 8, 8)}[direction]
        return tuple(v / 16.0 for v in d)
    x0, x1, y0, y1, z0, z1, bz0, bz1 = bundle_dims(block_id)
    d = {
        "DOWN": (8, y0 / 2.0, 8), "UP": (8, (y1 + 16.0) / 2.0, 8),
        "NORTH": (8, 8, z0 / 2.0), "SOUTH": (8, 8, (z1 + 16.0) / 2.0),
        "WEST": (x0 / 2.0, 8, 8), "EAST": ((x1 + 16.0) / 2.0, 8, 8),
    }[direction]
    return tuple(v / 16.0 for v in d)


def test_static(check):
    pipe = read("PipeBlock.java")
    liquid = read("LiquidPipeBlock.java")
    wireless = read("WirelessPipeBlock.java")
    hit = read("PipeHitTest.java")
    wrench = read("PipeWrenchItem.java")
    problems = []
    for direction in DIRS:
        needle = f"parts[1 + Direction.{direction}.ordinal()]"
        if needle not in pipe:
            problems.append(f"PipeBlock sin {needle}")
    if re.search(r"parts\[[1-6]\]\s*=", pipe):
        problems.append("PipeBlock conserva asignacion secuencial parts[1..6]")
    if "1 + Direction.NORTH.ordinal()" not in liquid or "bundleParts" not in liquid:
        problems.append("LiquidPipeBlock no indexa brazos por Direction.ordinal")
    for name, src in (("PipeBlock", pipe), ("LiquidPipeBlock", liquid)):
        if "PipePortShapes.withPorts(" not in src or "getCollisionShape" not in src:
            problems.append(f"{name} sin forma compuesta con puertos")
        if "PipeHitTest.test(" not in src:
            problems.append(f"{name} sin PipeHitTest en use()")
    if "PipeHitTest.test(" not in wireless:
        problems.append("WirelessPipeBlock.use sin PipeHitTest")
    for needle in ("coreBox(PipeThickness", "armBox(Direction",
                   "PipePortShapes.contains", "testLocal"):
        if needle not in hit:
            problems.append(f"PipeHitTest sin {needle}")
    for needle in ("PipeHitTest.test(state, level, pos, hit, clickedFace)",
                   "PipeHitTest.test(state, level, pos, hit, face)"):
        if needle not in pipe and needle not in wrench:
            problems.append(f"falta {needle}")
    if "PipeHitTest.test(state, level, pos, hit, face)" not in liquid:
        problems.append("LiquidPipeBlock sin hit-test en heuristicas")
    if "PipeHitTest.test(" not in pipe or "inventoryFaceFor" not in pipe:
        problems.append("PipeBlock.inventoryFaceFor/installedPortFor sin hit-test")
    check("H7-F5 estatico: PipeBlock indexa parts[1+Direction.ordinal] (sin bug secuencial), LiquidPipeBlock por ordinal, formas compuestas nucleo+brazos+puertos en seleccion y colision, y hit-test usado en use()/heuristicas de items, Ender y liquidos",
          not problems, "; ".join(problems[:8]))


def shape_iteration(rc, center, block_id, direction, low, high, bundle):
    cx, cy, cz = center
    rc.cmd(f"fill {cx - 1} {cy - 1} {cz - 1} {cx + 1} {cy + 1} {cz + 1} minecraft:air")
    rc.cmd(f"setblock {pos(center)} {block_id}")
    vx, vy, vz = VEC[direction]
    neighbor = (cx + vx, cy + vy, cz + vz)
    rc.cmd(f"setblock {pos(neighbor)} {block_id}")
    time.sleep(0.05)
    line = rc.cmd(f"linepipes shape {pos(center)}")
    shape, col, ports, dynamic = parse_shape(line)
    sample = arm_sample(direction, low, high, bundle, block_id)
    core = (0.5, 0.5, 0.5)
    if shape != col:
        return False, f"{block_id}/{direction}: seleccion != colision"
    if ports != 0 or not dynamic:
        return False, f"{block_id}/{direction}: ports={ports} dynamic={dynamic}"
    if not contains(shape, *core):
        return False, f"{block_id}/{direction}: falta nucleo"
    if not contains(shape, *sample):
        return False, f"{block_id}/{direction}: falta brazo en su direccion {sample}"
    for other in DIRS:
        if other == direction:
            continue
        other_sample = arm_sample(other, low, high, bundle, block_id)
        if contains(shape, *other_sample):
            return False, f"{block_id}/{direction}: contiene brazo {other} (bug de direccion)"
    # Hit-test en el brazo y en el nucleo.
    ax, ay, az = cx + sample[0], cy + sample[1], cz + sample[2]
    hit_arm = rc.cmd(f"linepipes hit {cx} {cy} {cz} {ax} {ay} {az} {direction.lower()}")
    if f"Hit: ARM {direction.lower()}" not in hit_arm:
        return False, f"{block_id}/{direction}: hit brazo={hit_arm!r}"
    hit_core = rc.cmd(f"linepipes hit {cx} {cy} {cz} {cx + 0.5} {cy + 0.5} {cz + 0.5} {direction.lower()}")
    if f"Hit: CORE {direction.lower()}" not in hit_core:
        return False, f"{block_id}/{direction}: hit nucleo={hit_core!r}"
    return True, ""


def test_all_directions_all_thicknesses(rc, check):
    center = (20, 120, 20)
    rc.cmd("forceload add 0 0 112 48")
    problems = []
    total = 0
    for block_id, low, high, bundle in ITEM_CASES + LIQUID_CASES:
        for direction in DIRS:
            ok, note = shape_iteration(rc, center, block_id, direction, low, high, bundle)
            total += 1
            if not ok:
                problems.append(note)
                if len(problems) >= 6:
                    break
        if len(problems) >= 6:
            break
    # H8-F9: 16x de liquidos es cubo completo 0..16 en las 6 direcciones; el
    # hit-test en el cubo devuelve CORE (no hay brazo visual diferenciado).
    rc.cmd(f"fill {center[0] - 2} {center[1] - 2} {center[2] - 2} {center[0] + 2} {center[1] + 2} {center[2] + 2} minecraft:air")
    rc.cmd(f"setblock {pos(center)} linepipes:liquid_line_pipe_16x")
    shape16, col16, ports16, dyn16 = parse_shape(rc.cmd(f"linepipes shape {pos(center)}"))
    cube_ok = (shape16 == col16 and ports16 == 0 and dyn16
               and min(b[0] for b in shape16) == 0.0 and max(b[3] for b in shape16) == 1.0
               and min(b[1] for b in shape16) == 0.0 and max(b[4] for b in shape16) == 1.0
               and min(b[2] for b in shape16) == 0.0 and max(b[5] for b in shape16) == 1.0)
    hit16 = rc.cmd(f"linepipes hit {center[0]} {center[1]} {center[2]} {center[0] + 0.5} {center[1] + 0.5} {center[2] + 0.5} east")
    cube_ok = cube_ok and "Hit: CORE east" in hit16
    if not cube_ok:
        problems.append(f"liquid_line_pipe_16x cubo completo/hit CORE fallo: shape={shape16} hit={hit16!r}")
    rc.cmd(f"fill {center[0] - 1} {center[1] - 1} {center[2] - 1} {center[0] + 1} {center[1] + 1} {center[2] + 1} minecraft:air")
    check(f"H7-F5 items 1x-8x, Ender y liquidos 1x-16x x 6 direcciones ({total} combinaciones + 16x cubo): seleccion == colision, solo el brazo de la direccion conectada aparece en su caja real, nucleo presente y hit-test devuelve ARM <dir> en el brazo y CORE <cara> en el centro",
          not problems, "; ".join(problems[:6]))


def test_composite_with_ports(rc, check):
    center = (30, 120, 20)
    rc.cmd(f"fill {center[0] - 1} {center[1] - 1} {center[2] - 1} {center[0] + 1} {center[1] + 1} {center[2] + 1} minecraft:air")
    rc.cmd(f"setblock {pos(center)} linepipes:line_pipe")
    # Brazos conectados en las 6 caras (vecinos tuberia) no dejan instalar puertos;
    # se comprueba la forma con 6 brazos en su direccion real y hit ARM.
    ok_arms = True
    for direction in DIRS:
        vx, vy, vz = VEC[direction]
        rc.cmd(f"setblock {center[0] + vx} {center[1] + vy} {center[2] + vz} linepipes:line_pipe")
    time.sleep(0.15)
    shape, col, ports, _ = parse_shape(rc.cmd(f"linepipes shape {pos(center)}"))
    ok_arms = shape == col and ports == 0
    for direction in DIRS:
        sample = arm_sample(direction, 5.45, 10.55, False, "linepipes:line_pipe")
        ax, ay, az = center[0] + sample[0], center[1] + sample[1], center[2] + sample[2]
        hit = rc.cmd(f"linepipes hit {center[0]} {center[1]} {center[2]} {ax} {ay} {az} {direction.lower()}")
        ok_arms = ok_arms and contains(shape, *sample) and f"Hit: ARM {direction.lower()}" in hit
    # Forma compuesta con puertos: barriles en las 6 caras y puertos en las 6 caras.
    rc.cmd(f"fill {center[0] - 1} {center[1] - 1} {center[2] - 1} {center[0] + 1} {center[1] + 1} {center[2] + 1} minecraft:air")
    for direction in DIRS:
        vx, vy, vz = VEC[direction]
        rc.cmd(f"setblock {center[0] + vx} {center[1] + vy} {center[2] + vz} minecraft:barrel")
    rc.cmd(f"setblock {pos(center)} linepipes:line_pipe")
    for direction in DIRS:
        rc.cmd(f"linepipes port {pos(center)} {direction.lower()} install")
    time.sleep(0.2)
    shape2, col2, ports2, _ = parse_shape(rc.cmd(f"linepipes shape {pos(center)}"))
    ok_ports = shape2 == col2 and ports2 == 63
    for direction in DIRS:
        arm = arm_sample(direction, 5.45, 10.55, False, "linepipes:line_pipe")
        ok_arms = ok_arms and contains(shape2, *arm)
        # Punto del puerto: eje del puerto cerca del borde exterior, eje perpendicular
        # en el borde visible escalado (5.2/16) y centro en el otro.
        if direction in ("EAST", "WEST"):
            px, py, pz = (15 / 16 if direction == "EAST" else 1 / 16), 5.2 / 16, 0.5
        elif direction in ("NORTH", "SOUTH"):
            px, py, pz = 5.2 / 16, 0.5, (1 / 16 if direction == "NORTH" else 15 / 16)
        elif direction == "UP":
            px, py, pz = 0.5, 15 / 16, 5.2 / 16
        else:
            px, py, pz = 0.5, 1 / 16, 5.2 / 16
        ok_ports = ok_ports and contains(shape2, px, py, pz)
        hit_port = rc.cmd(f"linepipes hit {center[0]} {center[1]} {center[2]} {center[0] + px} {center[1] + py} {center[2] + pz} {direction.lower()}")
        ok_ports = ok_ports and f"Hit: PORT {direction.lower()}" in hit_port
    rc.cmd(f"fill {center[0] - 1} {center[1] - 1} {center[2] - 1} {center[0] + 1} {center[1] + 1} {center[2] + 1} minecraft:air")
    check("H7-F5 compuestas: con 6 brazos reales la seleccion == colision y cada brazo se apunta como ARM; con 6 puertos+brazos la forma incluye las cajas de ambos y hit-test devuelve PORT en cada direccion",
          ok_arms and ok_ports, f"arms={ok_arms} ports={ok_ports}")


def test_bot_every_arm(rc, bot, check):
    clean(rc)
    center = (4, 100, 0)
    rc.cmd(f"fill {center[0] - 1} {center[1] - 1} {center[2] - 1} {center[0] + 1} {center[1] + 1} {center[2] + 1} minecraft:air")
    for direction in DIRS:
        vx, vy, vz = VEC[direction]
        rc.cmd(f"setblock {center[0] + vx} {center[1] + vy} {center[2] + vz} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(center)} linepipes:line_pipe")
    time.sleep(0.25)
    connected = all(block_is(rc, center, "line_pipe", f"{d.lower()}=true") for d in DIRS)
    bot_reset(rc, bot, x=6.5, z=0.5)
    rc.cmd(f"item replace entity {BOT_NAME} container.8 with linepipes:pipe_wrench 1")
    time.sleep(0.2)
    bot.cmd("HAND 8")
    arrows = {d: "out" for d in DIRS}
    problems = []
    for direction in DIRS:
        face = FACE_DIR[direction]
        bot.cmd(f"USE {pos(center)} {face}")
        time.sleep(0.2)
        arrows[direction] = "in"
        prop = "[" + ",".join(f"{ARROW_PROP[d]}=in" if d == direction else f"{ARROW_PROP[d]}={arrows[d]}" for d in DIRS) + "]"
        if not block_is(rc, center, "line_pipe", prop.strip("[]")):
            problems.append(f"girar {direction}: estado inesperado")
        # Shift + llave sobre ese brazo: desconecta centro y vecino opuesto.
        bot.cmd(f"REMOVE {pos(center)} {face}")
        time.sleep(0.2)
        vx, vy, vz = VEC[direction]
        neighbor = (center[0] + vx, center[1] + vy, center[2] + vz)
        opposite = DIRS[(DIRS.index(direction) + (1 if DIRS.index(direction) % 2 == 0 else -1))]
        # opuesto exacto segun VEC
        opp = {"DOWN": "UP", "UP": "DOWN", "NORTH": "SOUTH", "SOUTH": "NORTH",
               "WEST": "EAST", "EAST": "WEST"}[direction]
        cut = (block_is(rc, center, "line_pipe", f"{direction.lower()}=false")
               and block_is(rc, neighbor, "line_pipe", f"{opp.lower()}=false"))
        # Shift + llave sobre la misma cara del nucleo (sin brazo) reconecta.
        bot.cmd(f"REMOVE {pos(center)} {face}")
        time.sleep(0.2)
        back = (block_is(rc, center, "line_pipe", f"{direction.lower()}=true")
                and block_is(rc, neighbor, "line_pipe", f"{opp.lower()}=true"))
        if not (cut and back):
            problems.append(f"{direction}: cut={cut} back={back}")
    check("H7-F5 bot mineflayer: tuberia con 6 brazos; clic con llave sobre cada cara gira solo la flecha de ese brazo; Shift+llave sobre cada brazo desconecta esa cara y la opuesta del vecino; Shift+llave sobre la misma cara del nucleo (sin brazo) reconecta ambas",
          connected and not problems, f"connected={connected} " + "; ".join(problems[:4]))


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static(check)
    rc = Rcon()
    try:
        test_all_directions_all_thicknesses(rc, check)
        test_composite_with_ports(rc, check)
        rc.cmd("forceload add -2 -2 10 8")
        try:
            if bot_available():
                bot = PortBot()
                try:
                    test_bot_every_arm(rc, bot, check)
                finally:
                    bot.close()
            else:
                check("H7-F5 bot mineflayer: girar/desconectar/reconectar apuntando a cada uno de los 6 brazos", None,
                      "OMITIDA: falta node o mineflayer")
        finally:
            clean(rc)
            rc.cmd("forceload remove -2 -2 10 8")
    finally:
        rc.cmd("forceload add 0 0 112 48")
        rc.cmd("fill 0 119 0 112 122 32 minecraft:air")
        rc.sock.close()

    print("\n=== RESUMEN H7-F5 ===")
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
