"""Comprueba modelos, texturas, recetas e idiomas de LinePipes (4 tiers) sin juego.

Verifica que para cada tier (cobre, hierro, oro, netherita):
- el blockstate cubre el nucleo y los 6 brazos en sus dos estados (out e in);
- cada modelo referenciado existe y sus texturas tambien (16x16);
- todos los PNG bajo textures/ se decodifican por completo (CRC, zlib, filtros
  y pixeles RGBA) sin errores, no solo se comprueba su cabecera, incluidos los
  *_frame.png de los 4 tiers;
- los 364 modelos de tuberia declaran "render_type": "minecraft:cutout";
- *_core.png y *_arm.png de los 4 tiers usan solo alpha 0 o 255, con pixeles
  transparentes y opacos; *_frame.png, *_cap.png y *_socket.png son opacas
  (alpha 255 en todos sus pixeles);
- el nucleo tiene 13 elementos: vidrio #glass con *_core y marco #frame con
  *_frame (particula = *_frame);
- cada brazo tiene 9 elementos: vidrio con exactamente 4 caras #side y una
  tapa #cap en el borde exterior, y el resto de piezas con #frame;
- la flecha de cada cara #side de cada brazo apunta hacia fuera (out) o hacia
  dentro (in), usando la misma tabla de caras que Minecraft 1.20.1;
- no hay caras coplanares solapadas dentro de un modelo ni entre el nucleo y
  cada brazo;
- en las tuberias de liquidos (check_liquids), 1x conserva el tubo legado con
  vidrio y sello verde; 2x/4x/8x/16x son carcasas continuas: nucleo de vidrio
  enrejado (#glass/#frame) en las 6 caras, 6 tapas de punta con 2/4/6/9 bocas
  #mouth, brazos con labio y placa de bocas rehundida 0.53 px mas laterales de
  vidrio con marco/flechas #side y canales #glass (o collar macizo si el brazo
  mide menos de 1.2 px), overlays de flujo con flechas recortadas de arm.png y
  canales internos, multipart de 13/52 entradas con tapas y flujos solo donde
  toca, iconos de carcasa con rejilla frontal y vidrio lateral con marco, cero
  caras coplanares dentro y entre piezas y 16x de 14-15 px;
- existen modelo de item, loot table, receta e icono de cada tuberia y puerto,
  con su textura 16x16;
- las texturas de collar del renderizador y de boca de inventario existen;
- las recetas y los idiomas (en_us, es_es y es_mx) son JSON validos y con las
  mismas claves;
- mods.toml tiene la descripcion actual y los enlaces del repositorio;
- PipePortRenderer.java asocia cada una de las 6 direcciones a su cara
  geometrica correcta mediante claves Direction explicitas (sin ordinal()) y
  elige el collar segun el tier del puerto.

Uso: python tools/check_models.py
"""

import json
import os
import re
import struct
import sys
import zlib

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
import liquid_geometry as LG  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
MOD = "linepipes"

TIERS = [
    {"id": "copper", "prefix": "", "pipe": "line_pipe", "port": "port",
     "collar": "port_collar", "items": 1, "slots": 3, "rows": 1, "cols": 3},
    {"id": "iron", "prefix": "iron_", "pipe": "iron_line_pipe", "port": "iron_port",
     "collar": "iron_port_collar", "items": 4, "slots": 6, "rows": 2, "cols": 3},
    {"id": "gold", "prefix": "gold_", "pipe": "gold_line_pipe", "port": "gold_port",
     "collar": "gold_port_collar", "items": 16, "slots": 9, "rows": 3, "cols": 3},
    {"id": "netherite", "prefix": "netherite_", "pipe": "netherite_line_pipe",
     "port": "netherite_port", "collar": "netherite_port_collar",
     "items": 32, "slots": 15, "rows": 3, "cols": 5},
]

# Esquinas de cada cara en el orden de FaceInfo de Minecraft 1.20.1 (-1 = min, +1 = max).
FACE_CORNERS = {
    "down": [(-1, -1, 1), (-1, -1, -1), (1, -1, -1), (1, -1, 1)],
    "up": [(-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)],
    "north": [(1, 1, -1), (1, -1, -1), (-1, -1, -1), (-1, 1, -1)],
    "south": [(-1, 1, 1), (-1, -1, 1), (1, -1, 1), (1, 1, 1)],
    "west": [(-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)],
    "east": [(1, 1, 1), (1, -1, 1), (1, -1, -1), (1, 1, -1)],
}
NORMALS = {
    "down": (0, -1, 0), "up": (0, 1, 0), "north": (0, 0, -1),
    "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0),
}
SIDES = ("down", "up", "north", "south", "west", "east")
# Eje y signo de cada cara de un elemento de modelo (x=0, y=1, z=2).
FACE_AXIS = {
    "down": (1, -1), "up": (1, 1), "north": (2, -1),
    "south": (2, 1), "west": (0, -1), "east": (0, 1),
}
BLOCKSTATE_PROPS = {
    "north", "south", "east", "west", "up", "down",
    "north_arrow", "south_arrow", "east_arrow", "west_arrow", "up_arrow", "down_arrow",
    "oxidation",
}
COPPER_STAGES = (
    ("none", ""),
    ("exposed", "copper_exposed_"),
    ("weathered", "copper_weathered_"),
    ("oxidized", "copper_oxidized_"),
)

THICKNESSES = (
    {"id": "1x", "suffix": "", "multiplier": 1, "factor": 1.0, "low": 5.45, "high": 10.55},
    {"id": "2x", "suffix": "_2x", "multiplier": 2, "factor": 1.4118, "low": 4.40, "high": 11.60},
    {"id": "4x", "suffix": "_4x", "multiplier": 4, "factor": 1.8824, "low": 3.20, "high": 12.80},
    {"id": "8x", "suffix": "_8x", "multiplier": 8, "factor": 2.4706, "low": 1.70, "high": 14.30},
)


def oxidation_stages(tier):
    """Pares (etapa, prefijo de texturas) que debe tener un tier."""
    if tier["id"] == "copper":
        return list(COPPER_STAGES)
    return [("none", tier["prefix"])]


def thickness_model_prefix(tier, thickness, stage):
    """Prefijo de los modelos de bloque de un tier, grosor y etapa."""
    tag = thickness["id"]
    if tier["id"] == "copper":
        if stage == "none":
            return "" if tag == "1x" else f"copper_{tag}_"
        return f"copper_{stage}_" if tag == "1x" else f"copper_{stage}_{tag}_"
    base = tier["prefix"]
    return base if tag == "1x" else f"{tier['id']}_{tag}_"


def scaled_coord(value, factor):
    return round(8.0 + (value - 8.0) * factor, 3)



def load_json(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as handle:
        return json.load(handle)


def corner_pos(face, lo, hi, index):
    corner = FACE_CORNERS[face][index]
    return tuple(hi[k] if corner[k] > 0 else lo[k] for k in range(3))


def texture_up(face, lo, hi, rotation):
    """Vector 3D (en coordenadas de bloque) hacia donde apunta la flecha de la textura."""
    top, bottom = [], []
    for i in range(4):
        j = (i + rotation // 90) % 4
        # j=0 TL, j=1 BL, j=2 BR, j=3 TR; la punta de la flecha esta arriba (v=0)
        (top if j in (0, 3) else bottom).append(corner_pos(face, lo, hi, i))
    return tuple(
        sum(p[k] for p in top) / 2.0 - sum(p[k] for p in bottom) / 2.0 for k in range(3)
    )


def sign(value):
    return (value > 0) - (value < 0)


def face_planes(elements):
    """Devuelve (indice, cara, eje, plano, rango u, rango v) de cada cara."""
    planes = []
    for index, element in enumerate(elements):
        lo, hi = element["from"], element["to"]
        for face, data in element.get("faces", {}).items():
            if face not in FACE_AXIS:
                continue
            axis, side = FACE_AXIS[face]
            plane = lo[axis] if side < 0 else hi[axis]
            u, v = [k for k in range(3) if k != axis]
            planes.append((index, face, axis, plane, (lo[u], hi[u]), (lo[v], hi[v])))
    return planes


def coplanar_overlaps(elements_a, elements_b=None):
    """Pares de caras coplanares con solape positivo.

    Sin elements_b compara entre elementos distintos de la misma lista.
    Con elements_b compara solo caras de A contra caras de B. Indexa por eje y
    plano ordenado para no ser cuadratico en modelos con muchos elementos.
    """
    planes_a = face_planes(elements_a)
    overlaps = []

    def solapan(fa, fb):
        if fa[2] != fb[2] or abs(fa[3] - fb[3]) > 1e-6:
            return False
        if min(fa[4][1], fb[4][1]) - max(fa[4][0], fb[4][0]) <= 1e-6:
            return False
        if min(fa[5][1], fb[5][1]) - max(fa[5][0], fb[5][0]) <= 1e-6:
            return False
        return True

    if elements_b is None:
        for axis in range(3):
            planes = sorted((p for p in planes_a if p[2] == axis), key=lambda p: p[3])
            for i in range(len(planes)):
                fa = planes[i]
                for j in range(i + 1, len(planes)):
                    fb = planes[j]
                    if fb[3] - fa[3] > 1e-6:
                        break
                    if fa[0] == fb[0]:
                        continue
                    if solapan(fa, fb):
                        overlaps.append((fa, fb))
        return overlaps

    planes_b = face_planes(elements_b)
    for axis in range(3):
        aa = sorted((p for p in planes_a if p[2] == axis), key=lambda p: p[3])
        bb = sorted((p for p in planes_b if p[2] == axis), key=lambda p: p[3])
        for fa in aa:
            for fb in bb:
                if fb[3] < fa[3] - 1e-6:
                    continue
                if fb[3] > fa[3] + 1e-6:
                    break
                if solapan(fa, fb):
                    overlaps.append((fa, fb))
    return overlaps


# Eje y lado de cada Direction de Minecraft 1.20.1: (eje, signo, plano de la cara).
# x=0, y=1, z=2; signo -1 = cara negativa (0), +1 = cara positiva (16).
RENDERER_FACES = {
    "DOWN": (1, -1, 0.0),
    "UP": (1, 1, 16.0),
    "NORTH": (2, -1, 0.0),
    "SOUTH": (2, 1, 16.0),
    "WEST": (0, -1, 0.0),
    "EAST": (0, 1, 16.0),
}
RENDERER_TABLES = ("COLLARS", "BANDS", "SOCKETS")
RENDERER_PUT = re.compile(
    r"(COLLARS|BANDS|SOCKETS)\.put\(\s*Direction\.(DOWN|UP|NORTH|SOUTH|EAST|WEST)\s*,"
    r"\s*new float\[\]\[\]\s*\{\s*\{([^}]*)\}\s*,\s*\{([^}]*)\}\s*\}\s*\)")


def numbers(raw):
    return [float(value) for value in re.findall(r"-?\d+(?:\.\d+)?", raw)]


def check_renderer_directions(check):
    """Valida que PipePortRenderer asigne cada Direction a su cara geometrica."""
    path = os.path.join(JAVA_DIR, "PipePortRenderer.java")
    check(os.path.isfile(path), "renderer: falta PipePortRenderer.java")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as handle:
        source = handle.read()
    check(not re.search(r"\.ordinal\s*\(\s*\)", source),
          "renderer: PipePortRenderer no debe usar ordinal() para indexar caras")
    for table in RENDERER_TABLES:
        check(f"{table}.get(direction)" in source,
              f"renderer: {table} debe leerse con .get(direction)")
    check("portTier(direction).collarTexture()" in source,
          "renderer: el collar debe elegir la textura segun portTier(direction)")
    check("socketTexture()" in source,
          "renderer: la boca sin puerto debe usar la textura del tier de la tuberia")
    boxes = {table: {} for table in RENDERER_TABLES}
    duplicates = []
    for match in RENDERER_PUT.finditer(source):
        table, direction, raw_a, raw_b = match.groups()
        if direction in boxes[table]:
            duplicates.append(f"{table}.{direction}")
        a, b = numbers(raw_a), numbers(raw_b)
        if len(a) == 3 and len(b) == 3:
            boxes[table][direction] = (a, b)
    check(not duplicates, f"renderer: direcciones repetidas {duplicates}")
    for table in RENDERER_TABLES:
        present = set(boxes[table])
        check(present == set(RENDERER_FACES),
              f"renderer: {table} debe cubrir las 6 direcciones exactamente; faltan "
              f"{sorted(set(RENDERER_FACES) - present)}")
        for direction, (axis, side, plane) in RENDERER_FACES.items():
            if direction not in boxes[table]:
                continue
            a, b = boxes[table][direction]
            lo = [min(a[k], b[k]) for k in range(3)]
            hi = [max(a[k], b[k]) for k in range(3)]
            if side < 0:
                perp = [k for k in range(3) if k != axis]
                centered = all(3.0 <= lo[k] and hi[k] <= 13.0 for k in perp)
                if table == "COLLARS":
                    ok = centered and abs(lo[axis] - plane) < 1e-6 and hi[axis] <= 3.5
                elif table == "BANDS":
                    ok = centered and 0.5 <= lo[axis] and hi[axis] <= 3.5
                else:
                    ok = centered and -0.5 <= lo[axis] <= 0.0 and 0.2 <= hi[axis] <= 1.5
            else:
                perp = [k for k in range(3) if k != axis]
                centered = all(3.0 <= lo[k] and hi[k] <= 13.0 for k in perp)
                if table == "COLLARS":
                    ok = centered and abs(hi[axis] - plane) < 1e-6 and lo[axis] >= 12.5
                elif table == "BANDS":
                    ok = centered and 12.5 <= lo[axis] and hi[axis] <= 15.5
                else:
                    ok = centered and 15.0 <= lo[axis] <= 16.0 and 16.0 <= hi[axis] <= 16.5
            check(ok, f"renderer: {table}[Direction.{direction}] no corresponde a su cara "
                      f"geometrica (caja {a}..{b})")


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def decode_png(path):
    """Decodifica un PNG completo y devuelve (ancho, alto, bytes RGBA).

    Valida firma, CRC de cada chunk, IHDR 8 bits RGBA sin entrelazar,
    descompresion zlib completa de IDAT, filtros de fila 0..4 y reconstruye
    todos los pixeles. Lanza ValueError con el motivo ante cualquier fallo.
    """
    with open(path, "rb") as handle:
        data = handle.read()
    if data[:8] != PNG_SIGNATURE:
        raise ValueError("firma PNG invalida")
    pos = 8
    header = None
    idat = []
    seen_iend = False
    while pos < len(data):
        if pos + 12 > len(data):
            raise ValueError("chunk truncado")
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        end = pos + 12 + length
        if end > len(data):
            raise ValueError(f"chunk {kind!r} truncado")
        body = data[pos + 8:pos + 8 + length]
        crc = struct.unpack(">I", data[pos + 8 + length:end])[0]
        if crc != (zlib.crc32(kind + body) & 0xFFFFFFFF):
            raise ValueError(f"CRC invalido en {kind!r}")
        if kind == b"IHDR":
            if length != 13:
                raise ValueError("IHDR con longitud invalida")
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            seen_iend = True
            break
        pos = end
    if header is None:
        raise ValueError("falta IHDR")
    if not seen_iend:
        raise ValueError("falta IEND")
    width, height, bit_depth, color_type, compression, filter_method, interlace = header
    if width == 0 or height == 0:
        raise ValueError("dimensiones vacias")
    if (bit_depth, color_type, compression, filter_method, interlace) != (8, 6, 0, 0, 0):
        raise ValueError("no es PNG RGBA de 8 bits sin entrelazar")
    if not idat:
        raise ValueError("falta IDAT")
    try:
        raw = zlib.decompress(b"".join(idat))
    except zlib.error as error:
        raise ValueError(f"zlib: {error}") from error
    bpp = 4
    stride = width * bpp
    expected = height * (stride + 1)
    if len(raw) != expected:
        raise ValueError(f"datos de pixeles con longitud {len(raw)}, se esperaban {expected}")
    previous = bytearray(stride)
    pixels = bytearray(height * stride)
    for y in range(height):
        base = y * (stride + 1)
        filter_type = raw[base]
        if filter_type > 4:
            raise ValueError(f"filtro PNG invalido {filter_type} en fila {y}")
        row = bytearray(raw[base + 1:base + 1 + stride])
        if filter_type == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif filter_type == 2:
            for i in range(stride):
                row[i] = (row[i] + previous[i]) & 0xFF
        elif filter_type == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + previous[i]) >> 1)) & 0xFF
        elif filter_type == 4:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = previous[i]
                up_left = previous[i - bpp] if i >= bpp else 0
                estimate = left + up - up_left
                da = abs(estimate - left)
                db = abs(estimate - up)
                dc = abs(estimate - up_left)
                predictor = left if (da <= db and da <= dc) else (up if db <= dc else up_left)
                row[i] = (row[i] + predictor) & 0xFF
        pixels[y * stride:(y + 1) * stride] = row
        previous = row
    return width, height, bytes(pixels)


def check_png(check, rel_path, label, width=16, height=16):
    path = os.path.join(ASSETS, rel_path)
    exists = os.path.exists(path)
    check(exists, f"falta la textura {rel_path}")
    if not exists:
        return False
    try:
        real_width, real_height, pixels = decode_png(path)
        ok = (real_width == width and real_height == height
              and len(pixels) == width * height * 4)
        detail = f"{real_width}x{real_height}"
    except (OSError, ValueError) as error:
        ok = False
        detail = str(error)
    check(ok, f"textura {rel_path} invalida o no es {width}x{height} ({detail})")
    return ok


def check_png_alpha(check, rel_path, mode):
    """Valida el canal alpha de una textura ya comprobada por check_png.

    mode="glass" exige solo alpha 0 o 255 y que existan pixeles de ambos tipos.
    mode="opaque" exige alpha 255 en todos los pixeles.
    """
    path = os.path.join(ASSETS, rel_path)
    if not os.path.exists(path):
        return
    try:
        width, height, pixels = decode_png(path)
    except (OSError, ValueError):
        return
    if len(pixels) != width * height * 4:
        return
    alphas = pixels[3::4]
    if mode == "glass":
        invalid = sum(1 for alpha in alphas if alpha not in (0, 255))
        check(invalid == 0,
              f"textura {rel_path}: alpha distinto de 0/255 en {invalid} pixeles")
        check(0 in alphas, f"textura {rel_path}: sin pixeles transparentes (alpha 0)")
        check(255 in alphas, f"textura {rel_path}: sin pixeles opacos (alpha 255)")
    else:
        invalid = sum(1 for alpha in alphas if alpha != 255)
        check(invalid == 0,
              f"textura {rel_path}: alpha distinto de 255 en {invalid} pixeles")


def check_pipe_tier(check, tier):
    tid = tier["id"]
    prefix = tier["prefix"]
    stages = oxidation_stages(tier)
    for thickness in THICKNESSES:
        tag = thickness["id"]
        factor = thickness["factor"]
        low, high = thickness["low"], thickness["high"]
        pipe = tier["pipe"] + thickness["suffix"]
        state_path = os.path.join(ASSETS, "blockstates", pipe + ".json")
        check(os.path.exists(state_path), f"blockstate ausente: {pipe}.json")
        if not os.path.exists(state_path):
            return
        entries = load_json(state_path).get("multipart", [])
        check(len(entries) == 13 * len(stages),
              f"blockstate {pipe}: se esperaban {13 * len(stages)} entradas y hay {len(entries)}")
        stage_prefix = {stage: thickness_model_prefix(tier, thickness, stage)
                        for stage, _ in stages}
        covered = set()
        for entry in entries:
            when = entry.get("when")
            model = entry.get("apply", {}).get("model", "")
            check(model.startswith(MOD + ":block/"), f"blockstate {pipe}: modelo raro {model}")
            model_path = os.path.join(ASSETS, "models", "block", model.split("/", 1)[-1] + ".json")
            check(os.path.exists(model_path), f"blockstate {pipe}: falta el modelo {model}")
            if when is None:
                check(tid != "copper", f"blockstate {pipe}: toda entrada de Cobre debe filtrar por oxidation")
                check(model == f"{MOD}:block/{prefix}line_pipe_core" if tag == "1x"
                      else model == f"{MOD}:block/{pref_for_none(tier, thickness)}line_pipe_core",
                      f"blockstate {pipe}: la entrada base no es el nucleo")
                covered.add(("none", "core", None))
                continue
            check(set(when) <= BLOCKSTATE_PROPS, f"blockstate {pipe}: propiedades desconocidas en {when}")
            stage_value = when.get("oxidation", "none")
            check(stage_value in stage_prefix, f"blockstate {pipe}: oxidation invalida {stage_value}")
            sprefix = stage_prefix.get(stage_value, prefix)
            check(model.startswith(f"{MOD}:block/{sprefix}line_pipe_"),
                  f"blockstate {pipe}: modelo {model} no usa el prefijo de la etapa {stage_value}")
            arm_conditions = {name: value for name, value in when.items() if name.endswith("_arrow")}
            if not arm_conditions:
                check(model == f"{MOD}:block/{sprefix}line_pipe_core",
                      f"blockstate {pipe}: la entrada base de {stage_value} no es el nucleo")
                covered.add((stage_value, "core", None))
                continue
            for name, value in arm_conditions.items():
                check(value in ("out", "in"), f"blockstate {pipe}: valor de flecha invalido {name}={value}")
                arm = name[:-6]
                check(when.get(arm) is True, f"blockstate {pipe}: {arm}_arrow sin {arm}=true")
                check(model == f"{MOD}:block/{sprefix}line_pipe_arm_{arm}"
                              + ("_in" if value == "in" else ""),
                      f"blockstate {pipe}: modelo {model} no corresponde a {arm}/{value}")
                covered.add((stage_value, arm, value))
        for stage_value, _ in stages:
            check((stage_value, "core", None) in covered,
                  f"blockstate {pipe}: falta el nucleo de oxidation={stage_value}")
            for arm in SIDES:
                for value in ("out", "in"):
                    check((stage_value, arm, value) in covered,
                          f"blockstate {pipe}: falta el estado {arm}_arrow={value} en oxidation={stage_value}")

        glass_lo = scaled_coord(5.45, factor) if False else round(8.0 - 2.0 * factor, 3)
        glass_hi = round(8.0 + 2.0 * factor, 3)
        frame_lo = round(8.0 - (8.0 - 5.35) * factor * 1.012, 3)
        frame_hi = round(8.0 + (10.65 - 8.0) * factor * 1.012, 3)
        scale_factor = factor if False else None
        all_arm_elements = {}
        for stage_value, _ in stages:
            sprefix = stage_prefix[stage_value]
            side_tex = f"{MOD}:block/{stage_prefix_for_texture(tier, stage_value)}pipe_arm"
            cap_tex = f"{MOD}:block/{stage_prefix_for_texture(tier, stage_value)}pipe_cap"
            frame_tex = f"{MOD}:block/{stage_prefix_for_texture(tier, stage_value)}pipe_frame"
            arm_elements = []
            for arm, outward in NORMALS.items():
                for suffix, expected in (("", outward), ("_in", tuple(-v for v in outward))):
                    name = f"{sprefix}line_pipe_arm_{arm}{suffix}"
                    path = os.path.join(ASSETS, "models", "block", name + ".json")
                    check(os.path.exists(path), f"modelo ausente: {name}.json")
                    if not os.path.exists(path):
                        continue
                    model = load_json(path)
                    check(model.get("render_type") == "minecraft:cutout",
                          f"{name}: render_type inesperado {model.get('render_type')}")
                    textures = model.get("textures", {})
                    for ref, want in (("side", side_tex), ("cap", cap_tex),
                                      ("frame", frame_tex), ("particle", frame_tex)):
                        check(textures.get(ref) == want,
                              f"{name}: textura {ref} inesperada {textures.get(ref)}")
                        loc = textures.get(ref, "")
                        tex_path = os.path.join(ASSETS, "textures", "block",
                                                loc.split(":")[-1].replace("block/", "") + ".png")
                        check(os.path.exists(tex_path), f"{name}: falta la textura {loc}")
                    elements = model.get("elements", [])
                    check(len(elements) == 9, f"{name}: se esperaban 9 elementos y hay {len(elements)}")
                    arm_elements.append((name, elements))
                    all_arm_elements[name] = elements
                    check(not coplanar_overlaps(elements),
                          f"{name}: tiene caras coplanares solapadas entre sus elementos")
                    if not elements:
                        continue
                    arrow_faces = 0
                    cap_faces = 0
                    glass_elements = 0
                    for element in elements:
                        lo, hi = element["from"], element["to"]
                        face_map = element.get("faces", {})
                        refs = {data.get("texture") for data in face_map.values()}
                        if "#side" in refs:
                            glass_elements += 1
                            axis, side = FACE_AXIS[arm]
                            perp = [k for k in range(3) if k != axis]
                            check(abs(lo[perp[0]] - glass_lo) < 0.01
                                  and abs(hi[perp[0]] - glass_hi) < 0.01
                                  and abs(lo[perp[1]] - glass_lo) < 0.01
                                  and abs(hi[perp[1]] - glass_hi) < 0.01,
                                  f"{name}: vidrio perpendicular {lo}..{hi}, se esperaba {glass_lo}..{glass_hi}")
                            axis_negative = outward[axis] < 0
                            if axis_negative:
                                axis_ok = (abs(lo[axis] - 0.0) < 0.01
                                           and abs(hi[axis] - glass_lo) < 0.01)
                            else:
                                axis_ok = (abs(lo[axis] - glass_hi) < 0.01
                                           and abs(hi[axis] - 16.0) < 0.01)
                            check(axis_ok, f"{name}: vidrio en eje {lo}..{hi}")
                            check(refs <= {"#side", "#cap"},
                                  f"{name}: el vidrio usa texturas inesperadas {sorted(refs)}")
                            for face, data in face_map.items():
                                ref = data.get("texture")
                                if ref == "#side":
                                    arrow_faces += 1
                                    rotation = data.get("rotation", 0)
                                    check(data.get("uv") == [0, 0, 16, 16],
                                          f"{name}: UV inesperada en {face}")
                                    up = texture_up(face, lo, hi, rotation)
                                    direction = tuple(sign(v) for v in up)
                                    check(direction == expected,
                                          f"{name}: flecha en cara {face} apunta {direction}, "
                                          f"se esperaba {expected}")
                                elif ref == "#cap":
                                    cap_faces += 1
                                    check(face == arm,
                                          f"{name}: la tapa debe estar en la cara exterior {arm} y esta en {face}")
                                    axis2, side2 = FACE_AXIS[arm]
                                    outer = lo[axis2] if side2 < 0 else hi[axis2]
                                    edge = 0.0 if side2 < 0 else 16.0
                                    check(abs(outer - edge) < 1e-6,
                                          f"{name}: la tapa no queda en el borde exterior ({outer})")
                                    check(data.get("uv") == [0, 0, 16, 16],
                                          f"{name}: UV inesperada en la tapa {face}")
                                else:
                                    check(False, f"{name}: cara {face} del vidrio con textura {ref}")
                        else:
                            check(refs == {"#frame"},
                                  f"{name}: las piezas de marco deben usar #frame ({sorted(refs)})")
                            axis, side = FACE_AXIS[arm]
                            for k in range(3):
                                if k == axis:
                                    continue
                                check(lo[k] >= frame_lo - 0.02 and hi[k] <= frame_hi + 0.02,
                                      f"{name}: marco perpendicular fuera de rango {lo}..{hi}")
                            near = lo[axis] if side < 0 else 16.0 - hi[axis]
                            far = hi[axis] if side < 0 else 16.0 - lo[axis]
                            axis_scale = glass_lo / 6.0
                            check(near >= 0.30 * axis_scale - 0.01
                                  and far <= 5.30 * axis_scale + 0.01,
                                  f"{name}: marco en eje inesperado {lo}..{hi}")
                    check(glass_elements == 1,
                          f"{name}: se esperaba un elemento de vidrio y hay {glass_elements}")
                    check(arrow_faces == 4,
                          f"{name}: se esperaban 4 caras con flecha y hay {arrow_faces}")
                    check(cap_faces == 1,
                          f"{name}: se esperaba 1 cara de tapa y hay {cap_faces}")

            core_name = f"{sprefix}line_pipe_core"
            core = load_json(ASSETS, "models", "block", core_name + ".json")
            check(core.get("render_type") == "minecraft:cutout",
                  f"nucleo {pipe}/{stage_value}: render_type inesperado {core.get('render_type')}")
            core_tex = f"{MOD}:block/{stage_prefix_for_texture(tier, stage_value)}pipe_core"
            core_textures = core.get("textures", {})
            check(core_textures.get("glass") == core_tex,
                  f"{pipe}/{stage_value}: el vidrio del nucleo debe usar {core_tex}")
            check(core_textures.get("frame") == frame_tex,
                  f"{pipe}/{stage_value}: el marco del nucleo debe usar {frame_tex}")
            check(core_textures.get("particle") == frame_tex,
                  f"{pipe}/{stage_value}: la particula del nucleo debe usar {frame_tex}")
            core_elements = core.get("elements", [])
            check(len(core_elements) == 13,
                  f"nucleo {pipe}/{stage_value}: se esperaban 13 elementos y hay {len(core_elements)}")
            check(not coplanar_overlaps(core_elements),
                  f"nucleo {pipe}/{stage_value}: tiene caras coplanares solapadas entre sus elementos")
            glass_elements = 0
            frame_elements = 0
            for element in core_elements:
                lo, hi = element["from"], element["to"]
                face_map = element.get("faces", {})
                refs = {data.get("texture") for data in face_map.values()}
                if "#glass" in refs:
                    glass_elements += 1
                    check(refs == {"#glass"},
                          f"nucleo {pipe}/{stage_value}: el vidrio mezcla texturas {sorted(refs)}")
                    check(all(abs(lo[k] - glass_lo) < 0.01 and abs(hi[k] - glass_hi) < 0.01
                              for k in range(3)),
                          f"nucleo {pipe}/{stage_value}: caja de vidrio inesperada {lo}..{hi}")
                    for face, data in face_map.items():
                        check(data.get("uv") == [0, 0, 16, 16],
                              f"nucleo {pipe}/{stage_value}: cara {face} sin UV completa")
                else:
                    frame_elements += 1
                    check(refs == {"#frame"},
                          f"nucleo {pipe}/{stage_value}: el marco debe usar #frame ({sorted(refs)})")
                    check(all(lo[k] >= low - 0.01 and hi[k] <= high + 0.01 for k in range(3)),
                          f"nucleo {pipe}/{stage_value}: marco fuera de {low}..{high} {lo}..{hi}")
            check(glass_elements == 1,
                  f"nucleo {pipe}/{stage_value}: se esperaba un elemento de vidrio y hay {glass_elements}")
            check(frame_elements == 12,
                  f"nucleo {pipe}/{stage_value}: se esperaban 12 elementos de marco y hay {frame_elements}")
            for name, elements in arm_elements:
                check(not coplanar_overlaps(core_elements, elements),
                      f"{name}: caras coplanares solapadas entre el nucleo y el brazo")

        item_model_path = os.path.join(ASSETS, "models", "item", pipe + ".json")
        check(os.path.exists(item_model_path), f"falta el modelo de item {pipe}")
        if os.path.exists(item_model_path):
            item_model = load_json(item_model_path)
            check(item_model.get("parent") == "minecraft:item/generated",
                  f"modelo de item {pipe}: parent inesperado {item_model.get('parent')}")
            layer = item_model.get("textures", {}).get("layer0", "")
            check(layer == f"{MOD}:item/{pipe}",
                  f"modelo de item {pipe}: layer0 inesperado {layer}")
        check_png(check, f"textures/item/{pipe}.png", f"icono {pipe}")

        loot_path = os.path.join(RES, "data", MOD, "loot_tables", "blocks", pipe + ".json")
        check(os.path.exists(loot_path), f"falta la loot table {pipe}.json")
        if os.path.exists(loot_path):
            loot = load_json(loot_path)
            entries = [entry.get("name")
                       for pool in loot.get("pools", [])
                       for entry in pool.get("entries", [])]
            check(f"{MOD}:{pipe}" in entries,
                  f"loot table {pipe}: no suelta {MOD}:{pipe} ({entries})")

        recipe_path = os.path.join(RES, "data", MOD, "recipes", pipe + ".json")
        check(os.path.exists(recipe_path), f"falta la receta {pipe}.json")
        if os.path.exists(recipe_path):
            recipe = load_json(recipe_path)
            check(recipe.get("result", {}).get("item") == f"{MOD}:{pipe}",
                  f"receta {pipe}: resultado inesperado")
            check(int(recipe.get("result", {}).get("count", 0)) >= 1,
                  f"receta {pipe}: cantidad invalida")
            check(bool(recipe.get("key", recipe.get("ingredients"))),
                  f"receta {pipe}: sin ingredientes")

    # Texturas compartidas por todos los grosores de cada etapa del tier.
    for stage_value, sprefix in stages:
        for suffix, alpha_mode in (("pipe_core", "glass"), ("pipe_arm", "glass"),
                                   ("pipe_cap", "opaque"), ("pipe_frame", "opaque")):
            rel = f"textures/block/{sprefix}{suffix}.png"
            check_png(check, rel, f"{tid}/{stage_value}:{suffix}")
            check_png_alpha(check, rel, alpha_mode)
    check_png(check, f"textures/block/{prefix}pipe_socket.png", f"{tid}:socket")
    check_png_alpha(check, f"textures/block/{prefix}pipe_socket.png", "opaque")
    check_png(check, f"textures/block/{tier['collar']}.png", f"{tid}:collar")


def pref_for_none(tier, thickness):
    return thickness_model_prefix(tier, thickness, "none")


def stage_prefix_for_texture(tier, stage):
    if tier["id"] == "copper" and stage != "none":
        return f"copper_{stage}_"
    return tier["prefix"]


def check_port_tier(check, tier):
    prefix = tier["prefix"]
    port = tier["port"]
    item_model_path = os.path.join(ASSETS, "models", "item", port + ".json")
    check(os.path.exists(item_model_path), f"falta el modelo de item {port}")
    expected_tex = f"textures/item/{prefix}port.png"
    if os.path.exists(item_model_path):
        model = load_json(item_model_path)
        layer = model.get("textures", {}).get("layer0", "")
        check(layer == f"{MOD}:item/{prefix}port",
              f"modelo de item {port}: layer0 inesperado {layer}")
    check_png(check, expected_tex, f"icono {port}")
    recipe_path = os.path.join(RES, "data", MOD, "recipes", port + ".json")
    check(os.path.exists(recipe_path), f"falta la receta {port}.json")
    if os.path.exists(recipe_path):
        recipe = load_json(recipe_path)
        check(recipe.get("result", {}).get("item") == f"{MOD}:{port}",
              f"receta {port}: resultado inesperado")
        check(int(recipe.get("result", {}).get("count", 0)) >= 1,
              f"receta {port}: cantidad invalida")


def check_adapter(check):
    """Valida recursos del Adaptador universal (H4-F3)."""
    state_path = os.path.join(ASSETS, "blockstates", "adapter.json")
    check(os.path.exists(state_path), "adaptador: falta blockstates/adapter.json")
    if os.path.exists(state_path):
        multipart = load_json(state_path).get("multipart", [])
        check(len(multipart) == 7, f"adaptador: blockstate con {len(multipart)} entradas (esperadas 7)")
        models_seen = set()
        for entry in multipart:
            model = entry.get("apply", {}).get("model", "")
            stem = model.split("/", 1)[-1]
            models_seen.add(stem)
            path = os.path.join(ASSETS, "models", "block", stem + ".json")
            check(os.path.exists(path), f"adaptador: falta modelo {stem}")
            if os.path.exists(path):
                data = load_json(path)
                check(data.get("render_type") == "minecraft:cutout", f"adaptador: {stem} sin cutout")
                textures = data.get("textures", {})
                check(textures.get("all") == f"{MOD}:block/adapter"
                      and textures.get("particle") == f"{MOD}:block/adapter",
                      f"adaptador: {stem} con texturas inesperadas {textures}")
                elements = data.get("elements", [])
                check(len(elements) == 1, f"adaptador: {stem} debe tener 1 elemento")
                if elements:
                    lo, hi = elements[0]["from"], elements[0]["to"]
                    if stem == "adapter_core":
                        check(lo == [2.5, 2.5, 2.5] and hi == [13.5, 13.5, 13.5],
                              f"adaptador: caja central inesperada {lo}..{hi}")
                    else:
                        side = stem.replace("adapter_arm_", "")
                        check(side in SIDES, f"adaptador: brazo desconocido {stem}")
                        if side in SIDES:
                            axis, sign = FACE_AXIS[side]
                            edge = lo[axis] if sign < 0 else hi[axis]
                            check(abs(edge - (0.06 if sign < 0 else 15.94)) < 1e-6,
                                  f"adaptador: {stem} debe quedar 0.06 px dentro del borde ({edge})")
                            inner = hi[axis] if sign < 0 else lo[axis]
                            if sign < 0:
                                inner_ok = 2.5 + 1e-6 < inner <= 2.6
                            else:
                                inner_ok = 13.4 <= inner < 13.5 - 1e-6
                            check(inner_ok,
                                  f"adaptador: {stem} debe solapar el cuerpo central ({inner})")
        check(models_seen == {"adapter_core"} | {f"adapter_arm_{s}" for s in SIDES},
              f"adaptador: modelos inesperados {sorted(models_seen)}")
    check_png(check, "textures/block/adapter.png", "adaptador bloque")
    check_png(check, "textures/item/adapter.png", "adaptador icono")
    check_png_alpha(check, "textures/block/adapter.png", "opaque")
    item_model_path = os.path.join(ASSETS, "models", "item", "adapter.json")
    check(os.path.exists(item_model_path), "adaptador: falta modelo de item")
    if os.path.exists(item_model_path):
        item_model = load_json(item_model_path)
        check(item_model.get("parent") == "minecraft:item/generated"
              and item_model.get("textures", {}).get("layer0") == f"{MOD}:item/adapter",
              "adaptador: modelo de item inesperado")
    recipe_path = os.path.join(RES, "data", MOD, "recipes", "adapter.json")
    check(os.path.exists(recipe_path), "adaptador: falta receta")
    if os.path.exists(recipe_path):
        recipe = load_json(recipe_path)
        check(recipe.get("result", {}).get("item") == f"{MOD}:adapter"
              and int(recipe.get("result", {}).get("count", 0)) >= 1,
              "adaptador: receta con resultado inesperado")
        ingredients = [v.get("item") for v in recipe.get("key", {}).values()]
        check("minecraft:iron_ingot" in ingredients and "minecraft:glass" in ingredients,
              f"adaptador: ingredientes inesperados {ingredients}")
    loot_path = os.path.join(RES, "data", MOD, "loot_tables", "blocks", "adapter.json")
    check(os.path.exists(loot_path), "adaptador: falta loot table")
    if os.path.exists(loot_path):
        loot = load_json(loot_path)
        entries = [e.get("name") for pool in loot.get("pools", []) for e in pool.get("entries", [])]
        check(f"{MOD}:adapter" in entries, "adaptador: la loot table no suelta adapter")
    tag_path = os.path.join(RES, "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json")
    if os.path.exists(tag_path):
        check(f"{MOD}:adapter" in load_json(tag_path).get("values", []),
              "adaptador: falta en tag mineable/pickaxe")
    lang_dir = os.path.join(ASSETS, "lang")
    langs = {name: load_json(lang_dir, name + ".json") for name in ("en_us", "es_es", "es_mx")}
    for name, data in langs.items():
        check("block.linepipes.adapter" in data, f"adaptador: falta nombre en {name}")
    check(langs["es_es"].get("block.linepipes.adapter") != langs["en_us"].get("block.linepipes.adapter")
          and langs["es_mx"].get("block.linepipes.adapter") != langs["en_us"].get("block.linepipes.adapter"),
          "adaptador: nombre sin traducir en es_es/es_mx")


WIRELESS_METALS = (
    {"id": "copper", "block": "wireless_line_pipe", "pipe": "line_pipe", "en": "Copper", "es": "cobre",
     "stages": (("none", "", ""),)},
    {"id": "iron", "block": "iron_wireless_line_pipe", "pipe": "iron_line_pipe", "en": "Iron", "es": "hierro",
     "stages": (("none", "iron_", "iron_"),)},
    {"id": "gold", "block": "gold_wireless_line_pipe", "pipe": "gold_line_pipe", "en": "Gold", "es": "oro",
     "stages": (("none", "gold_", "gold_"),)},
    {"id": "netherite", "block": "netherite_wireless_line_pipe", "pipe": "netherite_line_pipe",
     "en": "Netherite", "es": "netherita", "stages": (("none", "netherite_", "netherite_"),)},
)
WIRELESS_RANGES = ("t1", "t2", "t3", "t4", "t5")


def wireless_model_prefix(metal_id, stage_name, range_id):
    tag = f"wireless_{range_id}_" if stage_name == "none" else f"wireless_{stage_name}_{range_id}_"
    if metal_id == "copper":
        return tag
    return f"{metal_id}_{tag}"


def check_wireless(check):
    """Valida recursos y contrato Java de las 20 tuberias inalambricas H5-F1."""
    langs = {name: load_json(os.path.join(ASSETS, "lang", name + ".json"))
             for name in ("en_us", "es_es", "es_mx")}
    for range_id in WIRELESS_RANGES:
        rel = f"textures/block/wireless_pearl_{range_id}.png"
        check_png(check, rel, f"perla inalambrica {range_id}")
        check_png_alpha(check, rel, "opaque")
    tag = load_json(os.path.join(RES, "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json"))
    lang_keys = (
        "linepipes.tooltip.wireless", "linepipes.tooltip.wireless_range",
        "linepipes.jade.wireless_metal_range", "linepipes.jade.wireless_link",
        "linepipes.jade.wireless_status", "linepipes.jade.link_none",
        "linepipes.jade.peer_at", "linepipes.message.wireless_linked",
        "linepipes.message.wireless_selected", "linepipes.message.wireless_unlinked",
        "linepipes.message.wireless_different_metal",
        "linepipes.message.wireless_target_not_loaded",
    )
    for range_id in WIRELESS_RANGES:
        lang_keys += (f"linepipes.wireless.{range_id}",)
        for status in ("linked", "no_peer", "out_of_range", "chunk_unloaded", "broken", "wrong_metal"):
            lang_keys += (f"linepipes.wireless.status.{status}",)
    for key in lang_keys:
        check(all(key in langs[name] and str(langs[name][key]).strip() for name in langs),
              f"inalambrica: falta texto {key} en algun idioma")
        if all(key in langs[name] for name in langs):
            check(langs["es_es"][key] != langs["en_us"][key] and langs["es_mx"][key] != langs["en_us"][key],
                  f"inalambrica: {key} sin traducir en es_es/es_mx")
    model_count = 0
    block_ids = []
    for metal in WIRELESS_METALS:
        for stage_name, base_prefix, tex_prefix in metal["stages"]:
            wtex = f"{tex_prefix}wireless_pipe_"
            frame_tex = f"{MOD}:block/{wtex}frame"
            core_tex = f"{MOD}:block/{wtex}core"
            arm_tex = f"{MOD}:block/{wtex}arm"
            cap_tex = f"{MOD}:block/{wtex}cap"
            for kind, mode in (("frame", "opaque"), ("core", "glass"), ("arm", "glass"), ("cap", "opaque")):
                rel = f"textures/block/{wtex}{kind}.png"
                check_png(check, rel, f"inalambrica {metal['id']}/{stage_name}:{kind}")
                check_png_alpha(check, rel, mode)
            for range_id in WIRELESS_RANGES:
                wprefix = wireless_model_prefix(metal["id"], stage_name, range_id)
                core_name = f"{wprefix}line_pipe_core"
                core_path = os.path.join(ASSETS, "models", "block", core_name + ".json")
                check(os.path.exists(core_path), f"inalambrica: falta modelo {core_name}")
                if os.path.exists(core_path):
                    core = load_json(core_path)
                    check(core.get("render_type") == "minecraft:cutout",
                          f"inalambrica: {core_name} sin cutout")
                    textures = core.get("textures", {})
                    expected_tex = {"particle": frame_tex, "frame": frame_tex,
                                    "glass": core_tex,
                                    "pearl": f"{MOD}:block/wireless_pearl_{range_id}"}
                    check(all(textures.get(k) == v for k, v in expected_tex.items()),
                          f"inalambrica: {core_name} texturas inesperadas {textures}")
                    elements = core.get("elements", [])
                    check(len(elements) == 14,
                          f"inalambrica: {core_name} debe tener 14 elementos (13 de marco/vidrio + perla) y tiene {len(elements)}")
                    check(not coplanar_overlaps(elements), f"inalambrica: {core_name} con caras coplanares")
                    if len(elements) >= 14:
                        pearl = elements[-1]
                        check(pearl.get("from") == [7, 7, 7] and pearl.get("to") == [9, 9, 9]
                              and all(face.get("texture") == "#pearl"
                                      for face in pearl.get("faces", {}).values())
                              and len(pearl.get("faces", {})) == 6,
                              f"inalambrica: {core_name} perla interior inesperada")
                        glass_ok = any(
                            "#glass" in {d.get("texture") for d in e.get("faces", {}).values()}
                            and e.get("from") == [6, 6, 6] and e.get("to") == [10, 10, 10]
                            for e in elements[:-1])
                        check(glass_ok, f"inalambrica: {core_name} vidrio 1x 6..10 inesperado")
                    model_count += 1
                for arm in SIDES:
                    for suffix in ("", "_in"):
                        arm_name = f"{wprefix}line_pipe_arm_{arm}{suffix}"
                        arm_path = os.path.join(ASSETS, "models", "block", arm_name + ".json")
                        check(os.path.exists(arm_path), f"inalambrica: falta modelo {arm_name}")
                        if not os.path.exists(arm_path):
                            continue
                        data = load_json(arm_path)
                        check(data.get("render_type") == "minecraft:cutout",
                              f"inalambrica: {arm_name} sin cutout")
                        textures = data.get("textures", {})
                        expected_tex = {"particle": frame_tex, "frame": frame_tex,
                                        "side": arm_tex, "cap": cap_tex}
                        check(all(textures.get(k) == v for k, v in expected_tex.items()),
                              f"inalambrica: {arm_name} texturas inesperadas {textures}")
                        elements = data.get("elements", [])
                        check(len(elements) == 9,
                              f"inalambrica: {arm_name} debe tener 9 elementos y tiene {len(elements)}")
                        check(not coplanar_overlaps(elements), f"inalambrica: {arm_name} con caras coplanares")
                        model_count += 1
        for range_id in WIRELESS_RANGES:
            block_id = f"{metal['block']}_{range_id}"
            block_ids.append(block_id)
            state_path = os.path.join(ASSETS, "blockstates", block_id + ".json")
            check(os.path.exists(state_path), f"inalambrica: falta blockstate {block_id}")
            if os.path.exists(state_path):
                entries = load_json(state_path).get("multipart", [])
                expected_entries = 13 * len(metal["stages"])
                check(len(entries) == expected_entries,
                      f"inalambrica: blockstate {block_id} con {len(entries)} entradas (esperadas {expected_entries})")
                seen_models = set()
                for entry in entries:
                    model = entry.get("apply", {}).get("model", "")
                    stem = model.split("/", 1)[-1]
                    seen_models.add(stem)
                    check(os.path.exists(os.path.join(ASSETS, "models", "block", stem + ".json")),
                          f"inalambrica: {block_id} referencia modelo ausente {stem}")
                    when = entry.get("when") or {}
                    check("oxidation" not in when,
                          f"inalambrica: {block_id} no debe usar oxidation (estado reducido)")
                    if any(k.endswith("_arrow") for k in when):
                        arm_keys = [k for k in when if k.endswith("_arrow")]
                        check(len(arm_keys) == 1, f"inalambrica: {block_id} con varias flechas en {when}")
                        side = arm_keys[0][:-6]
                        check(when.get(side) is True and when[arm_keys[0]] in ("out", "in"),
                              f"inalambrica: {block_id} condicion de brazo invalida {when}")
                expected_models = set()
                for stage_name, _, _ in metal["stages"]:
                    wprefix = wireless_model_prefix(metal["id"], stage_name, range_id)
                    expected_models.add(f"{wprefix}line_pipe_core")
                    for arm in SIDES:
                        expected_models.add(f"{wprefix}line_pipe_arm_{arm}")
                        expected_models.add(f"{wprefix}line_pipe_arm_{arm}_in")
                check(seen_models == expected_models,
                      f"inalambrica: blockstate {block_id} no cubre exactamente sus modelos")
            item_model_path = os.path.join(ASSETS, "models", "item", block_id + ".json")
            check(os.path.exists(item_model_path), f"inalambrica: falta modelo de item {block_id}")
            if os.path.exists(item_model_path):
                item_model = load_json(item_model_path)
                check(item_model.get("parent") == "minecraft:item/generated"
                      and item_model.get("textures", {}).get("layer0") == f"{MOD}:item/{block_id}",
                      f"inalambrica: modelo de item {block_id} inesperado")
            check_png(check, f"textures/item/{block_id}.png", f"icono {block_id}")
            recipe_path = os.path.join(RES, "data", MOD, "recipes", block_id + ".json")
            check(os.path.exists(recipe_path), f"inalambrica: falta receta {block_id}")
            if os.path.exists(recipe_path):
                recipe = load_json(recipe_path)
                check(recipe.get("result", {}).get("item") == f"{MOD}:{block_id}",
                      f"inalambrica: receta {block_id} con resultado inesperado")
                ingredients = [v.get("item") for v in recipe.get("key", {}).values()]
                check("minecraft:ender_pearl" in ingredients or "minecraft:ender_eye" in ingredients,
                      f"inalambrica: receta {block_id} sin Perla/Ojo de Ender")
                prev = recipe.get("key", {}).get("W", {}).get("item")
                if range_id == "t1":
                    check(prev == f"{MOD}:{metal['pipe']}",
                          f"inalambrica: receta {block_id} debe partir de {metal['pipe']} y parte de {prev}")
                else:
                    previous_index = WIRELESS_RANGES.index(range_id) - 1
                    previous_block = f"{metal['block']}_{WIRELESS_RANGES[previous_index]}"
                    check(prev == f"{MOD}:{previous_block}",
                          f"inalambrica: receta {block_id} debe encadenar desde {previous_block} y usa {prev}")
            loot_path = os.path.join(RES, "data", MOD, "loot_tables", "blocks", block_id + ".json")
            check(os.path.exists(loot_path), f"inalambrica: falta loot table {block_id}")
            if os.path.exists(loot_path):
                loot = load_json(loot_path)
                entries = [e.get("name") for pool in loot.get("pools", []) for e in pool.get("entries", [])]
                check(f"{MOD}:{block_id}" in entries, f"inalambrica: loot {block_id} no suelta su bloque")
            check(f"{MOD}:{block_id}" in tag.get("values", []),
                  f"inalambrica: {block_id} fuera de mineable/pickaxe")
            for lang, data in langs.items():
                key = f"block.linepipes.{block_id}"
                check(key in data and str(data[key]).strip(), f"inalambrica: falta {key} en {lang}")
                if key in data:
                    check(data[key] != langs["en_us"].get(key) if lang != "en_us" else True,
                          f"inalambrica: {key} sin traducir en {lang}")
    check(len(block_ids) == 20, f"inalambrica: se esperaban 20 bloques y hay {len(block_ids)}")
    check(model_count == 260, f"inalambrica: se esperaban 260 modelos y hay {model_count}")
    # Contrato Java H5-F1.
    files = {name: open(os.path.join(JAVA_DIR, name), encoding="utf-8").read()
             for name in ("WirelessRange.java", "WirelessPipeBlock.java", "WirelessLinks.java",
                          "WirelessPipeItem.java", "PipeBlockEntity.java", "PipeDisplayData.java",
                          "PipeJadeProvider.java", "LineNetwork.java", "LinePipes.java")}
    for needle in ('T1("t1", 1', 'T2("t2", 3', 'T3("t3", 5', 'T4("t4", 0', 'T5("t5", -1',
                   "within(ResourceKey<Level>", "effective(WirelessRange"):
        check(needle in files["WirelessRange.java"], f"inalambrica: WirelessRange sin {needle}")
    check("class WirelessPipeBlock extends PipeBlock" in files["WirelessPipeBlock.java"],
          "inalambrica: WirelessPipeBlock debe extender PipeBlock")
    check("PipeThickness.NORMAL" in files["WirelessPipeBlock.java"],
          "inalambrica: la tuberia inalambrica conserva el grosor 1x")
    check("createBlockStateDefinition" in files["WirelessPipeBlock.java"]
          and "CONNECTIONS.values().forEach(builder::add)" in files["WirelessPipeBlock.java"],
          "inalambrica: WirelessPipeBlock debe reducir sus estados (sin oxidation/waxed)")
    for needle in ("enum LinkStatus", "activePeer", "status(ServerLevel", "pair(", "unlink(",
                   "linepipes.message.wireless_different_metal", "OUT_OF_RANGE", "CHUNK_UNLOADED"):
        check(needle in files["WirelessLinks.java"], f"inalambrica: WirelessLinks sin {needle}")
    for needle in ('tag.put("WirelessPeer"', 'tag.contains("WirelessPeer"', "setWirelessPeer",
                   "hasWirelessPeer", "wirelessPeerRange"):
        check(needle in files["PipeBlockEntity.java"], f"inalambrica: PipeBlockEntity sin {needle}")
    for needle in ("WirelessPipeBlock", "WirelessLinks.status", "LINK_STATUS", "EFFECTIVE_RANGE", "PEER"):
        check(needle in files["PipeDisplayData.java"], f"inalambrica: PipeDisplayData sin {needle}")
    for needle in ("linepipes.jade.wireless_metal_range", "linepipes.jade.wireless_link",
                   "linepipes.jade.wireless_status", "linepipes.jade.link_none"):
        check(needle in files["PipeJadeProvider.java"], f"inalambrica: PipeJadeProvider sin {needle}")
    for needle in ("WirelessPipeBlock", "WirelessLinks.activePeer", "undirectedPipeNeighbors",
                   "directedEdges", "record Node(ServerLevel level, BlockPos pos)"):
        check(needle in files["LineNetwork.java"], f"inalambrica: LineNetwork sin {needle}")
    for needle in ('"wireless_line_pipe_t1"', '"wireless_line_pipe_t5"',
                   '"iron_wireless_line_pipe_t1"', '"gold_wireless_line_pipe_t3"',
                   '"netherite_wireless_line_pipe_t5"', "new WirelessPipeBlock", "new WirelessPipeItem"):
        check(needle in files["LinePipes.java"], f"inalambrica: LinePipes sin {needle}")
    check("snownee." not in files["PipeDisplayData.java"], "inalambrica: PipeDisplayData no debe depender de Jade")
    toml = open(os.path.join(RES, "META-INF", "mods.toml"), encoding="utf-8").read()
    check("inalambr" in toml.lower(), "inalambrica: mods.toml debe describir las tuberias inalambricas")


LIQUID_METALS = (
    {"id": "copper", "block": "liquid_line_pipe", "pipe": "line_pipe", "ingot": "minecraft:copper_ingot",
     "en": "Copper", "es": "cobre", "src": ""},
    {"id": "iron", "block": "iron_liquid_line_pipe", "pipe": "iron_line_pipe", "ingot": "minecraft:iron_ingot",
     "en": "Iron", "es": "hierro", "src": "iron_"},
    {"id": "gold", "block": "gold_liquid_line_pipe", "pipe": "gold_line_pipe", "ingot": "minecraft:gold_ingot",
     "en": "Gold", "es": "oro", "src": "gold_"},
    {"id": "netherite", "block": "netherite_liquid_line_pipe", "pipe": "netherite_line_pipe",
     "ingot": "minecraft:netherite_ingot", "en": "Netherite", "es": "netherita", "src": "netherite_"},
)
LIQUID_THICKNESSES = (("1x", ""), ("2x", "_2x"), ("4x", "_4x"), ("8x", "_8x"), ("16x", "_16x"))
LIQUID_TIER = {"1x": 1, "2x": 2, "4x": 3, "8x": 4, "16x": 5}
LIQUID_CHANNELS = {"1x": 1, "2x": 2, "4x": 4, "8x": 6, "16x": 9}



def _slime_px(pixels, width, x, y):
    i = (y * width + x) * 4
    r, g, b, a = pixels[i:i + 4]
    return a == 255 and g >= 120 and g - r >= 45 and g - b >= 45


def _slime_px(pixels, width, x, y):
    i = (y * width + x) * 4
    r, g, b, a = pixels[i:i + 4]
    return a == 255 and g >= 120 and g - r >= 45 and g - b >= 45


def _lum(r, g, b):
    return 0.299 * r + 0.587 * g + 0.114 * b


def _px_rgba(pixels, width, x, y):
    i = (y * width + x) * 4
    return tuple(pixels[i:i + 4])


def check_mouth_texture(check, rel_path):
    """Valida la textura de boca: marco metalico, anillo slime y hueco oscuro."""
    path = os.path.join(ASSETS, rel_path)
    if not os.path.exists(path):
        return
    width, height, pixels = decode_png(path)
    slime = 0
    dark = 0
    center_dark = 0
    for yy in range(16):
        for xx in range(16):
            r, g, b, a = _px_rgba(pixels, width, xx, yy)
            if a == 255 and g >= 120 and g - r >= 45 and g - b >= 45:
                slime += 1
            if _lum(r, g, b) < 48:
                dark += 1
                if 4 <= xx <= 11 and 4 <= yy <= 11:
                    center_dark += 1
    check(slime >= 30, f"liquidos: {rel_path} sin anillo de sello slime ({slime})")
    check(center_dark >= 40,
          f"liquidos: {rel_path} sin hueco oscuro central ({center_dark})")
    frame_ok = True
    for yy in range(16):
        for xx in range(16):
            if min(xx, yy, 15 - xx, 15 - yy) <= 1:
                r, g, b, a = _px_rgba(pixels, width, xx, yy)
                if a != 255 or (g - r >= 45 and g - b >= 45) or _lum(r, g, b) < 48:
                    frame_ok = False
    check(frame_ok, f"liquidos: {rel_path} con marco exterior no metalico")


def check_window_texture(check, rel_path):
    """Valida el vidrio grande: sello slime perimetral, centro cutout y brillo."""
    path = os.path.join(ASSETS, rel_path)
    if not os.path.exists(path):
        return
    width, height, pixels = decode_png(path)
    ring = ring_slime = transparent = opaque_inner = 0
    alpha_bad = 0
    for yy in range(16):
        for xx in range(16):
            r, g, b, a = _px_rgba(pixels, width, xx, yy)
            if a not in (0, 255):
                alpha_bad += 1
                continue
            slime = a == 255 and g >= 120 and g - r >= 45 and g - b >= 45
            if min(xx, yy, 15 - xx, 15 - yy) <= 1:
                ring += 1
                if slime:
                    ring_slime += 1
            elif a == 0:
                transparent += 1
            else:
                opaque_inner += 1
    check(alpha_bad == 0, f"liquidos: {rel_path} con alpha distinto de 0/255 ({alpha_bad})")
    check(ring_slime == ring and ring >= 100,
          f"liquidos: {rel_path} sin banda perimetral completa de sello slime "
          f"({ring_slime}/{ring})")
    check(transparent >= 120,
          f"liquidos: {rel_path} con centro poco transparente ({transparent})")
    check(1 <= opaque_inner <= 12,
          f"liquidos: {rel_path} con brillo de cristal inesperado ({opaque_inner})")


def check_channel_texture(check, rel_path):
    """Valida el tubo/canal interno: opaco, borde oscuro y relleno de fluido azul."""
    path = os.path.join(ASSETS, rel_path)
    if not os.path.exists(path):
        return
    width, height, pixels = decode_png(path)
    opaque = blue = dark_border = 0
    for yy in range(16):
        for xx in range(16):
            r, g, b, a = _px_rgba(pixels, width, xx, yy)
            if a != 255:
                continue
            opaque += 1
            if b > r + 25 and b > 70:
                blue += 1
            if min(xx, yy, 15 - xx, 15 - yy) <= 1 and _lum(r, g, b) < 130:
                dark_border += 1
    check(opaque == 256, f"liquidos: {rel_path} debe ser opaco ({opaque}/256)")
    check(blue >= 40, f"liquidos: {rel_path} sin relleno de fluido azul ({blue})")
    check(dark_border >= 60,
          f"liquidos: {rel_path} sin borde oscuro de tubo ({dark_border})")


def check_liquid_icon(check, rel_path, block_id, tag_name):
    """Valida el icono: 1x legado; 2x..16x carcasa con bocas al frente y vidrio."""
    path = os.path.join(ASSETS, rel_path)
    if not os.path.exists(path):
        return
    width, height, pixels = decode_png(path)
    if tag_name == "1x":
        ring_ok = True
        for x in range(2, 14):
            for y in (3, 12):
                if not _slime_px(pixels, width, x, y):
                    ring_ok = False
        for y in range(3, 13):
            for x in (2, 13):
                if not _slime_px(pixels, width, x, y):
                    ring_ok = False
        check(ring_ok, f"liquidos: icono {block_id} sin sello verde legado completo")
        return
    lay = LG.icon_layout(tag_name)
    mask = LG.icon_mask(tag_name)
    fx, fy, fw, fh = lay["front"]
    front_pixels = {(x, y) for y in range(fy, fy + fh) for x in range(fx, fx + fw)}
    cell_pixels = set()
    for cx, cy, cell in lay["cells"]:
        coords = [(cx + dx, cy + dy) for dy in range(cell) for dx in range(cell)]
        cell_pixels.update(coords)
        slime = 0
        dark = 0
        for (x, y) in coords:
            r, g, b, a = _px_rgba(pixels, width, x, y)
            if a != 255:
                continue
            if g >= 120 and g - r >= 45 and g - b >= 45:
                slime += 1
            if _lum(r, g, b) < 34:
                dark += 1
        check(slime >= 3 and dark >= 1,
              f"liquidos: icono {block_id} boca ({cx},{cy}) sin sello slime ({slime}) "
              f"o sin hueco oscuro ({dark})")
    frame = front_pixels - cell_pixels
    frame_slime = sum(1 for (x, y) in frame if _slime_px(pixels, width, x, y))
    frame_dark = sum(1 for (x, y) in frame
                     if _lum(*_px_rgba(pixels, width, x, y)[:3]) < 30)
    check(frame_slime == 0 and frame_dark == 0,
          f"liquidos: icono {block_id} con slime/hueco fuera de las bocas frontales")
    closed = mask - front_pixels
    closed_slime = 0
    closed_glass = 0
    closed_metal = 0
    closed_dark = 0
    for (x, y) in closed:
        r, g, b, a = _px_rgba(pixels, width, x, y)
        if a != 255:
            continue
        lum = _lum(r, g, b)
        if g >= 120 and g - r >= 45 and g - b >= 45:
            closed_slime += 1
        elif lum < 34:
            closed_dark += 1
        elif b > r + 25 and b > 70:
            closed_glass += 1
        else:
            closed_metal += 1
    check(closed_slime >= 4 and closed_glass >= 4 and closed_metal >= 12 and closed_dark == 0,
          f"liquidos: icono {block_id} sin ventana de vidrio con marco/slime en las caras "
          f"laterales (slime {closed_slime}, vidrio {closed_glass}, marco {closed_metal}, "
          f"huecos {closed_dark})")
    outside = 0
    for yy in range(height):
        for xx in range(width):
            if (xx, yy) not in mask and pixels[(yy * width + xx) * 4 + 3] != 0:
                outside += 1
    inside_holes = sum(1 for (x, y) in mask if pixels[(y * width + x) * 4 + 3] != 255)
    check(outside == 0 and inside_holes == 0,
          f"liquidos: icono {block_id} con silueta inesperada "
          f"(fuera {outside}, huecos {inside_holes})")


def _core_face_plane(face, m):
    return {"north": m["z0"], "south": m["z1"], "west": m["x0"], "east": m["x1"],
            "down": m["y0"], "up": m["y1"]}[face]


def _plane_coord(face, box):
    axis, side = FACE_AXIS[face]
    return box[axis] if side < 0 else box[3 + axis]


def _local_uv(face, box):
    lo, hi = box[:3], box[3:]
    if face in ("north", "south"):
        return (lo[0], hi[0]), (lo[1], hi[1])
    if face in ("west", "east"):
        return (lo[2], hi[2]), (lo[1], hi[1])
    return (lo[0], hi[0]), (lo[2], hi[2])


def _rbox(box):
    return tuple(round(min(box[k], box[k + 3]), 3) for k in range(3)) + \
        tuple(round(max(box[k], box[k + 3]), 3) for k in range(3))


def _el_box(el):
    return tuple(el["from"] + el["to"])


def _arrow_dir_ok(face, lo, hi, rotation, target):
    up = texture_up(face, lo, hi, rotation)
    return tuple(sign(v) for v in up) == target


def validate_casing_core(check, label, core, cols, rows, expected_tex):
    """Un vidrio grande por cara con marco perimetral, sin travesanos internos."""
    problems = []
    if core.get("render_type") != "minecraft:cutout":
        problems.append(f"{label} sin cutout")
    if core.get("textures") != expected_tex:
        problems.append(f"{label} texturas inesperadas {core.get('textures')}")
    elements = core.get("elements", [])
    m = LG.metrics(cols, rows)
    # 6 caras x (4 barras de marco + 1 vidrio) = 30 elementos
    if len(elements) != 30:
        problems.append(f"{label}: {len(elements)} elementos (esperados 30 = 24 barras "
                        f"perimetrales + 6 vidrios grandes)")
    glass_by_face = {face: [] for face in SIDES}
    frame_els = []
    for el in elements:
        faces = el.get("faces", {})
        refs = {d.get("texture") for d in faces.values()}
        if refs == {"#window"}:
            if len(faces) != 1:
                problems.append(f"{label}: vidrio con caras inesperadas {sorted(faces)}")
                continue
            face = next(iter(faces))
            if faces[face].get("uv") != [0, 0, 16, 16]:
                problems.append(f"{label}: vidrio {face} sin UV completa")
            glass_by_face.setdefault(face, []).append(el)
        elif refs == {"#frame"}:
            if set(faces) != set(SIDES):
                problems.append(f"{label}: barra de marco sin las 6 caras")
            for face, d in faces.items():
                if d.get("uv") != [0, 0, 16, 16]:
                    problems.append(f"{label}: barra sin UV completa en {face}")
            frame_els.append(el)
        else:
            problems.append(f"{label}: elemento con texturas inesperadas {sorted(refs)}")
    if len(frame_els) != 24:
        problems.append(f"{label}: {len(frame_els)} barras de marco (esperadas 24 = 4 por cara)")
    # Cada barra es perimetral en al menos una cara (toca un borde de esa cara y
    # es fina en el eje transversal); no se admiten travesanos interiores.
    face_planes = _core_face_plane
    for el in frame_els:
        box = _el_box(el)
        lo, hi = box[:3], box[3:]
        ok_bar = False
        for face in SIDES:
            axis, side = FACE_AXIS[face]
            plane = face_planes(face, m)
            depth_lo = lo[axis] - plane if side < 0 else plane - hi[axis]
            depth_hi = hi[axis] - plane if side < 0 else plane - lo[axis]
            if depth_lo < -0.002 or depth_lo > 0.14 or depth_hi > 0.78:
                continue
            ur, vr = _local_uv(face, box)
            (U0, U1), (V0, V1) = LG.face_bounds(face, m)
            w_u, w_v = ur[1] - ur[0], vr[1] - vr[0]
            thin_u = w_u <= LG.FRAME + 0.10
            thin_v = w_v <= LG.FRAME + 0.10
            border_u = ur[0] - U0 <= 0.10 or U1 - ur[1] <= 0.10
            border_v = vr[0] - V0 <= 0.10 or V1 - vr[1] <= 0.10
            if thin_u and border_u and w_v >= (V1 - V0) - 0.12:
                ok_bar = True
            if thin_v and border_v and w_u >= (U1 - U0) - 0.80:
                ok_bar = True
            if ok_bar:
                break
        if not ok_bar:
            problems.append(f"{label}: barra de marco no perimetral o travesano interior {box}")
            break
    for face in SIDES:
        panes = glass_by_face[face]
        if len(panes) != 1:
            problems.append(f"{label}: cara {face} con {len(panes)} vidrios "
                            f"(esperado 1 vidrio grande, sin subdivision)")
            continue
        el = panes[0]
        faces = el.get("faces", {})
        if list(faces) != [face] or faces[face].get("texture") != "#window":
            problems.append(f"{label}: vidrio de {face} con cara/textura inesperada")
        u0, u1, v0, v1, d_plane = LG.core_pane_opening(face, cols, rows)
        actual = LG._rbox(_el_box(el)) if hasattr(LG, "_rbox") else None
        ur, vr = _local_uv(face, _el_box(el))
        if abs(ur[0] - u0) > 0.03 or abs(ur[1] - u1) > 0.03 \
                or abs(vr[0] - v0) > 0.03 or abs(vr[1] - v1) > 0.03:
            problems.append(f"{label}: vidrio de {face} no ocupa la abertura del marco "
                            f"({ur[0]:.2f}..{ur[1]:.2f} x {vr[0]:.2f}..{vr[1]:.2f})")
        box = _el_box(el)
        depth = abs(abs(_plane_coord(face, box)) - abs(_core_face_plane(face, m)))
        if abs(depth - d_plane) > 0.01:
            problems.append(f"{label}: vidrio de {face} a {depth:.3f} px (esperado {d_plane:.3f})")
    if elements and coplanar_overlaps(elements):
        problems.append(f"{label} con caras coplanares")
    if elements:
        coords = [c for e in elements for key in ("from", "to") for c in e[key]]
        if min(coords) < -1e-6 or max(coords) > 16.0 + 1e-6:
            problems.append(f"{label}: coordenadas fuera de 0..16")
        spans = []
        for k in range(3):
            low = min(e["from"][k] for e in elements)
            high = max(e["to"][k] for e in elements)
            spans.append(high - low)
        expected_spans = (m["wx"], m["hy"], m["wz"])
        for k in range(3):
            if abs(spans[k] - expected_spans[k]) > 0.06:
                problems.append(f"{label}: envolvente eje {k} de {spans[k]:.3f} "
                                f"(esperada {expected_spans[k]:.3f})")
    check(not problems, "; ".join(problems[:6]))


def validate_casing_flow(check, label, data, flow_axis, cols, rows, expected_tex):
    """Una flecha recortada por cara lateral + tubos de canal visibles (#channel)."""
    problems = []
    if data.get("render_type") != "minecraft:cutout":
        problems.append(f"{label} sin cutout")
    if data.get("textures") != expected_tex:
        problems.append(f"{label} texturas inesperadas {data.get('textures')}")
    elements = data.get("elements", [])
    layout = LG.flow_elements(flow_axis, cols, rows)
    arrow_expected = 4
    tube_expected = len(layout["tubes"])
    if len(elements) != arrow_expected + tube_expected:
        problems.append(f"{label}: {len(elements)} elementos "
                        f"(esperados {arrow_expected + tube_expected} = 4 flechas + "
                        f"{tube_expected} tubos)")
    target = (0, 0, 1) if flow_axis == "z" else (0, 1, 0)
    arrows = []
    tubes = []
    for el in elements:
        faces = el.get("faces", {})
        refs = {d.get("texture") for d in faces.values()}
        if refs == {"#side"}:
            if len(faces) != 1:
                problems.append(f"{label}: flecha con caras inesperadas")
                continue
            face = next(iter(faces))
            d = faces[face]
            if d.get("uv") != list(LG.ARROW_UV):
                problems.append(f"{label}: flecha en {face} sin recorte UV de arm.png")
            arrows.append((face, el, d.get("rotation", 0)))
        elif refs == {"#channel"}:
            if set(faces) != set(SIDES):
                problems.append(f"{label}: tubo interno sin las 6 caras")
            for d in faces.values():
                if d.get("uv") != [0, 0, 16, 16]:
                    problems.append(f"{label}: tubo interno sin UV completa")
            tubes.append(el)
        else:
            problems.append(f"{label}: elemento con texturas inesperadas {sorted(refs)}")
    if len(arrows) != arrow_expected:
        problems.append(f"{label}: {len(arrows)} flechas (esperadas {arrow_expected}, una por cara)")
    if len(tubes) != tube_expected:
        problems.append(f"{label}: {len(tubes)} tubos internos (esperados {tube_expected})")
    m = LG.metrics(cols, rows)
    expected_faces = ("east", "west", "up", "down") if flow_axis == "z" else \
        ("north", "south", "east", "west")
    if sorted(a[0] for a in arrows) != sorted(expected_faces):
        problems.append(f"{label}: caras con flecha {sorted(a[0] for a in arrows)} "
                        f"(esperadas {sorted(expected_faces)})")
    for face in expected_faces:
        face_arrows = [a for a in arrows if a[0] == face]
        if len(face_arrows) != 1:
            continue
        _, el, rotation = face_arrows[0]
        u0, u1, v0, v1, _ = LG.core_pane_opening(face, cols, rows)
        uc, vc = (u0 + u1) / 2.0, (v0 + v1) / 2.0
        size = LG.arrow_size(u1 - u0, v1 - v0)
        box = _el_box(el)
        ur, vr = _local_uv(face, box)
        if abs((ur[0] + ur[1]) / 2.0 - uc) > 0.03 or abs((vr[0] + vr[1]) / 2.0 - vc) > 0.03:
            problems.append(f"{label}: flecha en {face} descentrada respecto al vidrio grande")
        if abs((ur[1] - ur[0]) - size) > 0.03 or abs((vr[1] - vr[0]) - size) > 0.03:
            problems.append(f"{label}: flecha en {face} con tamano inesperado")
        depth = abs(abs(_plane_coord(face, box)) - abs(_core_face_plane(face, m)))
        depth_expected = LG.CORE_FACE[face]["d0"] + LG.ARROW_PLANE
        if abs(depth - depth_expected) > 0.01:
            problems.append(f"{label}: flecha en {face} a {depth:.3f} px "
                            f"(esperado {depth_expected:.3f})")
        if not _arrow_dir_ok(face, box[:3], box[3:], rotation, target):
            problems.append(f"{label}: flecha en {face} no apunta a {target}")
    expected_tubes = sorted(_rbox(b) for b in LG.inner_tubes(flow_axis, cols, rows))
    actual_tubes = sorted(_rbox(_el_box(e)) for e in tubes)
    if actual_tubes != expected_tubes:
        problems.append(f"{label}: tubos internos fuera de su rejilla de canales")
    if elements and coplanar_overlaps(elements):
        problems.append(f"{label} con caras coplanares")
    check(not problems, "; ".join(problems[:6]))


def validate_casing_tip(check, label, tip, face, cols, rows, expected_tex):
    problems = []
    if tip.get("render_type") != "minecraft:cutout":
        problems.append(f"{label} sin cutout")
    if tip.get("textures") != expected_tex:
        problems.append(f"{label} texturas inesperadas {tip.get('textures')}")
    elements = tip.get("elements", [])
    n = cols * rows
    if len(elements) != 1 + n:
        problems.append(f"{label}: {len(elements)} elementos (esperados {1 + n}: placa + {n} bocas)")
    plates = []
    sockets = []
    for el in elements:
        faces = el.get("faces", {})
        refs = {d.get("texture") for d in faces.values()}
        if refs == {"#frame"}:
            if set(faces) != set(SIDES):
                problems.append(f"{label}: placa de punta sin las 6 caras")
            plates.append(el)
        elif refs == {"#mouth"}:
            if set(faces) != {face}:
                problems.append(f"{label}: boca fuera de la cara {face}")
            elif faces[face].get("uv") != [0, 0, 16, 16]:
                problems.append(f"{label}: boca sin UV completa")
            sockets.append(el)
        else:
            problems.append(f"{label}: elemento con texturas inesperadas {sorted(refs)}")
    if len(plates) != 1:
        problems.append(f"{label}: {len(plates)} placas (esperada 1)")
    else:
        if _rbox(_el_box(plates[0])) != _rbox(LG.tip_plate_box(face, cols, rows)):
            problems.append(f"{label}: placa de punta inesperada")
    if len(sockets) != n:
        problems.append(f"{label}: {len(sockets)} bocas (esperadas {n})")
    expected = sorted(_rbox(b) for b in LG.tip_socket_boxes(face, cols, rows))
    actual = sorted(_rbox(_el_box(e)) for e in sockets)
    if actual != expected:
        problems.append(f"{label}: bocas de punta fuera de su rejilla")
    m = LG.metrics(cols, rows)
    base = _core_face_plane(face, m)
    side = FACE_AXIS[face][1]
    for el in sockets:
        box = _el_box(el)
        if abs(_plane_coord(face, box) - (base + side * LG.TIP_SOCKET_FRONT)) > 0.002:
            problems.append(f"{label}: boca fuera del plano de tapa")
    coords = [c for e in elements for key in ("from", "to") for c in e[key]]
    if coords and (min(coords) < -1e-6 or max(coords) > 16.0 + 1e-6):
        problems.append(f"{label}: coordenadas fuera de 0..16")
    if elements and coplanar_overlaps(elements):
        problems.append(f"{label} con caras coplanares")
    check(not problems, "; ".join(problems[:6]))


def validate_casing_arm(check, label, data, arm, arrow, cols, rows, tag_name, expected_tex):
    problems = []
    if data.get("render_type") != "minecraft:cutout":
        problems.append(f"{label} sin cutout")
    if data.get("textures") != expected_tex:
        problems.append(f"{label} texturas inesperadas {data.get('textures')}")
    elements = data.get("elements", [])
    counts = LG.arm_element_counts(arm, cols, rows)
    glazed = not counts["short"]
    if len(elements) != counts["total"]:
        problems.append(f"{label}: {len(elements)} elementos (esperados {counts['total']})")
    axis, face_sign, (ua, va) = LG.arm_axis(arm)
    opposite = {"north": "south", "south": "north", "west": "east",
                "east": "west", "up": "down", "down": "up"}[arm]
    lateral_faces = set(SIDES) - {arm, opposite}
    sockets, panes, arrows, tubes = [], [], [], []
    frame_all6, frame_5 = [], []
    for el in elements:
        faces = el.get("faces", {})
        refs = {d.get("texture") for d in faces.values()}
        keys = set(faces)
        if refs == {"#mouth"} and keys == {arm}:
            if faces[arm].get("uv") != [0, 0, 16, 16]:
                problems.append(f"{label}: boca sin UV completa")
            sockets.append(el)
        elif refs == {"#window"} and len(keys) == 1 and keys <= lateral_faces:
            face = next(iter(keys))
            if faces[face].get("uv") != [0, 0, 16, 16]:
                problems.append(f"{label}: vidrio {face} sin UV completa")
            panes.append((face, el))
        elif refs == {"#side"} and len(keys) == 1 and keys <= lateral_faces:
            face = next(iter(keys))
            if faces[face].get("uv") != list(LG.ARROW_UV):
                problems.append(f"{label}: flecha {face} sin recorte UV de arm.png")
            arrows.append((face, el, faces[face].get("rotation", 0)))
        elif refs == {"#channel"} and keys == set(SIDES):
            for d in faces.values():
                if d.get("uv") != [0, 0, 16, 16]:
                    problems.append(f"{label}: tubo interno sin UV completa")
            tubes.append(el)
        elif refs == {"#frame"}:
            if keys == set(SIDES):
                frame_all6.append(el)
            elif keys == set(SIDES) - {opposite}:
                frame_5.append(el)
            else:
                problems.append(f"{label}: pieza de marco con caras inesperadas {sorted(keys)}")
            for face, d in faces.items():
                if d.get("uv") != [0, 0, 16, 16]:
                    problems.append(f"{label}: marco sin UV completa en {face}")
        else:
            problems.append(f"{label}: elemento inesperado refs={sorted(refs)} caras={sorted(keys)}")
    # Bocas
    if len(sockets) != counts["sockets"]:
        problems.append(f"{label}: {len(sockets)} bocas (esperadas {counts['sockets']})")
    if sorted(_rbox(_el_box(e)) for e in sockets) != \
            sorted(_rbox(b) for b in LG.arm_socket_boxes(arm, cols, rows)):
        problems.append(f"{label}: bocas del brazo fuera de su rejilla")
    # Marco: labio + placa/cuerpo + barras perimetrales de los 4 vidrios grandes
    expected_all6 = [_rbox(b) for b in LG.arm_rim_boxes(arm, cols, rows)]
    if glazed:
        expected_all6.append(_rbox(LG.arm_backing_box(arm, cols, rows)))
        expected_5 = []
        lateral_frames = LG.arm_lateral_frames(arm, cols, rows, arrow)
        for lf in lateral_frames:
            for spec in lf["specs"]:
                if spec["kind"] != "glass":
                    expected_5.append(_rbox(spec["box"]))
        if len(frame_all6) != 5:
            problems.append(f"{label}: {len(frame_all6)} piezas de marco de 6 caras "
                            f"(esperadas 5: labio + placa de fondo)")
        if len(frame_5) != 12:
            problems.append(f"{label}: {len(frame_5)} barras de marco laterales "
                            f"(esperadas 12 = 3 por cara, sin travesanos)")
        if sorted(_rbox(_el_box(e)) for e in frame_5) != sorted(expected_5):
            problems.append(f"{label}: barras de marco laterales fuera de su sitio")
    else:
        expected_5 = [_rbox(LG.arm_body_box(arm, cols, rows))]
        if len(frame_5) != 1:
            problems.append(f"{label}: {len(frame_5)} cuerpos cortos (esperado 1)")
        if len(frame_all6) != 4:
            problems.append(f"{label}: {len(frame_all6)} barras de labio (esperadas 4)")
    if sorted(_rbox(_el_box(e)) for e in frame_all6) != sorted(expected_all6):
        problems.append(f"{label}: labio/placa del brazo inesperado")
    if not glazed and sorted(_rbox(_el_box(e)) for e in frame_5) != sorted(expected_5):
        problems.append(f"{label}: cuerpo del brazo corto inesperado")
    if glazed:
        lateral_frames = LG.arm_lateral_frames(arm, cols, rows, arrow)
        expected_panes = sorted((lf["normal"], _rbox(lf["pane"]))
                                for lf in lateral_frames if lf["pane"] is not None)
        actual_panes = sorted((face, _rbox(_el_box(el))) for face, el in panes)
        if len(panes) != 4:
            problems.append(f"{label}: {len(panes)} vidrios laterales "
                            f"(esperados 4: uno grande por cara)")
        if actual_panes != expected_panes:
            problems.append(f"{label}: vidrios laterales fuera de su abertura")
        target = LG.NORMALS[arm]
        if arrow == "in":
            target = tuple(-v for v in target)
        if sorted(a[0] for a in arrows) != sorted(lateral_faces):
            problems.append(f"{label}: caras con flecha {sorted(a[0] for a in arrows)} "
                            f"(esperadas {sorted(lateral_faces)})")
        expected_arrows = {(lf["normal"]): lf["arrow"] for lf in lateral_frames
                           if lf["arrow"] is not None}
        for face, el, rotation in arrows:
            box = _el_box(el)
            if not _arrow_dir_ok(face, box[:3], box[3:], rotation, target):
                problems.append(f"{label}: flecha del vidrio {face} no apunta a {target}")
            spec = expected_arrows.get(face)
            if spec is None or _rbox(box) != _rbox(spec["box"]):
                problems.append(f"{label}: flecha del vidrio {face} fuera de su sitio")
        expected_tubes = sorted(_rbox(b) for b in LG.arm_inner_tubes(arm, cols, rows))
        actual_tubes = sorted(_rbox(_el_box(e)) for e in tubes)
        if len(tubes) != counts["tubes"] or actual_tubes != expected_tubes:
            problems.append(f"{label}: tubos internos del brazo inesperados")
    elif panes or arrows or tubes:
        problems.append(f"{label}: brazo corto no debe tener vidrios, flechas ni tubos")
    coords = [c for e in elements for key in ("from", "to") for c in e[key]]
    if coords and (min(coords) < -1e-6 or max(coords) > 16.0 + 1e-6):
        problems.append(f"{label}: coordenadas fuera de 0..16")
    if tag_name == "16x" and elements:
        spans = [max(e["to"][k] for e in elements) - min(e["from"][k] for e in elements)
                 for k in range(3)]
        cross = [spans[k] for k in range(3) if k != axis]
        if not all(14.0 <= span <= 15.0 for span in cross):
            problems.append(f"{label} 16x: ancho de carcasa {cross} fuera de 14-15 px")
    if elements and coplanar_overlaps(elements):
        problems.append(f"{label} con caras coplanares")
    check(not problems, "; ".join(problems[:6]))


def _flow_sign(neg_state, pos_state):
    if pos_state == "out":
        return 1
    if neg_state == "out":
        return -1
    if pos_state == "in":
        return -1
    if neg_state == "in":
        return 1
    return 1


def validate_casing_blockstate(check, label, state, prefix, cols, rows):
    """Valida el multipart de 2x-16x: 1 nucleo + 12 brazos + 14 tapas + 25 flujos = 52."""
    problems = []
    entries = state.get("multipart", [])
    opposite = {"north": "south", "south": "north", "west": "east",
                "east": "west", "up": "down", "down": "up"}
    if len(entries) != 52:
        problems.append(f"blockstate {label} con {len(entries)} entradas (esperadas 52)")
    bases, arms, tips, flows = [], {}, [], []
    for entry in entries:
        apply = entry.get("apply", {})
        model = apply.get("model", "")
        stem = model.split("/", 1)[-1]
        when = entry.get("when")
        if not model.startswith(MOD + ":block/"):
            problems.append(f"blockstate {label}: modelo raro {model}")
        path = os.path.join(ASSETS, "models", "block", stem + ".json")
        if not os.path.exists(path):
            problems.append(f"blockstate {label}: falta modelo {stem}")
        rotation = {}
        if apply.get("x"):
            rotation["x"] = apply["x"]
        if apply.get("y"):
            rotation["y"] = apply["y"]
        if when is None:
            bases.append(stem)
        elif len(when) == 1 and list(when)[0].endswith("_arm") and "_tip_" not in stem \
                and "_flow_" not in stem:
            side = list(when)[0][:-4]
            arms[(side, when[list(when)[0]])] = stem
        elif "_tip_" in stem:
            tips.append((when, stem))
        elif "_flow_" in stem:
            flows.append((when, stem, rotation))
        else:
            problems.append(f"blockstate {label}: entrada inesperada {stem} {when}")
    if bases != [f"{prefix}line_pipe_core"]:
        problems.append(f"blockstate {label}: entrada base inesperada {bases}")
    expected_arms = {}
    for side in SIDES:
        expected_arms[(side, "out")] = f"{prefix}line_pipe_arm_{side}"
        expected_arms[(side, "in")] = f"{prefix}line_pipe_arm_{side}_in"
    if arms != expected_arms:
        problems.append(f"blockstate {label}: brazos inesperados {sorted(arms.keys())}")
    all_none = {f"{side}_arm": "none" for side in SIDES}
    expected_tips = {
        (tuple(sorted(all_none.items())), f"{prefix}line_pipe_tip_north"),
        (tuple(sorted(all_none.items())), f"{prefix}line_pipe_tip_south"),
    }
    for side in SIDES:
        for arrow in ("out", "in"):
            when = dict(all_none)
            when[f"{side}_arm"] = arrow
            expected_tips.add((tuple(sorted(when.items())),
                               f"{prefix}line_pipe_tip_{opposite[side]}"))
    actual_tips = {(tuple(sorted(when.items())), stem) for when, stem in tips}
    if actual_tips != expected_tips:
        problems.append(f"blockstate {label}: tapas de punta inesperadas "
                        f"(faltan {len(expected_tips - actual_tips)}, "
                        f"sobran {len(actual_tips - expected_tips)})")
    # Flujos esperados
    states = ("none", "out", "in")
    expected_flows = set()
    for north in states:
        for south in states:
            when = {f"{side}_arm": "none" for side in ("east", "west", "up", "down")}
            when["north_arm"], when["south_arm"] = north, south
            rot = {} if _flow_sign(north, south) > 0 else {"y": 180}
            expected_flows.add((tuple(sorted(when.items())), f"{prefix}line_pipe_flow_z",
                                tuple(sorted(rot.items()))))
    for west in states:
        for east in states:
            if west == "none" and east == "none":
                continue
            when = {f"{side}_arm": "none" for side in ("north", "south", "up", "down")}
            when["west_arm"], when["east_arm"] = west, east
            rot = {"y": 270} if _flow_sign(west, east) > 0 else {"y": 90}
            expected_flows.add((tuple(sorted(when.items())), f"{prefix}line_pipe_flow_z",
                                tuple(sorted(rot.items()))))
    for down in states:
        for up in states:
            if down == "none" and up == "none":
                continue
            when = {f"{side}_arm": "none" for side in ("north", "south", "east", "west")}
            when["down_arm"], when["up_arm"] = down, up
            rot = {} if _flow_sign(down, up) > 0 else {"x": 180}
            expected_flows.add((tuple(sorted(when.items())), f"{prefix}line_pipe_flow_y",
                                tuple(sorted(rot.items()))))
    actual_flows = {(tuple(sorted(when.items())), stem, tuple(sorted(rot.items())))
                    for when, stem, rot in flows}
    if actual_flows != expected_flows:
        problems.append(f"blockstate {label}: flujos inesperados "
                        f"(faltan {len(expected_flows - actual_flows)}, "
                        f"sobran {len(actual_flows - expected_flows)})")
    for entry in entries:
        when = entry.get("when") or {}
        if "oxidation" in when or "waxed" in when:
            problems.append(f"blockstate {label}: usa oxidation/waxed")
            break
    check(not problems, "; ".join(problems[:6]))


def check_liquids(check):
    """Valida recursos y contrato Java de las 20 tuberias de liquidos H6-F1."""
    langs = {name: load_json(os.path.join(ASSETS, "lang", name + ".json"))
             for name in ("en_us", "es_es", "es_mx")}
    tag = load_json(os.path.join(RES, "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json"))
    lang_keys = (
        "linepipes.tooltip.liquid", "linepipes.tooltip.liquid_stats",
        "linepipes.tooltip.pipe_wrench_liquid",
        "linepipes.jade.liquid_pipe", "linepipes.jade.liquid_capacity",
        "linepipes.jade.liquid_channel", "linepipes.jade.liquid_channel_empty",
        "linepipes.jade.liquid_empty_summary", "linepipes.jade.liquid_status",
        "linepipes.message.port_needs_fluid_tank", "linepipes.message.port_no_fluid_tank",
        "linepipes.message.fluid_port_installed", "linepipes.message.fluid_filter_added",
        "linepipes.message.fluid_filter_exists", "block.linepipes.test_tank",
    )
    for key in lang_keys:
        check(all(key in langs[name] and str(langs[name][key]).strip() for name in langs),
              f"liquidos: falta texto {key} en algun idioma")
        if all(key in langs[name] for name in langs):
            check(langs["es_es"][key] != langs["en_us"][key] and langs["es_mx"][key] != langs["en_us"][key],
                  f"liquidos: {key} sin traducir en es_es/es_mx")
    for lang in langs:
        for thick_tag, _ in LIQUID_THICKNESSES:
            check(f"linepipes.thickness.{thick_tag}" in langs[lang],
                  f"liquidos: falta linepipes.thickness.{thick_tag} en {lang}")
    model_count = 0
    block_ids = []
    for metal in LIQUID_METALS:
        tex_prefix = f"liquid_{metal['id']}_pipe_"
        frame_tex = f"{MOD}:block/{tex_prefix}frame"
        core_tex = f"{MOD}:block/{tex_prefix}core"
        arm_tex = f"{MOD}:block/{tex_prefix}arm"
        cap_tex = f"{MOD}:block/{tex_prefix}cap"
        mouth_tex = f"{MOD}:block/{tex_prefix}mouth"
        window_tex = f"{MOD}:block/{tex_prefix}window"
        channel_tex = f"{MOD}:block/{tex_prefix}channel"
        core_model_tex = {"particle": frame_tex, "frame": frame_tex, "window": window_tex}
        flow_model_tex = {"particle": frame_tex, "frame": frame_tex,
                          "channel": channel_tex, "side": arm_tex}
        tip_model_tex = {"particle": frame_tex, "frame": frame_tex, "mouth": mouth_tex}
        arm_model_tex = {"particle": frame_tex, "frame": frame_tex, "window": window_tex,
                         "side": arm_tex, "channel": channel_tex, "mouth": mouth_tex}
        for kind, mode in (("frame", "opaque"), ("core", "glass"), ("arm", "glass"),
                           ("cap", "opaque"), ("mouth", "opaque"), ("window", "glass"),
                           ("channel", "opaque")):
            rel = f"textures/block/{tex_prefix}{kind}.png"
            check(os.path.exists(os.path.join(ASSETS, rel)), f"liquidos: falta textura {rel}")
            if os.path.exists(os.path.join(ASSETS, rel)):
                check_png_alpha(check, rel, mode)
        check_mouth_texture(check, f"textures/block/{tex_prefix}mouth.png")
        check_window_texture(check, f"textures/block/{tex_prefix}window.png")
        check_channel_texture(check, f"textures/block/{tex_prefix}channel.png")
        for tag_name, suffix in LIQUID_THICKNESSES:
            prefix = f"liquid_{metal['id']}_{tag_name}_"
            core_name = f"{prefix}line_pipe_core"
            core_path = os.path.join(ASSETS, "models", "block", core_name + ".json")
            check(os.path.exists(core_path), f"liquidos: falta modelo {core_name}")
            bundle = LG.layout(tag_name)
            core_elements = []
            if os.path.exists(core_path):
                core = load_json(core_path)
                core_elements = core.get("elements", [])
                if bundle is None:
                    check(core.get("render_type") == "minecraft:cutout",
                          f"liquidos: {core_name} sin cutout")
                    textures = core.get("textures", {})
                    expected_tex = {"particle": frame_tex, "frame": frame_tex, "glass": core_tex}
                    check(all(textures.get(k) == v for k, v in expected_tex.items()),
                          f"liquidos: {core_name} texturas inesperadas {textures}")
                    check(len(core_elements) == 13,
                          f"liquidos: {core_name} debe tener 13 elementos y tiene {len(core_elements)}")
                    check(not coplanar_overlaps(core_elements),
                          f"liquidos: {core_name} con caras coplanares")
                    glass_els = [e for e in core_elements
                                 if "#glass" in {d.get("texture") for d in e.get("faces", {}).values()}]
                    check(len(glass_els) == 1, f"liquidos: {core_name} debe tener 1 vidrio legado")
                    check(all(len(e.get("faces", {})) == 6 for e in core_elements),
                          f"liquidos: {core_name} legado con caras incompletas")
                    coords = [c for e in core_elements for key in ("from", "to") for c in e[key]]
                    check(all(0.0 <= c <= 16.0 for c in coords),
                          f"liquidos: {core_name} se sale del bloque 0..16")
                else:
                    cols, rows = bundle
                    validate_casing_core(check, core_name, core, cols, rows, core_model_tex)
                model_count += 1
            arm_elements_by_side = {}
            for arm in SIDES:
                for arm_suffix, arrow in (("", "out"), ("_in", "in")):
                    arm_name = f"{prefix}line_pipe_arm_{arm}{arm_suffix}"
                    arm_path = os.path.join(ASSETS, "models", "block", arm_name + ".json")
                    check(os.path.exists(arm_path), f"liquidos: falta modelo {arm_name}")
                    if not os.path.exists(arm_path):
                        continue
                    data = load_json(arm_path)
                    elements = data.get("elements", [])
                    arm_elements_by_side.setdefault(arm, []).append(elements)
                    if bundle is None:
                        check(data.get("render_type") == "minecraft:cutout",
                              f"liquidos: {arm_name} sin cutout")
                        textures = data.get("textures", {})
                        expected = {"particle": frame_tex, "frame": frame_tex,
                                    "side": arm_tex, "cap": cap_tex}
                        check(all(textures.get(k) == v for k, v in expected.items()),
                              f"liquidos: {arm_name} texturas inesperadas {textures}")
                        check(len(elements) == 9,
                              f"liquidos: {arm_name} debe tener 9 elementos y tiene {len(elements)}")
                        check(not coplanar_overlaps(elements),
                              f"liquidos: {arm_name} con caras coplanares")
                        side_faces = sum(1 for e in elements for f in e.get("faces", {}).values()
                                         if f.get("texture") == "#side")
                        cap_faces = sum(1 for e in elements for f in e.get("faces", {}).values()
                                        if f.get("texture") == "#cap")
                        check(side_faces == 4 and cap_faces == 1,
                              f"liquidos: {arm_name} debe tener 4 caras #side y 1 #cap")
                        coords = [c for e in elements for key in ("from", "to") for c in e[key]]
                        check(all(0.0 <= c <= 16.0 for c in coords),
                              f"liquidos: {arm_name} se sale del bloque 0..16")
                    else:
                        cols, rows = bundle
                        validate_casing_arm(check, arm_name, data, arm, arrow, cols, rows,
                                            tag_name, arm_model_tex)
                        if core_elements:
                            check(not coplanar_overlaps(core_elements, elements),
                                  f"liquidos: {arm_name} tiene caras coplanares con el nucleo")
                    model_count += 1
            if bundle is not None:
                cols, rows = bundle
                out_arm = load_json(os.path.join(ASSETS, "models", "block",
                                                  f"{prefix}line_pipe_arm_north.json"))
                in_arm = load_json(os.path.join(ASSETS, "models", "block",
                                                f"{prefix}line_pipe_arm_north_in.json"))
                def _geom_no_rot(elements):
                    result = []
                    for e in elements:
                        result.append({
                            "from": e.get("from"), "to": e.get("to"),
                            "faces": {k: {kk: vv for kk, vv in v.items() if kk != "rotation"}
                                      for k, v in e.get("faces", {}).items()},
                        })
                    return result
                if _geom_no_rot(out_arm.get("elements", [])) != \
                        _geom_no_rot(in_arm.get("elements", [])):
                    check(False, f"liquidos: {prefix}brazos out/in deben tener la misma "
                                 f"geometria de carcasa")
                flows = {}
                for kind in ("z", "y"):
                    flow_name = f"{prefix}line_pipe_flow_{kind}"
                    flow_path = os.path.join(ASSETS, "models", "block", flow_name + ".json")
                    check(os.path.exists(flow_path), f"liquidos: falta modelo {flow_name}")
                    if not os.path.exists(flow_path):
                        continue
                    flow = load_json(flow_path)
                    validate_casing_flow(check, flow_name, flow, kind, cols, rows, flow_model_tex)
                    flows[kind] = flow.get("elements", [])
                    if core_elements:
                        check(not coplanar_overlaps(core_elements, flows[kind]),
                              f"liquidos: {flow_name} tiene caras coplanares con el nucleo")
                    model_count += 1
                tips_by_face = {}
                for face in SIDES:
                    tip_name = f"{prefix}line_pipe_tip_{face}"
                    tip_path = os.path.join(ASSETS, "models", "block", tip_name + ".json")
                    check(os.path.exists(tip_path), f"liquidos: falta modelo {tip_name}")
                    if not os.path.exists(tip_path):
                        continue
                    tip = load_json(tip_path)
                    validate_casing_tip(check, tip_name, tip, face, cols, rows, tip_model_tex)
                    tips_by_face[face] = tip.get("elements", [])
                    if core_elements:
                        check(not coplanar_overlaps(core_elements, tips_by_face[face]),
                              f"liquidos: {tip_name} tiene caras coplanares con el nucleo")
                    for kind, fl in flows.items():
                        check(not coplanar_overlaps(fl, tips_by_face[face]),
                              f"liquidos: {tip_name} tiene caras coplanares con flow_{kind}")
                    model_count += 1
                if "north" in tips_by_face and "south" in tips_by_face:
                    check(not coplanar_overlaps(tips_by_face["north"], tips_by_face["south"]),
                          f"liquidos: tapas norte y sur de {prefix} con caras coplanares")
                # Coexistencia de overlays de flujo con brazos y tapas con brazos de otro eje
                flow_arm_issues = []
                for kind, fl in flows.items():
                    for side, arm_list in arm_elements_by_side.items():
                        for arm_els in arm_list:
                            if coplanar_overlaps(fl, arm_els):
                                flow_arm_issues.append((kind, side))
                                break
                check(not flow_arm_issues,
                      f"liquidos: flujos de {prefix} con caras coplanares con brazos {flow_arm_issues[:2]}")
                tip_arm_issues = []
                for face, tip_els in tips_by_face.items():
                    for side, arm_list in arm_elements_by_side.items():
                        if side == face:
                            continue
                        for arm_els in arm_list:
                            if coplanar_overlaps(tip_els, arm_els):
                                tip_arm_issues.append((face, side))
                                break
                check(not tip_arm_issues,
                      f"liquidos: tapas de {prefix} con caras coplanares con brazos de otro eje "
                      f"{tip_arm_issues[:2]}")
                issues_cross = []
                for i, side_a in enumerate(SIDES):
                    for side_b in SIDES[i + 1:]:
                        for ea in arm_elements_by_side.get(side_a, []):
                            for eb in arm_elements_by_side.get(side_b, []):
                                if coplanar_overlaps(ea, eb):
                                    issues_cross.append((side_a, side_b))
                                    break
                            if issues_cross:
                                break
                        if issues_cross:
                            break
                    if issues_cross:
                        break
                check(not issues_cross,
                      f"liquidos: brazos de {prefix} con caras coplanares entre si {issues_cross[:2]}")
                # Aislado: tapa norte+sur + flujo z; recto z: nucleo+brazos+flujo z. Nunca
                # coexisten flow_y con flujo z en el mismo estado (se valida en blockstate).
            block_id = f"{metal['block']}{suffix}"
            block_ids.append(block_id)
            state_path = os.path.join(ASSETS, "blockstates", block_id + ".json")
            check(os.path.exists(state_path), f"liquidos: falta blockstate {block_id}")
            if os.path.exists(state_path):
                state = load_json(state_path)
                if bundle is None:
                    entries = state.get("multipart", [])
                    check(len(entries) == 13,
                          f"liquidos: blockstate {block_id} con {len(entries)} entradas (esperadas 13)")
                    seen_models = set()
                    for entry in entries:
                        model = entry.get("apply", {}).get("model", "")
                        stem = model.split("/", 1)[-1]
                        seen_models.add(stem)
                        check(os.path.exists(os.path.join(ASSETS, "models", "block", stem + ".json")),
                              f"liquidos: {block_id} referencia modelo ausente {stem}")
                        when = entry.get("when") or {}
                        check("oxidation" not in when and "waxed" not in when,
                              f"liquidos: {block_id} no debe usar oxidation/waxed")
                        if when:
                            keys = list(when.keys())
                            check(len(keys) == 1 and keys[0].endswith("_arm")
                                  and when[keys[0]] in ("out", "in"),
                                  f"liquidos: {block_id} condicion de brazo invalida {when}")
                    expected_models = {f"{prefix}line_pipe_core"}
                    for arm in SIDES:
                        expected_models.add(f"{prefix}line_pipe_arm_{arm}")
                        expected_models.add(f"{prefix}line_pipe_arm_{arm}_in")
                    check(seen_models == expected_models,
                          f"liquidos: blockstate {block_id} no cubre exactamente sus modelos")
                else:
                    cols, rows = bundle
                    validate_casing_blockstate(check, block_id, state, prefix, cols, rows)
            item_model_path = os.path.join(ASSETS, "models", "item", block_id + ".json")
            check(os.path.exists(item_model_path), f"liquidos: falta modelo de item {block_id}")
            if os.path.exists(item_model_path):
                item_model = load_json(item_model_path)
                check(item_model.get("parent") == "minecraft:item/generated"
                      and item_model.get("textures", {}).get("layer0") == f"{MOD}:item/{block_id}",
                      f"liquidos: modelo de item {block_id} inesperado")
            check_png(check, f"textures/item/{block_id}.png", f"icono {block_id}")
            check_liquid_icon(check, f"textures/item/{block_id}.png", block_id, tag_name)
            recipe_path = os.path.join(RES, "data", MOD, "recipes", block_id + ".json")
            check(os.path.exists(recipe_path), f"liquidos: falta receta {block_id}")
            if os.path.exists(recipe_path):
                recipe = load_json(recipe_path)
                result = recipe.get("result", {})
                check(result.get("item") == f"{MOD}:{block_id}",
                      f"liquidos: receta {block_id} con resultado inesperado")
                expected_count = 2 if tag_name == "2x" else 1
                check(result.get("count") == expected_count,
                      f"liquidos: receta {block_id} debe rendir {expected_count}")
                key = recipe.get("key", {})
                ingredients = [v.get("item") for v in key.values()]
                if tag_name == "1x":
                    check(key.get("P", {}).get("item") == f"{MOD}:{metal['pipe']}",
                          f"liquidos: receta {block_id} debe partir de {metal['pipe']}")
                    check("minecraft:glass" in ingredients and "minecraft:slime_ball" in ingredients
                          and "minecraft:bucket" not in ingredients,
                          f"liquidos: receta {block_id} sin cristal o bola de slime")
                    check(recipe.get("pattern") == [" G ", "GPG", " B "],
                          f"liquidos: receta {block_id} con patron inesperado")
                else:
                    previous_tag, previous_suffix = LIQUID_THICKNESSES[
                        [t for t, _ in LIQUID_THICKNESSES].index(tag_name) - 1]
                    previous = f"{metal['block']}{previous_suffix}"
                    check(key.get("P", {}).get("item") == f"{MOD}:{previous}",
                          f"liquidos: receta {block_id} debe encadenar desde {previous}")
                    check(key.get("M", {}).get("item") == metal["ingot"],
                          f"liquidos: receta {block_id} sin lingote {metal['ingot']}")
                    check(recipe.get("pattern") == ["MMM", "MPM", "MMM"],
                          f"liquidos: receta {block_id} con patron inesperado")
            loot_path = os.path.join(RES, "data", MOD, "loot_tables", "blocks", block_id + ".json")
            check(os.path.exists(loot_path), f"liquidos: falta loot table {block_id}")
            if os.path.exists(loot_path):
                loot = load_json(loot_path)
                entries = [e.get("name") for pool in loot.get("pools", []) for e in pool.get("entries", [])]
                check(f"{MOD}:{block_id}" in entries, f"liquidos: loot {block_id} no suelta su bloque")
            check(f"{MOD}:{block_id}" in tag.get("values", []),
                  f"liquidos: {block_id} fuera de mineable/pickaxe")
            tier_number = LIQUID_TIER[tag_name]
            for lang, data in langs.items():
                key_name = f"block.linepipes.{block_id}"
                check(key_name in data and str(data[key_name]).strip(),
                      f"liquidos: falta {key_name} en {lang}")
                if key_name in data:
                    if lang == "en_us":
                        expected_name = (f"{metal['en']} Liquid Pipe — "
                                         f"Tier {tier_number} ({tag_name})")
                    else:
                        expected_name = (f"Tubería de líquidos de {metal['es']} — "
                                         f"Tier {tier_number} ({tag_name})")
                    check(data[key_name] == expected_name,
                          f"liquidos: nombre {key_name} en {lang} es {data[key_name]!r}, "
                          f"esperado {expected_name!r}")
                if key_name in data and lang != "en_us":
                    check(data[key_name] != langs["en_us"].get(key_name),
                          f"liquidos: {key_name} sin traducir en {lang}")
    check(len(block_ids) == 20, f"liquidos: se esperaban 20 bloques y hay {len(block_ids)}")
    check(model_count == 388,
          f"liquidos: se esperaban 388 modelos (260 + 96 tapas + 32 flujos) y hay {model_count}")
    for tier in TIERS:
        for rel in (f"recipes/{tier['pipe']}_16x.json",
                    f"blockstates/{tier['pipe']}_16x.json"):
            check(not os.path.exists(os.path.join(RES, "data", MOD, rel))
                  if rel.startswith("recipes/")
                  else not os.path.exists(os.path.join(ASSETS, rel)),
                  f"liquidos: las tuberias de items {tier['pipe']} no deben tener 16x")

    # Tanque de prueba: bloque, entidad, modelos, texturas, receta, loot, tag e idioma.
    check_png(check, "textures/block/test_tank_frame.png", "tanque: marco")
    check_png_alpha(check, "textures/block/test_tank_frame.png", "opaque")
    check_png(check, "textures/block/test_tank_glass.png", "tanque: cristal")
    check_png_alpha(check, "textures/block/test_tank_glass.png", "glass")
    check_png(check, "textures/item/test_tank.png", "tanque: icono")
    check(os.path.exists(os.path.join(ASSETS, "models", "block", "test_tank.json")),
          "tanque: falta modelo de bloque")
    if os.path.exists(os.path.join(ASSETS, "models", "block", "test_tank.json")):
        tank_model = load_json(os.path.join(ASSETS, "models", "block", "test_tank.json"))
        check(tank_model.get("render_type") == "minecraft:cutout"
              and len(tank_model.get("elements", [])) == 7,
              "tanque: modelo inesperado")
        textures = tank_model.get("textures", {})
        check(textures.get("frame") == f"{MOD}:block/test_tank_frame"
              and textures.get("glass") == f"{MOD}:block/test_tank_glass",
              "tanque: texturas inesperadas")
    state_path = os.path.join(ASSETS, "blockstates", "test_tank.json")
    check(os.path.exists(state_path)
          and load_json(state_path).get("variants", {}).get("", {}).get("model")
          == f"{MOD}:block/test_tank",
          "tanque: blockstate inesperado")
    item_model_path = os.path.join(ASSETS, "models", "item", "test_tank.json")
    check(os.path.exists(item_model_path)
          and load_json(item_model_path).get("textures", {}).get("layer0")
          == f"{MOD}:item/test_tank",
          "tanque: modelo de item inesperado")
    recipe_path = os.path.join(RES, "data", MOD, "recipes", "test_tank.json")
    check(os.path.exists(recipe_path), "tanque: falta receta")
    if os.path.exists(recipe_path):
        recipe = load_json(recipe_path)
        check(recipe.get("result", {}).get("item") == f"{MOD}:test_tank",
              "tanque: receta con resultado inesperado")
    loot_path = os.path.join(RES, "data", MOD, "loot_tables", "blocks", "test_tank.json")
    check(os.path.exists(loot_path), "tanque: falta loot table")
    if os.path.exists(loot_path):
        entries = [e.get("name") for pool in load_json(loot_path).get("pools", [])
                   for e in pool.get("entries", [])]
        check(f"{MOD}:test_tank" in entries, "tanque: loot no suelta test_tank")
    check(f"{MOD}:test_tank" in tag.get("values", []), "tanque: fuera de mineable/pickaxe")

    # Contrato Java H6-F1.
    files = {}
    for name in ("LiquidPipeBlock.java", "LiquidPipeBlockEntity.java", "LiquidNetwork.java",
                 "FluidFilter.java", "TestTankBlock.java", "TestTankBlockEntity.java",
                 "LiquidPipeItem.java", "LinePipes.java", "PipeTier.java", "AdapterBlock.java",
                 "PortItem.java", "PipeWrenchItem.java", "PipeDisplayData.java",
                 "PipeJadeProvider.java", "JadePlugin.java", "LinePipesCommand.java"):
        path = os.path.join(JAVA_DIR, name)
        check(os.path.isfile(path), f"liquidos: falta {name}")
        if os.path.isfile(path):
            files[name] = open(path, encoding="utf-8").read()
    if len(files) == 17:
        for needle in ("extends BaseEntityBlock", "ForgeCapabilities.FLUID_HANDLER",
                       "pipeEntity.hasPort(direction)", "LiquidPipeBlockEntity",
                       "EnumProperty<ArmState>", "ArmState.NONE", "hasFluidHandlerAt"):
            check(needle in files["LiquidPipeBlock.java"], f"liquidos: LiquidPipeBlock sin {needle}")
        for needle in ("PipeTier.MAX_LIQUID_CHANNELS", "FluidStack[] channels", 'tag.put("Channels"',
                       '"Channels"', 'tag.put("FluidPortFilters"', "insertFluid",
                       "extractFluid", "roomForFluid", "channelCapacity", "channelCount",
                       "dormantChannelCount", "FluidFilter"):
            check(needle in files["LiquidPipeBlockEntity.java"],
                  f"liquidos: LiquidPipeBlockEntity sin {needle}")
        for needle in ("normalizeItemThickness", "MAX_LIQUID_CHANNELS = 9",
                       "liquidChannelsForThickness", "normalizeThickness"):
            check(needle in files["PipeTier.java"], f"liquidos: PipeTier sin {needle}")
        thickness_path = os.path.join(JAVA_DIR, "PipeThickness.java")
        thickness_src = open(thickness_path, encoding="utf-8").read() if os.path.isfile(thickness_path) else ""
        for needle in ('TITANIC("16x", 16, 64, 1.00F, 15.00F, 9)', "ITEM_VALUES", "LIQUID_VALUES",
                       "liquidChannels()", "tierNumber()"):
            check(needle in thickness_src, f"liquidos: PipeThickness sin {needle}")
        for needle in ("IFluidHandler", "FluidBudget", "pumpSources", "flushPipe",
                       "directedEdges", "instanceof AdapterBlock", "instanceof LiquidPipeBlock",
                       "FluidAction.SIMULATE", "FluidAction.EXECUTE", "fluidPerCycleAtThickness",
                       "effectiveChannels", "admits", "liquidChannels()"):
            check(needle in files["LiquidNetwork.java"], f"liquidos: LiquidNetwork sin {needle}")
        for needle in ("FluidUtil.getFluidContained", "FluidStack", "activeSlots", "whitelist",
                       "addFluid", "allows", 'tag.put("Fluids"'):
            check(needle in files["FluidFilter.java"], f"liquidos: FluidFilter sin {needle}")
        for needle in ("ForgeCapabilities.FLUID_HANDLER", "TANKS = 4", "CAPACITY = 16000",
                       'tag.put("Tanks"', "implements IFluidHandler"):
            check(needle in files["TestTankBlockEntity.java"],
                  f"liquidos: TestTankBlockEntity sin {needle}")
        for needle in ("FluidUtil.interactWithFluidHandler", "extends BaseEntityBlock"):
            check(needle in files["TestTankBlock.java"], f"liquidos: TestTankBlock sin {needle}")
        for needle in ("extends BlockItem", "linepipes.tooltip.liquid_stats"):
            check(needle in files["LiquidPipeItem.java"], f"liquidos: LiquidPipeItem sin {needle}")
        for needle in ('"liquid_line_pipe"', '"liquid_line_pipe_2x"', '"iron_liquid_line_pipe"',
                       '"gold_liquid_line_pipe_4x"', '"netherite_liquid_line_pipe_8x"',
                       '"liquid_line_pipe_16x"', '"iron_liquid_line_pipe_16x"',
                       '"gold_liquid_line_pipe_16x"', '"netherite_liquid_line_pipe_16x"',
                       '"test_tank"', "new LiquidPipeBlock", "new LiquidPipeItem",
                       "new TestTankBlock", "LiquidNetwork::onServerTick",
                       "PipeThickness.ITEM_VALUES", "PipeThickness.LIQUID_VALUES"):
            check(needle in files["LinePipes.java"], f"liquidos: LinePipes sin {needle}")
        for needle in ("fluidPerCycle()", "fluidPerCycleAtThickness", "fluidPerSecondAtThickness",
                       "fluidBufferAtThickness", "normalizeItemThickness",
                       "liquidChannelsForThickness", "MAX_LIQUID_CHANNELS = 9"):
            check(needle in files["PipeTier.java"], f"liquidos: PipeTier sin {needle}")
        check("neighbour instanceof LiquidPipeBlock" in files["AdapterBlock.java"],
              "liquidos: AdapterBlock debe conectar tuberias de liquidos")
        for needle in ("useOnLiquidPipe", "LiquidPipeBlock.fluidFaceFor", "installPort(face, tier)"):
            check(needle in files["PortItem.java"], f"liquidos: PortItem sin {needle}")
        for needle in ("useOnLiquid", "LiquidPipeBlock.setArrow", "LiquidPipeBlock.toggleManualConnection"):
            check(needle in files["PipeWrenchItem.java"], f"liquidos: PipeWrenchItem sin {needle}")
        for needle in ("LIQUID", "CHANNELS", "FLUID_PER_CYCLE", "summary(LiquidPipeBlockEntity",
                       "channelCapacity"):
            check(needle in files["PipeDisplayData.java"], f"liquidos: PipeDisplayData sin {needle}")
        for needle in ("LiquidPipeBlockEntity", "FluidStack", "linepipes.jade.liquid_pipe",
                       "linepipes.jade.liquid_capacity", "linepipes.jade.liquid_channel",
                       "linepipes.jade.liquid_channel_empty", "linepipes.jade.liquid_empty_summary",
                       "linepipes.jade.liquid_status", "channelCount > 4"):
            check(needle in files["PipeJadeProvider.java"], f"liquidos: PipeJadeProvider sin {needle}")
        for needle in ("registerBlockDataProvider(PipeJadeProvider.INSTANCE, LiquidPipeBlockEntity.class)",
                       "registerBlockComponent(PipeJadeProvider.INSTANCE, LiquidPipeBlock.class)",
                       "registerBlockDataProvider(PipeJadeProvider.INSTANCE, PipeBlockEntity.class)",
                       "registerBlockComponent(PipeJadeProvider.INSTANCE, PipeBlock.class)"):
            check(needle in files["JadePlugin.java"], f"liquidos: JadePlugin sin {needle}")
        for needle in ('literal("fluidfilter")', "fluidCapacity", "tankFill", "parseFluidArgument",
                       "LiquidNetwork.force", "LiquidPipeBlockEntity"):
            check(needle in files["LinePipesCommand.java"],
                  f"liquidos: LinePipesCommand sin {needle}")
        for needle in ("enum ArmState", "NONE(", "OUT(", "IN("):
            check(needle in files["ArmState.java"], f"liquidos: ArmState sin {needle}")
    toml = open(os.path.join(RES, "META-INF", "mods.toml"), encoding="utf-8").read()
    lower = toml.lower()
    check("liquidos" in lower or "líquidos" in lower, "liquidos: mods.toml debe describir los liquidos")
    check("multi-canal" in lower or "multicanal" in lower,
          "liquidos: mods.toml debe mencionar multi-canal")


def check_pipe_tier_java(check):
    path = os.path.join(JAVA_DIR, "PipeTier.java")
    check(os.path.isfile(path), "falta PipeTier.java")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as handle:
        source = handle.read()
    for tier in TIERS:
        pattern = (r'%s\("%s",\s*"%s",\s*"%s",\s*%d,\s*%d,\s*%d,\s*%d,'
                   % (tier["id"].upper(), tier["id"], tier["pipe"], tier["port"],
                      tier["items"], tier["slots"], tier["rows"], tier["cols"]))
        check(re.search(pattern, source) is not None,
              f"PipeTier.java: {tier['id'].upper()} no declara %d items/ciclo, %d slots, "
              f"%dx%d" % (tier["items"], tier["slots"], tier["rows"], tier["cols"]))


def main():
    errors = []
    checks = 0

    def check(condition, message):
        nonlocal checks
        checks += 1
        if not condition:
            errors.append(message)

    # --- Todos los PNG bajo textures/: decodificacion completa de pixeles y filtros
    textures_root = os.path.join(ASSETS, "textures")
    png_files = []
    for folder, _, files in os.walk(textures_root):
        for name in files:
            if name.lower().endswith(".png"):
                png_files.append(os.path.join(folder, name))
    png_files.sort()
    check(bool(png_files), "texturas: no se encontro ningun PNG bajo textures/")
    for path in png_files:
        rel = os.path.relpath(path, ASSETS).replace(os.sep, "/")
        try:
            real_width, real_height, pixels = decode_png(path)
            ok = (real_width == 16 and real_height == 16
                  and len(pixels) == real_width * real_height * 4)
            detail = f"{real_width}x{real_height}"
        except (OSError, ValueError) as error:
            ok = False
            detail = str(error)
        check(ok, f"PNG {rel} no decodifica limpiamente ({detail})")

    # --- Tiers de tuberia y puerto (modelos, blockstates, texturas, loot, recetas)
    for tier in TIERS:
        check_pipe_tier(check, tier)
        check_port_tier(check, tier)
    check_adapter(check)
    check_wireless(check)
    check_liquids(check)

    # --- Renderizador del puerto: cada Direction en su cara geometrica y collar por tier
    check_renderer_directions(check)
    check_pipe_tier_java(check)

    # --- Texturas comunes del puerto instalado y de objetos
    for tex in ("block/port_indicator_extract", "block/port_indicator_insert",
                "block/port_indicator_both", "block/port_indicator_off",
                "item/pipe_wrench", "item/port_marker"):
        check_png(check, f"textures/{tex}.png", tex)

    # --- Recetas base (ademas de las 4 tuberias y 4 puertos ya comprobadas)
    recipes = os.path.join(RES, "data", MOD, "recipes")
    for name in ("port_marker", "pipe_wrench"):
        path = os.path.join(recipes, name + ".json")
        check(os.path.exists(path), f"falta la receta {name}.json")
        if os.path.exists(path):
            recipe = load_json(path)
            check(recipe.get("result", {}).get("item") == f"{MOD}:{name}",
                  f"receta {name}: resultado inesperado")

    # --- Idiomas: mismas claves, sin valores vacios y claves nuevas traducidas
    lang_dir = os.path.join(ASSETS, "lang")
    es = load_json(lang_dir, "es_es.json")
    en = load_json(lang_dir, "en_us.json")
    mx = load_json(lang_dir, "es_mx.json")
    check(set(es) == set(en), f"idiomas: claves distintas es_es/en_us {set(es) ^ set(en)}")
    check(set(mx) == set(en), f"idiomas: claves distintas es_mx/en_us {set(mx) ^ set(en)}")
    check(set(mx) == set(es), f"idiomas: claves distintas es_mx/es_es {set(mx) ^ set(es)}")
    for name, lang in (("en_us", en), ("es_es", es), ("es_mx", mx)):
        for key, value in lang.items():
            check(isinstance(value, str) and value.strip() != "",
                  f"idiomas: {name}.json tiene valor vacio o invalido en {key}")
    required = [
        "item.linepipes.port", "linepipes.tooltip.port",
        "linepipes.message.no_port", "linepipes.message.port_needs_inventory",
        "linepipes.message.port_no_inventory", "linepipes.message.port_installed",
        "linepipes.message.port_removed",
        "item.linepipes.pipe_wrench", "linepipes.tooltip.pipe_wrench",
        "linepipes.message.arrow", "linepipes.message.arrow_mode",
        "linepipes.message.wrench_no_arm",
        "linepipes.arrow.out", "linepipes.arrow.in",
        "container.linepipes.port", "linepipes.port.extract", "linepipes.port.insert",
        "linepipes.port.mode.extract", "linepipes.port.mode.insert",
        "linepipes.port.extract.on", "linepipes.port.insert.on",
        "linepipes.port.whitelist", "linepipes.port.blacklist",
        "linepipes.port.meta.on", "linepipes.port.meta.off",
        "linepipes.port.filter", "linepipes.port.filter.extract",
        "linepipes.port.filter.insert",
        "linepipes.port.header", "linepipes.port.no_inventory",
        "linepipes.port.priority", "linepipes.port.order",
        "linepipes.port.minus", "linepipes.port.plus",
        "linepipes.port.tier_line", "linepipes.tooltip.port.stats",
        "linepipes.message.port_already_installed",
    ]
    for thickness in THICKNESSES:
        required.append(f"linepipes.thickness.{thickness['id']}")
    for tier in TIERS:
        required.extend([
            f"block.linepipes.{tier['pipe']}",
            f"item.linepipes.{tier['port']}",
            f"linepipes.tier.{tier['id']}",
        ])
        for thickness in THICKNESSES:
            required.append(f"block.linepipes.{tier['pipe']}{thickness['suffix']}")
    for key in required:
        check(key in es and key in en and key in mx, f"idiomas: falta la clave {key}")
    for tier in TIERS:
        key = f"linepipes.tier.{tier['id']}"
        check(key in en and key in es and key in mx
              and es.get(key) != en.get(key) and mx.get(key) != en.get(key),
              f"idiomas: {key} debe estar traducido en es_es y es_mx")
    for key in ("linepipes.port.tier_line", "linepipes.tooltip.port.stats",
                "linepipes.message.port_already_installed"):
        check(key in en and key in es and key in mx
              and es.get(key) != en.get(key) and mx.get(key) != en.get(key),
              f"idiomas: {key} debe estar traducido en es_es y es_mx")
    for thickness in THICKNESSES:
        key = f"linepipes.thickness.{thickness['id']}"
        check(key in en and key in es and key in mx,
              f"idiomas: falta {key}")
        for tier in TIERS:
            block_key = f"block.linepipes.{tier['pipe']}{thickness['suffix']}"
            check(block_key in en and block_key in es and block_key in mx,
                  f"idiomas: falta {block_key}")
        if thickness["id"] != "1x":
            check(en.get(key) != "Normal" and es.get(key) != "Normal",
                  f"idiomas: {key} debe distinguirse entre grosores")

    # --- mods.toml: descripcion actual y enlaces reales del repositorio
    toml_path = os.path.join(RES, "META-INF", "mods.toml")
    check(os.path.exists(toml_path), "mods.toml: no existe")
    if os.path.exists(toml_path):
        with open(toml_path, encoding="utf-8") as handle:
            toml_text = handle.read()
        check("example.local" not in toml_text, "mods.toml: sigue el enlace de ejemplo example.local")
        check('issueTrackerURL="https://github.com/angelaramiz/linepipe/issues"' in toml_text,
              "mods.toml: issueTrackerURL no apunta a https://github.com/angelaramiz/linepipe/issues")
        if "displayURL=" in toml_text:
            check('displayURL="https://github.com/angelaramiz/linepipe"' in toml_text,
                  "mods.toml: displayURL no apunta a https://github.com/angelaramiz/linepipe")
        lower = toml_text.lower()
        for needle, label in (("flechas", "flechas"), ("puerto", "puerto"),
                              ("gui", "GUI"), ("filtros", "filtros"),
                              ("prioridad", "prioridad"), ("orden", "orden"),
                              ("despachador", "despacho inteligente"),
                              ("tier", "tiers")):
            check(needle in lower, f"mods.toml: la descripcion no menciona {label}")
        check('modId="linepipes"' in toml_text and 'version="${version}"' in toml_text,
              "mods.toml: modId o version inesperados")

    if errors:
        print(f"FALLOS ({len(errors)} de {checks} comprobaciones):")
        for message in errors:
            print("  -", message)
        return 1
    print(f"OK: {checks} comprobaciones de 4 tiers fisicos, 20 tuberias inalambricas, 20 tuberias de liquidos multi-canal (1x-16x) y tanque de prueba (modelos, flechas, renderizador, recetas, loot e idiomas).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
