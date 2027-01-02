"""Pruebas de LinePipes 0.8.4: sin puerto no hay brazo hacia un contenedor.

Cubre:
  1. Sin servidor (estaticas):
     - contrato de PipeBlock/PipeBlockEntity/LineNetwork: computeConnections
       exige hasPort en caras hacia inventario (y pipeEntity null cuenta como
       sin puerto), installPort/uninstallPort recalculan CONNECTIONS por un
       mismo camino, installPort limpia Disconnected, getStateForPlacement
       conserva IN contra inventario sin puerto y collectPorts sigue exigiendo
       puerto + CONNECTIONS;
     - version y documentacion 0.8.4 (gradle.properties, CHANGELOG, README,
       docs, log de carga, test_v084.py listado en COMPILAR.md y regla nueva).
  2. En servidor Forge con RCON y bot mineflayer:
     - tuberia junto a cofre sin puerto: CONNECTIONS=false en esa cara y sin
       transferencia;
     - instalar puerto (item con clic derecho sobre la tuberia y comando):
       CONNECTIONS=true y transfiere items;
     - quitar puerto (Shift + llave): vuelve a CONNECTIONS=false y deja de
       transferir;
     - tuberia con tuberia del mismo tier sigue conectando y la desconexion
       manual entre tuberias sigue funcionando (sin flujo y reconecta);
     - colocar la primera tuberia contra un cofre: brazo oculto, cara en IN;
       al instalar el puerto aparece el brazo (west=true) sin girar flechas.

Uso: python tools/test_v084.py
Requiere el servidor Forge encendido con RCON en 127.0.0.1:25575 y password
prueba123. Las pruebas de instalacion/llave/colocacion usan tools/bot/ (node +
mineflayer); si no esta disponible se marcan como OMITIDAS.
"""

import os
import re
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items, fill
from test_v050 import (
    PortBot, bot_available, bot_reset, clean, give_bot, moved_in_run,
    player_items, port_bytes, pos, BOT_NAME,
)

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
PIPE_BLOCK = os.path.join(JAVA_DIR, "PipeBlock.java")
PIPE_ENTITY = os.path.join(JAVA_DIR, "PipeBlockEntity.java")
LINE_NETWORK = os.path.join(JAVA_DIR, "LineNetwork.java")
LINEPIPES = os.path.join(JAVA_DIR, "LinePipes.java")
CHANGELOG_PATH = os.path.join(ROOT, "CHANGELOG.md")
README_PATH = os.path.join(ROOT, "README.md")
DOCS_DIR = os.path.join(ROOT, "docs")
MODS_TOML = os.path.join(ROOT, "src", "main", "resources", "META-INF", "mods.toml")

DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)
SRC = (0, 100, 0)
PIPE1 = (1, 100, 0)
PIPE2 = (2, 100, 0)
DST = (3, 100, 0)
CHAIN_ARROWS = ("north_arrow=out,south_arrow=out,east_arrow=out,west_arrow=in,"
                "up_arrow=out,down_arrow=out")
ZERO_BYTES = [0, 0, 0, 0, 0, 0]
FAR_CHUNK = "1600 1600"
FAR_PIPE = (1604, 100, 1604)
FAR_CHEST = (1603, 100, 1604)


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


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


def setup_chain(rc, ports=False):
    """Cofre (0) -> tuberia (1) -> tuberia (2) -> barril (3)."""
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"setblock {pos(PIPE1)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(PIPE2)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    for p in (PIPE1, PIPE2):
        rc.cmd(f"linepipes arrow {pos(p)} west in")
        rc.cmd(f"linepipes arrow {pos(p)} east out")
    if ports:
        rc.cmd(f"linepipes port {pos(PIPE1)} west install")
        rc.cmd(f"linepipes port {pos(PIPE2)} east install")
    time.sleep(0.25)


# ---------------------------------------------------------------------------
# 1. Comprobaciones estaticas (sin servidor)
# ---------------------------------------------------------------------------

def test_static_rule(check):
    pipe = read(PIPE_BLOCK)
    entity = read(PIPE_ENTITY)
    network = read(LINE_NETWORK)

    compute = method_body(pipe, "computeConnections")
    compute_ok = (
        "pipeEntity.isDisconnected(direction)" in compute
        and "other.thickness() == ownThickness" in compute
        and "else if (pipeEntity != null && pipeEntity.hasPort(direction))" in compute
        and "ForgeCapabilities.ITEM_HANDLER" in compute
        and "CONNECTIONS.get(direction)" in compute
    )
    placement = method_body(pipe, "getStateForPlacement")
    placement_ok = (
        "computeConnections(context.getLevel(), context.getClickedPos()," in placement
        and "hasInventoryAt(context.getLevel(), context.getClickedPos(), against)" in placement
        and "state.getValue(CONNECTIONS.get(against))" in placement
        and "state.setValue(ARROWS.get(against), FlowArrow.IN)" in placement
    )
    install = method_body(entity, "installPort")
    refresh = method_body(entity, "refreshPortConnections")
    entity_ok = (
        "disconnected[index] = false;" in install
        and "refreshPortConnections(level);" in install
        and entity.count("refreshPortConnections(level);") >= 3
        and "computeConnections(server, worldPosition, state)" in refresh
        and "server.setBlock(worldPosition, updated, Block.UPDATE_ALL)" in refresh
        and "LineNetwork.invalidate(server)" in refresh
    )
    collect = method_body(network, "collectPorts")
    network_ok = (
        "owner.hasPort(direction)" in collect
        and "state.getValue(PipeBlock.CONNECTIONS.get(direction))" in collect
    )
    ok = compute_ok and placement_ok and entity_ok and network_ok
    check("Contrato 0.8.4: computeConnections exige hasPort en caras a inventario, install/uninstall recalculan por un camino comun, install limpia Disconnected, placement conserva IN y collectPorts exige puerto+CONNECTIONS",
          ok, f"compute={compute_ok} placement={placement_ok} entity={entity_ok} network={network_ok}")


def test_static_version_and_docs(check):
    props = read(os.path.join(ROOT, "gradle.properties"))
    version_match = re.search(r"^mod_version=(\d+\.\d+\.\d+)\s*$", props, re.M)
    version = version_match.group(1) if version_match else None
    changelog = read(CHANGELOG_PATH)
    readme = read(README_PATH)
    problems = []
    if version not in ("0.8.4", "0.9.0", "1.0.0", "1.1.0", "1.2.0", "1.3.0", "1.3.1", "1.3.2"):
        problems.append(f"mod_version={version}")
    if "## [0.8.4]" not in changelog or "## [0.8.3]" not in changelog or "## [0.8.2]" not in changelog:
        problems.append("CHANGELOG sin [0.8.4]/[0.8.3]/[0.8.2]")
    if "0.8.4" not in readme:
        problems.append("README sin 0.8.4")
    if not ("sin puerto" in readme.lower() and "brazo" in readme.lower()):
        problems.append("README sin la regla nueva (sin puerto no hay brazo hacia contenedor)")
    for name in ("COMPILAR.md", "CONTEXTO.md", "LINE PIPES - DISENO.md", "LINE PIPES - PRUEBA.md"):
        path = os.path.join(DOCS_DIR, name)
        if not os.path.isfile(path) or "0.8.4" not in read(path):
            problems.append(f"docs/{name} sin 0.8.4")
    compilar = read(os.path.join(DOCS_DIR, "COMPILAR.md"))
    if "test_v084.py" not in compilar:
        problems.append("COMPILAR.md no lista test_v084.py")
    if 'version="${version}"' not in read(MODS_TOML):
        problems.append("mods.toml no usa version=${version}")
    if version is None or f"LinePipes {version} listo" not in read(LINEPIPES):
        problems.append("log de carga no dice 0.8.4")
    check("Version y documentacion 0.8.4: mod_version, mods.toml, CHANGELOG [0.8.4], README y docs con la regla de puertos, log de carga y test_v084.py listado",
          not problems, "; ".join(problems))


# ---------------------------------------------------------------------------
# 2. Pruebas en servidor Forge
# ---------------------------------------------------------------------------

def test_no_port_no_connection(rc, check):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    rc.cmd(f"setblock {pos(PIPE1)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos((2, 100, 0))} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE1)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE1)} east out")
    time.sleep(0.25)
    off = block_is(rc, PIPE1, "line_pipe",
                   "west=false,east=false,north=false,south=false,up=false,down=false")
    no_ports = port_bytes(rc, PIPE1) == ["0b"] * 6
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.15)
    moved = run_cycles(rc, PIPE1, 8)
    source = count_items(rc, SRC)
    dest = count_items(rc, (2, 100, 0))
    ok = (off and no_ports and moved == 0
          and source == {"minecraft:iron_ingot": 4} and dest == {})
    check("Caso 1: tuberia junto a cofre sin puerto tiene CONNECTIONS=false en esa cara (sin brazo) y no transfiere ningun objeto",
          ok, f"conexiones_off={off} puertos={port_bytes(rc, PIPE1)} movidos={moved} origen={source} destino={dest}")


def test_legacy_world_arm_removed_on_chunk_load(rc, check):
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.3)
    rc.cmd(f"setblock {pos(FAR_CHEST)} minecraft:chest")
    rc.cmd(f"setblock {pos(FAR_PIPE)} linepipes:line_pipe")
    for face, value in (("west", "in"), ("east", "out"), ("north", "out"),
                        ("south", "out"), ("up", "out"), ("down", "out")):
        rc.cmd(f"linepipes arrow {pos(FAR_PIPE)} {face} {value}")
    rc.cmd(f"linepipes port {pos(FAR_PIPE)} west install")
    time.sleep(0.35)
    before = block_is(rc, FAR_PIPE, "line_pipe", "west=true")
    # Simula un mundo 0.8.3: el blockstate guarda west=true pero el BlockEntity ya no tiene puerto.
    rc.cmd(f"data merge block {pos(FAR_PIPE)} {{Ports:[0b,0b,0b,0b,0b,0b]}}")
    time.sleep(0.2)
    rc.cmd("save-all flush")
    time.sleep(0.5)
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    time.sleep(2.3)
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(1.1)
    still_pipe = block_is(rc, FAR_PIPE, "line_pipe")
    removed_arm = block_is(rc, FAR_PIPE, "line_pipe", "west=false")
    arrows = block_is(rc, FAR_PIPE, "line_pipe",
                      "west_arrow=in,east_arrow=out,north_arrow=out,south_arrow=out,"
                      "up_arrow=out,down_arrow=out")
    no_ports = port_bytes(rc, FAR_PIPE) == ["0b"] * 6
    chest_kept = command_ok(rc, f"execute if block {pos(FAR_CHEST)} minecraft:chest")
    ok = before and still_pipe and removed_arm and arrows and no_ports and chest_kept
    check("Mundos 0.8.3: al cargar el chunk, la tuberia guardada junto a un cofre sin puerto pierde el brazo (west=false) sin romperse y conserva sus flechas",
          ok, f"antes={before} tuberia={still_pipe} brazo_quitado={removed_arm} flechas={arrows} "
              f"puertos={port_bytes(rc, FAR_PIPE)} cofre={chest_kept}")
    rc.cmd(f"setblock {pos(FAR_PIPE)} minecraft:air")
    rc.cmd(f"setblock {pos(FAR_CHEST)} minecraft:air")
    rc.cmd(f"forceload remove {FAR_CHUNK}")


def test_install_port_item_and_command(rc, bot, check):
    setup_chain(rc)
    initial = (block_is(rc, PIPE1, "line_pipe", "west=false,east=true")
               and block_is(rc, PIPE2, "line_pipe", "west=true,east=false"))
    bot_reset(rc, bot, x=2.5, z=2.5)
    give_bot(rc, "linepipes:port", 1, 8)
    time.sleep(0.2)
    bot.cmd("HAND 8")
    use = bot.cmd(f"USE {pos(PIPE1)} {WEST}")
    time.sleep(0.4)
    bot.cmd("CLOSE")
    inventory = player_items(rc)
    item_ok = (use.get("ok")
               and port_bytes(rc, PIPE1)[WEST] == "1b"
               and block_is(rc, PIPE1, "line_pipe", "west=true,east=true")
               and inventory.get("linepipes:port", 0) == 0)
    reply = rc.cmd(f"linepipes port {pos(PIPE2)} east install")
    time.sleep(0.35)
    cmd_ok = (port_bytes(rc, PIPE2)[EAST] == "1b"
              and block_is(rc, PIPE2, "line_pipe", "west=true,east=true")
              and "instalado" in reply.lower())
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.15)
    moved = run_cycles(rc, PIPE1, 8)
    source = count_items(rc, SRC)
    dest = count_items(rc, DST)
    arrows_kept = (block_is(rc, PIPE1, "line_pipe", CHAIN_ARROWS)
                   and block_is(rc, PIPE2, "line_pipe", CHAIN_ARROWS))
    ok = (initial and item_ok and cmd_ok and arrows_kept
          and moved >= 1 and source == {} and dest == {"minecraft:iron_ingot": 4})
    check("Caso 2: instalar puerto con el item (clic derecho sobre la tuberia) y con el comando pone CONNECTIONS=true y transfiere los 4 objetos",
          ok, f"inicial={initial} item={item_ok} (inv={inventory},use={use}) cmd={cmd_ok} "
              f"flechas={arrows_kept} movidos={moved} origen={source} destino={dest}")


def test_uninstall_port_stops_connection(rc, bot, check):
    setup_chain(rc, ports=True)
    connected = (block_is(rc, PIPE1, "line_pipe", "west=true,east=true")
                 and block_is(rc, PIPE2, "line_pipe", "west=true,east=true"))
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.15)
    moved_before = run_cycles(rc, PIPE1, 6)
    dest_before = count_items(rc, DST)
    bot_reset(rc, bot, x=2.5, z=2.5)
    give_wrench(rc, bot)
    removed = bot.cmd(f"REMOVE {pos(PIPE1)} {WEST}")
    time.sleep(0.4)
    inventory = player_items(rc)
    after = (removed.get("ok")
             and port_bytes(rc, PIPE1)[WEST] == "0b"
             and block_is(rc, PIPE1, "line_pipe", "west=false,east=true")
             and inventory.get("linepipes:port") == 1
             and inventory.get("linepipes:pipe_wrench") == 1)
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.15)
    moved_after = run_cycles(rc, PIPE1, 8)
    source_after = count_items(rc, SRC)
    dest_after = count_items(rc, DST)
    ok = (connected and moved_before >= 1 and dest_before == {"minecraft:iron_ingot": 4}
          and after and moved_after == 0
          and source_after == {"minecraft:iron_ingot": 4}
          and dest_after == dest_before)
    check("Caso 3: quitar el puerto con Shift + llave deja west=false, devuelve el puerto al jugador y la tuberia deja de transferir",
          ok, f"conectado={connected} antes=({moved_before},{dest_before}) despues={after} "
              f"movidos_tras_quitar={moved_after} origen={source_after} destino={dest_after} inv={inventory}")


def test_pipe_to_pipe_and_manual_disconnect(rc, bot, check):
    setup_chain(rc, ports=True)
    linked = (block_is(rc, PIPE1, "line_pipe", "west=true,east=true")
              and block_is(rc, PIPE2, "line_pipe", "west=true,east=true"))
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.15)
    moved1 = run_cycles(rc, PIPE1, 8)
    dest1 = count_items(rc, DST)
    bot_reset(rc, bot, x=2.5, z=2.5)
    give_wrench(rc, bot)
    bot.cmd(f"REMOVE {pos(PIPE1)} {EAST}")
    time.sleep(0.4)
    bytes_a = disconnected_bytes(rc, PIPE1)
    bytes_b = disconnected_bytes(rc, PIPE2)
    cut = (bytes_a == [0, 0, 0, 0, 0, 1] and bytes_b == [0, 0, 0, 0, 1, 0]
           and block_is(rc, PIPE1, "line_pipe", "east=false,west=true")
           and block_is(rc, PIPE2, "line_pipe", "west=false,east=true"))
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.15)
    moved_off = run_cycles(rc, PIPE1, 6)
    source_off = count_items(rc, SRC)
    dest_off = count_items(rc, DST)
    bot.cmd(f"REMOVE {pos(PIPE1)} {EAST}")
    time.sleep(0.4)
    bytes_a2 = disconnected_bytes(rc, PIPE1)
    bytes_b2 = disconnected_bytes(rc, PIPE2)
    back = (bytes_a2 == ZERO_BYTES and bytes_b2 == ZERO_BYTES
            and block_is(rc, PIPE1, "line_pipe", "east=true")
            and block_is(rc, PIPE2, "line_pipe", "west=true"))
    moved2 = run_cycles(rc, PIPE1, 8)
    source_end = count_items(rc, SRC)
    dest_end = count_items(rc, DST)
    ok = (linked and moved1 >= 1 and dest1 == {"minecraft:iron_ingot": 4}
          and cut and moved_off == 0
          and source_off == {"minecraft:iron_ingot": 4} and dest_off == dest1
          and back and moved2 >= 1
          and source_end == {} and dest_end == {"minecraft:iron_ingot": 8})
    check("Caso 4: tuberias del mismo tier siguen conectando; Shift + llave desconecta y reconecta la union entre tuberias (sin flujo mientras tanto)",
          ok, f"unidas={linked} ida=({moved1},{dest1}) corte={cut}/{bytes_a}/{bytes_b} "
              f"apagado=({moved_off},{source_off},{dest_off}) vuelta={back}/{bytes_a2}/{bytes_b2} "
              f"final=({moved2},{source_end},{dest_end})")


def test_placement_against_chest_keeps_in(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    bot_reset(rc, bot, x=3.5, z=2.5)
    give_bot(rc, "linepipes:line_pipe", 1, 8)
    time.sleep(0.2)
    bot.cmd("HAND 8")
    bot.cmd(f"REMOVE {pos(SRC)} {EAST}")
    time.sleep(0.35)
    placed = block_is(rc, PIPE1, "line_pipe")
    hidden = block_is(rc, PIPE1, "line_pipe",
                      "west=false,east=false,north=false,south=false,up=false,down=false")
    arrows = block_is(rc, PIPE1, "line_pipe", CHAIN_ARROWS)
    rc.cmd(f"linepipes port {pos(PIPE1)} west install")
    time.sleep(0.35)
    shown = (block_is(rc, PIPE1, "line_pipe", "west=true,east=false")
             and arrows and block_is(rc, PIPE1, "line_pipe", CHAIN_ARROWS)
             and port_bytes(rc, PIPE1)[WEST] == "1b")
    ok = placed and hidden and arrows and shown
    check("Caso 5: colocar la primera tuberia contra un cofre la deja sin brazo (west=false) con west_arrow=in; al instalar el puerto aparece el brazo (west=true) sin girar flechas",
          ok, f"puesta={placed} brazo_oculto={hidden} flechas_in={arrows} brazo_tras_puerto={shown}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_rule(check)
    test_static_version_and_docs(check)

    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        if bot_available():
            bot = PortBot()
            try:
                test_no_port_no_connection(rc, check)
                test_legacy_world_arm_removed_on_chunk_load(rc, check)
                test_install_port_item_and_command(rc, bot, check)
                test_uninstall_port_stops_connection(rc, bot, check)
                test_pipe_to_pipe_and_manual_disconnect(rc, bot, check)
                test_placement_against_chest_keeps_in(rc, bot, check)
            finally:
                bot.close()
        else:
            for name in (
                "Caso 1: tuberia junto a cofre sin puerto tiene CONNECTIONS=false en esa cara (sin brazo) y no transfiere ningun objeto",
                "Mundos 0.8.3: al cargar el chunk, la tuberia guardada junto a un cofre sin puerto pierde el brazo (west=false) sin romperse y conserva sus flechas",
                "Caso 2: instalar puerto con el item (clic derecho sobre la tuberia) y con el comando pone CONNECTIONS=true y transfiere los 4 objetos",
                "Caso 3: quitar el puerto con Shift + llave deja west=false, devuelve el puerto al jugador y la tuberia deja de transferir",
                "Caso 4: tuberias del mismo tier siguen conectando; Shift + llave desconecta y reconecta la union entre tuberias (sin flujo mientras tanto)",
                "Caso 5: colocar la primera tuberia contra un cofre la deja sin brazo (west=false) con west_arrow=in; al instalar el puerto aparece el brazo (west=true) sin girar flechas",
            ):
                check(name, None, "OMITIDA: falta node o tools/bot/node_modules/mineflayer")
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN v0.8.4 ===")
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
