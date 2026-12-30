"""Pruebas estaticas de LinePipes 0.8.2: tuberia delgada y flechas de la banda.

No necesita servidor ni Java. Valida leyendo las fuentes y los recursos reales:
- modelos delgados: los 52 JSON con render_type cutout; vidrio del nucleo
  [6,6,6]..[10,10,10] y todo el marco del nucleo dentro de 5.45..10.55; vidrio
  de cada brazo con la caja 6..10 en los ejes perpendiculares y 0..6 / 10..16
  en el eje del brazo; marco de cada brazo dentro de 5.35..10.65 (perpendiculares)
  y 0.30..5.30 desde el borde exterior en el eje del brazo;
- PipeBlock.java: las 7 formas VoxelShape con los valores exactos 5.45..10.55;
- PipePortRenderer.java: tablas COLLARS/BANDS/SOCKETS con las cajas nuevas;
- PipePortRenderer.java: drawBandBox rota los vertices de cada cara lateral
  con k explicito por Direction (sin ordinal()) y, simulando el mapeo UV de
  quad (p1->(u0,v1), p2->(u1,v1), p3->(u1,v0), p4->(u0,v0)), v1->v0 sigue
  portDirection.getOpposite() en las 24 caras laterales (6 puertos x 4), de
  modo que la punta de extraccion (v0) va del cofre a la tuberia y la de
  insercion (v1) de la tuberia al cofre; las 12 tapas conservan el orden
  original de drawBox.

Uso: python tools/test_v082.py
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
MODELS = os.path.join(ASSETS, "models", "block")
JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
PIPE_BLOCK = os.path.join(JAVA_DIR, "PipeBlock.java")
RENDERER = os.path.join(JAVA_DIR, "PipePortRenderer.java")

DIRS = ("DOWN", "UP", "NORTH", "SOUTH", "WEST", "EAST")
OPPOSITE = {"DOWN": "UP", "UP": "DOWN", "NORTH": "SOUTH", "SOUTH": "NORTH",
            "WEST": "EAST", "EAST": "WEST"}
FACE_LOWER = {name: name.lower() for name in DIRS}
# eje (x=0, y=1, z=2) y signo de cada Direction.
DIR_AXIS = {"DOWN": (1, -1), "UP": (1, 1), "NORTH": (2, -1), "SOUTH": (2, 1),
            "WEST": (0, -1), "EAST": (0, 1)}
EXPECTED_NORMALS = {
    "north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0),
    "east": (1, 0, 0), "down": (0, -1, 0), "up": (0, 1, 0),
}

EXPECTED_SHAPES = {
    "CORE": [5.45, 5.45, 5.45, 10.55, 10.55, 10.55],
    "ARM_NORTH": [5.45, 5.45, 0, 10.55, 10.55, 5.45],
    "ARM_SOUTH": [5.45, 5.45, 10.55, 10.55, 10.55, 16],
    "ARM_WEST": [0, 5.45, 5.45, 5.45, 10.55, 10.55],
    "ARM_EAST": [10.55, 5.45, 5.45, 16, 10.55, 10.55],
    "ARM_DOWN": [5.45, 0, 5.45, 10.55, 5.45, 10.55],
    "ARM_UP": [5.45, 10.55, 5.45, 10.55, 16, 10.55],
}

EXPECTED_BOXES = {
    "COLLARS": {
        "DOWN": [(5.15, 0.0, 5.15), (10.85, 2.5, 10.85)],
        "UP": [(5.15, 13.5, 5.15), (10.85, 16.0, 10.85)],
        "NORTH": [(5.15, 5.15, 0.0), (10.85, 10.85, 2.5)],
        "SOUTH": [(5.15, 5.15, 13.5), (10.85, 10.85, 16.0)],
        "WEST": [(0.0, 5.15, 5.15), (2.5, 10.85, 10.85)],
        "EAST": [(13.5, 5.15, 5.15), (16.0, 10.85, 10.85)],
    },
    "BANDS": {
        "DOWN": [(4.85, 1.1, 4.85), (11.15,2.9, 11.15)],
        "UP": [(4.85, 13.1, 4.85), (11.15, 14.9, 11.15)],
        "NORTH": [(4.85, 4.85, 1.1), (11.15, 11.15, 2.9)],
        "SOUTH": [(4.85, 4.85, 13.1), (11.15, 11.15, 14.9)],
        "WEST": [(1.1, 4.85, 4.85), (2.9, 11.15, 11.15)],
        "EAST": [(13.1, 4.85, 4.85), (14.9, 11.15, 11.15)],
    },
    "SOCKETS": {
        "DOWN": [(5.10, -0.02, 5.10), (10.90, 0.8, 10.90)],
        "UP": [(5.10, 16.02, 5.10), (10.90, 15.2, 10.90)],
        "NORTH": [(5.10, 5.10, -0.02), (10.90, 10.90, 0.8)],
        "SOUTH": [(5.10, 5.10, 16.02), (10.90, 10.90, 15.2)],
        "WEST": [(-0.02, 5.10, 5.10), (0.8, 10.90, 10.90)],
        "EAST": [(16.02, 5.10, 5.10), (15.2, 10.90, 10.90)],
    },
}

# Tabla k de la tarea: puerto -> cara -> k. Las tapas paralelas al eje van a 0.
EXPECTED_K = {
    "DOWN": {"NORTH": 0, "SOUTH": 0, "WEST": 0, "EAST": 0, "DOWN": 0, "UP": 0},
    "UP": {"NORTH": 2, "SOUTH": 2, "WEST": 2, "EAST": 2, "DOWN": 0, "UP": 0},
    "NORTH": {"DOWN": 0, "UP": 2, "WEST": 3, "EAST": 1, "NORTH": 0, "SOUTH": 0},
    "SOUTH": {"DOWN": 2, "UP": 0, "WEST": 1, "EAST": 3, "NORTH": 0, "SOUTH": 0},
    "WEST": {"DOWN": 3, "UP": 3, "NORTH": 1, "SOUTH": 3, "WEST": 0, "EAST": 0},
    "EAST": {"DOWN": 1, "UP": 1, "NORTH": 3, "SOUTH": 1, "WEST": 0, "EAST": 0},
}

# Orden de vertices actual de drawBox por cara (north, south, west, east, down, up).
BASE_ORDER = {
    "north": [(1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0)],
    "south": [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
    "west": [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)],
    "east": [(1, 0, 1), (1, 0, 0), (1, 1, 0), (1, 1, 1)],
    "down": [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)],
    "up": [(0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0)],
}


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def digits_ok(got, expected, tol=1e-6):
    return len(got) == len(expected) and all(abs(a - b) <= tol for a, b in zip(got, expected))


def parse_shapes(source):
    shapes = {}
    for name in EXPECTED_SHAPES:
        match = re.search(rf"\b{name}\s*=\s*Block\.box\(([^)]*)\)", source)
        if match:
            shapes[name] = [float(value) for value in match.group(1).split(",")]
    return shapes


def parse_boxes(source):
    boxes = {}
    for table, direction, raw_a, raw_b in re.findall(
            r"(COLLARS|BANDS|SOCKETS)\.put\(\s*Direction\.(\w+)\s*,\s*new float\[\]\[\]\s*"
            r"\{\s*\{([^}]*)\}\s*,\s*\{([^}]*)\}\s*\}\s*\)", source):
        a = tuple(float(v.strip().rstrip("Ff")) for v in raw_a.split(","))
        b = tuple(float(v.strip().rstrip("Ff")) for v in raw_b.split(","))
        boxes.setdefault(table, {})[direction] = (a, b)
    return boxes


def parse_band_rotation(source):
    match = re.search(r"private static int bandRotation\(Direction port, Direction face\)\s*\{(.*?)\n    \}",
                      source, re.S)
    if not match:
        return None
    parts = re.split(r"\n            case (DOWN|UP|NORTH|SOUTH|WEST|EAST):", match.group(1))
    rotation = {}
    for index in range(1, len(parts), 2):
        port, block = parts[index], parts[index + 1]
        mapping = {face: int(value) for face, value in
                   re.findall(r"case (DOWN|UP|NORTH|SOUTH|WEST|EAST):\s*return (\d+);", block)}
        rotation[port] = mapping
    return rotation


def parse_quads(method_body, call_name):
    """Extrae cara -> (vertices, normal) de llamadas quad/rotatedQuad reales."""
    if call_name == "rotatedQuad":
        pattern = (r"rotatedQuad\(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,\s*"
                   r"bandRotation\(port, Direction\.(\w+)\),\s*([^;]*?)\);")
    else:
        pattern = (r"quad\(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,\s*"
                   r"([^;]*?)\);")
    result = {}
    for match in re.finditer(pattern, method_body, re.S):
        if call_name == "rotatedQuad":
            face, raw = match.group(1).lower(), match.group(2)
        else:
            # drawBox emite las caras siempre en este orden.
            order = ("north", "south", "west", "east", "down", "up")
            face, raw = order[len(result)] if len(result) < len(order) else None, match.group(1)
        tokens = [token.strip() for token in raw.replace("\n", " ").split(",") if token.strip()]
        if len(tokens) != 15:
            result[face or f"?{len(result)}"] = None
            continue
        points = []
        for start in range(0, 12, 3):
            point = []
            for token in tokens[start:start + 3]:
                if not re.fullmatch(r"[xyz][01]", token):
                    point = None
                    break
                point.append((token[0], int(token[1])))
            points.append(tuple(point) if point else None)
        normal = tuple(float(token) for token in tokens[12:15])
        result[face] = (points, normal)
    return result


def point_corners(points, lo, hi):
    coords = []
    for point in points:
        if point is None:
            return None
        coords.append(tuple(hi["xyz".index(axis)] if bit else lo["xyz".index(axis)]
                            for axis, bit in point))
    return coords


def midpoint(a, b):
    return tuple((a[i] + b[i]) / 2.0 for i in range(3))


def direction_sign(vector):
    return tuple((value > 1e-9) - (value < -1e-9) for value in vector)


def dir_vector(name):
    axis, side = DIR_AXIS[name]
    vector = [0, 0, 0]
    vector[axis] = side
    return tuple(vector)


def check_models(check):
    all_json = []
    for folder, _, files in os.walk(MODELS):
        for name in files:
            if name.endswith(".json"):
                all_json.append(os.path.join(folder, name))
    all_names = sorted(os.path.basename(path) for path in all_json)
    geo_names = [name for name in all_names if name in (
        ["proxy.json", "test_tank.json", "wireless_core.json", "adapter_core.json"]
        + [f"adapter_arm_{face}.json" for face in FACE_LOWER.values()])]
    item_names = [name for name in all_names
                  if name.startswith("item_") and "_arm_" in name or
                  (name.startswith("item_") and name.endswith("_core.json"))]
    liquid_names = [name for name in all_names if name.startswith("liq_")]
    bindings_path = os.path.join(ASSETS, "model_bindings.json")
    bindings = json.loads(read(bindings_path)) if os.path.exists(bindings_path) else {}
    total_elements = sum(len(json.loads(read(path)).get("elements", [])) for path in all_json)
    check("modelos: hay como maximo 98 JSON de bloque (plantillas geo/ + proxy + tanque) con hasta 1214 elements y 42 bloques enlazados en model_bindings.json (familia Ender unificada sin metal en H7-F1)",
          len(all_names) <= 98 and total_elements <= 1214 and len(bindings.get("blocks", {})) == 42
          and len(liquid_names) == 60 and len(item_names) == 28,
          f"hay {len(all_names)} JSON (elements {total_elements}, enlaces {len(bindings.get('blocks', {}))}, "
          f"items {len(item_names)}, liquidos {len(liquid_names)})")
    cutout_missing = []
    for path in all_json:
        model = json.loads(read(path))
        if model.get("render_type") != "minecraft:cutout":
            cutout_missing.append(os.path.basename(path))
    check("modelos: todas las plantillas declaradas declaran render_type minecraft:cutout",
          not cutout_missing, f"sin cutout: {cutout_missing[:4]}")
    core_bad = []
    arm_bad = []
    item_geo = os.path.join(MODELS, "geo")
    for tag in ("1x", "2x", "4x", "8x"):
        core_name = f"item_{tag}_core.json"
        core_model = json.loads(read(os.path.join(item_geo, core_name)))
        elements = core_model.get("elements", [])
        is_base = tag == "1x"
        if len(elements) != 13:
            core_bad.append(f"{core_name}: {len(elements)} elementos")
        if is_base:
            for element in elements:
                lo, hi = element["from"], element["to"]
                refs = {data.get("texture") for data in element.get("faces", {}).values()}
                if "#glass" in refs:
                    if lo != [6, 6, 6] or hi != [10, 10, 10]:
                        core_bad.append(f"{core_name}: vidrio {lo}..{hi}")
                elif any(lo[k] < 5.45 - 1e-9 or hi[k] > 10.55 + 1e-9 for k in range(3)):
                    core_bad.append(f"{core_name}: marco fuera de 5.45..10.55 {lo}..{hi}")
        for arm in FACE_LOWER.values():
            arm_name = f"item_{tag}_arm_{arm}.json"
            arm_model = json.loads(read(os.path.join(item_geo, arm_name)))
            arm_els = arm_model.get("elements", [])
            axis, side = DIR_AXIS[arm.upper()]
            seen_glass = 0
            if len(arm_els) != 9:
                arm_bad.append(f"{arm_name}: {len(arm_els)} elementos")
            for element in arm_els:
                lo, hi = element["from"], element["to"]
                refs = {data.get("texture") for data in element.get("faces", {}).values()}
                if "#side" in refs:
                    seen_glass += 1
                    if is_base:
                        want_lo = [6, 6, 6]
                        want_hi = [10, 10, 10]
                        if side < 0:
                            want_lo[axis], want_hi[axis] = 0, 6
                        else:
                            want_lo[axis], want_hi[axis] = 10, 16
                        if lo != want_lo or hi != want_hi:
                            arm_bad.append(f"{arm_name}: vidrio {lo}..{hi} != {want_lo}..{want_hi}")
                    else:
                        if side < 0 and abs(lo[axis]) > 1e-6:
                            arm_bad.append(f"{arm_name}: vidrio no nace en 0 ({lo}..{hi})")
                        if side > 0 and abs(hi[axis] - 16.0) > 1e-6:
                            arm_bad.append(f"{arm_name}: vidrio no nace en 16 ({lo}..{hi})")
                elif is_base:
                    for k in range(3):
                        if k == axis:
                            continue
                        if lo[k] < 5.35 - 1e-9 or hi[k] > 10.65 + 1e-9:
                            arm_bad.append(f"{arm_name}: marco perpendicular {lo}..{hi}")
                    near = lo[axis] if side < 0 else 16.0 - hi[axis]
                    far = hi[axis] if side < 0 else 16.0 - lo[axis]
                    if near < 0.30 - 1e-9 or far > 5.30 + 1e-9:
                        arm_bad.append(f"{arm_name}: marco en eje {lo}..{hi}")
            if seen_glass != 1:
                arm_bad.append(f"{arm_name}: {seen_glass} vidrios")
    check("modelos: nucleos de 13 elementos y vidrio/marco 1x exactos (6..10 / 5.45..10.55) en la plantilla compartida",
          not core_bad, "; ".join(core_bad[:4]))
    check("modelos: brazos de 9 elementos, vidrio/marco 1x exactos y nacen en el borde en todas las plantillas de grosor",
          not arm_bad, "; ".join(arm_bad[:4]))
    expected_parts = {"proxy.json", "test_tank.json", "wireless_core.json", "adapter_core.json"}
    expected_parts |= {f"adapter_arm_{face}.json" for face in FACE_LOWER.values()}
    expected_parts |= {f"item_{tag}_arm_{face}.json" for tag in ("1x", "2x", "4x", "8x")
                       for face in FACE_LOWER.values()}
    expected_parts |= {f"item_{tag}_core.json" for tag in ("1x", "2x", "4x", "8x")}
    expected_parts |= {f"liq_{tag}_arm_{face}.json" for tag in ("2x", "4x", "8x", "16x")
                       for face in FACE_LOWER.values()}
    expected_parts |= {f"liq_{tag}_tip_{face}.json" for tag in ("2x", "4x", "8x", "16x")
                       for face in FACE_LOWER.values()}
    expected_parts |= {f"liq_{tag}_core.json" for tag in ("2x", "4x", "8x", "16x")}
    expected_parts |= {f"liq_{tag}_flow_{kind}.json" for tag in ("2x", "4x", "8x", "16x")
                       for kind in ("z", "y")}
    check("modelos: 28 plantillas de tuberias fisicas + 60 de carcasas de liquidos + 7 del Adaptador + nucleo inalambrico + proxy + tanque",
          set(all_names) == expected_parts,
          f"faltan {sorted(expected_parts - set(all_names))[:4]}, sobran {sorted(set(all_names) - expected_parts)[:4]}")
    state_dir = os.path.join(ASSETS, "blockstates")
    refs = 0
    for name in sorted(os.listdir(state_dir)):
        if name.endswith(".json"):
            state = json.loads(read(os.path.join(state_dir, name)))
            if "multipart" in state:
                refs += len(state["multipart"])
            else:
                refs += sum(len(v) if isinstance(v, list) else 1
                            for v in state.get("variants", {}).values())
    check("modelos: una referencia de blockstate por bloque (42 dinamicos + tanque + loose_attachment = 44)",
          refs == 44, f"hay {refs} referencias")


def check_pipe_block(check):
    source = read(PIPE_BLOCK)
    shapes = parse_shapes(source)
    for name, expected in EXPECTED_SHAPES.items():
        got = shapes.get(name)
        check(f"PipeBlock: {name} = Block.box({', '.join(str(v) for v in expected)})",
              got is not None and digits_ok(got, expected), f"got={got}")


def check_renderer(check):
    source = read(RENDERER)
    check("renderer: sin ordinal()", not re.search(r"\.ordinal\s*\(\s*\)", source), "usa ordinal()")

    boxes = parse_boxes(source)
    for table, expected in EXPECTED_BOXES.items():
        problems = []
        for direction in DIRS:
            got = boxes.get(table, {}).get(direction)
            if got is None or not (digits_ok(got[0], expected[direction][0])
                                   and digits_ok(got[1], expected[direction][1])):
                problems.append(f"{direction}={got}")
        check(f"renderer: {table} tiene las 6 cajas nuevas de la tabla", not problems,
              "; ".join(problems[:3]))

    render_match = re.search(r"public void render\(.*?\n    \}", source, re.S)
    render_body = render_match.group(0) if render_match else ""
    band_call = re.search(r"drawBandBox\(consumer, matrix, last, BANDS\.get\(direction\), bandSprite, "
                          r"light, packedOverlay,\s*direction\);", render_body, re.S)
    collar_ok = "drawBox(consumer, matrix, last, COLLARS.get(direction), collarSprite, light, packedOverlay);" in render_body
    socket_ok = "drawBox(consumer, matrix, last, SOCKETS.get(direction), socketSprite, light, packedOverlay);" in render_body
    old_band = re.search(r"drawBox\(consumer, matrix, last, BANDS\.get\(direction\)", render_body)
    check("renderer: solo BANDS usa drawBandBox(..., direction); COLLARS y SOCKETS siguen con drawBox",
          bool(band_call) and collar_ok and socket_ok and not old_band,
          f"band={bool(band_call)} collar={collar_ok} socket={socket_ok} old={bool(old_band)}")

    rotation = parse_band_rotation(source)
    check("renderer: bandRotation usa switch explicito por Direction (sin ordinal)",
          rotation is not None and set(rotation) == set(DIRS)
          and all(rotation[p] == EXPECTED_K[p] for p in DIRS),
          f"got={rotation}")
    if rotation is None:
        return

    draw_box_match = re.search(r"(?:private )?static void drawBox\(.*?\n    \}", source, re.S)
    draw_band_match = re.search(r"(?:private )?static void drawBandBox\(.*?\n    \}", source, re.S)
    box_quads = parse_quads(draw_box_match.group(0), "quad") if draw_box_match else {}
    band_quads = parse_quads(draw_band_match.group(0), "rotatedQuad") if draw_band_match else {}
    check("renderer: drawBox conserva las 6 caras con su orden de vertices original",
          set(box_quads) == set(BASE_ORDER)
          and all(box_quads[face]
                  and [tuple(bit for _, bit in point) for point in box_quads[face][0]]
                  == BASE_ORDER[face] for face in BASE_ORDER),
          f"caras={sorted(box_quads)}")
    check("renderer: drawBandBox dibuja las 6 caras con su normal correcta",
          set(band_quads) == set(BASE_ORDER)
          and all(band_quads[face] and tuple(band_quads[face][1]) == EXPECTED_NORMALS[face]
                  for face in BASE_ORDER),
          f"caras={sorted(band_quads)}")
    if set(band_quads) != set(BASE_ORDER):
        return

    lateral_total = 0
    lateral_ok = 0
    caps_total = 0
    caps_ok = 0
    failures = []
    for port in DIRS:
        lo, hi = boxes["BANDS"][port] if port in boxes.get("BANDS", {}) else (None, None)
        if lo is None:
            continue
        # El render usa min/max igual que drawBandBox.
        lo = tuple(min(a, b) for a, b in zip(lo, hi))
        hi = tuple(max(a, b) for a, b in zip(lo, hi))
        port_axis, _ = DIR_AXIS[port]
        for face in BASE_ORDER:
            points, _normal = band_quads[face]
            corners = point_corners(points, lo, hi)
            k = rotation[port].get(face.upper(), 0)
            order = [point_corners([points[(k + i) % 4]], lo, hi)[0] for i in range(4)]
            face_axis, _ = DIR_AXIS[face.upper()]
            if face_axis == port_axis:
                # Tapa: debe conservar el mapeo actual (k = 0 y mismo orden).
                caps_total += 1
                base_symbolic = [tuple(("xyz"[i], v) for i, v in enumerate(point))
                                 for point in BASE_ORDER[face]]
                if k == 0 and corners == point_corners(base_symbolic, lo, hi) \
                        and order == corners:
                    caps_ok += 1
                else:
                    failures.append(f"{port}/{face}: tapa alterada k={k}")
                continue
            lateral_total += 1
            # quad: p1->(u0,v1), p2->(u1,v1), p3->(u1,v0), p4->(u0,v0).
            v1_mid = midpoint(order[0], order[1])
            v0_mid = midpoint(order[2], order[3])
            v1_to_v0 = direction_sign(tuple(v0_mid[i] - v1_mid[i] for i in range(3)))
            extract_dir = v1_to_v0                    # punta de extraccion en v0
            insert_dir = direction_sign(tuple(-v for v in v1_to_v0))  # punta de insercion en v1
            want_extract = dir_vector(OPPOSITE[port])
            want_insert = dir_vector(port)
            if extract_dir == want_extract and insert_dir == want_insert:
                lateral_ok += 1
            else:
                failures.append(
                    f"{port}/{face}: k={k} v1->v0={v1_to_v0} extraccion={extract_dir}"
                    f" (esperado {want_extract}) insercion={insert_dir} (esperado {want_insert})")
    check("renderer: 24/24 caras laterales con v1->v0 = opposite(port) (extraccion y insercion correctas)",
          lateral_total == 24 and lateral_ok == 24, f"{lateral_ok}/{lateral_total} " + "; ".join(failures[:4]))
    check("renderer: 12/12 tapas conservan el mapeo actual de drawBox",
          caps_total == 12 and caps_ok == 12, f"{caps_ok}/{caps_total} " + "; ".join(failures[:4]))


def main():
    results = []

    def check(name, condition, detail=""):
        results.append((name, bool(condition), detail))

    check_models(check)
    check_pipe_block(check)
    check_renderer(check)

    failed = [item for item in results if not item[1]]
    for name, ok, detail in results:
        print(("OK   " if ok else "FALLO"), "-", name)
        if not ok and detail:
            print("       ", detail)
    print(f"\nRESUMEN v0.8.2: {len(results) - len(failed)}/{len(results)} comprobaciones OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
