"""v1.2.9 punto 2: lineas rectas largas y configuracion del servidor.

- maxTransitHops y maxSinkScanHops por defecto 1024 (antes 256 y 512),
  configurables en <mundo>/serverconfig/linepipes-server.toml; el rastreo
  nunca usa menos saltos que el transito. Tope de nodos maxSinkScanNodes
  (16384) para acotar el costo en redes densas.
- Pruebas en vivo: recta de 300 tuberias de oro y recta de 600 tuberias de
  oro; 128 items por /linepipes run (forzado) y 128 por flujo natural llegan
  completos al destino. MSPT medido con forge tps durante el flujo natural.
"""

import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items  # noqa: E402
from test_v050 import clean, pos  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
SERVER_DIR = os.environ.get("LINEPIPES_SERVER_DIR", os.path.join(ROOT, "..", "server"))
WORLD_DIR = os.environ.get("LINEPIPES_WORLD_DIR", os.path.join(SERVER_DIR, "world"))


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def test_static(check):
    cfg = read("LinePipesConfig.java")
    transit = read("PipeTransit.java")
    pbe = read("PipeBlockEntity.java")
    lp = read("LinePipes.java")
    problems = []
    for needle in ("DEFAULT_MAX_TRANSIT_HOPS = 1024", "DEFAULT_MAX_SINK_SCAN_HOPS = 1024",
                   "DEFAULT_MAX_SINK_SCAN_NODES = 16384", "ForgeConfigSpec", "maxTransitHops",
                   "maxSinkScanHops", "maxSinkScanNodes", "Math.max(configured, maxTransitHops())"):
        if needle not in cfg:
            problems.append(f"LinePipesConfig sin {needle}")
    if "registerConfig(ModConfig.Type.SERVER, LinePipesConfig.SPEC)" not in lp:
        problems.append("LinePipes no registra la config SERVER")
    for needle in ("sinkScanHops()", "sinkScanNodes()", "ArraysDeque", "ArrayDeque<SinkScanNode>",
                   "PipeBlockEntity.maxTransitHops()"):
        if needle == "ArraysDeque":
            continue
        if needle not in transit:
            problems.append(f"PipeTransit sin {needle}")
    if "MAX_SINK_SCAN_HOPS = 512" in transit or "MAX_SINK_SCAN_NODES = 4096" in transit:
        problems.append("PipeTransit conserva los topes fijos antiguos 512/4096")
    if "MAX_TRANSIT_HOPS = 256" in pbe:
        problems.append("PipeBlockEntity conserva MAX_TRANSIT_HOPS=256")
    config_file = os.path.join(WORLD_DIR, "serverconfig", "linepipes-server.toml")
    config_ok = False
    config_text = ""
    if os.path.isfile(config_file):
        with open(config_file, encoding="utf-8") as handle:
            config_text = handle.read()
        config_ok = ("maxTransitHops = 1024" in config_text
                     and "maxSinkScanHops = 1024" in config_text
                     and "maxSinkScanNodes = 16384" in config_text)
    else:
        problems.append(f"no existe {config_file}")
    check("v1.2.9-2 estatico/config: limites por defecto 1024 transito y 1024 rastreo (coherentes) + tope 16384 nodos, configurables en serverconfig/linepipes-server.toml y registrados como config SERVER",
          not problems and config_ok,
          "; ".join(problems[:6]) + ("" if config_ok else f" config={config_text[:300]!r}"))


def parse_tps(body):
    """Devuelve {'overworld': ms, 'overall': ms, 'tps': tps}."""
    over = re.search(r"minecraft:overworld.*?Mean tick time:\s*([0-9.]+)\s*ms", body)
    overall = re.search(r"Overall:\s*Mean tick time:\s*([0-9.]+)\s*ms\.\s*Mean TPS:\s*([0-9.]+)", body)
    return {
        "overworld": float(over.group(1)) if over else None,
        "overall": float(overall.group(1)) if overall else None,
        "tps": float(overall.group(2)) if overall else None,
    }


def build_line(rc, left, right, y, z):
    src = (left - 1, y, z)
    dst = (right + 1, y, z)
    x1 = left - 4
    x2 = right + 4
    rc.cmd(f"forceload add {x1} {z - 4} {x2} {z + 4}")
    for _ in range(2):
        rc.cmd(f"fill {x1} {y - 1} {z - 4} {x2} {y + 2} {z + 4} minecraft:air")
        time.sleep(0.1)
    rc.cmd(f"setblock {pos(src)} minecraft:barrel")
    # Construccion por lotes de fill por tipo de bloque no es posible con flechas
    # distintas por bloque; se colocan tuberia + flechas por posicion.
    for x in range(left, right + 1):
        rc.cmd(f"setblock {x} {y} {z} linepipes:gold_line_pipe")
    rc.cmd(f"setblock {pos(dst)} minecraft:barrel")
    for x in range(left, right + 1):
        rc.cmd(f"linepipes arrow {x} {y} {z} west in")
        rc.cmd(f"linepipes arrow {x} {y} {z} east out")
    rc.cmd(f"linepipes port {pos((left, y, z))} west install netherite")
    rc.cmd(f"linepipes port {pos((right, y, z))} east install netherite")
    time.sleep(0.25)
    return src, dst


def fill_two_stacks(rc, p, item="minecraft:iron_ingot"):
    rc.cmd(f"item replace block {pos(p)} container.0 with {item} 64")
    rc.cmd(f"item replace block {pos(p)} container.1 with {item} 64")
    time.sleep(0.15)


def moved_in_run(rc, p):
    body = rc.cmd(f"linepipes run {pos(p)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def test_long_line(rc, conn, length, left, right, y, z, check):
    src, dst = build_line(rc, left, right, y, z)
    pipe_start = (left, y, z)
    info = rc.cmd(f"linepipes info {pos(pipe_start)}")
    info_ok = f"Red de {length} tubos" in info
    item = "minecraft:iron_ingot"
    target = dst
    count_target = lambda: count_items(rc, target).get(item, 0)  # noqa: E731
    count_src = lambda: count_items(rc, src).get(item, 0)  # noqa: E731

    # --- Fase forzada: 128 items por /linepipes run ---
    fill_two_stacks(rc, src, item)
    forced_seq = []
    t0 = time.time()
    for _ in range(10):
        if count_src() == 0:
            break
        forced_seq.append(moved_in_run(rc, pipe_start))
        time.sleep(0.02)
    # La extraccion forzada y los pulsos naturales pueden coexistir en la
    # recta larga (cada /linepipes run simula ~7 s en 600 tubos); la fase
    # natural espera a que TODO el lote (128 + 128) llegue al destino.
    forced_dst = count_target()
    forced_src = count_src()
    forced_ok = forced_src == 0 and any(m > 0 for m in forced_seq)
    forced_time = time.time() - t0

    # --- Fase natural: 128 items por pulsos naturales de Oro + MSPT ---
    # Se coloca el pulso natural inicial tras el llenado; se muestrea forge tps.
    fill_two_stacks(rc, src, item)
    tps_before = parse_tps(rc.cmd("forge tps"))
    samples = []
    natural_deadline = time.time() + (80 if length <= 300 else 150)
    last_tps = time.time() + 0.6
    while time.time() < natural_deadline:
        now = time.time()
        if now >= last_tps:
            samples.append(parse_tps(rc.cmd("forge tps")))
            last_tps = now + 0.8
        if count_src() == 0 and count_target() >= 256:
            break
        time.sleep(0.15)
    # Si termino antes de muestra amplia, aun se mide unos segundos mas si hay transito.
    forced_natural_dst = count_target()
    natural_ok = forced_natural_dst == 256 and count_src() == 0
    valid = [s for s in samples if s["overworld"] is not None and s["overall"] is not None]
    max_over = max(s["overworld"] for s in valid) if valid else None
    avg_over = sum(s["overworld"] for s in valid) / len(valid) if valid else None
    max_overall = max(s["overall"] for s in valid) if valid else None
    min_tps = min(s["tps"] for s in valid) if valid else None
    mspt_ok = bool(valid) and max_over is not None and max_over < 50.0 and (min_tps is None or min_tps >= 19.0)
    base_over = tps_before["overworld"]
    print(f"[MSPT {length}] base_overworld={base_over} muestras={len(valid)} "
          f"overworld_mean={None if avg_over is None else round(avg_over, 3)}ms "
          f"overworld_max={None if max_over is None else round(max_over, 3)}ms "
          f"overall_max={None if max_overall is None else round(max_overall, 3)}ms "
          f"min_tps={min_tps} forzado={forced_time:.2f}s seq={forced_seq}")
    ok = info_ok and forced_ok and natural_ok and mspt_ok
    check(f"v1.2.9-2 recta de {length} tuberias de oro: 128 items del pulso forzado + 128 naturales llegan completos (256/256, fuente 0) y MSPT medido durante el transito natural por debajo de 50 ms (TPS 20)",
          ok,
          f"info_ok={info_ok} info={info.splitlines()[:1]!r} seq={forced_seq} "
          f"forzado_parcial={forced_dst}/src={forced_src} final={forced_natural_dst}/src={count_src()} "
          f"mspt={None if max_over is None else round(max_over, 3)} tps={min_tps} muestras={len(valid)}")
    # Limpieza del tramo.
    x1 = left - 4
    x2 = right + 4
    rc.cmd(f"fill {x1} {y - 1} {z - 4} {x2} {y + 2} {z + 4} minecraft:air")
    rc.cmd(f"forceload remove {x1} {z - 4} {x2} {z + 4}")
    time.sleep(0.2)


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static(check)
    rc = Rcon()
    try:
        test_long_line(rc, None, 300, 500, 799, 100, 360, check)
        test_long_line(rc, None, 600, 700, 1299, 100, 360, check)
    finally:
        clean(rc)
        rc.sock.close()

    print("\n=== RESUMEN v1.2.9 punto 2 (lineas largas) ===")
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
