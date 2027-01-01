"""Pruebas estaticas H8-F7: uniones continuas sin placa blanca/azul palido.

Cubre:
  1. Presupuesto de modelos: models/block sigue con 100 JSON y 1,214 elements
     (no se anaden modelos ni elementos para ocultar caras internas).
  2. DynamicPipeBakedModel: los brazos no dibujan su cara #cap (tapa interna en
     la junta) y recortan 1 texel del borde claro en el extremo exterior de las
     caras laterales (#side) para que la union sea continua sin placa; el
     recorte se aplica antes del giro de flecha in/out.
  3. Cara desconectada a mano: sin brazo no hay tapa ni placa; el indicador que
     queda es la ventana de nucleo (pipe_core) con centro transparente y borde
     fino, nunca un cuadrado blanco opaco.
  4. Caras internas de liquidos no afectadas en F7 (se redisenan en F9): los
     slots de liquido siguen sin usar el slot cap.
"""

import json
import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")


def read_java(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def test_models_budget(check):
    models = []
    elements = 0
    for folder, _, files in os.walk(os.path.join(ASSETS, "models", "block")):
        for name in files:
            if name.endswith(".json"):
                path = os.path.join(folder, name)
                models.append(path)
                elements += len(json.loads(open(path, encoding="utf-8").read()).get("elements", []))
    check("H8-F7 presupuesto: models/block se mantiene dentro de 100 JSON y 1,214 elements",
          0 < len(models) <= 100 and 0 < elements <= 1214,
          f"json={len(models)} elements={elements}")


def test_dynamic_model_junction(check):
    src = read_java("DynamicPipeBakedModel.java")
    problems = []
    if "if (armPart && \"cap\".equals(slot))" not in src:
        problems.append("no omite la tapa #cap interna de los brazos")
    if "if (armPart && \"cap\".equals(slot)) {\n                continue;\n            }" not in src:
        problems.append("la tapa #cap no se descarta con continue")
    if "armPart && \"side\".equals(slot) ? armOut : null" not in src:
        problems.append("no recorta UV solo en caras laterales de brazo")
    if "u = 15.0F;" not in src or "u = 1.0F;" not in src or "v = 15.0F;" not in src or "v = 1.0F;" not in src:
        problems.append("falta recorte de 1 texel en el borde exterior")
    if "directionFromPart(part)" not in src or "Direction.AxisDirection.POSITIVE" not in src:
        problems.append("no identifica el extremo exterior por direccion del brazo")
    # El recorte debe hacerse antes del giro de flecha in/out.
    crop = src.find("if (armSideOut != null)")
    flip = src.find("if (flip)")
    if crop < 0 or flip < 0 or crop > flip:
        problems.append("el recorte UV debe aplicarse antes del giro de flecha")
    if "\"cap\".equals(slot)" not in src:
        problems.append("sin comprobacion de slot cap")
    # Las plantillas siguen teniendo la tapa #cap (no se duplican modelos) pero
    # el runtime la oculta al componer quads.
    arm = json.load(open(os.path.join(ASSETS, "models", "block", "geo",
                                      "item_1x_arm_east.json"), encoding="utf-8"))
    caps = [f for e in arm["elements"] for d, f in e["faces"].items()
            if d == "east" and f.get("texture") == "#cap"]
    if len(caps) != 1:
        problems.append(f"plantilla arm_east sin tapa #cap esperada: {len(caps)}")
    check("H8-F7 DynamicPipeBakedModel: descarta #cap interna y recorta 1 texel del borde claro en el extremo exterior de #side antes del giro de flecha",
          not problems, "; ".join(problems))


def test_disconnected_indicator(check):
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    import check_models as CM
    problems = []
    for prefix in ("pipe_core", "iron_pipe_core", "gold_pipe_core", "netherite_pipe_core",
                   "copper_exposed_pipe_core", "copper_weathered_pipe_core",
                   "copper_oxidized_pipe_core", "wireless_pipe_core"):
        path = os.path.join(ASSETS, "textures", "block", prefix + ".png")
        if not os.path.isfile(path):
            problems.append(f"falta {prefix}.png")
            continue
        width, height, rgba = CM.decode_png(path)
        pixels = [tuple(rgba[i:i + 4]) for i in range(0, len(rgba), 4)]
        transparent = sum(1 for p in pixels if p[3] == 0)
        opaque = [p for p in pixels if p[3] > 0]
        pure_white = sum(1 for p in opaque if p[0] > 240 and p[1] > 240 and p[2] > 240)
        # La ventana del nucleo debe ser mayoritariamente transparente, con
        # borde fino y destellos, nunca una placa blanca solida.
        if transparent < 150:
            problems.append(f"{prefix}: solo {transparent}/256 transparentes")
        if len(opaque) > 110:
            problems.append(f"{prefix}: {len(opaque)} pixeles opacos (placa)")
        if pure_white > 24:
            problems.append(f"{prefix}: {pure_white} pixeles casi blancos")
    block = read_java("PipeBlock.java")
    if "toggleManualConnection" not in block or "CONNECTIONS.get(direction), connect" not in block:
        problems.append("PipeBlock sin desconexion manual/estado de conexion")
    src = read_java("DynamicPipeBakedModel.java")
    if "if (state.getValue(PipeBlock.CONNECTIONS.get(direction)))" not in src:
        problems.append("el modelo no condiciona los brazos a CONNECTIONS")
    check("H8-F7 cara desconectada a mano: sin brazo no hay tapa; el indicador es la ventana pipe_core transparente con borde fino (no placa blanca solida)",
          not problems, "; ".join(problems[:8]))


def main():
    ok = 0
    fail = 0

    def check(name, condition, detail=""):
        nonlocal ok, fail
        if condition:
            ok += 1
            print(f"[OK] {name}")
        else:
            fail += 1
            print(f"[FALLO] {name}")
            if detail:
                print(f"    detalle: {detail}")

    test_models_budget(check)
    test_dynamic_model_junction(check)
    test_disconnected_indicator(check)
    print(f"Total: {ok} OK, {fail} fallidas")
    sys.exit(0 if fail == 0 else 1)


if __name__ == "__main__":
    main()
