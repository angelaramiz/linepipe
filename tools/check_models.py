"""Comprueba blockstate, modelos y texturas de LinePipes sin encender el juego.

Verifica que:
- el blockstate cubre el nucleo y los 6 brazos en sus dos estados (out e in);
- cada modelo referenciado existe y sus texturas tambien;
- la flecha de cada cara lateral de cada brazo apunta hacia fuera (out) o
  hacia dentro (in), usando la misma tabla de caras que Minecraft 1.20.1;
- las recetas y los idiomas (en_us, es_es y es_mx) son JSON validos y con las
  mismas claves;
- mods.toml tiene la descripcion actual y los enlaces del repositorio;
- PipePortRenderer.java asocia cada una de las 6 direcciones a su cara
  geometrica correcta mediante claves Direction explicitas (sin ordinal()).

Uso: python tools\\check_models.py
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
MOD = "linepipes"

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
BLOCKSTATE_PROPS = {
    "north", "south", "east", "west", "up", "down",
    "north_arrow", "south_arrow", "east_arrow", "west_arrow", "up_arrow", "down_arrow",
}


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
    path = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes",
                        "PipePortRenderer.java")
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


def main():
    errors = []
    checks = 0

    def check(condition, message):
        nonlocal checks
        checks += 1
        if not condition:
            errors.append(message)

    # --- Blockstate: una entrada por nucleo y por brazo en sus dos estados
    state = load_json(ASSETS, "blockstates", "line_pipe.json")
    entries = state.get("multipart", [])
    check(len(entries) == 13, f"blockstate: se esperaban 13 entradas y hay {len(entries)}")
    covered = set()
    for entry in entries:
        when = entry.get("when")
        model = entry.get("apply", {}).get("model", "")
        check(model.startswith(MOD + ":block/"), f"blockstate: modelo raro {model}")
        model_path = os.path.join(ASSETS, "models", "block", model.split("/", 1)[-1] + ".json")
        check(os.path.exists(model_path), f"blockstate: falta el modelo {model}")
        if when is None:
            check(model == MOD + ":block/line_pipe_core", "blockstate: la entrada base no es el nucleo")
            continue
        check(set(when) <= BLOCKSTATE_PROPS, f"blockstate: propiedades desconocidas en {when}")
        for name, value in when.items():
            if name.endswith("_arrow"):
                check(value in ("out", "in"), f"blockstate: valor de flecha invalido {name}={value}")
                arm = name[:-6]
                check(when.get(arm) is True, f"blockstate: {arm}_arrow sin {arm}=true")
                covered.add((arm, value))
    for arm in ("north", "south", "east", "west", "up", "down"):
        for value in ("out", "in"):
            check((arm, value) in covered, f"blockstate: falta el estado {arm}_arrow={value}")

    # --- Modelos de brazo: la flecha de cada cara lateral apunta en su direccion
    for arm, outward in NORMALS.items():
        for suffix, expected in (("", outward), ("_in", tuple(-v for v in outward))):
            name = f"line_pipe_arm_{arm}{suffix}"
            path = os.path.join(ASSETS, "models", "block", name + ".json")
            check(os.path.exists(path), f"modelo ausente: {name}.json")
            if not os.path.exists(path):
                continue
            model = load_json(path)
            textures = model.get("textures", {})
            for ref in ("side", "cap"):
                loc = textures.get(ref, "")
                tex_path = os.path.join(ASSETS, "textures", "block", loc.split(":")[-1].replace("block/", "") + ".png")
                check(os.path.exists(tex_path), f"{name}: falta la textura {loc}")
            element = model["elements"][0]
            lo, hi = element["from"], element["to"]
            arrow_faces = 0
            for face, data in element["faces"].items():
                if data.get("texture") != "#side":
                    continue
                arrow_faces += 1
                rotation = data.get("rotation", 0)
                check(data.get("uv") == [0, 0, 16, 16], f"{name}: UV inesperada en {face}")
                up = texture_up(face, lo, hi, rotation)
                direction = tuple(sign(v) for v in up)
                check(direction == expected,
                      f"{name}: flecha en cara {face} apunta {direction}, se esperaba {expected}")
            check(arrow_faces == 4, f"{name}: se esperaban 4 caras con flecha y hay {arrow_faces}")

    # --- Nucleo, item y textos
    core = load_json(ASSETS, "models", "block", "line_pipe_core.json")
    for face, data in core["elements"][0]["faces"].items():
        check(data.get("texture") == "#part" and data.get("uv") == [0, 0, 16, 16],
              f"nucleo: cara {face} sin UV completa")
    for item, tex in (("line_pipe", "block/pipe_core"), ("pipe_wrench", "item/pipe_wrench"),
                      ("port", "item/port")):
        model_path = os.path.join(ASSETS, "models", "item", item + ".json")
        check(os.path.exists(model_path), f"falta el modelo de item {item}")
        tex_path = os.path.join(ASSETS, "textures", tex + ".png")
        check(os.path.exists(tex_path), f"falta la textura {tex}.png")
    for marker in ("port_marker",):
        check(os.path.exists(os.path.join(ASSETS, "textures", "item", marker + ".png")),
              f"falta la textura item/{marker}.png")
    # Texturas del renderizador del puerto instalado (PipePortRenderer).
    for tex in ("block/port_collar", "block/pipe_socket",
                "block/port_indicator_extract", "block/port_indicator_insert",
                "block/port_indicator_both", "block/port_indicator_off"):
        tex_path = os.path.join(ASSETS, "textures", tex + ".png")
        exists = os.path.exists(tex_path)
        check(exists, f"falta la textura {tex}.png")
        if exists:
            with open(tex_path, "rb") as handle:
                head = handle.read(24)
            check(head[:8] == b"\x89PNG\r\n\x1a\n" and len(head) == 24
                  and head[12:16] == b"IHDR" and int.from_bytes(head[16:20], "big") == 16
                  and int.from_bytes(head[20:24], "big") == 16,
                  f"textura {tex}.png invalida o no es 16x16")

    # --- Renderizador del puerto: cada Direction en su cara geometrica
    check_renderer_directions(check)

    # --- Recetas e idiomas
    recipes = os.path.join(RES, "data", MOD, "recipes")
    for name in ("line_pipe", "port", "port_marker", "pipe_wrench"):
        path = os.path.join(recipes, name + ".json")
        check(os.path.exists(path), f"falta la receta {name}.json")
        if os.path.exists(path):
            recipe = load_json(path)
            check(recipe.get("result", {}).get("item") == f"{MOD}:{name}",
                  f"receta {name}: resultado inesperado")
    lang_dir = os.path.join(ASSETS, "lang")
    es = load_json(lang_dir, "es_es.json")
    en = load_json(lang_dir, "en_us.json")
    mx_path = os.path.join(lang_dir, "es_mx.json")
    check(os.path.exists(mx_path), "idiomas: falta es_mx.json")
    mx = load_json(lang_dir, "es_mx.json") if os.path.exists(mx_path) else {}
    check(set(es) == set(en), f"idiomas: claves distintas es_es/en_us {set(es) ^ set(en)}")
    check(set(mx) == set(en), f"idiomas: claves distintas es_mx/en_us {set(mx) ^ set(en)}")
    check(set(mx) == set(es), f"idiomas: claves distintas es_mx/es_es {set(mx) ^ set(es)}")
    for name, lang in (("en_us", en), ("es_es", es), ("es_mx", mx)):
        for key, value in lang.items():
            check(isinstance(value, str) and value.strip() != "",
                  f"idiomas: {name}.json tiene valor vacio o invalido en {key}")
    for key in ("item.linepipes.port", "linepipes.tooltip.port",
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
                "linepipes.port.minus", "linepipes.port.plus"):
        check(key in es and key in en and key in mx, f"idiomas: falta la clave {key}")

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
                              ("despachador", "despacho inteligente")):
            check(needle in lower, f"mods.toml: la descripcion no menciona {label}")
        check('modId="linepipes"' in toml_text and 'version="${version}"' in toml_text,
              "mods.toml: modId o version inesperados")

    if errors:
        print(f"FALLOS ({len(errors)} de {checks} comprobaciones):")
        for message in errors:
            print("  -", message)
        return 1
    print(f"OK: {checks} comprobaciones de modelos, flechas, renderizador, recetas e idiomas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
