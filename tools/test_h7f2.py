"""Pruebas nuevas H7-F2: puerto con forma y colision propias + hit-test comun.

Cubre:
  1. Estatico: dynamicShape en LinePipes.pipeProperties; getShape y
     getCollisionShape en PipeBlock/LiquidPipeBlock unen las cajas de puertos via
     PipePortShapes; portMask y sincronizacion (refreshVisualState,
     getUpdateTag/getUpdatePacket) en ambas BlockEntity; PipePortShapes con las
     tablas COLLARS/BANDS escaladas perpendicularmente y cache LRU acotada;
     PipeHitTest con BlockHitResult y UseOnContext, partes CORE/ARM/PORT, y su
     uso en use() de PipeBlock, WirelessPipeBlock y LiquidPipeBlock.
  2. Servidor: tuberia 1x con puertos en las 6 caras (ítems y Ender): forma de
     seleccion == colision e incluye la caja visible de cada puerto; al quitar
     un puerto desaparece su caja; escalado perpendicular correcto en 2x/4x/8x
     (items y Ender) y en liquidos 1x..16x con tanques; sincronizacion de forma
     tras descargar/recargar chunk; hit-test /linepipes hit devuelve PORT en la
     caja del puerto, ARM en un brazo conectado y CORE con la cara pulsada.
     El comando /linepipes shape expone forma, colision, mascara y dynamicShape.

Uso: python tools/test_h7f2.py
Requiere el servidor Forge encendido con RCON en 127.0.0.1:25575 y password
prueba123.
"""

import math
import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
BOX_RE = re.compile(r"\[([-0-9.]+),([-0-9.]+),([-0-9.]+)\.\.([-0-9.]+),([-0-9.]+),([-0-9.]+)\]")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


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


def test_static(check):
    problems = []
    lp = read("LinePipes.java")
    if "pipeProperties" not in lp or lp.count(".dynamicShape()") < 4:
        problems.append("LinePipes.pipeProperties sin dynamicShape() en los 4 metales")
    pipe = read("PipeBlock.java")
    liquid = read("LiquidPipeBlock.java")
    for name, source in (("PipeBlock", pipe), ("LiquidPipeBlock", liquid)):
        if "getCollisionShape" not in source:
            problems.append(f"{name} sin getCollisionShape")
        if "PipePortShapes.withPorts(" not in source:
            problems.append(f"{name} sin PipePortShapes.withPorts")
        if "PipeHitTest.test(" not in source:
            problems.append(f"{name}.use sin PipeHitTest.test")
    wireless = read("WirelessPipeBlock.java")
    if "PipeHitTest.test(" not in wireless:
        problems.append("WirelessPipeBlock.use sin PipeHitTest.test")
    shapes = read("PipePortShapes.java")
    for needle in ("COLLARS.put(Direction.DOWN", "BANDS.put(Direction.DOWN",
                   "scaleBox", "CACHE_LIMIT = 512", "removeEldestEntry",
                   "Shapes.or(base, PORT_MASKS", "withPorts", "contains("):
        if needle not in shapes:
            problems.append(f"PipePortShapes sin {needle}")
    hit = read("PipeHitTest.java")
    for needle in ("enum Part", "CORE", "ARM", "PORT", "BlockHitResult", "UseOnContext",
                   "testLocal", "armBox", "coreBox", "PipePortShapes.contains"):
        if needle not in hit:
            problems.append(f"PipeHitTest sin {needle}")
    pe = read("PipeBlockEntity.java")
    if "public int portMask()" not in pe or "refreshVisualState" not in pe:
        problems.append("PipeBlockEntity sin portMask/refreshVisualState")
    le = read("LiquidPipeBlockEntity.java")
    for needle in ("public int portMask()", "refreshVisualState()", "getUpdateTag()",
                   "getUpdatePacket()", "ClientboundBlockEntityDataPacket.create(this)",
                   "refreshVisualState();"):
        if needle not in le:
            problems.append(f"LiquidPipeBlockEntity sin {needle}")
    # Tabla de cajas de puerto identica a COLLARS/BANDS del renderizador (6 caras).
    for needle in ("5.15F, 0F, 5.15F", "10.85F, 2.5F, 10.85F",
                   "4.85F, 13.1F, 4.85F", "11.15F, 14.9F, 11.15F"):
        if needle not in shapes:
            problems.append(f"PipePortShapes no replica caja {needle}")
    check("H7-F2 estatico: dynamicShape, getShape/getCollisionShape con PipePortShapes en items/Ender/liquidos, portMask y sincronizacion en ambas BlockEntity, cache LRU 512 y PipeHitTest (BlockHitResult + UseOnContext) usado en use()",
          not problems, "; ".join(problems[:8]))


def setup_arena(rc):
    rc.cmd("forceload add 0 0 112 48")
    clear_fill(rc, "fill 0 119 0 112 122 32 minecraft:air")
    time.sleep(0.15)


def clear_fill(rc, command):
    # H8-F6: romper una tuberia con puertos deja loose_attachment; dos pasadas
    # evitan que la tuberia nueva lo adopte y herede puertos.
    for _ in range(2):
        rc.cmd(command)
        time.sleep(0.15)


def shape_at(rc, p):
    return parse_shape(rc.cmd(f"linepipes shape {pos(p)}"))


def test_six_faces_items_and_ender(rc, check):
    setup_arena(rc)
    center = (10, 120, 12)
    dirs = {"north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0),
            "east": (1, 0, 0), "down": (0, -1, 0), "up": (0, 1, 0)}
    problems = []
    for block in ("linepipes:line_pipe", "linepipes:wireless_line_pipe_t3"):
        clear_fill(rc, "fill 8 118 10 12 122 14 minecraft:air")
        for dx, dy, dz in dirs.values():
            rc.cmd(f"setblock {center[0] + dx} {center[1] + dy} {center[2] + dz} minecraft:barrel")
        rc.cmd(f"setblock {pos(center)} {block}")
        time.sleep(0.15)
        base_shape, base_col, base_ports, dynamic = shape_at(rc, center)
        if base_ports != 0 or not dynamic:
            problems.append(f"{block}: base ports={base_ports} dynamic={dynamic}")
            continue
        for face in dirs:
            rc.cmd(f"linepipes port {pos(center)} {face} install")
        time.sleep(0.2)
        shape, col, ports, dynamic = shape_at(rc, center)
        if ports != 63:
            problems.append(f"{block}: puertos={ports} (esperado 63)")
            continue
        if shape != col:
            problems.append(f"{block}: seleccion != colision")
        for face in dirs:
            if face in ("east", "west"):
                xx = 15 / 16 if face == "east" else 1 / 16
                point = (xx, 5.2 / 16, 8 / 16)
            elif face in ("north", "south"):
                zz = 1 / 16 if face == "north" else 15 / 16
                point = (5.2 / 16, 8 / 16, zz)
            elif face == "up":
                point = (8 / 16, 15 / 16, 5.2 / 16)
            else:
                point = (8 / 16, 1 / 16, 5.2 / 16)
            if not contains(shape, *point):
                problems.append(f"{block}: puerto {face} ausente en forma")
            if contains(base_shape, *point):
                problems.append(f"{block}: la forma base ya contenia el punto del puerto {face}")
        rc.cmd(f"linepipes port {pos(center)} east remove")
        time.sleep(0.15)
        shape2, col2, ports2, _ = shape_at(rc, center)
        east_point = (15 / 16, 5.2 / 16, 8 / 16)
        if ports2 != 63 - (1 << 5) or shape2 != col2 or contains(shape2, *east_point):
            problems.append(f"{block}: quitar east ports={ports2} contiene={contains(shape2, *east_point)}")
        rc.cmd(f"linepipes port {pos(center)} east install")
        time.sleep(0.1)
    check("H7-F2 6 caras (items y Ender): con puertos en las 6 caras la seleccion coincide con la colision e incluye la caja visible de cada puerto; al quitar east desaparece su caja; dynamicShape activo y puertos 6 bits",
          not problems, "; ".join(problems[:6]))


def test_thickness_scaling_items(rc, check):
    setup_arena(rc)
    center = (20, 120, 12)
    detail = []
    ok = True
    for block, factor in (("linepipes:line_pipe", 1.0), ("linepipes:line_pipe_2x", 1.4118),
                          ("linepipes:line_pipe_4x", 1.8824), ("linepipes:line_pipe_8x", 2.4706),
                          ("linepipes:wireless_line_pipe_t2", 1.0)):
        clear_fill(rc, f"fill {center[0] - 1} {center[1] - 1} {center[2] - 1} {center[0] + 1} {center[1] + 1} {center[2] + 1} minecraft:air")
        rc.cmd(f"setblock {center[0] + 1} {center[1]} {center[2]} minecraft:barrel")
        rc.cmd(f"setblock {pos(center)} {block}")
        time.sleep(0.12)
        base_shape, _, _, _ = shape_at(rc, center)
        rc.cmd(f"linepipes port {pos(center)} east install")
        time.sleep(0.12)
        shape, col, ports, _ = shape_at(rc, center)
        # Punto dentro del collar escalado y fuera del brazo (min perpendicular = 8-(8-5.15)*factor).
        y_px = 8.0 - 2.85 * factor + 0.05
        point = (15 / 16, y_px / 16, 8 / 16)
        if ports != (1 << 5) or shape != col or not contains(shape, *point) or contains(base_shape, *point):
            ok = False
            detail.append(f"{block}: ports={ports} eq={shape == col} in={contains(shape, *point)} base={contains(base_shape, *point)} y={y_px:.3f}")
    check("H7-F2 escalado perpendicular (items 1x/2x/4x/8x y Ender): la caja del puerto crece con scalePerpendicular (factor de grosor) y queda en seleccion y colision",
          ok, "; ".join(detail))


def test_liquid_shapes(rc, check):
    setup_arena(rc)
    center = (30, 120, 12)
    detail = []
    ok = True
    cases = (("linepipes:liquid_line_pipe", 1.0, 5.45, 10.55),
             ("linepipes:liquid_line_pipe_2x", 1.4118, 4.40, 11.60),
             ("linepipes:liquid_line_pipe_4x", 1.8824, 3.20, 12.80),
             ("linepipes:liquid_line_pipe_8x", 2.4706, 1.70, 14.30),
             ("linepipes:liquid_line_pipe_16x", 2.7451, 1.00, 15.00))
    for block, factor, low, high in cases:
        clear_fill(rc, f"fill {center[0] - 1} {center[1] - 1} {center[2] - 1} {center[0] + 1} {center[1] + 1} {center[2] + 1} minecraft:air")
        rc.cmd(f"setblock {center[0] + 1} {center[1]} {center[2]} linepipes:test_tank")
        rc.cmd(f"setblock {pos(center)} {block}")
        time.sleep(0.15)
        base_shape, _, _, _ = shape_at(rc, center)
        r = rc.cmd(f"linepipes port {pos(center)} east install")
        time.sleep(0.15)
        shape, col, ports, _ = shape_at(rc, center)
        # Punto dentro del collar escalado; para liquidos 2x+ el brazo es la carcasa (min low-b).
        collar_min = 8.0 - (8.0 - 5.15) * factor
        # El brazo east perpendicular min es low (1x) o low (bundle y/x0: 2x/4x/8x 3.3/5.9, 16x 0.7). Usamos un punto
        # dentro del collar y fuera de la carcasa: collar_min + 0.02 si queda por debajo del min del brazo.
        arm_min = 5.45 if factor == 1.0 else (1.0 - 0.02 if block.endswith("16x") else
                                              (0.7 - 0.02 if block.endswith("16x") else
                                               (3.3 - 0.02 if block.endswith(("4x", "8x")) else 5.9 - 0.02)))
        # Para 2x..16x calcular el minimo real de la carcasa en el eje Y perpendicular.
        if factor != 1.0:
            if block.endswith("16x"):
                arm_min = 8.0 - (3 * 4.2 + 2 * 1.0) / 2.0 - 0.02
            else:
                rows = 2 if block.endswith(("4x", "8x")) else 1
                arm_min = 8.0 - (rows * 4.2 + (rows - 1) * 1.0) / 2.0 - 0.02
        y_px = collar_min + 0.02
        if y_px >= arm_min:
            y_px = max(collar_min + 0.01, arm_min - 0.01)
        point = (15 / 16, y_px / 16, 8 / 16)
        # Verifica que el punto de muestra este dentro del collar visible.
        in_port = abs(y_px - 8.0) <= 2.85 * factor + 1e-3 and 13.5 <= 15 <= 16
        if "instalado" not in r.lower() or ports != (1 << 5) or shape != col or not contains(shape, *point) or not in_port:
            ok = False
            detail.append(f"{block}: r={r[:30]!r} ports={ports} eq={shape == col} in={contains(shape, *point)} y={y_px:.3f} arm={arm_min:.3f}")
        # Tras quitar el puerto, el tanque no conecta y la caja del puerto desaparece.
        rc.cmd(f"linepipes port {pos(center)} east remove")
        time.sleep(0.12)
        shape2, col2, ports2, _ = shape_at(rc, center)
        if ports2 != 0 or shape2 != col2:
            ok = False
            detail.append(f"{block}: tras quitar ports={ports2} eq={shape2 == col2}")
    check("H7-F2 liquidos 1x-16x: puerto con caja escalada perpendicularmente en seleccion y colision, creada al instalar contra test_tank y eliminada al quitar",
          ok, "; ".join(detail[:4]))


def test_sync_and_hit(rc, check):
    setup_arena(rc)
    center = (50, 120, 12)
    # Tuberia con puerto east para las pruebas de hit-test.
    clear_fill(rc, f"fill {center[0] - 1} {center[1] - 1} {center[2] - 1} {center[0] + 1} {center[1] + 1} {center[2] + 1} minecraft:air")
    rc.cmd(f"setblock {center[0] + 1} {center[1]} {center[2]} minecraft:barrel")
    rc.cmd(f"setblock {pos(center)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(center)} east install")
    time.sleep(0.15)
    x, y, z = center
    hit_port = rc.cmd(f"linepipes hit {x} {y} {z} {x + 0.94} {y + 0.5} {z + 0.5} east")
    hit_arm = rc.cmd(f"linepipes hit {x} {y} {z} {x + 0.72} {y + 0.5} {z + 0.5} east")
    hit_core = rc.cmd(f"linepipes hit {x} {y} {z} {x + 0.5} {y + 0.5} {z + 0.5} up")
    hits_ok = ("Hit: PORT east" in hit_port and "Hit: ARM east" in hit_arm
               and "Hit: CORE up" in hit_core)
    # Tras guardar y recargar el chunk, la forma del servidor conserva el puerto.
    rc.cmd("save-all flush")
    time.sleep(0.3)
    with_ports, _, ports_before, _ = shape_at(rc, center)
    rc.cmd("forceload add 1600 1600")
    time.sleep(0.3)
    clear_fill(rc, "fill 1604 119 1604 1606 122 1606 minecraft:air")
    rc.cmd(f"setblock 1605 120 1605 linepipes:line_pipe")
    rc.cmd(f"setblock 1606 120 1605 minecraft:barrel")
    rc.cmd(f"linepipes port 1605 120 1605 east install")
    time.sleep(0.2)
    far_ports, far_col, far_mask, far_dyn = shape_at(rc, (1605, 120, 1605))
    far_point = (0.94, 5.2 / 16, 0.5)
    before_ok = far_mask == (1 << 5) and far_ports == far_col and contains(far_ports, *far_point)
    rc.cmd("save-all flush")
    time.sleep(0.3)
    rc.cmd("forceload remove 1600 1600")
    time.sleep(2.3)
    rc.cmd("forceload add 1600 1600")
    time.sleep(0.9)
    far_ports2, far_col2, far_mask2, _ = shape_at(rc, (1605, 120, 1605))
    reload_ok = far_mask2 == (1 << 5) and far_ports2 == far_col2 and contains(far_ports2, *far_point)
    clear_fill(rc, "fill 1604 119 1604 1606 122 1606 minecraft:air")
    rc.cmd("forceload remove 1600 1600")
    check("H7-F2 sincronizacion y hit-test: /linepipes hit devuelve PORT en la caja del puerto, ARM en el brazo east y CORE con la cara pulsada; la forma con puerto persiste tras descargar/recargar chunk; /linepipes shape expone seleccion, colision, mascara y dynamicShape",
          hits_ok and before_ok and reload_ok and ports_before == 32,
          f"hits={hit_port!r}/{hit_arm!r}/{hit_core!r} before={before_ok} reload={reload_ok} ports={ports_before}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static(check)
    rc = Rcon()
    try:
        test_six_faces_items_and_ender(rc, check)
        test_thickness_scaling_items(rc, check)
        test_liquid_shapes(rc, check)
        test_sync_and_hit(rc, check)
    finally:
        setup_arena(rc)
        clear_fill(rc, "fill 0 119 0 112 122 32 minecraft:air")
        rc.sock.close()

    print("\n=== RESUMEN H7-F2 ===")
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
