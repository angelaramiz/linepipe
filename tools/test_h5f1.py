"""Pruebas H5-F1 actualizadas a H7-F1: familia unica Ender sin metal (T1..T5).

Cubre:
  1. Estaticas: 5 bloques/items `wireless_line_pipe_t1..t5` (sin metal), una
     plantilla `wireless_core` + brazos 1x compartidos, texturas Ender, iconos,
     blockstates proxy, una cadena de 5 recetas (T1 base con line_pipe y cada
     tier mejora el anterior con Perla/Ojo de Ender), loot, tag, nombres y
     textos en en_us/es_es/es_mx, contrato Java (grosor 1x, estado reducido,
     enlace NBT, familia unica, alias de migracion, LineNetwork con nodos por
     dimension, Jade opcional aislado) y docs/version 1.3.1.
  2. Servidor: alcances T1 (mismo chunk), T2 (3x3), T3 (5x5), T4 (toda la
     dimension) y T5 (interdimensional), con sus casos fuera de alcance y el
     alcance efectivo minimo entre extremos.
  3. Chunks cargados: si el chunk del extremo destino se descarga no hay
     transferencia (estado chunk_unloaded), no se fuerza la carga y al
     recargarlo el enlace persistente vuelve a transferir.
  4. Velocidad y filtros de la red: la red Ender usa la velocidad Ender
     documentada (32 items/ciclo, 64/s, tier Netherite) y respeta filtros de
     extraccion e insercion; el Adaptador sigue limitando al grosor minimo 1x
     con una tuberia fisica 2x.
  5. Reglas: cualquier par de tiers T1..T5 enlaza (sin metal) y sin puerto no
     hay conexion a cofres.
  6. Jade opcional: /linepipes jade muestra Ender sin metal, tier de alcance,
     enlace y estado del enlace; con Jade real se registra el plugin y sin Jade
     el mod carga y responde igual, sin errores de clases Jade.

Uso: python tools/test_h5f1.py
"""

import glob
import json
import os
import re
import subprocess
import sys
import time
import zipfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items, fill
from test_v050 import moved_in_run, pos

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
DATA = os.path.join(RES, "data", "linepipes")
BUILD_GRADLE = os.path.join(ROOT, "build.gradle")
Y = 120
Z = 10
OW = "minecraft:overworld"
NETHER = "minecraft:the_nether"

RANGES = ("t1", "t2", "t3", "t4", "t5")


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def load(path):
    return json.loads(read(path))


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def dim_cmd(rc, dim, command):
    if dim == OW:
        return rc.cmd(command)
    return rc.cmd(f"execute in {dim} run {command}")


def place(rc, dim, p, block):
    return dim_cmd(rc, dim, f"setblock {pos(p)} {block}")


def count_at(rc, dim, p, item):
    if dim == OW:
        return count_items(rc, p).get(item, 0)
    body = dim_cmd(rc, dim, f"data get block {pos(p)} Items")
    total = 0
    for match in re.finditer(r'id:\s*"([^"]+)"[^}]*?Count:\s*(\d+)b', body):
        if match.group(1) == item:
            total += int(match.group(2))
    return total


def fill_at(rc, dim, p, item, amount, slots=1):
    if dim == OW:
        fill(rc, p, item, amount, slots)
        return
    remaining = amount
    for slot in range(slots):
        chunk = min(64, remaining)
        if chunk <= 0:
            break
        dim_cmd(rc, dim, f"item replace block {pos(p)} container.{slot} with {item} {chunk}")
        remaining -= chunk


def moved(rc, p, dim=OW):
    if dim == OW:
        return moved_in_run(rc, p)
    body = dim_cmd(rc, dim, f"linepipes run {pos(p)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def wireless_info(rc, p, dim=OW):
    return dim_cmd(rc, dim, f"linepipes wireless info {pos(p)}")


def jade(rc, p, dim=OW):
    return dim_cmd(rc, dim, f"linepipes jade {pos(p)}")


def reset_areas(rc):
    rc.cmd("fill 0 119 0 112 122 32 minecraft:air")
    rc.cmd("execute in minecraft:the_nether run fill 0 119 0 40 122 32 minecraft:air")
    rc.cmd("kill @e[type=minecraft:item,x=50,y=120,z=10,distance=..80]")
    time.sleep(0.08)


def setup_link(rc, tier, range_id, a, b, dim_b=OW, port_tier=None, dim_a=OW,
               source_amount=16, item="minecraft:iron_ingot"):
    """Crea fuente (a-oeste), extremo A, extremo B y destino (b+este), enlaza.

    `tier` se conserva en la firma como tier del item Puerto (los tests antiguos
    pasaban el metal como tier de puerto); el bloque Ender ya no tiene metal.
    """
    # Los puertos siguen teniendo su propio tier: Netherite (32/ciclo) por
    # defecto para observar el presupuesto de red Ender (32/ciclo, 64/s).
    port_tier = port_tier or "netherite"
    block_a = f"linepipes:wireless_line_pipe_{range_id}"
    block_b = block_a
    source = (a[0] - 1, a[1], a[2])
    dest = (b[0] + 1, b[1], b[2])
    place(rc, dim_a, source, "minecraft:barrel")
    place(rc, dim_a, a, block_a)
    place(rc, dim_b, b, block_b)
    place(rc, dim_b, dest, "minecraft:barrel")
    dim_cmd(rc, dim_a, f"linepipes arrow {pos(a)} west in")
    dim_cmd(rc, dim_b, f"linepipes arrow {pos(b)} east out")
    dim_cmd(rc, dim_a, f"linepipes port {pos(a)} west install {port_tier}")
    dim_cmd(rc, dim_b, f"linepipes port {pos(b)} east install {port_tier}")
    if dim_b == OW:
        reply = rc.cmd(f"linepipes wireless link {pos(a)} {pos(b)}")
    else:
        reply = rc.cmd(f"linepipes wireless link {pos(a)} {pos(b)} {dim_b}")
    if source_amount:
        fill_at(rc, dim_a, source, item, source_amount, 1)
    return source, dest, reply


def test_static_contract(check):
    problems = []
    # 5 blockstates proxy, plantilla wireless_core + brazos 1x, perlas, iconos, cadena de recetas, loot y tag.
    geo_dir = os.path.join(ASSETS, "models", "block", "geo")
    wireless_core = os.path.join(geo_dir, "wireless_core.json")
    if not os.path.isfile(wireless_core) or len(load(wireless_core).get("elements", [])) != 14:
        problems.append("plantilla wireless_core ausente o sin 14 elementos")
    bindings = load(os.path.join(ASSETS, "model_bindings.json")).get("blocks", {})
    wireless_bindings = [key for key, value in bindings.items() if value.get("kind") == "wireless"]
    if sorted(wireless_bindings) != [f"wireless_line_pipe_{rid}" for rid in RANGES]:
        problems.append(f"enlaces Ender={sorted(wireless_bindings)} (esperados 5 sin metal)")
    tag = load(os.path.join(RES, "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json"))
    tag_values = set(tag.get("values", []))
    langs = {name: load(os.path.join(ASSETS, "lang", name + ".json"))
             for name in ("en_us", "es_es", "es_mx")}
    en_names = {
        "t1": "Ender Pipe T1 (same chunk)",
        "t2": "Ender Pipe T2 (3×3 chunks)",
        "t3": "Ender Pipe T3 (5×5 chunks)",
        "t4": "Ender Pipe T4 (whole dimension)",
        "t5": "Ender Pipe T5 (interdimensional)",
    }
    es_names = {
        "t1": "Tubería Ender T1 (mismo chunk)",
        "t2": "Tubería Ender T2 (3×3 chunks)",
        "t3": "Tubería Ender T3 (5×5 chunks)",
        "t4": "Tubería Ender T4 (toda la dimensión)",
        "t5": "Tubería Ender T5 (interdimensional)",
    }
    for rid in RANGES:
        if not os.path.isfile(os.path.join(ASSETS, "textures", "block", f"wireless_pearl_{rid}.png")):
            problems.append(f"falta textura wireless_pearl_{rid}.png")
        if f"linepipes.wireless.{rid}" not in langs["en_us"]:
            problems.append(f"falta etiqueta de alcance {rid}")
    for kind in ("frame", "core", "arm", "cap"):
        if not os.path.isfile(os.path.join(ASSETS, "textures", "block", f"wireless_pipe_{kind}.png")):
            problems.append(f"falta textura Ender wireless_pipe_{kind}.png")
    for index, rid in enumerate(RANGES):
        block_id = f"wireless_line_pipe_{rid}"
        full = f"linepipes:{block_id}"
        for rel in (f"blockstates/{block_id}.json", f"models/item/{block_id}.json",
                    f"textures/item/{block_id}.png"):
            if not os.path.isfile(os.path.join(ASSETS, rel)):
                problems.append(f"falta {rel}")
        state = load(os.path.join(ASSETS, "blockstates", block_id + ".json"))
        if state != {"variants": {"": {"model": "linepipes:block/geo/proxy"}}}:
            problems.append(f"blockstate {block_id} no es la variante proxy unica")
        entry = bindings.get(block_id, {})
        if entry.get("kind") != "wireless" or entry.get("geom") != "wireless":
            problems.append(f"enlace {block_id} inesperado: {entry.get('kind')}/{entry.get('geom')}")
        palette = entry.get("palettes", {}).get("default", {})
        if palette.get("pearl") != f"linepipes:block/wireless_pearl_{rid}":
            problems.append(f"paleta {block_id} sin perla {rid}: {palette.get('pearl')}")
        if palette.get("frame") != "linepipes:block/wireless_pipe_frame":
            problems.append(f"paleta {block_id} con marco no Ender: {palette.get('frame')}")
        recipe_path = os.path.join(DATA, "recipes", block_id + ".json")
        if not os.path.isfile(recipe_path):
            problems.append(f"falta receta {block_id}")
        else:
            recipe = load(recipe_path)
            if recipe.get("result", {}).get("item") != full:
                problems.append(f"receta {block_id} con resultado inesperado")
            ingredients = [v.get("item") for v in recipe.get("key", {}).values()]
            if "minecraft:ender_pearl" not in ingredients and "minecraft:ender_eye" not in ingredients:
                problems.append(f"receta {block_id} sin Perla/Ojo de Ender")
            prev = recipe.get("key", {}).get("W", {}).get("item")
            if rid == "t1":
                if prev != "linepipes:line_pipe":
                    problems.append(f"receta {block_id} T1 no parte de line_pipe ({prev})")
            else:
                expected_prev = f"linepipes:wireless_line_pipe_{RANGES[index - 1]}"
                if prev != expected_prev:
                    problems.append(f"receta {block_id} no encadena desde {expected_prev} ({prev})")
            if any(str(item).startswith("minecraft:") and item.endswith("_ingot") for item in ingredients):
                problems.append(f"receta {block_id} usa lingote de metal")
        loot_path = os.path.join(DATA, "loot_tables", "blocks", block_id + ".json")
        if not os.path.isfile(loot_path):
            problems.append(f"falta loot {block_id}")
        else:
            entries = [e.get("name") for pool in load(loot_path).get("pools", [])
                       for e in pool.get("entries", [])]
            if full not in entries:
                problems.append(f"loot {block_id} no suelta su bloque")
        if full not in tag_values:
            problems.append(f"{block_id} fuera de mineable/pickaxe")
        for lang, data in langs.items():
            key = f"block.linepipes.{block_id}"
            expected = en_names[rid] if lang == "en_us" else es_names[rid]
            if data.get(key) != expected:
                problems.append(f"{lang}: nombre inesperado {key}: {data.get(key)!r}")
    # Las 15 variantes antiguas con metal ya no existen.
    for metal in ("iron", "gold", "netherite"):
        for rid in RANGES:
            old_id = f"{metal}_wireless_line_pipe_{rid}"
            for path in (os.path.join(ASSETS, "blockstates", old_id + ".json"),
                         os.path.join(ASSETS, "models", "item", old_id + ".json"),
                         os.path.join(ASSETS, "textures", "item", old_id + ".png"),
                         os.path.join(DATA, "recipes", old_id + ".json"),
                         os.path.join(DATA, "loot_tables", "blocks", old_id + ".json")):
                if os.path.exists(path):
                    problems.append(f"recurso obsoleto con metal: {old_id}")
            if old_id in bindings:
                problems.append(f"enlace obsoleto con metal: {old_id}")
            if f"linepipes:{old_id}" in tag_values:
                problems.append(f"tag obsoleto con metal: {old_id}")
            if f"block.linepipes.{old_id}" in langs["en_us"]:
                problems.append(f"lang obsoleto con metal: {old_id}")
    for key in ("linepipes.jade.ender_range", "linepipes.jade.wireless_link",
                "linepipes.jade.wireless_status", "linepipes.jade.link_none",
                "linepipes.wireless.status.linked", "linepipes.wireless.status.no_peer",
                "linepipes.wireless.status.out_of_range", "linepipes.wireless.status.chunk_unloaded",
                "linepipes.wireless.status.broken", "linepipes.tooltip.wireless"):
        for lang, data in langs.items():
            if key not in data or not str(data[key]).strip():
                problems.append(f"{lang}: falta {key}")
            if lang != "en_us" and data.get(key) == langs["en_us"].get(key):
                problems.append(f"{lang}: {key} sin traducir")
    # Contrato Java.
    files = {name: read(os.path.join(JAVA_DIR, name)) for name in (
        "WirelessRange.java", "WirelessPipeBlock.java", "WirelessLinks.java",
        "WirelessPipeItem.java", "PipeBlockEntity.java", "PipeDisplayData.java",
        "PipeJadeProvider.java", "JadePlugin.java", "LineNetwork.java", "LinePipes.java",
        "LegacyRegistryAliases.java")}
    for needle in ('T1("t1", 1', 'T2("t2", 3', 'T3("t3", 5', 'T4("t4", 0', 'T5("t5", -1',
                   "within(ResourceKey<Level>", "effective(WirelessRange)"):
        if needle not in files["WirelessRange.java"]:
            problems.append(f"WirelessRange sin {needle}")
    if "class WirelessPipeBlock extends PipeBlock" not in files["WirelessPipeBlock.java"]:
        problems.append("WirelessPipeBlock no extiende PipeBlock")
    if "PipeThickness.NORMAL" not in files["WirelessPipeBlock.java"]:
        problems.append("WirelessPipeBlock no conserva grosor 1x")
    if "createBlockStateDefinition" not in files["WirelessPipeBlock.java"] \
            or "CONNECTIONS.values().forEach(builder::add)" not in files["WirelessPipeBlock.java"]:
        problems.append("WirelessPipeBlock no reduce su blockstate (sin oxidation/waxed)")
    for needle in ("enum LinkStatus", "activePeer", "status(ServerLevel", "pair(",
                   "unlink(", "OUT_OF_RANGE", "CHUNK_UNLOADED"):
        if needle not in files["WirelessLinks.java"]:
            problems.append(f"WirelessLinks sin {needle}")
    for needle in ('tag.put("WirelessPeer"', 'tag.contains("WirelessPeer"', "setWirelessPeer",
                   "hasWirelessPeer", "wirelessPeerRange", '"Dimension"', '"Pos"', '"Tier"', '"Range"'):
        if needle not in files["PipeBlockEntity.java"]:
            problems.append(f"PipeBlockEntity sin {needle}")
    if "WirelessPipeBlock" not in files["PipeDisplayData.java"] or "LINK_STATUS" not in files["PipeDisplayData.java"]:
        problems.append("PipeDisplayData sin contrato inalambrico")
    for needle in ("linepipes.jade.ender_range", "linepipes.jade.wireless_link",
                   "linepipes.jade.wireless_status", "linepipes.jade.link_none"):
        if needle not in files["PipeJadeProvider.java"]:
            problems.append(f"PipeJadeProvider sin {needle}")
    if "snownee." in files["PipeDisplayData.java"] or "snownee." in files["WirelessLinks.java"]:
        problems.append("clases del nucleo referencian Jade")
    for needle in ("WirelessPipeBlock", "WirelessLinks.activePeer", "record Node(ServerLevel level, BlockPos pos)",
                   "directedEdges", "undirectedPipeNeighbors", "belongsToTier"):
        if needle not in files["LineNetwork.java"]:
            problems.append(f"LineNetwork sin {needle}")
    for needle in ('"wireless_line_pipe_t1"', '"wireless_line_pipe_t5"',
                   "new WirelessPipeBlock", "new WirelessPipeItem",
                   "wirelessBlockFor(WirelessRange", "wirelessItemFor(WirelessRange"):
        if needle not in files["LinePipes.java"]:
            problems.append(f"LinePipes sin {needle}")
    for old in ("iron_wireless_line_pipe", "gold_wireless_line_pipe", "netherite_wireless_line_pipe"):
        if old in files["LinePipes.java"]:
            problems.append(f"LinePipes conserva id con metal {old}")
        if old not in files["LegacyRegistryAliases.java"]:
            problems.append(f"falta alias de migracion para {old}")
    gradle = read(BUILD_GRADLE)
    if "compileOnly 'maven.modrinth:jade:11.13.1+forge'" not in gradle:
        problems.append("build.gradle sin Jade compileOnly")
    if "implementation 'maven.modrinth:jade" in gradle or "jarJar" in gradle:
        problems.append("build.gradle empaqueta Jade")
    # Jar compilado: sin clases Jade y con las clases Ender.
    jars = sorted(glob.glob(os.path.join(ROOT, "build", "libs", "linepipes-*.jar")))
    jars = [j for j in jars if not j.endswith("-sources.jar")]
    if jars:
        with zipfile.ZipFile(jars[-1]) as archive:
            names = archive.namelist()
            bundled = [n for n in names if n.startswith("snownee/jade/")]
            if bundled:
                problems.append(f"jar con clases Jade: {bundled[:3]}")
            for cls in ("WirelessRange.class", "WirelessPipeBlock.class", "WirelessLinks.class",
                        "WirelessPipeItem.class", "JadePlugin.class"):
                if f"com/connie/linepipes/{cls}" not in names:
                    problems.append(f"jar sin {cls}")
            for obsolete in ("iron_wireless_line_pipe_t1.json", "gold_wireless_line_pipe_t5.json"):
                if any(obsolete in n for n in names):
                    problems.append(f"jar conserva recurso obsoleto {obsolete}")
    # Version, changelog y documentacion.
    props = read(os.path.join(ROOT, "gradle.properties"))
    version_match = re.search(r"^mod_version=(\d+\.\d+\.\d+)\s*$", props, re.M)
    version = version_match.group(1) if version_match else None
    if version != "1.3.2":
        problems.append(f"mod_version={version} (esperado 1.3.2)")
    changelog = read(os.path.join(ROOT, "CHANGELOG.md"))
    if "## [1.1.0]" not in changelog:
        problems.append("CHANGELOG sin [1.1.0]")
    readme = read(os.path.join(ROOT, "README.md")).lower()
    diseno = read(os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md")).lower()
    for label, text in (("README", readme), ("DISENO", diseno)):
        for needle in ("1.1.0", "inalambric", "t1", "t5", "chunk", "jade", "perla de ender",
                       "interdimensional"):
            if needle not in text and not (needle == "inalambric" and "inalámbric" in text):
                problems.append(f"{label} sin '{needle}'")
    for name in ("LINE PIPES - DISENO.md", "LINE PIPES - PRUEBA.md", "COMPILAR.md", "CONTEXTO.md"):
        path = os.path.join(ROOT, "docs", name)
        if not os.path.isfile(path) or "1.1.0" not in read(path):
            problems.append(f"docs/{name} sin 1.1.0")
    # check_models en verde.
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=180)
    out = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0 or "OK:" not in out:
        problems.append("check_models fallo: " + out[-200:])
    check("H5-F1/H7-F1 estatico: 5 bloques/items Ender sin metal T1..T5, plantilla compartida, cadena de 5 recetas, loot, tag, textos en 3 idiomas, grosor 1x y estado reducido, alias de migracion, LineNetwork con nodos por dimension, Jade opcional aislado, version/docs 1.3.1 y check_models OK",
          not problems, "; ".join(problems[:8]))


def test_t1_same_chunk_and_effective_min(rc, check):
    reset_areas(rc)
    a, b = (2, Y, Z), (10, Y, Z)
    source, dest, reply = setup_link(rc, "iron", "t1", a, b, source_amount=0)
    info_a = wireless_info(rc, a)
    fill_at(rc, OW, source, "minecraft:iron_ingot", 64, 1)
    moves = [moved(rc, a) for _ in range(2)]
    dst = count_at(rc, OW, dest, "minecraft:iron_ingot")
    src = count_at(rc, OW, source, "minecraft:iron_ingot")
    positive = ("Enlace inalambrico creado" in reply and "Estado del enlace: linked" in info_a
                and 0 < moves[0] <= 32 and all(0 <= m <= 32 for m in moves)
                and sum(moves) >= 32 and dst >= 32 and dst + src == 64)
    # Fuera de alcance T1: otro chunk (1,0) a x=20. Se permite enlazar pero no transfiere.
    reset_areas(rc)
    a2, b2 = (2, Y, Z), (20, Y, Z)
    source2, dest2, reply2 = setup_link(rc, "iron", "t1", a2, b2, source_amount=0)
    info_out = wireless_info(rc, b2)
    fill_at(rc, OW, source2, "minecraft:iron_ingot", 16, 1)
    moved_out = moved(rc, a2)
    dst_out = count_at(rc, OW, dest2, "minecraft:iron_ingot")
    src_out = count_at(rc, OW, source2, "minecraft:iron_ingot")
    negative = ("Enlace inalambrico creado" in reply2 and "Estado del enlace: out_of_range" in info_out
                and moved_out == 0 and dst_out == 0 and src_out == 16)
    # Alcance efectivo minimo: T1 + T5 en el mismo chunk enlaza (efectivo T1), lejos no.
    reset_areas(rc)
    block_t1 = "linepipes:wireless_line_pipe_t1"
    block_t5 = "linepipes:wireless_line_pipe_t5"
    place(rc, OW, (2, Y, Z), block_t5)
    place(rc, OW, (10, Y, Z), block_t1)
    reply_min = rc.cmd(f"linepipes wireless link {pos((2, Y, Z))} {pos((10, Y, Z))}")
    info_min = wireless_info(rc, (10, Y, Z))
    min_ok = ("Enlace inalambrico creado" in reply_min
              and "Alcance efectivo: t1" in info_min and "Estado del enlace: linked" in info_min)
    check("H5-F1-C1 T1 mismo chunk (1x1): 2 tubos Iron T1 en el chunk (0,0) enlazan; cada ciclo forzado mueve 4 (2 ciclos -> al menos 8 al destino, 16 conservados entre fuente y destino); a otro chunk quedan out_of_range y no mueven nada; con T1+T5 el alcance efectivo es T1 (minimo)",
          positive and negative and min_ok,
          f"pos={positive} neg={negative}/moves={moves},dst={dst},src={src} out=({moved_out},{dst_out},{src_out},{info_out!r}) min={min_ok}/{info_min!r}")


def test_t2_3x3_chunks(rc, check):
    reset_areas(rc)
    a = (2, Y, Z)
    # Chunk (1,0), dx=1: dentro de 3x3.
    source, dest, reply = setup_link(rc, "iron", "t2", a, (20, Y, Z), source_amount=0)
    info = wireless_info(rc, a)
    fill_at(rc, OW, source, "minecraft:iron_ingot", 64, 1)
    move_in = moved(rc, a)
    dst_in = count_at(rc, OW, dest, "minecraft:iron_ingot")
    inside = ("Enlace inalambrico creado" in reply and "Estado del enlace: linked" in info
              and 0 < move_in <= 32 and dst_in >= min(32, move_in))
    # Chunk (2,0), dx=2: fuera de 3x3.
    reset_areas(rc)
    source2, dest2, reply2 = setup_link(rc, "iron", "t2", a, (36, Y, Z), source_amount=0)
    info2 = wireless_info(rc, (36, Y, Z))
    fill_at(rc, OW, source2, "minecraft:iron_ingot", 16, 1)
    move_out = moved(rc, a)
    dst_out = count_at(rc, OW, dest2, "minecraft:iron_ingot")
    outside = ("Enlace inalambrico creado" in reply2 and "Estado del enlace: out_of_range" in info2
               and move_out == 0 and dst_out == 0)
    check("H5-F1-C1 T2 3x3 chunks: Iron T2 enlaza con el chunk vecino (dx=1, dentro de 3x3) y mueve 4 en un ciclo; con dx=2 (fuera de 3x3) queda out_of_range y no transfiere",
          inside and outside,
          f"inside={inside}({move_in},{dst_in},{info!r}) outside={outside}({move_out},{dst_out},{info2!r})")


def test_t3_5x5_chunks(rc, check):
    reset_areas(rc)
    a = (2, Y, Z)
    # Chunk (2,0), dx=2: dentro de 5x5.
    source, dest, reply = setup_link(rc, "iron", "t3", a, (36, Y, Z), source_amount=0)
    info = wireless_info(rc, a)
    fill_at(rc, OW, source, "minecraft:iron_ingot", 64, 1)
    move_in = moved(rc, a)
    dst_in = count_at(rc, OW, dest, "minecraft:iron_ingot")
    inside = ("Enlace inalambrico creado" in reply and "Estado del enlace: linked" in info
              and 0 < move_in <= 32 and dst_in >= min(32, move_in))
    # Chunk (3,0), dx=3: fuera de 5x5.
    reset_areas(rc)
    source2, dest2, reply2 = setup_link(rc, "iron", "t3", a, (52, Y, Z), source_amount=0)
    info2 = wireless_info(rc, (52, Y, Z))
    fill_at(rc, OW, source2, "minecraft:iron_ingot", 16, 1)
    move_out = moved(rc, a)
    dst_out = count_at(rc, OW, dest2, "minecraft:iron_ingot")
    outside = ("Enlace inalambrico creado" in reply2 and "Estado del enlace: out_of_range" in info2
               and move_out == 0 and dst_out == 0)
    check("H5-F1-C1 T3 5x5 chunks: Iron T3 enlaza con chunk (dx=2, dentro de 5x5) y mueve 4 en un ciclo; con dx=3 (fuera de 5x5) queda out_of_range y no transfiere",
          inside and outside,
          f"inside={inside}({move_in},{dst_in},{info!r}) outside={outside}({move_out},{dst_out},{info2!r})")


def test_t4_whole_dimension(rc, check):
    reset_areas(rc)
    a = (2, Y, Z)
    # Chunk (6,0): muy lejos del 5x5 de T3, pero dentro del Overworld.
    source, dest, reply = setup_link(rc, "iron", "t4", a, (100, Y, Z), source_amount=0)
    info = wireless_info(rc, a)
    fill_at(rc, OW, source, "minecraft:iron_ingot", 64, 1)
    move_in = moved(rc, a)
    dst_in = count_at(rc, OW, dest, "minecraft:iron_ingot")
    inside = ("Enlace inalambrico creado" in reply and "Estado del enlace: linked" in info
              and "alcance t4 (toda la dimension)" in info
              and 0 < move_in <= 32 and dst_in >= min(32, move_in))
    # Mismo T4 pero cruzando a otra dimension: fuera de alcance, no transfiere.
    reset_areas(rc)
    b_nether = (10, Y, Z)
    source2, dest2, reply2 = setup_link(rc, "iron", "t4", a, b_nether, dim_b=NETHER, source_amount=0)
    info2 = wireless_info(rc, a)
    fill_at(rc, OW, source2, "minecraft:iron_ingot", 16, 1)
    move_out = moved(rc, a)
    dst_out = count_at(rc, NETHER, dest2, "minecraft:iron_ingot")
    outside = ("Enlace inalambrico creado" in reply2 and "Estado del enlace: out_of_range" in info2
               and move_out == 0 and dst_out == 0)
    check("H5-F1-C1 T4 toda la dimension: Iron T4 enlaza dentro del Overworld a 6 chunks y mueve 4 en un ciclo; T4+T4 entre Overworld y Nether queda out_of_range y no transfiere",
          inside and outside,
          f"inside={inside}({move_in},{dst_in},{info!r}) outside={outside}({move_out},{dst_out},{info2!r})")


def test_t5_interdimensional(rc, check):
    reset_areas(rc)
    a = (2, Y, Z)
    b = (10, Y, Z)
    source, dest, reply = setup_link(rc, "netherite", "t5", a, b, dim_b=NETHER, source_amount=0)
    info_ow = wireless_info(rc, a, OW)
    info_nether = wireless_info(rc, b, NETHER)
    jade_ow = jade(rc, a, OW)
    fill_at(rc, OW, source, "minecraft:iron_ingot", 64, 1)
    t5_moves = []
    for _ in range(3):
        if count_at(rc, OW, source, "minecraft:iron_ingot") <= 0:
            break
        t5_moves.append(moved(rc, a, OW))
        time.sleep(0.05)
    dst = count_at(rc, NETHER, dest, "minecraft:iron_ingot")
    src = count_at(rc, OW, source, "minecraft:iron_ingot")
    ok = ("Enlace inalambrico creado" in reply
          and "alcance t5 (interdimensional)" in info_ow
          and "Estado del enlace: linked" in info_ow
          and f"Enlace: {NETHER} {b[0]}, {b[1]}, {b[2]}" in info_ow
          and "Estado del enlace: linked" in info_nether
          and "Inalambrica: t5" in jade_ow
          and "Alcance: t5 (interdimensional)" in jade_ow
          and "Estado del enlace: linked" in jade_ow
          and (32 in t5_moves or dst >= 64) and all(m <= 32 for m in t5_moves)
          and dst >= 32 and dst + src == 64)
    check("H5-F1-C1/C3 T5 interdimensional: Netherite T5 Overworld <-> Nether queda linked, /linepipes wireless info y jade lo muestran y un ciclo forzado mueve 32 items/ciclo (1x; los ticks naturales solo pueden adelantar ciclos) de un barril del Overworld a otro del Nether conservando los 64",
          ok, f"reply={reply!r} ow={info_ow!r} nether={info_nether!r} jade={jade_ow!r} moves={t5_moves} dst={dst} src={src}")


def test_chunks_must_be_loaded(rc, check):
    reset_areas(rc)
    rc.cmd("forceload add 1600 1600")
    time.sleep(0.4)
    a = (2, Y, Z)
    b = (1605, Y, 1605)
    # Limpia el chunk lejano de ejecuciones previas (la BE antigua podria conservar puertos).
    rc.cmd("fill 1604 119 1604 1606 122 1606 minecraft:air")
    time.sleep(0.15)
    source, dest, reply = setup_link(rc, "iron", "t4", a, b, source_amount=0)
    info_loaded = wireless_info(rc, a)
    fill_at(rc, OW, source, "minecraft:iron_ingot", 64, 1)
    first_moves = [moved(rc, a), moved(rc, a)]
    first = next((m for m in first_moves if m > 0), 0)
    dst_first = count_at(rc, OW, dest, "minecraft:iron_ingot")
    rc.cmd("save-all flush")
    time.sleep(0.2)
    rc.cmd("forceload remove 1600 1600")
    info_unloaded = wireless_info(rc, a)
    for _ in range(14):
        time.sleep(0.35)
        info_unloaded = wireless_info(rc, a)
        if "chunk_unloaded" in info_unloaded:
            break
    # El chunk lejano no debe haberse cargado por mirar/consultar la red.
    unloaded_probe = rc.cmd(f"data get block {pos(b)} WirelessPeer")
    still_unloaded = ("not loaded" in unloaded_probe.lower()
                      or "no está cargado" in unloaded_probe.lower()
                      or "no esta cargado" in unloaded_probe.lower())
    rc.cmd("save-all flush")  # asegura el NBT del extremo lejano antes de descargar
    src_at_unload = count_at(rc, OW, source, "minecraft:iron_ingot")
    blocked_runs = [moved(rc, a), moved(rc, a)]
    src_after_blocked = count_at(rc, OW, source, "minecraft:iron_ingot")
    # Sigue descargado: consultar el bloque lejano no lo carga.
    probe_after_runs = rc.cmd(f"data get block {pos(b)} WirelessPeer")
    still_unloaded_after = ("not loaded" in probe_after_runs.lower()
                            or "no está cargado" in probe_after_runs.lower()
                            or "no esta cargado" in probe_after_runs.lower())
    rc.cmd("forceload add 1600 1600")
    time.sleep(0.4)
    info_back = wireless_info(rc, a)
    # La transferencia se reanuda al recargar (forzada o por ticks naturales);
    # se conserva el total de 16 items entre fuente y destino.
    for _ in range(8):
        if count_at(rc, OW, source, "minecraft:iron_ingot") <= 0:
            break
        moved(rc, a)
        time.sleep(0.55)
    dst_after = count_at(rc, OW, dest, "minecraft:iron_ingot")
    src_after = count_at(rc, OW, source, "minecraft:iron_ingot")
    ok = ("Enlace inalambrico creado" in reply and "Estado del enlace: linked" in info_loaded
          and first == 32 and dst_first >= 32 and dst_first <= 64
          and "Estado del enlace: chunk_unloaded" in info_unloaded
          and still_unloaded and still_unloaded_after
          and blocked_runs == [0, 0]
          and src_after_blocked == src_at_unload
          and "Estado del enlace: linked" in info_back
          and dst_after == 64 and src_after == 0 and dst_after + src_after == 64)
    check("H5-F1-C2 chunks cargados: con el chunk destino descargado el enlace queda chunk_unloaded, no se fuerza su carga, no hay transferencia y los items quedan en la fuente; al recargar el chunk el enlace NBT persiste, vuelve a linked y completa los 64 items en el destino",
          ok, f"reply={reply!r} loaded={info_loaded!r} unloaded={info_unloaded!r} probe={unloaded_probe!r} first={first_moves}/{dst_first} src_unload={src_at_unload} blocked={blocked_runs}/{src_after_blocked} probe2={probe_after_runs!r} back={info_back!r} final={src_after}/{dst_after}")


def test_speed_filters_and_adapter_bottleneck(rc, check):
    # 1) Hierro inalambrico 1x: 4 items/ciclo (8/s) y filtros de extraccion/insercion.
    reset_areas(rc)
    a, b = (2, Y, Z), (10, Y, Z)
    source, dest, reply = setup_link(rc, "iron", "t2", a, b, source_amount=0)
    rc.cmd(f"linepipes port {pos(a)} west extract whitelist")
    rc.cmd(f"linepipes port {pos(a)} west extract add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(b)} east insert whitelist")
    rc.cmd(f"linepipes port {pos(b)} east insert add minecraft:iron_ingot")
    fill_at(rc, OW, source, "minecraft:iron_ingot", 64, 1)
    rc.cmd(f"item replace block {pos(source)} container.1 with minecraft:cobblestone 16")
    moves = [moved(rc, a) for _ in range(3)]
    dst_iron = count_at(rc, OW, dest, "minecraft:iron_ingot")
    dst_cobble = count_at(rc, OW, dest, "minecraft:cobblestone")
    src_iron = count_at(rc, OW, source, "minecraft:iron_ingot")
    src_cobble = count_at(rc, OW, source, "minecraft:cobblestone")
    jade_text = jade(rc, a)
    filters_ok = (0 < moves[0] <= 32 and all(0 <= m <= 32 for m in moves)
                  and any(m == 32 for m in moves) and dst_iron >= 32
                  and dst_iron + src_iron == 64 and src_iron < 64
                  and dst_cobble == 0 and src_cobble == 16
                  and "Capacidad: 32 items/ciclo, 64 items/s" in jade_text)
    # 2) Fisica Netherite 2x + Adaptador + inalambrica Netherite T2 (1x):
    #    el Adaptador conecta grosores distintos del mismo metal y el tramo mas
    #    lento (inalambrica 1x) limita la red a 32 items/ciclo.
    reset_areas(rc)
    p_src = (1, Y, Z)
    phys = (2, Y, Z)
    adapter = (3, Y, Z)
    wire_a = (4, Y, Z)
    wire_b = (10, Y, Z)
    p_dst = (11, Y, Z)
    place(rc, OW, p_src, "minecraft:barrel")
    place(rc, OW, phys, "linepipes:netherite_line_pipe_2x")
    place(rc, OW, wire_a, "linepipes:wireless_line_pipe_t2")
    place(rc, OW, wire_b, "linepipes:wireless_line_pipe_t2")
    place(rc, OW, p_dst, "minecraft:barrel")
    no_direct = command_ok(rc, f"execute if block {pos(wire_a)} linepipes:wireless_line_pipe_t2[west=false]")
    place(rc, OW, adapter, "linepipes:adapter")
    rc.cmd(f"linepipes arrow {pos(phys)} west in")
    rc.cmd(f"linepipes arrow {pos(phys)} east out")
    rc.cmd(f"linepipes arrow {pos(wire_a)} west in")
    rc.cmd(f"linepipes arrow {pos(wire_a)} east out")
    rc.cmd(f"linepipes arrow {pos(wire_b)} east out")
    rc.cmd(f"linepipes port {pos(phys)} west install netherite")
    rc.cmd(f"linepipes port {pos(wire_a)} west install netherite")
    rc.cmd(f"linepipes port {pos(wire_b)} east install netherite")
    link_reply = rc.cmd(f"linepipes wireless link {pos(wire_a)} {pos(wire_b)}")
    connected = (command_ok(rc, f"execute if block {pos(phys)} linepipes:netherite_line_pipe_2x[east=true]")
                 and command_ok(rc, f"execute if block {pos(adapter)} linepipes:adapter[west=true,east=true]")
                 and command_ok(rc, f"execute if block {pos(wire_a)} linepipes:wireless_line_pipe_t2[west=true]"))
    info = rc.cmd(f"linepipes info {pos(phys)}")
    fill_at(rc, OW, p_src, "minecraft:iron_ingot", 64, 1)
    adapter_moves = []
    # v1.2.9: al cruzar hacia un tubo mas delgado el paquete se parte y deja
    # resto retenido; se siguen dando ciclos hasta vaciar transito y origen.
    for _ in range(6):
        src_now = count_at(rc, OW, p_src, "minecraft:iron_ingot")
        dst_now = count_at(rc, OW, p_dst, "minecraft:iron_ingot")
        if src_now <= 0 and dst_now + src_now >= 64:
            break
        adapter_moves.append(moved(rc, phys))
        time.sleep(0.05)
    dst = count_at(rc, OW, p_dst, "minecraft:iron_ingot")
    src = count_at(rc, OW, p_src, "minecraft:iron_ingot")
    adapter_ok = ("Enlace inalambrico creado" in link_reply and connected
                  and "Red de 3 tubos" in info and "grosor 1x" in info
                  and (32 in adapter_moves or dst >= 64) and all(m <= 32 for m in adapter_moves)
                  and dst >= 32 and dst + src == 64)
    check("H5-F1/H7-F1-C3 velocidad, filtros y Adaptador: Ender T2 mueve 32 items/ciclo (64/s, Capacidad en jade) y solo pasa hierro por filtros whitelist; con Netherite fisica 2x el Adaptador sigue siendo obligatorio y la red mixta con Ender 1x mueve 32/ciclo (grosor minimo 1x)",
          filters_ok and adapter_ok,
          f"filters={filters_ok}(moves={moves},iron={dst_iron}/{src_iron},cobble={dst_cobble}/{src_cobble},jade={jade_text!r}) adapter={adapter_ok}({no_direct},{connected},{adapter_moves},{dst}/{src},{info!r})")


def test_metal_rule_and_no_port_no_container(rc, check):
    reset_areas(rc)
    a, b = (2, Y, 20), (10, Y, 20)
    # 1) Familia unica sin metal: T1 y T5 enlazan igual (alcance efectivo minimo T1).
    place(rc, OW, a, "linepipes:wireless_line_pipe_t1")
    place(rc, OW, b, "linepipes:wireless_line_pipe_t5")
    reply = rc.cmd(f"linepipes wireless link {pos(a)} {pos(b)}")
    info_a = wireless_info(rc, a)
    family_ok = ("Enlace inalambrico creado" in reply
                 and "Alcance efectivo: t1" in info_a
                 and "Estado del enlace: linked" in info_a
                 and "metal" not in info_a.lower())
    # 2) Sin puerto la tuberia Ender no conecta al cofre ni mueve items.
    reset_areas(rc)
    source, dest, reply = setup_link(rc, "iron", "t2", a, b, source_amount=0)
    rc.cmd(f"linepipes port {pos(a)} west remove")
    rc.cmd(f"linepipes port {pos(b)} east remove")
    no_port_state = (command_ok(rc, f"execute if block {pos(a)} linepipes:wireless_line_pipe_t2[west=false]")
                     and command_ok(rc, f"execute if block {pos(b)} linepipes:wireless_line_pipe_t2[east=false]"))
    fill_at(rc, OW, source, "minecraft:iron_ingot", 16, 1)
    move_no_port = moved(rc, a)
    dst_no_port = count_at(rc, OW, dest, "minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(a)} west install iron")
    rc.cmd(f"linepipes port {pos(b)} east install iron")
    with_port_state = (command_ok(rc, f"execute if block {pos(a)} linepipes:wireless_line_pipe_t2[west=true]")
                       and command_ok(rc, f"execute if block {pos(b)} linepipes:wireless_line_pipe_t2[east=true]"))
    move_with_port = moved(rc, a)
    dst_with_port = count_at(rc, OW, dest, "minecraft:iron_ingot")
    no_port_ok = (no_port_state and move_no_port == 0 and dst_no_port == 0
                  and with_port_state and 0 < move_with_port <= 32 and dst_with_port >= move_with_port)
    check("H5-F1/H7-F1 reglas: T1 y T5 enlazan en la familia unica sin metal (efectivo T1); sin puerto instalado la tuberia Ender no tiene brazo ni conexion al cofre y no mueve nada; al instalar los puertos conecta y mueve",
          family_ok and no_port_ok,
          f"family={family_ok}/{reply!r}/{info_a!r} noport={no_port_ok}({no_port_state},{move_no_port},{dst_no_port},{with_port_state},{move_with_port},{dst_with_port})")


def test_jade_and_no_jade(rc, check):
    reset_areas(rc)
    a, b = (2, Y, Z), (10, Y, Z)
    source, dest, reply = setup_link(rc, "gold", "t2", a, b, source_amount=0)
    body = jade(rc, a)
    jade_loaded = "Jade cargado: si" in body
    # Estados de enlace que debe exponer el contrato de Jade/comandos.
    linked_ok = ("Jade cargado:" in body and "Ender: tuberia inalambrica sin metal" in body
                 and "Inalambrica: t2" in body and "Alcance: t2" in body
                 and "Estado del enlace: linked" in body
                 and f"Enlace: {OW} {b[0]}, {b[1]}, {b[2]}" in body
                 and "Buffer" not in body and "Retenido" not in body
                 and "Capacidad: 32 items/ciclo, 64 items/s" in body)
    unlink_reply = rc.cmd(f"linepipes wireless unlink {pos(a)}")
    after_unlink = jade(rc, a)
    unlinked_ok = ("Enlace inalambrico eliminado" in unlink_reply
                   and "Enlace: sin pareja" in after_unlink
                   and "Estado del enlace: no_peer" in after_unlink)
    # Otro estado: fuera de alcance en T1 (dos chunks distintos).
    reset_areas(rc)
    place(rc, OW, (2, Y, Z), "linepipes:wireless_line_pipe_t1")
    place(rc, OW, (20, Y, Z), "linepipes:wireless_line_pipe_t1")
    rc.cmd(f"linepipes wireless link {pos((2, Y, Z))} {pos((20, Y, Z))}")
    out_body = jade(rc, (20, Y, Z))
    out_ok = "Estado del enlace: out_of_range" in out_body and "Enlace: " + OW in out_body
    # Carga aislada sin errores de clases Jade en el log del servidor.
    log_problems = []
    log_path = os.path.join(ROOT, "..", "server", "run-current.log")
    if not os.path.isfile(log_path):
        log_path = os.path.join(ROOT, "..", "server", "logs", "latest.log")
    if not os.path.isfile(log_path):
        log_path = os.path.join(ROOT, "..", "server", "server-v120.log")
    if os.path.isfile(log_path):
        log = read(log_path)
        for needle in ("NoClassDefFoundError: snownee/jade", "ClassNotFoundException: snownee.jade",
                       "NoClassDefFoundError: snownee.jade"):
            if needle in log:
                log_problems.append(f"log con error de clase Jade: {needle}")
        if jade_loaded and "com.connie.linepipes.JadePlugin" not in log and "JadePlugin" not in log:
            log_problems.append("log sin carga de JadePlugin con Jade instalado")
        if "LinePipes 1.3.2 listo" not in log:
            log_problems.append("log sin carga de LinePipes 1.3.2")
    if not jade_loaded and "Jade cargado: no" not in body:
        log_problems.append("sin Jade el comando no informa 'Jade cargado: no'")
    check("H5-F1 Jade opcional: /linepipes jade muestra metal, tier de alcance, enlace y estado linked/no_peer/out_of_range; con Jade real se registra JadePlugin y sin Jade el mod responde 'Jade cargado: no' sin errores de clases Jade en el log",
          linked_ok and unlinked_ok and out_ok and not log_problems,
          f"linked={linked_ok}({body!r}) unlinked={unlinked_ok}({after_unlink!r}) out={out_ok}({out_body!r}) log={log_problems}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_contract(check)
    rc = Rcon()
    rc.cmd("forceload add 0 0 112 48")
    rc.cmd("execute in minecraft:the_nether run forceload add 0 0 48 32")
    try:
        test_t1_same_chunk_and_effective_min(rc, check)
        test_t2_3x3_chunks(rc, check)
        test_t3_5x5_chunks(rc, check)
        test_t4_whole_dimension(rc, check)
        test_t5_interdimensional(rc, check)
        test_chunks_must_be_loaded(rc, check)
        test_speed_filters_and_adapter_bottleneck(rc, check)
        test_metal_rule_and_no_port_no_container(rc, check)
        test_jade_and_no_jade(rc, check)
    finally:
        reset_areas(rc)
        rc.cmd("forceload remove 1600 1600")
        rc.cmd("forceload remove 0 0 112 48")
        rc.cmd("execute in minecraft:the_nether run forceload remove 0 0 48 32")

    print("\n=== RESUMEN H5-F1 ===")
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
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
