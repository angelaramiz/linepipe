"""LinePipes 1.3.1: escala del item en transito dentro del tubo (sin servidor).

Lee el ancho interior REAL de los modelos de cada grosor:
- hueco del vidrio del brazo item_{tag}_arm_north (e0: ejes perpendiculares),
- hueco del puerto port_3d_* (4.2 px) escalado con PipeGeoModels.scaleToThickness
  (mismo calculo que PipeThickness/PipeGeoModels: target = max(pipeWidth, pipeWidth+lip)),
- hueco de los acoples coupling_item_3d_* y coupling_liquid_3d_* escalados igual.
El minimo de los cuatro es la abertura libre real. Comprueba que
TransitItemRenderer.innerClearWidthPx coincide, que la escala resulta de ese
ancho con margen y que el item (bloque 3D o plano, tamano FIXED = 0.5 bloque)
ni siquiera con el jitter maximo toca el marco o el vidrio en ningun grosor.
"""

import json
import os
import re
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
JAVA = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes",
                    "TransitItemRenderer.java")
GEO = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes",
                   "models", "block", "geo")
TAGS = ("1x", "2x", "4x", "8x")
THICK = {"1x": "NORMAL", "2x": "WIDE", "4x": "HUGE", "8x": "COLOSSAL"}
PIPE_WIDTH = {"1x": 10.55 - 5.45, "2x": 11.60 - 4.40, "4x": 12.80 - 3.20,
              "8x": 14.30 - 1.70}
BASE_HALF = (10.55 - 5.45) / 2.0
PORT_OPEN = 4.2
PORT_WIDTH = 7.4
COUPLING_WIDTH = {"item": 7.2, "liquid": 7.6}


def load(name):
    with open(os.path.join(GEO, name + ".json"), encoding="utf-8") as handle:
        return json.load(handle)


def model_width(model):
    spans = [max(e["to"][k] for e in model["elements"])
             - min(e["from"][k] for e in model["elements"]) for k in range(3)]
    return max(spans)


def scaled_open(base_width, tag):
    lip = max(0.0, base_width - 2.0 * BASE_HALF)
    pipe_w = PIPE_WIDTH[tag]
    target = min(16.0, max(pipe_w, pipe_w + lip))
    return PORT_OPEN * (target / base_width)


def real_openings():
    result = {}
    port_base = model_width(load("port_3d_north"))
    item_cpl = model_width(load("coupling_item_3d_north"))
    liquid_cpl = model_width(load("coupling_liquid_3d_north"))
    for tag in TAGS:
        arm = load(f"item_{tag}_arm_north")
        glass = arm["elements"][0]
        cross = [glass["to"][k] - glass["from"][k] for k in range(3)]
        pipe_open = min(cross[0], cross[1])
        result[tag] = {
            "pipe": pipe_open,
            "port": scaled_open(port_base, tag),
            "item_coupling": scaled_open(item_cpl, tag),
            "liquid_coupling": scaled_open(liquid_cpl, tag),
        }
        result[tag]["min"] = min(result[tag].values())
    return result, port_base, item_cpl, liquid_cpl


def parse_java():
    source = open(JAVA, encoding="utf-8").read()
    fixed = float(re.search(r"FIXED_ITEM_SIZE\s*=\s*([0-9.]+)F", source).group(1))
    margin = float(re.search(r"INNER_MARGIN\s*=\s*([0-9.]+)F", source).group(1))
    jitter = float(re.search(r"JITTER\s*=\s*([0-9.]+)F", source).group(1))
    values = {}
    for tag, name in THICK.items():
        match = re.search(rf"case {name}\s*->\s*([0-9.]+)F", source)
        values[tag] = float(match.group(1))
    formula_ok = "float sizeBlocks = innerPx / 16.0F * INNER_MARGIN;" in source \
        and "return sizeBlocks / FIXED_ITEM_SIZE;" in source
    old = "0.50F * Math.max(1.0F, Math.min(1.55F, factor))" in source
    scale_used = "float scale = itemScale(pipe.thickness());" in source
    held_uses_same = source.find("float scale = itemScale") < source.find("if (cargo.state != TransitCargo.State.HELD")
    return fixed, margin, jitter, values, formula_ok, old, scale_used, held_uses_same


def main():
    errors = []
    checks = 0

    def check(ok, message):
        nonlocal checks
        checks += 1
        if not ok:
            errors.append(message)

    openings, port_base, item_cpl, liquid_cpl = real_openings()
    fixed, margin, jitter, java_open, formula_ok, old, scale_used, held_same = parse_java()
    check(abs(port_base - PORT_WIDTH) < 0.05, f"ancho base de puerto {port_base} != {PORT_WIDTH}")
    check(abs(item_cpl - COUPLING_WIDTH['item']) < 0.05, f"ancho acople item {item_cpl}")
    check(abs(liquid_cpl - COUPLING_WIDTH['liquid']) < 0.05, f"ancho acople liquido {liquid_cpl}")
    check(abs(fixed - 0.5) < 1e-6, f"FIXED_ITEM_SIZE={fixed} (esperado 0.5)")
    check(0.4 <= margin <= 0.8, f"margen fuera de rango razonable: {margin}")
    check(formula_ok, "formula itemScale no usa sizeBlocks=innerPx/16*margin / FIXED_ITEM_SIZE")
    check(not old, "TransitItemRenderer conserva la escala vieja 0.50*widthFactor")
    check(scale_used, "render no llama itemScale(pipe.thickness())")
    check(held_same, "el calculo de escala debe aplicar tambien a cargas HELD (retenidas)")
    check(f"JITTER = {jitter}F" in open(JAVA, encoding="utf-8").read()
          or abs(jitter - 0.045) < 1e-6, f"JITTER inesperado {jitter}")
    for tag in TAGS:
        real = openings[tag]["min"]
        check(abs(java_open[tag] - real) <= 0.01,
              f"{tag}: innerClearWidthPx Java {java_open[tag]} != modelos {real:.4f} "
              f"({openings[tag]})")
        scale = (real / 16.0 * margin) / fixed
        final_size_blocks = fixed * scale
        # El centro puede desplazarse por el jitter por eje (+-jitter/2); en horizontal
        # el peor caso suma sqrt(2)*jitter/2 al semiancho del item.
        half = final_size_blocks / 2.0 + (jitter / 2.0) * (2.0 ** 0.5)
        opening_half = (real / 16.0) / 2.0
        check(half < opening_half,
              f"{tag}: item+jitter {half:.4f} bloques toca la abertura {opening_half:.4f}")
        check(final_size_blocks < real / 16.0,
              f"{tag}: item {final_size_blocks:.4f} bloques mayor que hueco {real/16.0:.4f}")
        old_scale = 0.5 * max(1.0, min(1.55, PIPE_WIDTH[tag] / 5.1))
        check(scale < old_scale,
              f"{tag}: escala {scale:.4f} no es menor que la anterior {old_scale:.4f}")
    if errors:
        print(f"FALLOS ({len(errors)} de {checks} comprobaciones):")
        for message in errors:
            print("  -", message)
        return 1
    print(f"OK: {checks} comprobaciones de escala de item en transito "
          f"(aberturas reales 1x..8x, margen {margin}, jitter {jitter}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
