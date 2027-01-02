"""Pruebas de direccion real de las flechas de LinePipes 1.3.1 (sin servidor).

Calcula, con la tabla de vertices real de render (PipeGeoModels.VERTICES, que
invierte Z en west/east respecto de FaceInfo) y la direccion que marca cada
textura 16x16 leida pixel a pixel, hacia donde apunta cada cara con flecha:

- Puertos 3D port_3d_{north,south,east,west,up,down}: las 4 caras laterales
  #band apuntan juntas hacia afuera del inventario en extraccion (opuesto a la
  direccion del puerto) y hacia adentro en insercion, para los 4 tiers.
- Tuberias item_{1x,2x,4x,8x}_arm_{north,south,east,west,up,down}: las 4 caras
  laterales #side apuntan hacia fuera del nucleo en OUT y hacia dentro en IN
  (el cliente invierte la UV 180 grados para IN), para los 4 tiers y grosores.
- Acoples coupling_{item,liquid}_3d_*: las 4 caras #band de cada direccion
  apuntan juntas en el mismo sentido (hacia la tuberia duena, como la banda de
  extraccion) para todos los tiers de item (1..3) y liquido (1..4).

Falla con los modelos 1.3.0 (64 caras de brazo + 64 de puerto + 200 de acople)
y pasa con los de 1.3.1.

Uso: python tools/test_v131_flechas.py
"""

import json
import os
import re
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import check_models as CM  # noqa: E402

ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
GEO = os.path.join(ASSETS, "models", "block", "geo")
JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
DIRECTIONS = ("north", "south", "east", "west", "up", "down")
SIDES = ("down", "up", "north", "south", "west", "east")
# Orden de Direction.values() en Minecraft 1.20.1, igual que PipeGeoModels.VERTICES.
JAVA_ORDER = ("down", "up", "north", "south", "west", "east")
OPPOSITE = {"north": "south", "south": "north", "east": "west",
            "west": "east", "up": "down", "down": "up"}
VECTORS = {
    "north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0),
    "west": (-1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0),
}
TIERS = ("copper", "iron", "gold", "netherite")
TAGS = ("1x", "2x", "4x", "8x")


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def load_json(path):
    return json.loads(read(path))


def negate(vector):
    return tuple(-value for value in vector)


def sign(vector):
    return tuple((value > 1e-9) - (value < -1e-9) for value in vector)


def parse_pipe_geo_vertices():
    """Lee PipeGeoModels.VERTICES del Java y lo devuelve como tabla por cara."""
    source = read(os.path.join(JAVA_DIR, "PipeGeoModels.java"))
    match = re.search(r"VERTICES\s*=\s*\{(.*?)\n\s*\};", source, re.S)
    if not match:
        raise AssertionError("PipeGeoModels.java: no se encontro VERTICES")
    rows = re.findall(r"\{\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\}", match.group(1))
    if len(rows) != 24:
        raise AssertionError(f"PipeGeoModels.VERTICES: {len(rows)} vertices (esperados 24)")
    vertices = {}
    for index, face in enumerate(JAVA_ORDER):
        vertices[face] = [tuple(int(value) for value in rows[index * 4 + offset])
                          for offset in range(4)]
    return vertices


def arrow_texture_direction(texture_rel):
    """Direccion de la flecha dibujada en una textura 16x16: 'up' (v0) o 'down' (v1)."""
    path = os.path.join(ASSETS, "textures", texture_rel + ".png")
    if not os.path.exists(path):
        raise AssertionError(f"falta textura {texture_rel}.png")
    width, height, pixels = CM.decode_png(path)
    points = []
    for y in range(height):
        for x in range(width):
            index = (y * width + x) * 4
            r, g, b, a = pixels[index:index + 4]
            if a >= 128 and min(r, g, b) >= 230:
                points.append((x, y))
    if not points:
        raise AssertionError(f"{texture_rel}: no se detecta flecha clara")
    cy = sum(y for _, y in points) / len(points)
    if abs(cy - 7.5) < 0.03:
        raise AssertionError(f"{texture_rel}: textura simetrica (cy={cy:.2f}), no direccional")
    return "up" if cy > 7.5 else "down"


def arrow_on_face(vertices, face, lo, hi, rotation, texture_arrow):
    """Vector de la punta de la flecha sobre una cara, con la tabla real de render."""
    if rotation % 90 != 0:
        raise AssertionError(f"rotacion no multiplo de 90: {rotation}")
    top, bottom = [], []
    steps = int(rotation) // 90
    for index in range(4):
        j = (index + steps) % 4
        bits = vertices[face][index]
        point = tuple(hi[k] if bits[k] else lo[k] for k in range(3))
        (top if j in (0, 3) else bottom).append(point)
    v0_to_v1 = tuple(sum(p[k] for p in bottom) / 2.0 - sum(p[k] for p in top) / 2.0
                     for k in range(3))
    # Las texturas de flecha "up" (extract, arm, acople) apuntan a v0; insert a v1.
    tip = tuple(-value for value in v0_to_v1) if texture_arrow == "up" else v0_to_v1
    return sign(tip)


def band_faces(model):
    faces = []
    for ei, element in enumerate(model.get("elements", [])):
        for face, data in element.get("faces", {}).items():
            if data.get("texture") == "#band":
                faces.append((ei, face, element, data))
    return faces


def block_thickness(block_id):
    match = re.search(r"_(2x|4x|8x)$", block_id)
    return match.group(1) if match else "1x"


def main():
    errors = []
    checks = 0

    def check(condition, message):
        nonlocal checks
        checks += 1
        if not condition:
            errors.append(message)

    # 1) La tabla de vertices del test coincide con el renderizador Java y con check_models.
    try:
        vertices = parse_pipe_geo_vertices()
    except AssertionError as error:
        print(f"FALLOS (1 de 1): {error}")
        return 1
    for face in SIDES:
        expected = [tuple((1 if bit else -1) for bit in point) for point in vertices[face]]
        check(CM.FACE_CORNERS[face] == expected,
              f"FACE_CORNERS.{face}={CM.FACE_CORNERS[face]} no coincide con "
              f"PipeGeoModels.VERTICES {vertices[face]}")
    # Oeste/este reales: Z invertida respecto de FaceInfo.
    check([p[2] for p in CM.FACE_CORNERS["west"]] == [1, 1, -1, -1],
          "FACE_CORNERS.west debe invertir Z (orden PipeGeoModels)")
    check([p[2] for p in CM.FACE_CORNERS["east"]] == [-1, -1, 1, 1],
          "FACE_CORNERS.east debe invertir Z (orden PipeGeoModels)")

    # 2) Texturas direccionales y contrato del renderizador de puertos.
    band_arrow = {}
    for mode in ("extract", "insert"):
        try:
            band_arrow[mode] = arrow_texture_direction(f"block/port_band_{mode}")
        except AssertionError as error:
            check(False, str(error))
            band_arrow[mode] = "up"
    check(band_arrow["extract"] == "up", "port_band_extract debe apuntar arriba (v0)")
    check(band_arrow["insert"] == "down", "port_band_insert debe apuntar abajo (v1)")

    pipe_source = read(os.path.join(JAVA_DIR, "PipePortRenderer.java"))
    check('out.put("band", LinePipes.MOD_ID + ":block/port_band_" + mode)' in pipe_source,
          "PipePortRenderer debe elegir la banda por modo (port_band_<mode>)")
    loose_source = read(os.path.join(JAVA_DIR, "LooseAttachmentRenderer.java"))
    check('"port_3d_" + direction.getName()' in loose_source,
          "LooseAttachmentRenderer debe usar port_3d_<direction> (sueltos e instalados)")

    # 3) Puertos: 6 direcciones x 4 caras x 2 modos x 4 tiers.
    for direction in DIRECTIONS:
        model = load_json(os.path.join(GEO, f"port_3d_{direction}.json"))
        faces = band_faces(model)
        lateral = sorted(set(SIDES) - {direction, OPPOSITE[direction]})
        check(sorted(face for _, face, _, _ in faces) == lateral and len(faces) == 4,
              f"port_3d_{direction}: caras #band "
              f"{sorted(face for _, face, _, _ in faces)} (esperadas {lateral})")
        for mode, expected_sign in (("extract", -1), ("insert", 1)):
            # Extraccion: hacia afuera del inventario = hacia la tuberia (-puerto).
            # Insercion: hacia adentro del inventario (+puerto).
            expected = tuple(expected_sign * value for value in VECTORS[direction])
            for tier in TIERS:
                bad = []
                for _, face, element, data in faces:
                    got = arrow_on_face(vertices, face, element["from"], element["to"],
                                        data.get("rotation", 0), band_arrow[mode])
                    if got != expected:
                        bad.append(f"{face}={got}")
                check(not bad,
                      f"port_3d_{direction} [{tier}/{mode}] debe apuntar {expected} en todas "
                      f"las caras #band; fallan: {', '.join(bad)}")

    # 4) Tuberias: 4 tiers x 4 grosores x 6 brazos x OUT/IN.
    bindings = CM.bindings()
    pipe_blocks = {name: data for name, data in bindings["blocks"].items()
                   if data.get("kind") == "pipe"}
    for tag in TAGS:
        geom = f"item_{tag}"
        tag_blocks = {name: data for name, data in pipe_blocks.items()
                      if data.get("geom") == geom}
        for tier in TIERS:
            prefix = "" if tier == "copper" else tier + "_"
            block_id = f"{prefix}line_pipe" + ("" if tag == "1x" else f"_{tag}")
            check(block_id in tag_blocks,
                  f"{geom}: falta el bloque de tier {tier} ({block_id}) en model_bindings")
            if block_id not in tag_blocks:
                continue
            tier_textures = sorted({
                palette.get("side", "").split(":", 1)[1]
                for palette in tag_blocks[block_id]["palettes"].values()
            })
            check(bool(tier_textures), f"{block_id}: paletas sin textura side")
            for direction in DIRECTIONS:
                model = load_json(os.path.join(GEO, f"item_{tag}_arm_{direction}.json"))
                arrows = []
                for element in model.get("elements", []):
                    for face, data in element.get("faces", {}).items():
                        if data.get("texture") == "#side":
                            arrows.append((face, element, data))
                lateral = sorted(set(SIDES) - {direction, OPPOSITE[direction]})
                check(sorted(face for face, _, _ in arrows) == lateral and len(arrows) == 4,
                      f"item_{tag}_arm_{direction}: caras #side "
                      f"{sorted(face for face, _, _ in arrows)} (esperadas {lateral})")
                for texture in tier_textures:
                    try:
                        arrow = arrow_texture_direction(texture)
                    except AssertionError as error:
                        check(False, str(error))
                        continue
                    check(arrow == "up", f"{texture}: la flecha del brazo debe apuntar arriba (v0)")
                    for mode, expected_sign in (("OUT", 1), ("IN", -1)):
                        # OUT usa el modelo tal cual; IN gira 180 la UV (#side).
                        expected = tuple(expected_sign * value for value in VECTORS[direction])
                        bad = []
                        for face, element, data in arrows:
                            got = arrow_on_face(vertices, face, element["from"], element["to"],
                                                data.get("rotation", 0), arrow)
                            if mode == "IN":
                                got = negate(got)
                            if got != expected:
                                bad.append(f"{face}={got}")
                        check(not bad,
                              f"item_{tag}_arm_{direction} [{tier}/{texture}/{mode}] debe apuntar "
                              f"{expected}; fallan: {', '.join(bad)}")

    dyn_source = read(os.path.join(JAVA_DIR, "DynamicPipeBakedModel.java"))
    check('boolean flip = (in && "side".equals(slot)) ^ geoFlip;' in dyn_source
          and "u = 16.0F - u;" in dyn_source and "v = 16.0F - v;" in dyn_source
          and 'quad.getDirection() == Direction.WEST' in dyn_source
          and 'quad.getDirection() == Direction.EAST' in dyn_source,
          "DynamicPipeBakedModel debe invertir 180 grados la UV #side en IN y compensar "
          "el orden FaceInfo de west/east con PipeGeoModels")

    # 5) Acoples: item (tiers 1..3) y liquido (tiers 1..4), 6 direcciones.
    coupling_source = read(os.path.join(JAVA_DIR, "PipeCouplingRenderer.java"))
    check('"coupling_" + family + "_3d_" + direction.getName()' in coupling_source,
          "PipeCouplingRenderer debe usar coupling_{familia}_3d_<direction>")
    for family, tiers in (("item", (1, 2, 3)), ("liquid", (1, 2, 3, 4))):
        family_arrows = {}
        for tier in tiers:
            texture = f"block/coupling_{family}_t{tier}_band"
            try:
                direction_arrow = arrow_texture_direction(texture)
            except AssertionError as error:
                check(False, str(error))
                continue
            family_arrows[tier] = direction_arrow
            check(direction_arrow == "up", f"{texture}: la flecha del acople debe apuntar arriba (v0)")
        for direction in DIRECTIONS:
            model = load_json(os.path.join(GEO, f"coupling_{family}_3d_{direction}.json"))
            faces = band_faces(model)
            lateral = sorted(set(SIDES) - {direction, OPPOSITE[direction]})
            check(sorted(face for _, face, _, _ in faces) == lateral and len(faces) == 4,
                  f"coupling_{family}_3d_{direction}: caras #band "
                  f"{sorted(face for _, face, _, _ in faces)} (esperadas {lateral})")
            expected = negate(VECTORS[direction])
            for tier in tiers:
                arrow = family_arrows.get(tier, "up")
                bad = []
                for _, face, element, data in faces:
                    got = arrow_on_face(vertices, face, element["from"], element["to"],
                                        data.get("rotation", 0), arrow)
                    if got != expected:
                        bad.append(f"{face}={got}")
                check(not bad,
                      f"coupling_{family}_3d_{direction} [t{tier}] debe apuntar {expected} en "
                      f"todas las caras #band; fallan: {', '.join(bad)}")

    if errors:
        print(f"FALLOS ({len(errors)} de {checks} comprobaciones):")
        for message in errors:
            print("  -", message)
        return 1
    print(f"OK: {checks} comprobaciones de direccion real de flechas (6 direcciones, "
          f"extraccion/insercion, 4 tiers, 4 grosores y acoples de item/liquido).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
