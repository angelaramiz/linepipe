"""H9-F3: lineas de produccion con bancas encadenadas.

Cubre la linea de referencia tronco -> tablones -> palos -> antorchas (con
carbon por puerto propio), balance exacto de materiales, linea sin puerto
intermedio, red compartida con filtros, contrapresion por cofre final lleno y
banca intermedia apagada con reanudacion, objetivos estables en las tres
etapas, ciclo acotado entre bancas sin perdida/duplicado ni bloqueo, y
guardar/recargar con items en transito.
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
from test_v050 import clean, pos  # noqa: E402
from test_h8f1 import run_force  # noqa: E402
from test_h9f1 import (bench_info, nbt_items, set_input, set_output,  # noqa: E402
                       set_pattern, wait_for)
from test_h9f2 import set_continuous, set_redstone, set_target, set_lever  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def transit_items(rc, pipes):
    counts = {}
    for p in pipes:
        body = rc.cmd(f"data get block {pos(p)} Transit")
        for match in re.finditer(r'id:\s*"([^"]+)"[^}]*?Count:\s*(\d+)b', body):
            key = match.group(1)
            counts[key] = counts.get(key, 0) + int(match.group(2))
    return counts


def bench_items(rc, p):
    out = {}
    for key in ("Input", "Output"):
        for item, count in nbt_items(rc, p, key).items():
            out[item] = out.get(item, 0) + count
    return out


def all_material(rc, containers, pipes):
    total = {}
    for p in containers:
        for item, count in count_items(rc, p).items():
            total[item] = total.get(item, 0) + count
    for p in pipes:
        for item, count in transit_items(rc, [p]).items():
            total[item] = total.get(item, 0) + count
    for b in BENCHES(containers):
        for item, count in bench_items(rc, b).items():
            total[item] = total.get(item, 0) + count
    return total


def BENCHES(containers):
    return [p for p in containers if False]


def material_scores(rc, line):
    """Devuelve (equivalentes de planos, unidades de carbon) y valida que no haya items raros."""
    items = {}
    for p in (line["source"], line["final"], line["coal_chest"]):
        for item, count in count_items(rc, p).items():
            items[item] = items.get(item, 0) + count
    for b in (line["bench1"], line["bench2"], line["bench3"]):
        for item, count in bench_items(rc, b).items():
            items[item] = items.get(item, 0) + count
    for item, count in transit_items(rc, line["pipes"]).items():
        items[item] = items.get(item, 0) + count
    allowed = {"minecraft:oak_log", "minecraft:oak_planks", "minecraft:stick",
               "minecraft:torch", "minecraft:coal"}
    unexpected = {k: v for k, v in items.items() if k not in allowed and v > 0}
    wood = (items.get("minecraft:oak_log", 0) * 4.0
            + items.get("minecraft:oak_planks", 0)
            + items.get("minecraft:stick", 0) * 0.5
            + items.get("minecraft:torch", 0) * 0.125)
    carbon = items.get("minecraft:coal", 0) + items.get("minecraft:torch", 0) * 0.25
    return wood, carbon, items, unexpected


def clear_box(rc, x1, z1, x2, z2, y=100):
    for _ in range(2):
        rc.cmd(f"fill {x1} {y - 2} {z1} {x2} {y + 3} {z2} minecraft:air")
        time.sleep(0.07)


def pipe_line(rc, xs, y, z, face_from="west"):
    """Coloca una recta de tuberias de oro con flechas oeste->este."""
    for x in xs:
        rc.cmd(f"setblock {x} {y} {z} linepipes:gold_line_pipe")
    for x in xs:
        rc.cmd(f"linepipes arrow {x} {y} {z} west in")
        rc.cmd(f"linepipes arrow {x} {y} {z} east out")


def configure_bench(rc, p, pattern, target):
    set_pattern(rc, pattern, p)
    set_redstone(rc, "ignore", p)
    set_continuous(rc, False, p)
    set_target(rc, target, p)
    time.sleep(0.05)


def build_reference_line(rc, base_x, z, gap12=1, y=100):
    """Linea: cofre troncos -> tuberia -> banca1 -> ...gap12... -> banca2 -> tuberia -> banca3 -> tuberia -> cofre final, con carbon a banca3."""
    bench1 = (base_x + 2, y, z)
    bench2 = (base_x + 3 + gap12, y, z)
    bench3 = (bench2[0] + 2, y, z)
    final = (bench3[0] + 2, y, z)
    source = (base_x, y, z)
    p_src = (base_x + 1, y, z)
    seg12 = [(x, y, z) for x in range(base_x + 3, bench2[0])]
    pipe23 = (bench2[0] + 1, y, z)
    pipe34 = (bench3[0] + 1, y, z)
    coal_pipe = (bench3[0], y, z + 1)
    coal_chest = (bench3[0], y, z + 2)
    x1 = base_x - 2
    x2 = final[0] + 2
    z1 = z - 2
    z2 = z + 4
    clear_box(rc, x1, z1, x2, z2, y)
    rc.cmd(f"forceload add {x1} {z1} {x2} {z2}")
    rc.cmd(f"setblock {pos(source)} minecraft:chest")
    rc.cmd(f"setblock {pos(p_src)} linepipes:gold_line_pipe")
    rc.cmd(f"setblock {pos(bench1)} linepipes:auto_crafting_bench")
    pipe_line(rc, [p[0] for p in seg12], y, z)
    rc.cmd(f"setblock {pos(bench2)} linepipes:auto_crafting_bench")
    rc.cmd(f"setblock {pos(pipe23)} linepipes:gold_line_pipe")
    rc.cmd(f"setblock {pos(bench3)} linepipes:auto_crafting_bench")
    rc.cmd(f"setblock {pos(pipe34)} linepipes:gold_line_pipe")
    rc.cmd(f"setblock {pos(final)} minecraft:chest")
    rc.cmd(f"setblock {pos(coal_pipe)} linepipes:gold_line_pipe")
    rc.cmd(f"setblock {pos(coal_chest)} minecraft:chest")
    # Flechas y puertos de cada tramo.
    for p in (p_src, pipe23, pipe34):
        rc.cmd(f"linepipes arrow {pos(p)} west in")
        rc.cmd(f"linepipes arrow {pos(p)} east out")
        rc.cmd(f"linepipes port {pos(p)} west install netherite")
        rc.cmd(f"linepipes port {pos(p)} east install netherite")
    rc.cmd(f"linepipes port {pos(seg12[0])} west install netherite")
    rc.cmd(f"linepipes port {pos(seg12[-1])} east install netherite")
    rc.cmd(f"linepipes arrow {pos(coal_pipe)} north out")
    rc.cmd(f"linepipes arrow {pos(coal_pipe)} south in")
    rc.cmd(f"linepipes port {pos(coal_pipe)} north install netherite")
    rc.cmd(f"linepipes port {pos(coal_pipe)} south install netherite")
    time.sleep(0.18)
    configure_bench(rc, bench1, {4: "minecraft:oak_log"}, 2)
    configure_bench(rc, bench2, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"}, 3)
    configure_bench(rc, bench3, {0: "minecraft:coal", 3: "minecraft:stick"}, 4)
    pipes = [p_src] + seg12 + [pipe23, pipe34, coal_pipe]
    return {"base": (base_x, y, z), "source": source, "final": final, "coal_chest": coal_chest,
            "bench1": bench1, "bench2": bench2, "bench3": bench3,
            "seg12": seg12, "coal_pipe": coal_pipe, "pipes": pipes,
            "box": (x1, z1, x2, z2)}


def start_reference(rc, line, logs=1, coal=1):
    rc.cmd(f"item replace block {pos(line['source'])} container.0 with minecraft:oak_log {logs}")
    rc.cmd(f"item replace block {pos(line['coal_chest'])} container.0 with minecraft:coal {coal}")
    time.sleep(0.1)


def pump_line(rc, line):
    moved = 0
    for p in line["pipes"]:
        try:
            moved += max(0, run_force(rc, p))
        except Exception:
            pass
    return moved


def wait_line(rc, line, predicate, timeout=14.0, pump=True):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if pump:
            pump_line(rc, line)
        if predicate():
            return True
        time.sleep(0.12)
    return predicate()


def cleanup_line(rc, line):
    x1, z1, x2, z2 = line["box"]
    clear_box(rc, x1, z1, x2, z2, 100)
    rc.cmd(f"forceload remove {x1} {z1} {x2} {z2}")


def static_checks(check):
    problems = []
    import subprocess
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=180)
    out = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0 or "OK:" not in out:
        problems.append("check_models fallo: " + out[-200:])
    toml = open(os.path.join(ROOT, "src", "main", "resources", "META-INF", "mods.toml"),
                encoding="utf-8").read().lower()
    for bad in ("create", "ae2", "appliedenergistics", "erosionflow", "buildcraft"):
        if f'modid="{bad}"' in toml:
            problems.append(f"mods.toml depende de {bad}")
    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read().lower()
    changelog = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read().lower()
    diseno = open(os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md"), encoding="utf-8").read().lower()
    prueba = open(os.path.join(ROOT, "docs", "LINE PIPES - PRUEBA.md"), encoding="utf-8").read().lower()
    for label, text in (("README", readme), ("CHANGELOG", changelog),
                        ("DISENO", diseno), ("PRUEBA", prueba)):
        if "h9-f3" not in text or ("cadena" not in text and "encadenad" not in text):
            problems.append(f"{label} sin H9-F3/cadena")
    if "tres bancas" not in (readme + changelog + diseno + prueba) and "3 bancas" not in (readme + changelog + diseno + prueba):
        problems.append("docs sin linea de tres bancas")
    for name in ("test_h9f1.py", "test_h9f2.py", "test_h9f3.py"):
        if not os.path.isfile(os.path.join(TOOLS, name)):
            problems.append(f"falta tools/{name}")
    check("H9-F3 estatico: solo LinePipes base (sin mods de automatizacion), docs H9-F3 con linea encadenada de tres bancas, "
          "pruebas H9-F1/F2/F3 presentes y check_models OK",
          not problems, "; ".join(problems[:8]))


def test_reference_line_balance(rc, check):
    line = build_reference_line(rc, 20, 20, gap12=1)
    try:
        start_reference(rc, line)
        reached = wait_line(rc, line, lambda: count_items(rc, line["final"]).get("minecraft:torch", 0) >= 4, 14.0)
        time.sleep(0.6)
        pump_line(rc, line)
        time.sleep(0.4)
        final = count_items(rc, line["final"])
        src = count_items(rc, line["source"])
        coal_src = count_items(rc, line["coal_chest"])
        b1 = bench_items(rc, line["bench1"])
        b2 = bench_items(rc, line["bench2"])
        b3 = bench_items(rc, line["bench3"])
        transit = transit_items(rc, line["pipes"])
        status = [bench_info(rc, b).get("estado") for b in (line["bench1"], line["bench2"], line["bench3"])]
        wood, carbon, items, unexpected = material_scores(rc, line)
        expected = (reached and final.get("minecraft:torch", 0) == 4 and src == {}
                    and coal_src == {} and b1 == {} and b2 == {"minecraft:oak_planks": 2}
                    and b3 == {"minecraft:stick": 3} and transit == {}
                    and status == ["objetivo_alcanzado"] * 3
                    and abs(wood - 4.0) < 1e-9 and abs(carbon - 1.0) < 1e-9
                    and not unexpected)
        # Estabilizacion: mas pulsos/tiempo no cambian nada.
        for _ in range(3):
            pump_line(rc, line)
            time.sleep(0.35)
        stable = (count_items(rc, line["final"]).get("minecraft:torch", 0) == 4
                  and bench_items(rc, line["bench2"]) == {"minecraft:oak_planks": 2}
                  and bench_items(rc, line["bench3"]) == {"minecraft:stick": 3}
                  and transit_items(rc, line["pipes"]) == {})
        check("H9-F3 linea de referencia de 3 bancas (tronco->tablones->palos->antorchas con carbon por puerto): "
              "entrega 4 antorchas con sobrantes exactos 2 tablones + 3 palos, transito vacio, objetivos 2/3/4 estables y balance de material 4/4 y carbon 1/1",
              expected and stable, f"ok={expected}/{stable} final={final} src={src} coal={coal_src} b1={b1} b2={b2} b3={b3} "
              f"transit={transit} status={status} wood={wood} carbon={carbon} items={items} unexpected={unexpected}")
    finally:
        cleanup_line(rc, line)


def test_missing_port_and_no_direct_transfer(rc, check):
    line = build_reference_line(rc, 40, 20, gap12=1)
    try:
        # Sin puerto intermedio entre banca2 y banca3: no hay transferencia de palos.
        rc.cmd(f"linepipes port {pos((line['bench2'][0] + 1, 100, 20))} west remove")
        time.sleep(0.12)
        links = rc.cmd(f"linepipes links {line['bench2'][0] + 1} 100 20")
        start_reference(rc, line)
        wait_line(rc, line, lambda: False, timeout=4.0)
        b2 = bench_items(rc, line["bench2"])
        b3 = bench_items(rc, line["bench3"])
        final = count_items(rc, line["final"])
        b1 = bench_items(rc, line["bench1"])
        missing_ok = ("west=none" in links and final.get("minecraft:torch", 0) == 0
                      and b2 == {"minecraft:oak_planks": 2, "minecraft:stick": 4}
                      and "minecraft:stick" not in b3
                      and b1 == {}
                      and count_items(rc, line["source"]) == {})
    finally:
        cleanup_line(rc, line)
    # Dos bancas adyacentes no se transfieren directamente sin tuberia/puerto.
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    a, b = (2, 100, 0), (3, 100, 0)
    rc.cmd(f"setblock {pos(a)} linepipes:auto_crafting_bench")
    rc.cmd(f"setblock {pos(b)} linepipes:auto_crafting_bench")
    set_pattern(rc, {4: "minecraft:oak_log"}, a)
    set_redstone(rc, "ignore", a)
    set_continuous(rc, True, a)
    set_pattern(rc, {0: "minecraft:oak_planks", 3: "minecraft:oak_planks"}, b)
    set_redstone(rc, "ignore", b)
    set_input(rc, [(0, "minecraft:oak_log", 1)], a)
    time.sleep(1.2)
    a_out = nbt_items(rc, a, "Output")
    b_in = nbt_items(rc, b, "Input")
    b_out = nbt_items(rc, b, "Output")
    direct_ok = (a_out.get("minecraft:oak_planks", 0) == 4 and b_in == {} and b_out == {})
    check("H9-F3 sin puerto intermedio no hay transferencia entre etapas (banca2 retiene 4 palos y banca3 no recibe nada, sin antorchas); "
          "dos bancas adyacentes no se transfieren directamente sin tuberia/puerto",
          missing_ok and direct_ok, f"missing={missing_ok}/{links}/{b1}/{b2}/{b3}/{final} direct={direct_ok}/{a_out}/{b_in}/{b_out}")


def test_shared_network_with_filters(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 6 6")
    for _ in range(2):
        rc.cmd("fill -1 99 -2 6 102 5 minecraft:air")
        time.sleep(0.08)
    source = (0, 100, 0)
    p1 = (1, 100, 0)
    p2 = (2, 100, 0)
    bench_a = (3, 100, 0)   # tronco -> tablones
    bench_b = (2, 100, 1)   # 9 carbon -> bloque de carbon
    rc.cmd(f"setblock {pos(source)} minecraft:chest")
    rc.cmd(f"setblock {pos(p1)} linepipes:gold_line_pipe")
    rc.cmd(f"setblock {pos(p2)} linepipes:gold_line_pipe")
    rc.cmd(f"setblock {pos(bench_a)} linepipes:auto_crafting_bench")
    rc.cmd(f"setblock {pos(bench_b)} linepipes:auto_crafting_bench")
    for cmd in (f"linepipes arrow {pos(p1)} west in", f"linepipes arrow {pos(p1)} east out",
                f"linepipes arrow {pos(p2)} west in", f"linepipes arrow {pos(p2)} east out",
                f"linepipes arrow {pos(p2)} south out",
                f"linepipes port {pos(p1)} west install netherite",
                f"linepipes port {pos(p2)} east install netherite",
                f"linepipes port {pos(p2)} south install netherite",
                f"linepipes port {pos(p2)} east insert whitelist",
                f"linepipes port {pos(p2)} east insert add minecraft:oak_log",
                f"linepipes port {pos(p2)} south insert whitelist",
                f"linepipes port {pos(p2)} south insert add minecraft:coal"):
        rc.cmd(cmd)
    set_pattern(rc, {4: "minecraft:oak_log"}, bench_a)
    set_redstone(rc, "ignore", bench_a)
    set_continuous(rc, True, bench_a)
    set_pattern(rc, {i: "minecraft:coal" for i in range(9)}, bench_b)
    set_redstone(rc, "ignore", bench_b)
    set_continuous(rc, True, bench_b)
    rc.cmd(f"item replace block {pos(source)} container.0 with minecraft:oak_log 1")
    rc.cmd(f"item replace block {pos(source)} container.1 with minecraft:coal 9")
    time.sleep(0.15)
    deadline = time.time() + 9.0
    while time.time() < deadline:
        run_force(rc, p1)
        if (nbt_items(rc, bench_a, "Output").get("minecraft:oak_planks", 0) >= 4
            and nbt_items(rc, bench_b, "Output").get("minecraft:coal_block", 0) >= 1):
            break
        time.sleep(0.12)
    a_in = nbt_items(rc, bench_a, "Input")
    b_in = nbt_items(rc, bench_b, "Input")
    a_out = nbt_items(rc, bench_a, "Output")
    b_out = nbt_items(rc, bench_b, "Output")
    src = count_items(rc, source)
    ok = (a_out.get("minecraft:oak_planks", 0) == 4
          and b_out.get("minecraft:coal_block", 0) == 1
          and a_in == {} and b_in == {} and src == {})
    clean(rc)
    rc.cmd("forceload remove 0 0 6 6")
    check("H9-F3 red compartida con filtros: tronco y carbon del mismo cofre llegan cada uno a su banca (whitelist por puerto), "
          "banca A fabrica 4 tablones y banca B 1 bloque de carbon sin mezclar ingredientes",
          ok, f"a_out={a_out} b_out={b_out} a_in={a_in} b_in={b_in} src={src}")


def test_backpressure_full_and_off(rc, check):
    # A) Cofre final lleno: la banca 3 retiene las antorchas; al liberar un hueco salen.
    line = build_reference_line(rc, 60, 20, gap12=1)
    try:
        for slot in range(27):
            rc.cmd(f"item replace block {pos(line['final'])} container.{slot} with minecraft:cobblestone 64")
        start_reference(rc, line)
        wait_line(rc, line, lambda: False, timeout=3.5)
        full_final = count_items(rc, line["final"])
        b3_out_full = nbt_items(rc, line["bench3"], "Output")
        b2_full = bench_items(rc, line["bench2"])
        b1_full = bench_items(rc, line["bench1"])
        status_full = bench_info(rc, line["bench3"]).get("estado")
        full_ok = (full_final.get("minecraft:torch", 0) == 0
                   and b3_out_full.get("minecraft:torch", 0) == 4
                   and b2_full == {"minecraft:oak_planks": 2}
                   and b1_full == {}
                   and status_full == "objetivo_alcanzado")
        rc.cmd(f"item replace block {pos(line['final'])} container.0 with minecraft:air")
        time.sleep(0.15)
        reached = wait_line(rc, line,
                            lambda: count_items(rc, line["final"]).get("minecraft:torch", 0) == 4, 8.0)
        resumed_ok = (reached and count_items(rc, line["final"]).get("minecraft:torch", 0) == 4
                      and nbt_items(rc, line["bench3"], "Output") == {}
                      and bench_info(rc, line["bench3"]).get("estado") == "objetivo_alcanzado")
    finally:
        cleanup_line(rc, line)

    # B) Banca intermedia apagada: la linea se detiene guardando todo; al encender reanuda.
    line2 = build_reference_line(rc, 90, 20, gap12=1)
    try:
        lever = (line2["bench2"][0], 101, 20)
        set_lever(rc, lever, False)
        rc.cmd(f"linepipes bench redstone {pos(line2['bench2'])} on")
        start_reference(rc, line2)
        wait_line(rc, line2, lambda: False, timeout=3.0)
        b2_in = nbt_items(rc, line2["bench2"], "Input")
        b2_out = nbt_items(rc, line2["bench2"], "Output")
        final_off = count_items(rc, line2["final"])
        status_off = bench_info(rc, line2["bench2"]).get("estado")
        off_ok = (status_off == "apagada_redstone"
                  and b2_in.get("minecraft:oak_planks", 0) == 4 and b2_out == {}
                  and final_off.get("minecraft:torch", 0) == 0
                  and nbt_items(rc, line2["bench3"], "Output") == {})
        set_lever(rc, lever, True)
        time.sleep(0.15)
        reached2 = wait_line(rc, line2,
                             lambda: count_items(rc, line2["final"]).get("minecraft:torch", 0) == 4, 14.0)
        pump_line(rc, line2)
        time.sleep(0.35)
        final_on = count_items(rc, line2["final"])
        b2_after = bench_items(rc, line2["bench2"])
        b3_after = bench_items(rc, line2["bench3"])
        status_on = [bench_info(rc, b).get("estado") for b in (line2["bench1"], line2["bench2"], line2["bench3"])]
        resume_ok = (reached2 and final_on.get("minecraft:torch", 0) == 4
                     and b2_after == {"minecraft:oak_planks": 2}
                     and b3_after == {"minecraft:stick": 3}
                     and status_on == ["objetivo_alcanzado"] * 3)
    finally:
        cleanup_line(rc, line2)
    check("H9-F3 contrapresion: cofre final lleno retiene 4 antorchas en la salida de banca 3 sin perder nada y al liberar un hueco salen; "
          "banca intermedia apagada por redstone detiene la linea con 4 tablones en su entrada y al encender reanuda hasta 4 antorchas con objetivos 2/3/4",
          full_ok and resumed_ok and off_ok and resume_ok,
          f"full={full_ok}/{full_final}/{b3_out_full}/{b2_full}/{b1_full} resumed={resumed_ok} "
          f"off={off_ok}/{status_off}/{b2_in}/{b2_out}/{final_off} resume={resume_ok}/{status_on}/{b2_after}/{b3_after}")


def count_iron_units(rc, benches, pipes):
    units = 0.0
    for b in benches:
        for item, count in bench_items(rc, b).items():
            if item == "minecraft:iron_ingot":
                units += count
            elif item == "minecraft:iron_block":
                units += count * 9
            else:
                return -1
    for item, count in transit_items(rc, pipes).items():
        if item == "minecraft:iron_ingot":
            units += count
        elif item == "minecraft:iron_block":
            units += count * 9
        else:
            return -1
    return units


def test_cycle_bounded_conserved(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 8 8")
    for _ in range(2):
        rc.cmd("fill -1 99 -2 8 102 5 minecraft:air")
        time.sleep(0.08)
    a = (2, 100, 0)
    b = (4, 100, 0)
    pipe_ab = (3, 100, 0)           # A -> B (1x)
    p2a = [(4, 100, 1), (3, 100, 1), (2, 100, 1)]  # B -> A (2x, sin conectar al 1x)
    rc.cmd(f"setblock {pos(a)} linepipes:auto_crafting_bench")
    rc.cmd(f"setblock {pos(b)} linepipes:auto_crafting_bench")
    rc.cmd(f"setblock {pos(pipe_ab)} linepipes:iron_line_pipe")
    for p in p2a:
        rc.cmd(f"setblock {pos(p)} linepipes:iron_line_pipe_2x")
    for cmd in (f"linepipes arrow {pos(pipe_ab)} west in", f"linepipes arrow {pos(pipe_ab)} east out",
                f"linepipes port {pos(pipe_ab)} west install netherite",
                f"linepipes port {pos(pipe_ab)} east install netherite",
                f"linepipes port {pos(p2a[0])} north install netherite",
                f"linepipes arrow {pos(p2a[0])} north in",
                f"linepipes arrow {pos(p2a[0])} west out",
                f"linepipes arrow {pos(p2a[1])} west out",
                f"linepipes arrow {pos(p2a[1])} east in",
                f"linepipes arrow {pos(p2a[2])} east in",
                f"linepipes arrow {pos(p2a[2])} north out",
                f"linepipes port {pos(p2a[2])} north install netherite"):
        rc.cmd(cmd)
    set_pattern(rc, {i: "minecraft:iron_ingot" for i in range(9)}, a)
    set_redstone(rc, "ignore", a)
    set_target(rc, 1, a)
    set_pattern(rc, {4: "minecraft:iron_block"}, b)
    set_redstone(rc, "ignore", b)
    set_target(rc, 9, b)
    set_input(rc, [(0, "minecraft:iron_ingot", 9)], a)
    time.sleep(0.15)
    pipes = [pipe_ab] + p2a
    samples = []
    ok_responsive = True
    saw_block_or_cycles = False
    initial_state = bench_items(rc, a)
    deadline = time.time() + 5.0
    while time.time() < deadline:
        run_force(rc, pipe_ab)
        run_force(rc, p2a[1])
        units = count_iron_units(rc, (a, b), pipes)
        samples.append(units)
        if units != 9.0:
            ok_responsive = False
        state = (bench_items(rc, a), bench_items(rc, b), transit_items(rc, pipes))
        if state != (initial_state, {}, {}):
            saw_block_or_cycles = True
        time.sleep(0.18)
    # El servidor sigue respondiendo y los objetivos existen en la GUI/comandos.
    info_a = bench_info(rc, a)
    info_b = bench_info(rc, b)
    ok = (ok_responsive and saw_block_or_cycles and all(x == 9.0 for x in samples)
          and info_a.get("objetivo") == "1" and info_b.get("objetivo") == "9"
          and "Banca:" in info_a.get("raw", "") and len(samples) >= 8)
    clean(rc)
    rc.cmd("forceload remove 0 0 8 8")
    check("H9-F3 ciclo entre bancas (9 lingotes <-> bloque) durante ticks limitados: el servidor responde, "
          "el ciclo avanza y las 9 unidades de hierro se conservan exactas en cada muestra sin duplicar ni perder",
          ok, f"ok={ok} muestras={samples[:12]} n={len(samples)} avanza={saw_block_or_cycles} "
              f"a={info_a.get('raw')} b={info_b.get('raw')}")


def test_save_reload_with_transit(rc, check):
    line = build_reference_line(rc, 220, 220, gap12=15)
    try:
        start_reference(rc, line)
        # Avance natural: banca1 fabrica y los tablones quedan viajando por el tramo largo.
        deadline = time.time() + 6.0
        transit_now = {}
        while time.time() < deadline:
            transit_now = transit_items(rc, line["seg12"])
            if transit_now.get("minecraft:oak_planks", 0) > 0:
                break
            time.sleep(0.08)
        pre_wood, pre_carbon, pre_items, pre_unexpected = material_scores(rc, line)
        had_transit = transit_now.get("minecraft:oak_planks", 0) > 0
        rc.cmd("save-all flush")
        x1, z1, x2, z2 = line["box"]
        rc.cmd(f"forceload remove {x1} {z1} {x2} {z2}")
        time.sleep(1.2)
        rc.cmd(f"forceload add {x1} {z1} {x2} {z2}")
        time.sleep(0.8)
        post_wood, post_carbon, post_items, post_unexpected = material_scores(rc, line)
        # Terminar la linea tras recargar.
        reached = wait_line(rc, line,
                            lambda: count_items(rc, line["final"]).get("minecraft:torch", 0) >= 4, 16.0)
        pump_line(rc, line)
        time.sleep(0.4)
        final = count_items(rc, line["final"])
        b2 = bench_items(rc, line["bench2"])
        b3 = bench_items(rc, line["bench3"])
        b1 = bench_items(rc, line["bench1"])
        transit_end = transit_items(rc, line["pipes"])
        wood_end, carbon_end, items_end, unexpected_end = material_scores(rc, line)
        status = [bench_info(rc, b).get("estado") for b in (line["bench1"], line["bench2"], line["bench3"])]
        ok = (had_transit
              and abs(pre_wood - post_wood) < 1e-9 and abs(pre_carbon - post_carbon) < 1e-9
              and abs(pre_wood - 4.0) < 1e-9 and abs(pre_carbon - 1.0) < 1e-9
              and reached and final.get("minecraft:torch", 0) == 4
              and b1 == {} and b2 == {"minecraft:oak_planks": 2}
              and b3 == {"minecraft:stick": 3} and transit_end == {}
              and status == ["objetivo_alcanzado"] * 3
              and not pre_unexpected and not post_unexpected and not unexpected_end)
        check("H9-F3 guardar/recargar con tablones en transito por un tramo de 15 tuberias: el material se conserva (4 planos, 1 carbon) antes y despues de descargar/recargar, "
              "y la linea reanuda hasta 4 antorchas con sobrantes exactos 2 tablones + 3 palos y objetivos 2/3/4",
              ok, f"ok={ok} transit_pre={transit_now} pre={pre_wood}/{pre_carbon} post={post_wood}/{post_carbon} "
                  f"final={final} b1={b1} b2={b2} b3={b3} transit_end={transit_end} status={status}")
    finally:
        cleanup_line(rc, line)


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    try:
        test_reference_line_balance(rc, check)
        test_missing_port_and_no_direct_transfer(rc, check)
        test_shared_network_with_filters(rc, check)
        test_backpressure_full_and_off(rc, check)
        test_cycle_bounded_conserved(rc, check)
        test_save_reload_with_transit(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove 0 0 8 8")
        rc.sock.close()
    print("\n=== RESUMEN H9-F3 lineas encadenadas ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note[:2000]}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
