"""Pruebas de LinePipes 0.8.3 (actualizadas para 0.8.4): triangulos puros, flujo encadenado y desconexion manual.

Cubre:
  1. Sin servidor:
     - los 6 PNG de triangulos instalados byte a byte con su SHA-256, 16x16 RGBA,
       alpha 0/255 en los 4 brazos y alpha 255 en los 2 indicadores de puerto;
     - contrato de PipeBlock/PipeBlockEntity/PipeWrenchItem: getStateForPlacement
       orienta IN la cara contra el bloque anterior (tambien si es inventario sin
       puerto), computeConnections exige puerto hasPort en caras a inventario y
       respeta Disconnected, NBT ByteArray "Disconnected" guardado/cargado y
       sincronizado por getUpdateTag/getUpdatePacket, y la llave prioriza el
       puerto instalado antes de alternar la desconexion manual;
     - claves nuevas en en_us/es_es/es_mx y version/documentacion 0.8.3/0.8.4.
  2. En servidor Forge con RCON y bot mineflayer:
     - flujo encadenado al colocar con jugador: cofre -> tuberia -> tuberia ->
       tuberia, con oeste_arrow=in y este_arrow=out en cada una, resto out;
       un cambio de vecino posterior no reorienta las flechas y encadenar
       puertos oeste/este mueve objetos de punta a punta; colocar contra piedra
       deja las 6 flechas en out;
     - Shift + clic derecho con llave desconecta la cara (y la opuesta del vecino
       del mismo tier): CONNECTIONS=false en ambas, sin flujo; repetirlo (incluso
       pulsando una cara no-brazo y yendo al brazo mas cercano) reconecta ambas
       y vuelve el flujo; con vecino inventario solo cambia esa cara;
     - persistencia NBT de Disconnected al descargar/recargar el chunk y tras
       neighborChanged (colocar/quitar bloques al lado);
     - precedencia: Shift + clic derecho con llave sobre cara con puerto quita el
       puerto y devuelve su item; el clic derecho normal sigue alternando
       in <-> out sin tocar CONNECTIONS.

Uso: python tools/test_v083.py
Requiere el servidor Forge encendido con RCON en 127.0.0.1:25575 y password
prueba123. Las pruebas de llave y colocacion usan tools/bot/ (node + mineflayer);
si no esta disponible se marcan como OMITIDAS.
"""

import hashlib
import json
import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from check_models import decode_png
from test_linepipes import Rcon, count_items, fill
from test_v050 import (
    PortBot, bot_available, bot_reset, clean, moved_in_run, player_items,
    port_bytes, pos, BOT_NAME,
)

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
TEXTURES = os.path.join(ASSETS, "textures", "block")
LANG_DIR = os.path.join(ASSETS, "lang")
PIPE_BLOCK = os.path.join(JAVA_DIR, "PipeBlock.java")
PIPE_ENTITY = os.path.join(JAVA_DIR, "PipeBlockEntity.java")
WRENCH = os.path.join(JAVA_DIR, "PipeWrenchItem.java")
LINEPIPES = os.path.join(JAVA_DIR, "LinePipes.java")
CHANGELOG_PATH = os.path.join(ROOT, "CHANGELOG.md")
README_PATH = os.path.join(ROOT, "README.md")
DOCS_DIR = os.path.join(ROOT, "docs")

DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)
FAR_CHUNK = "1600 1600"
FAR_A = (1604, 100, 1604)
FAR_B = (1605, 100, 1604)
ALL_OUT = ("north_arrow=out,south_arrow=out,east_arrow=out,west_arrow=out,"
           "up_arrow=out,down_arrow=out")
CHAIN_ARROWS = ("north_arrow=out,south_arrow=out,east_arrow=out,west_arrow=in,"
                "up_arrow=out,down_arrow=out")

EXPECTED_TEXTURES = {
    # v1.2.8: los indicadores cambian la flecha por una boca cuadrada negra.
    "port_indicator_extract.png": "2546a4c167827be73faa86b4362b5d51fe86c0eb6cee60dca3181c78c1e62a1d",
    "port_indicator_insert.png": "a21216ae66836e159012324b871fac5ab22e35160b65f6765bec8c62d0a6aea9",
    "pipe_arm.png": "0f6f0ce5153dd744d6a119295bc287aa1f6a7b4c145104c2fb5b1fb175d8f833",
    "iron_pipe_arm.png": "0f6f0ce5153dd744d6a119295bc287aa1f6a7b4c145104c2fb5b1fb175d8f833",
    "gold_pipe_arm.png": "0f6f0ce5153dd744d6a119295bc287aa1f6a7b4c145104c2fb5b1fb175d8f833",
    "netherite_pipe_arm.png": "0f6f0ce5153dd744d6a119295bc287aa1f6a7b4c145104c2fb5b1fb175d8f833",
}


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def load_json(path):
    return json.loads(read(path))


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        digest.update(handle.read())
    return digest.hexdigest()


def method_body(source, name):
    match = re.search(rf"(?:public|private|protected)[^{{;]*\b{name}\s*\([^)]*\)\s*\{{", source)
    if not match:
        return ""
    start = match.end()
    depth = 1
    index = start
    while index < len(source) and depth > 0:
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
        index += 1
    return source[start:index - 1]


# ---------------------------------------------------------------------------
# 1. Comprobaciones estaticas (sin servidor)
# ---------------------------------------------------------------------------

def test_static_textures(check):
    problems = []
    for name, expected in EXPECTED_TEXTURES.items():
        path = os.path.join(TEXTURES, name)
        if not os.path.isfile(path):
            problems.append(f"{name}: falta")
            continue
        got = sha256(path)
        if got != expected:
            problems.append(f"{name}: sha256 {got} != {expected}")
    check("Texturas 0.8.3: los 6 PNG base instalados byte a byte con su SHA-256 (indicadores actualizados en v1.2.8)",
          not problems, "; ".join(problems))

    shape_problems = []
    for name in EXPECTED_TEXTURES:
        path = os.path.join(TEXTURES, name)
        if not os.path.isfile(path):
            shape_problems.append(f"{name}: falta")
            continue
        try:
            width, height, pixels = decode_png(path)
        except (OSError, ValueError) as error:
            shape_problems.append(f"{name}: {error}")
            continue
        alphas = pixels[3::4]
        if (width, height) != (16, 16):
            shape_problems.append(f"{name}: {width}x{height}")
        if name.startswith("port_indicator_"):
            if any(alpha != 255 for alpha in alphas):
                shape_problems.append(f"{name}: no es 100% opaco")
        else:
            if any(alpha not in (0, 255) for alpha in alphas):
                shape_problems.append(f"{name}: alpha distinto de 0/255")
            if 0 not in alphas or 255 not in alphas:
                shape_problems.append(f"{name}: sin vidrio transparente y opaco")
    check("Texturas 0.8.3: 16x16 RGBA, brazos con alpha solo 0/255 y ambos tipos, indicadores 100% opacos",
          not shape_problems, "; ".join(shape_problems))


def test_static_java(check):
    pipe = read(PIPE_BLOCK)
    entity = read(PIPE_ENTITY)
    wrench = read(WRENCH)

    placement = method_body(pipe, "getStateForPlacement")
    placement_ok = (
        "computeConnections(context.getLevel(), context.getClickedPos()," in placement
        and "defaultBlockState()" in placement
        and "context.getClickedFace().getOpposite()" in placement
        and "state.getValue(CONNECTIONS.get(against))" in placement
        and "hasInventoryAt(context.getLevel(), context.getClickedPos(), against)" in placement
        and "state.setValue(ARROWS.get(against), FlowArrow.IN)" in placement
        and placement.count("FlowArrow.IN") == 1
    )
    check("PipeBlock.getStateForPlacement: parte de computeConnections sobre defaultBlockState y pone IN la cara opuesta a clickedFace si conecta o toca un inventario (aunque sin puerto el brazo quede oculto)",
          placement_ok, placement[:400])

    compute = method_body(pipe, "computeConnections")
    compute_ok = ("pipeEntity.isDisconnected(direction)" in compute
                  and "level.getBlockEntity(pos)" in compute
                  and "pipeEntity != null && pipeEntity.hasPort(direction)" in compute
                  and "ForgeCapabilities.ITEM_HANDLER" in compute
                  and "SET" not in compute)
    onplace = method_body(pipe, "onPlace")
    neighbor = method_body(pipe, "neighborChanged")
    refresh_at = method_body(pipe, "refreshConnectionsAt")
    refresh_around = method_body(pipe, "refreshConnectionsAround")
    arrows_untouched = all("ARROWS" not in body and "FlowArrow" not in body
                           for body in (onplace, neighbor, refresh_at, refresh_around))
    toggle = method_body(pipe, "toggleManualConnection")
    toggle_ok = (
        "!entity.isDisconnected(direction)" in toggle
        and "entity.setDisconnected(direction, disconnected)" in toggle
        and "physicallyCompatible(state, pipe, neighbourState, other)" in toggle
        and "neighbourEntity.setDisconnected(direction.getOpposite(), disconnected)" in toggle
        and "refreshManualConnection(level, pos, entity)" in toggle
        and "refreshManualConnection(level, neighbourPos, neighbourEntity)" in toggle
        and "LineNetwork.invalidate(level)" in toggle
    )
    refresh_manual = method_body(pipe, "refreshManualConnection")
    refresh_manual_ok = (
        "computeConnections(level, pos, state)" in refresh_manual
        and "level.setBlock(pos, updated, Block.UPDATE_ALL)" in refresh_manual
        and "entity.refreshVisualState()" in refresh_manual
    )
    check("PipeBlock.computeConnections respeta isDisconnected; onPlace, neighborChanged y refrescos solo tocan CONNECTIONS (nunca ARROWS)",
          compute_ok and arrows_untouched, f"compute={compute_ok} arrows={arrows_untouched}")
    check("PipeBlock.toggleManualConnection: alterna la cara, la opuesta del vecino del mismo tier, recalcula con computeConnections, sincroniza y invalida la red",
          toggle_ok and refresh_manual_ok, f"toggle={toggle_ok} refresh={refresh_manual_ok}")

    fields_ok = "private final boolean[] disconnected = new boolean[6];" in entity
    accessors = method_body(entity, "isDisconnected") and method_body(entity, "setDisconnected")
    save = method_body(entity, "saveAdditional")
    load = method_body(entity, "load")
    nbt_ok = ('tag.putByteArray("Disconnected", disconnectedBytes)' in save
              and 'tag.getByteArray("Disconnected")' in load
              and 'tag.contains("Disconnected", Tag.TAG_BYTE_ARRAY)' in load)
    sync_ok = ("getUpdateTag() {\n        return saveWithoutMetadata();" in entity
               and "ClientboundBlockEntityDataPacket.create(this)" in entity)
    check("PipeBlockEntity: boolean[6] disconnected, isDisconnected/setDisconnected, NBT ByteArray Disconnected en save/load y sincronizacion getUpdateTag/getUpdatePacket",
          fields_ok and bool(accessors) and nbt_ok and sync_ok,
          f"campo={fields_ok} accesores={bool(accessors)} nbt={nbt_ok} sync={sync_ok}")

    port_target = method_body(wrench, "portTarget")
    target_arm = method_body(wrench, "targetArm")
    is_arm = method_body(wrench, "isArm")
    wrench_checks = {
        "hit-test por parte apuntada": ("PipeHitTest.test(state, level, pos, hit, clickedFace)" in wrench
                                       and "pointed.isPort()" in wrench
                                       and "pointed.isArm()" in wrench
                                       and "pointed.isCore()" in wrench),
        "puerto: girar modo / quitar": ("toggleItemPort(" in wrench
                                       and "pipe.uninstallPort(level, port, player)" in wrench
                                       and "linepipes.message.port_removed" in wrench
                                       and "PortMarks.get(server).setRole(pos.relative(port), null)" in wrench
                                       and "pipe.effectiveMode(server, port)" in wrench
                                       and "PipeBlock.setArrow(level, pos, port, next)" in wrench),
        "desconectar/reconectar brazo": ("PipeBlock.toggleManualConnection(level, pos, arm)" in wrench
                                       and "linepipes.message.face_disconnected" in wrench
                                       and "linepipes.message.face_reconnected" in wrench
                                       and "SoundEvents." in wrench),
        "reconectar cara del nucleo sin brazo": ("pipe.isDisconnected(pointed.direction())" in wrench
                                                and "arm = pointed.direction();" in wrench),
        "targetArm con desconectadas": ("isArm(connected, disconnected, clickedFace)" in target_arm
                                        and "isArm(connected, disconnected, direction)" in target_arm
                                        and "connected.test(direction) || disconnected.test(direction)" in is_arm
                                        and "pipe::isDisconnected" in wrench),
        "clic normal alterna flecha": ("state.getValue(property).next()" in wrench
                                       and "PipeBlock.setArrow(level, pos, arm, next)" in wrench),
        "liquidos": ("useOnLiquid" in wrench and "toggleLiquidPort(" in wrench
                     and "LiquidPipeBlock.setArrow(level, pos, port, next)" in wrench
                     and "LiquidPipeBlock.toggleManualConnection(level, pos, arm)" in wrench),
    }
    check("PipeWrenchItem (H7-F4): decide por PipeHitTest; en puerto girar alterna Extraccion/Insercion por setArrow limpiando PortMarks y Shift lo quita; en brazo Shift desconecta/reconecta; en nucleo permite reconectar la cara desconectada y conserva el resto",
          all(wrench_checks.values()), str({k: v for k, v in wrench_checks.items() if not v}))


def test_static_lang_and_version(check):
    langs = {name: load_json(os.path.join(LANG_DIR, name + ".json"))
             for name in ("en_us", "es_es", "es_mx")}
    keys = ("linepipes.message.face_disconnected", "linepipes.message.face_reconnected")
    problems = []
    if not (set(langs["en_us"]) == set(langs["es_es"]) == set(langs["es_mx"])):
        problems.append("claves distintas entre idiomas")
    for key in keys:
        for name, lang in langs.items():
            if not isinstance(lang.get(key), str) or not lang[key].strip():
                problems.append(f"{name}: falta {key}")
        if langs["es_es"].get(key) == langs["en_us"].get(key):
            problems.append(f"es_es sin traducir {key}")
        if langs["es_mx"].get(key) == langs["en_us"].get(key):
            problems.append(f"es_mx sin traducir {key}")
    if "face_disconnected" not in langs["es_es"].get("linepipes.tooltip.pipe_wrench", "") \
            and "desconecta" not in langs["es_es"].get("linepipes.tooltip.pipe_wrench", ""):
        problems.append("tooltip es_es sin mencionar la desconexion")
    check("Idiomas 0.8.3: claves face_disconnected/face_reconnected en en_us, es_es y es_mx, traducidas y con las mismas claves",
          not problems, "; ".join(problems))

    props = read(os.path.join(ROOT, "gradle.properties"))
    version_match = re.search(r"^mod_version=(\d+\.\d+\.\d+)\s*$", props, re.M)
    version = version_match.group(1) if version_match else None
    changelog = read(CHANGELOG_PATH)
    doc_problems = []
    if version not in ("0.8.3", "0.8.4", "0.9.0", "1.0.0", "1.1.0", "1.2.0"):
        doc_problems.append(f"mod_version={version}")
    if "## [0.8.3]" not in changelog or "## [0.8.2]" not in changelog:
        doc_problems.append("CHANGELOG sin [0.8.3] o sin conservar [0.8.2]")
    if version not in read(README_PATH):
        doc_problems.append(f"README sin {version}")
    for name in ("COMPILAR.md", "CONTEXTO.md", "LINE PIPES - DISENO.md", "LINE PIPES - PRUEBA.md"):
        path = os.path.join(DOCS_DIR, name)
        if not os.path.isfile(path) or (version and version not in read(path)):
            doc_problems.append(f"docs/{name} sin {version}")
    if "test_v083.py" not in read(os.path.join(DOCS_DIR, "COMPILAR.md")):
        doc_problems.append("COMPILAR.md no lista test_v083.py")
    if f"LinePipes {version} listo" not in read(LINEPIPES):
        doc_problems.append(f"log de carga no dice {version}")
    check("Version y documentacion 0.8.3/0.8.4: mod_version acepta 0.8.3 o 0.8.4, conserva CHANGELOG [0.8.3]/[0.8.2] y actualiza README, docs y log de carga",
          not doc_problems, "; ".join(doc_problems))


# ---------------------------------------------------------------------------
# Ayudas de servidor
# ---------------------------------------------------------------------------

def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def block_is(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    return command_ok(rc, f"execute if block {pos(p)} linepipes:{block}{suffix}")


def disconnected_bytes(rc, p):
    body = rc.cmd(f"data get block {pos(p)} Disconnected")
    match = re.search(r"\[B;\s*([^\]]*)\]", body)
    if not match:
        return []
    return [int(value) for value in re.findall(r"(-?\d+)[bB]", match.group(1))]


def run_cycles(rc, origin, times):
    return sum(max(0, moved_in_run(rc, origin)) for _ in range(times))


def give_wrench(rc, bot):
    bot.cmd("HAND 8")
    rc.cmd(f"item replace entity {BOT_NAME} container.8 with linepipes:pipe_wrench 1")
    time.sleep(0.25)
    bot.cmd("HAND 8")


def build_chain(rc):
    """Cofre (0) -> tuberia (1) -> tuberia (2) -> tuberia (3) -> barril (4)."""
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:chest")
    for x in (1, 2, 3):
        rc.cmd(f"setblock {pos((x, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"setblock {pos((4, 100, 0))} minecraft:barrel")
    for x in (1, 2, 3):
        rc.cmd(f"linepipes arrow {pos((x, 100, 0))} west in")
        rc.cmd(f"linepipes arrow {pos((x, 100, 0))} east out")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install")
    rc.cmd(f"linepipes port {pos((3, 100, 0))} east install")
    time.sleep(0.25)


# ---------------------------------------------------------------------------
# 2. Pruebas en servidor Forge
# ---------------------------------------------------------------------------

def test_auto_orientation_chain(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:chest")
    bot_reset(rc, bot, x=3.5, z=2.5)
    rc.cmd(f"item replace entity {BOT_NAME} container.8 with linepipes:line_pipe 8")
    time.sleep(0.2)
    bot.cmd("HAND 8")
    # El cofre intercepta el clic derecho normal: agachado se coloca la tuberia.
    bot.cmd(f"REMOVE {pos((0, 100, 0))} {EAST}")
    time.sleep(0.25)
    bot.cmd(f"USE {pos((1, 100, 0))} {EAST}")
    time.sleep(0.2)
    bot.cmd(f"USE {pos((2, 100, 0))} {EAST}")
    time.sleep(0.3)
    inventory_after = player_items(rc)
    placed = [block_is(rc, (x, 100, 0), "line_pipe") for x in (1, 2, 3)]
    arrows = [block_is(rc, (x, 100, 0), "line_pipe", CHAIN_ARROWS) for x in (1, 2, 3)]
    connections = (
        block_is(rc, (1, 100, 0), "line_pipe", "west=false,east=true")
        and block_is(rc, (2, 100, 0), "line_pipe", "west=true,east=true")
        and block_is(rc, (3, 100, 0), "line_pipe", "west=true,east=false")
    )
    check("Colocacion encadenada cofre->tuberia->tuberia->tuberia: cada nueva nace con west_arrow=in, east_arrow=out y el resto out; junto al cofre sin puerto west=false,east=true",
          all(placed) and all(arrows) and connections
          and inventory_after.get("linepipes:line_pipe") == 5,
          f"puestas={placed} flechas={arrows} conexiones={connections} inventario={inventory_after}")

    # Un vecino nuevo (barril al sur de la primera) no conecta sin puerto y no cambia las flechas.
    rc.cmd(f"setblock {pos((1, 100, 1))} minecraft:barrel")
    time.sleep(0.25)
    south_connected = block_is(rc, (1, 100, 0), "line_pipe", "south=false")
    arrows_neighbor = [block_is(rc, (x, 100, 0), "line_pipe", CHAIN_ARROWS) for x in (1, 2, 3)]
    rc.cmd(f"setblock {pos((1, 100, 1))} minecraft:air")
    rc.cmd(f"setblock {pos((3, 100, 1))} minecraft:stone")
    time.sleep(0.25)
    arrows_neighbor2 = [block_is(rc, (x, 100, 0), "line_pipe", CHAIN_ARROWS) for x in (1, 2, 3)]
    rc.cmd(f"setblock {pos((3, 100, 1))} minecraft:air")
    time.sleep(0.15)
    check("Cambiar vecinos despues de colocar (barril sin puerto/piedra al lado) deja south=false y no reorienta ninguna flecha",
          south_connected and all(arrows_neighbor) and all(arrows_neighbor2),
          f"sur_sin_puerto_false={south_connected} flechas={arrows_neighbor}/{arrows_neighbor2}")

    # Contra piedra (no conecta) las 6 flechas quedan en out.
    rc.cmd(f"setblock {pos((6, 100, 0))} minecraft:stone")
    time.sleep(0.15)
    bot.cmd(f"REMOVE {pos((6, 100, 0))} {EAST}")
    time.sleep(0.3)
    stone_pipe = block_is(rc, (7, 100, 0), "line_pipe", ALL_OUT)
    stone_all_off = block_is(rc, (7, 100, 0), "line_pipe",
                             "north=false,south=false,east=false,west=false,up=false,down=false")
    check("Colocar una tuberia contra piedra (no conecta) deja las 6 flechas en out y sin conexiones",
          stone_pipe and stone_all_off, f"flechas={stone_pipe} conexiones={stone_all_off}")
    rc.cmd(f"setblock {pos((7, 100, 0))} minecraft:air")
    rc.cmd(f"setblock {pos((6, 100, 0))} minecraft:air")

    # La cadena orientada mueve objetos de punta a punta al instalar puertos.
    rc.cmd(f"setblock {pos((4, 100, 0))} minecraft:barrel")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install")
    rc.cmd(f"linepipes port {pos((3, 100, 0))} east install")
    time.sleep(0.2)
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 4, 1)
    time.sleep(0.15)
    moved = run_cycles(rc, (1, 100, 0), 8)
    source = count_items(rc, (0, 100, 0))
    sink = count_items(rc, (4, 100, 0))
    arrows_after_ports = [block_is(rc, (x, 100, 0), "line_pipe", CHAIN_ARROWS) for x in (1, 2, 3)]
    check("Flujo encadenado real: con los puertos oeste/este la cadena orientada mueve los 4 objetos del cofre al barril final sin girar flechas a mano",
          moved >= 1 and source == {} and sink == {"minecraft:iron_ingot": 4}
          and all(arrows_after_ports),
          f"movidos={moved} origen={source} destino={sink} flechas={arrows_after_ports}")


def test_wrench_manual_disconnect_flow(rc, bot, check):
    build_chain(rc)
    bot_reset(rc, bot, x=2.5, z=2.5)
    give_wrench(rc, bot)
    bot.cmd(f"REMOVE {pos((1, 100, 0))} {EAST}")
    time.sleep(0.35)
    bytes_a = disconnected_bytes(rc, (1, 100, 0))
    bytes_b = disconnected_bytes(rc, (2, 100, 0))
    states = (
        block_is(rc, (1, 100, 0), "line_pipe", "east=false,west=true")
        and block_is(rc, (2, 100, 0), "line_pipe", "west=false,east=true")
        and block_is(rc, (3, 100, 0), "line_pipe", "west=true,east=true")
    )
    ports_kept = (port_bytes(rc, (1, 100, 0)) == ["0b", "0b", "0b", "0b", "1b", "0b"]
                  and port_bytes(rc, (3, 100, 0)) == ["0b", "0b", "0b", "0b", "0b", "1b"])
    arrows_kept = block_is(rc, (1, 100, 0), "line_pipe", CHAIN_ARROWS) and block_is(rc, (2, 100, 0), "line_pipe", CHAIN_ARROWS)
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 4, 1)
    time.sleep(0.15)
    moved_off = run_cycles(rc, (1, 100, 0), 4)
    # El puerto de la cara oeste de la tuberia 1 no se toca al desconectar la este.
    check("Shift+clic con llave en la cara este de la tuberia 1: desconecta su este y el oeste de la tuberia 2, CONNECTIONS=false en ambas, conserva flechas y puertos, y no fluye ningun objeto",
          bytes_a == [0, 0, 0, 0, 0, 1] and bytes_b == [0, 0, 0, 0, 1, 0]
          and states and ports_kept and arrows_kept and moved_off == 0
          and count_items(rc, (0, 100, 0)) == {"minecraft:iron_ingot": 4}
          and count_items(rc, (4, 100, 0)) == {},
          f"bytes={bytes_a}/{bytes_b} estados={states} puertos={ports_kept} flechas={arrows_kept} "
          f"movidos={moved_off} origen={count_items(rc, (0, 100, 0))} destino={count_items(rc, (4, 100, 0))}")

    # Reconectar una cara sin brazo: Shift + llave sobre la cara este del nucleo
    # (la direccion desconectada), H7-F4.
    bot.cmd(f"REMOVE {pos((1, 100, 0))} {EAST}")
    time.sleep(0.35)
    bytes_a2 = disconnected_bytes(rc, (1, 100, 0))
    bytes_b2 = disconnected_bytes(rc, (2, 100, 0))
    states2 = (
        block_is(rc, (1, 100, 0), "line_pipe", "east=true,west=true")
        and block_is(rc, (2, 100, 0), "line_pipe", "west=true,east=true")
    )
    moved_on = run_cycles(rc, (1, 100, 0), 8)
    check("Repetir Shift+clic sobre la cara este del nucleo (cara sin brazo) reconecta ambas caras simetricamente, y la cadena vuelve a mover los 4 objetos",
          bytes_a2 == [0, 0, 0, 0, 0, 0] and bytes_b2 == [0, 0, 0, 0, 0, 0]
          and states2 and moved_on >= 1
          and count_items(rc, (0, 100, 0)) == {}
          and count_items(rc, (4, 100, 0)) == {"minecraft:iron_ingot": 4},
          f"bytes={bytes_a2}/{bytes_b2} estados={states2} movidos={moved_on} "
          f"origen={count_items(rc, (0, 100, 0))} destino={count_items(rc, (4, 100, 0))}")


def test_wrench_inventory_only_that_face(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"setblock {pos((2, 100, 0))} minecraft:barrel")
    time.sleep(0.25)
    initial_off = block_is(rc, (1, 100, 0), "line_pipe", "west=false,east=false")
    bot_reset(rc, bot, x=2.5, z=2.5)
    give_wrench(rc, bot)
    bot.cmd(f"REMOVE {pos((1, 100, 0))} {WEST}")
    time.sleep(0.35)
    off = disconnected_bytes(rc, (1, 100, 0))
    off_state = (block_is(rc, (1, 100, 0), "line_pipe", "west=false,east=false")
                 and command_ok(rc, f"execute if block {pos((0, 100, 0))} minecraft:barrel"))
    bot.cmd(f"REMOVE {pos((1, 100, 0))} {WEST}")
    time.sleep(0.35)
    on = disconnected_bytes(rc, (1, 100, 0))
    on_state = block_is(rc, (1, 100, 0), "line_pipe", "west=false,east=false")
    check("Sin puerto las caras hacia barril ya estan en false y Shift+clic con llave no las conecta (ni marca desconexion manual)",
          initial_off and off == [0, 0, 0, 0, 0, 0] and off_state
          and on == [0, 0, 0, 0, 0, 0] and on_state,
          f"inicial={initial_off} tras_shift={off}/{off_state} segundo_shift={on}/{on_state}")


def test_persistence_and_neighbor_changed(rc, bot, check):
    rc.cmd(f"forceload add {FAR_CHUNK}")
    rc.cmd(f"setblock {pos(FAR_A)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(FAR_B)} linepipes:line_pipe")
    time.sleep(0.3)
    initially_connected = (block_is(rc, FAR_A, "line_pipe", "east=true")
                           and block_is(rc, FAR_B, "line_pipe", "west=true"))
    bot.cmd("CLOSE")
    rc.cmd(f"gamemode survival {BOT_NAME}")
    rc.cmd(f"tp {BOT_NAME} 1606.5 100 1605.5 90 0")
    rc.cmd(f"clear {BOT_NAME}")
    rc.cmd(f"item replace entity {BOT_NAME} container.8 with linepipes:pipe_wrench 1")
    time.sleep(0.4)
    bot.cmd("HAND 8")
    bot.cmd(f"REMOVE {pos(FAR_A)} {EAST}")
    time.sleep(0.4)
    before_a = disconnected_bytes(rc, FAR_A)
    before_b = disconnected_bytes(rc, FAR_B)
    before_off = (block_is(rc, FAR_A, "line_pipe", "east=false")
                  and block_is(rc, FAR_B, "line_pipe", "west=false"))
    rc.cmd("save-all flush")
    time.sleep(0.5)
    # Sacar al bot y descargar el chunk para recargarlo desde disco.
    rc.cmd(f"tp {BOT_NAME} 2.5 100 0.5 90 0")
    time.sleep(0.3)
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    time.sleep(2.3)
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.9)
    loaded_a = disconnected_bytes(rc, FAR_A)
    loaded_b = disconnected_bytes(rc, FAR_B)
    loaded_off = (block_is(rc, FAR_A, "line_pipe", "east=false")
                  and block_is(rc, FAR_B, "line_pipe", "west=false"))
    # neighborChanged al colocar y quitar bloques al lado no reconecta.
    rc.cmd(f"setblock {pos((1604, 100, 1605))} minecraft:stone")
    rc.cmd(f"setblock {pos((1605, 100, 1605))} minecraft:barrel")
    time.sleep(0.35)
    neighbor_a = disconnected_bytes(rc, FAR_A)
    neighbor_b = disconnected_bytes(rc, FAR_B)
    neighbor_off = (block_is(rc, FAR_A, "line_pipe", "east=false")
                    and block_is(rc, FAR_B, "line_pipe", "west=false"))
    rc.cmd(f"setblock {pos((1604, 100, 1605))} minecraft:air")
    rc.cmd(f"setblock {pos((1605, 100, 1605))} minecraft:air")
    time.sleep(0.3)
    neighbor2_off = (block_is(rc, FAR_A, "line_pipe", "east=false")
                     and block_is(rc, FAR_B, "line_pipe", "west=false"))
    # Tras la recarga, la llave sigue reconectando ambas caras.
    rc.cmd(f"tp {BOT_NAME} 1606.5 100 1605.5 90 0")
    time.sleep(0.4)
    give_wrench(rc, bot)
    bot.cmd(f"REMOVE {pos(FAR_A)} {EAST}")
    time.sleep(0.4)
    reconnect_a = disconnected_bytes(rc, FAR_A)
    reconnect_b = disconnected_bytes(rc, FAR_B)
    reconnected = (block_is(rc, FAR_A, "line_pipe", "east=true")
                   and block_is(rc, FAR_B, "line_pipe", "west=true"))
    rc.cmd(f"tp {BOT_NAME} 2.5 100 0.5 90 0")
    check("Persistencia NBT: Disconnected sobrevive a save-all + descarga/recarga del chunk, sigue desconectado tras neighborChanged (colocar/quitar vecinos) y la llave reconecta tras la recarga",
          initially_connected
          and before_a == [0, 0, 0, 0, 0, 1] and before_b == [0, 0, 0, 0, 1, 0]
          and before_off and loaded_a == before_a and loaded_b == before_b and loaded_off
          and neighbor_a == before_a and neighbor_b == before_b and neighbor_off and neighbor2_off
          and reconnect_a == [0, 0, 0, 0, 0, 0] and reconnect_b == [0, 0, 0, 0, 0, 0] and reconnected,
          f"inicial={initially_connected} antes={before_a}/{before_b}/{before_off} "
          f"cargado={loaded_a}/{loaded_b}/{loaded_off} vecino={neighbor_a}/{neighbor_b}/{neighbor_off}/{neighbor2_off} "
          f"reconectado={reconnect_a}/{reconnect_b}/{reconnected}")
    for p in ((1604, 100, 1605), (1605, 100, 1605), FAR_A, FAR_B):
        rc.cmd(f"setblock {pos(p)} minecraft:air")
    rc.cmd(f"forceload remove {FAR_CHUNK}")


def test_port_precedence_and_normal_click(rc, bot, check):
    clean(rc)
    pipe = (1, 100, 0)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:barrel")
    rc.cmd(f"setblock {pos(pipe)} linepipes:gold_line_pipe")
    rc.cmd(f"setblock {pos((2, 100, 0))} minecraft:barrel")
    rc.cmd(f"linepipes port {pos(pipe)} west install gold")
    time.sleep(0.25)
    bot_reset(rc, bot, x=2.5, z=2.5)
    give_wrench(rc, bot)

    # Con puerto solo al oeste: el oeste conecta y el este (barril sin puerto) no.
    initial_ok = block_is(rc, pipe, "gold_line_pipe", "west=true,east=false")
    # Clic derecho normal sobre el brazo oeste: alterna in <-> out sin tocar conexiones.
    use1 = bot.cmd(f"USE {pos(pipe)} {WEST}")
    time.sleep(0.2)
    in_ok = (block_is(rc, pipe, "gold_line_pipe", "west_arrow=in,east_arrow=out")
             and block_is(rc, pipe, "gold_line_pipe", "west=true,east=false")
             and disconnected_bytes(rc, pipe) == [0, 0, 0, 0, 0, 0])
    use2 = bot.cmd(f"USE {pos(pipe)} {WEST}")
    time.sleep(0.2)
    out_ok = (block_is(rc, pipe, "gold_line_pipe", "west_arrow=out,east_arrow=out")
              and block_is(rc, pipe, "gold_line_pipe", "west=true,east=false")
              and disconnected_bytes(rc, pipe) == [0, 0, 0, 0, 0, 0])
    normal_ok = initial_ok and use1.get("ok") and use2.get("ok") and in_ok and out_ok

    # Shift + clic con puerto: quita el puerto, devuelve el item y deja de conectar.
    bot.cmd(f"REMOVE {pos(pipe)} {WEST}")
    time.sleep(0.35)
    ports_after = port_bytes(rc, pipe)
    inventory = player_items(rc)
    port_ok = (ports_after == ["0b", "0b", "0b", "0b", "0b", "0b"]
               and inventory.get("linepipes:gold_port") == 1
               and inventory.get("linepipes:pipe_wrench") == 1
               and disconnected_bytes(rc, pipe) == [0, 0, 0, 0, 0, 0]
               and block_is(rc, pipe, "gold_line_pipe", "west=false,east=false")
               and block_is(rc, pipe, "gold_line_pipe", "west_arrow=out"))

    # Sin puerto, los Shift + clic siguientes no reconectan el oeste.
    bot.cmd(f"REMOVE {pos(pipe)} {WEST}")
    time.sleep(0.35)
    off_bytes = disconnected_bytes(rc, pipe)
    off_ok = (off_bytes == [0, 0, 0, 0, 0, 0]
              and block_is(rc, pipe, "gold_line_pipe", "west=false,east=false"))
    bot.cmd(f"REMOVE {pos(pipe)} {WEST}")
    time.sleep(0.35)
    on_bytes = disconnected_bytes(rc, pipe)
    on_ok = (on_bytes == [0, 0, 0, 0, 0, 0]
             and block_is(rc, pipe, "gold_line_pipe", "west=false,east=false"))
    check("Precedencia: con puerto solo al oeste west=true,east=false; clic normal alterna in<->out sin tocar CONNECTIONS; Shift+clic con puerto quita el puerto y devuelve su item; sin puerto west=false,east=false y los Shift siguientes no reconectan",
          normal_ok and port_ok and off_ok and on_ok,
          f"normal={normal_ok} (inicial={initial_ok},in={in_ok},out={out_ok}) "
          f"puerto={port_ok} (puertos={ports_after},inv={inventory}) "
          f"sin_puerto={off_ok} ({off_bytes}) sigue_sin_puerto={on_ok} ({on_bytes})")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_textures(check)
    test_static_java(check)
    test_static_lang_and_version(check)

    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        if bot_available():
            bot = PortBot()
            try:
                test_auto_orientation_chain(rc, bot, check)
                test_wrench_manual_disconnect_flow(rc, bot, check)
                test_wrench_inventory_only_that_face(rc, bot, check)
                test_persistence_and_neighbor_changed(rc, bot, check)
                test_port_precedence_and_normal_click(rc, bot, check)
            finally:
                bot.close()
        else:
            for name in (
                "Colocacion encadenada cofre->tuberia->tuberia->tuberia: cada nueva nace con west_arrow=in, east_arrow=out y el resto out; junto al cofre sin puerto west=false,east=true",
                "Cambiar vecinos despues de colocar (barril sin puerto/piedra al lado) deja south=false y no reorienta ninguna flecha",
                "Colocar una tuberia contra piedra (no conecta) deja las 6 flechas en out y sin conexiones",
                "Flujo encadenado real: con los puertos oeste/este la cadena orientada mueve los 4 objetos del cofre al barril final sin girar flechas a mano",
                "Shift+clic con llave en la cara este de la tuberia 1: desconecta su este y el oeste de la tuberia 2, CONNECTIONS=false en ambas, conserva flechas y puertos, y no fluye ningun objeto",
                "Repetir Shift+clic (desde una cara no-brazo) reconecta ambas caras simetricamente, y la cadena vuelve a mover los 4 objetos",
                "Sin puerto las caras hacia barril ya estan en false y Shift+clic con llave no las conecta (ni marca desconexion manual)",
                "Persistencia NBT: Disconnected sobrevive a save-all + descarga/recarga del chunk, sigue desconectado tras neighborChanged (colocar/quitar vecinos) y la llave reconecta tras la recarga",
                "Precedencia: con puerto solo al oeste west=true,east=false; clic normal alterna in<->out sin tocar CONNECTIONS; Shift+clic con puerto quita el puerto y devuelve su item; sin puerto west=false,east=false y los Shift siguientes no reconectan",
            ):
                check(name, None, "OMITIDA: falta node o tools/bot/node_modules/mineflayer")
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN v0.8.3 ===")
    failed = 0
    skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag = "OMITIDA"
            skipped += 1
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
