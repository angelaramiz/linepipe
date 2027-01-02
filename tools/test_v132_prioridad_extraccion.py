"""LinePipes 1.3.2: prioridad configurable en los puertos de EXTRACCION.

Cubre:
- Contrato estatico: prioridad de extraccion por cara (NBT ExtractPriorities,
  separada de Priorities), GUI de Extraccion con botones -/+ (0..99), comando
  /linepipes priority ... extract, Jade de puerto y arbitraje por prioridad en
  PipeTransit sin tocar la contabilidad unica de promesas.
- (a) Dos barriles con carbon al mismo horno: el de prioridad 5 se vacia
  primero y el de 0 solo entra cuando el de 5 se acaba.
- (b) Con el extractor de alta prioridad apagado por redstone, sin item o con
  filtro que no lo deja salir, el de baja prioridad surte sin huecos.
- (c) Tres extractores y dos destinos con prioridades cruzadas (extraccion e
  insercion + filtros): sin sobre-envio y con conservacion exacta.
- (d) Empate entre dos extractores: alternan de forma estable (round-robin).
- (e) Guardar/recargar conserva ambas prioridades; NBT 1.3.1 sin
  ExtractPriorities migra a prioridad de extraccion 0.
- GUI real con bot mineflayer y Jade (/linepipes jade) de la vista Extraccion.
"""

import json
import os
import re
import struct
import sys
import time
import zipfile
import zlib

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items  # noqa: E402
from test_v050 import (PortBot, bot_available, bot_reset, clean, int_array, pos,  # noqa: E402
                       setup_single_port)

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
LANG_DIR = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "lang")
CHANGELOG_PATH = os.path.join(ROOT, "CHANGELOG.md")
README_PATH = os.path.join(ROOT, "README.md")
DOCS_DIR = os.path.join(ROOT, "docs")
FAR_PIPE = (3204, 100, 3204)
FAR_BARREL = (3203, 100, 3204)
FAR_CHUNK = "3200 3200"
SERVER_DIR = os.environ.get("LINEPIPES_SERVER_DIR", "/var/tmp/opencode/lp132-server")


# --- Lector/escritor NBT minimo para simular un guardado 1.3.1 real ----------

def _nbt_str(buf, pos):
    length = int.from_bytes(buf[pos:pos + 2], "big")
    pos += 2
    return buf[pos:pos + length].decode("utf-8"), pos + length


def _nbt_write_str(text):
    raw = text.encode("utf-8")
    return len(raw).to_bytes(2, "big") + raw


def _nbt_read_payload(buf, pos, tag_type):
    if tag_type == 1:
        return struct.unpack_from(">b", buf, pos)[0], pos + 1
    if tag_type == 2:
        return struct.unpack_from(">h", buf, pos)[0], pos + 2
    if tag_type == 3:
        return struct.unpack_from(">i", buf, pos)[0], pos + 4
    if tag_type == 4:
        return struct.unpack_from(">q", buf, pos)[0], pos + 8
    if tag_type == 5:
        return struct.unpack_from(">f", buf, pos)[0], pos + 4
    if tag_type == 6:
        return struct.unpack_from(">d", buf, pos)[0], pos + 8
    if tag_type == 7:
        length = struct.unpack_from(">i", buf, pos)[0]
        pos += 4
        return bytes(buf[pos:pos + length]), pos + length
    if tag_type == 8:
        return _nbt_str(buf, pos)
    if tag_type == 9:
        elem_type = buf[pos]
        pos += 1
        length = struct.unpack_from(">i", buf, pos)[0]
        pos += 4
        values = []
        for _ in range(length):
            value, pos = _nbt_read_payload(buf, pos, elem_type)
            values.append(value)
        return (elem_type, values), pos
    if tag_type == 10:
        entries = []
        while True:
            child_type = buf[pos]
            pos += 1
            if child_type == 0:
                break
            name, pos = _nbt_str(buf, pos)
            value, pos = _nbt_read_payload(buf, pos, child_type)
            entries.append((name, child_type, value))
        return entries, pos
    if tag_type == 11:
        length = struct.unpack_from(">i", buf, pos)[0]
        pos += 4
        values = list(struct.unpack_from(f">{length}i", buf, pos))
        return values, pos + length * 4
    if tag_type == 12:
        length = struct.unpack_from(">i", buf, pos)[0]
        pos += 4
        values = list(struct.unpack_from(f">{length}q", buf, pos))
        return values, pos + length * 8
    raise ValueError(f"tipo NBT desconocido: {tag_type}")


def _nbt_write_payload(tag_type, value):
    if tag_type == 1:
        return struct.pack(">b", value)
    if tag_type == 2:
        return struct.pack(">h", value)
    if tag_type == 3:
        return struct.pack(">i", value)
    if tag_type == 4:
        return struct.pack(">q", value)
    if tag_type == 5:
        return struct.pack(">f", value)
    if tag_type == 6:
        return struct.pack(">d", value)
    if tag_type == 7:
        return struct.pack(">i", len(value)) + value
    if tag_type == 8:
        return _nbt_write_str(value)
    if tag_type == 9:
        elem_type, values = value
        out = bytes([elem_type]) + struct.pack(">i", len(values))
        for item in values:
            out += _nbt_write_payload(elem_type, item)
        return out
    if tag_type == 10:
        out = bytearray()
        for name, child_type, child_value in value:
            out.append(child_type)
            out += _nbt_write_str(name)
            out += _nbt_write_payload(child_type, child_value)
        out.append(0)
        return bytes(out)
    if tag_type == 11:
        return struct.pack(f">i{len(value)}i", len(value), *value)
    if tag_type == 12:
        return struct.pack(f">i{len(value)}q", len(value), *value)
    raise ValueError(f"tipo NBT desconocido: {tag_type}")


def strip_extract_priorities_from_region(block_pos):
    """Quita ExtractPriorities del BlockEntity en el .mca (simula guardado 1.3.1)."""
    cx, cz = block_pos[0] >> 4, block_pos[2] >> 4
    rx, rz = cx >> 5, cz >> 5
    path = os.path.join(SERVER_DIR, "world", "region", f"r.{rx}.{rz}.mca")
    if not os.path.isfile(path):
        return False, f"no existe {path}"
    data = bytearray(open(path, "rb").read())
    index = ((cx & 31) + (cz & 31) * 32) * 4
    location = int.from_bytes(data[index:index + 4], "big")
    offset, sectors = location >> 8, location & 0xFF
    if offset == 0 or sectors == 0:
        return False, "chunk sin datos en region"
    start = offset * 4096
    length = struct.unpack_from(">I", data, start)[0]
    compression = data[start + 4]
    if compression & 0x80:
        return False, "chunk externo no soportado"
    payload = bytes(data[start + 5:start + 4 + length])
    if compression == 1:
        raw = zlib.decompress(payload, 16 + zlib.MAX_WBITS)
    elif compression == 2:
        raw = zlib.decompress(payload)
    elif compression == 3:
        raw = payload
    else:
        return False, f"compresion {compression}"
    root_type = raw[0]
    if root_type != 10:
        return False, "raiz no compound"
    pos = 1
    _, pos = _nbt_str(raw, pos)
    root, _ = _nbt_read_payload(raw, pos, 10)
    removed = False
    for name, tag_type, value in root:
        if name != "block_entities" or tag_type != 9 or value[0] != 10:
            continue
        for entry in value[1]:
            fields = {field_name: (field_type, field_value)
                      for field_name, field_type, field_value in entry}
            if all(key in fields and fields[key][1] == block_pos[i]
                   for i, key in enumerate(("x", "y", "z"))):
                before = len(entry)
                entry[:] = [field for field in entry if field[0] != "ExtractPriorities"]
                if len(entry) != before:
                    removed = True
    if not removed:
        return False, "BlockEntity sin ExtractPriorities en disco"
    new_raw = bytes([10]) + _nbt_write_str("") + _nbt_write_payload(10, root)
    new_payload = zlib.compress(new_raw)
    if len(new_payload) + 1 > sectors * 4096 - 4:
        return False, "chunk editado no cabe en sectores"
    struct.pack_into(">I", data, start, len(new_payload) + 1)
    data[start + 4] = 2
    region_end = start + sectors * 4096
    data[start + 5:start + 5 + len(new_payload)] = new_payload
    data[start + 5 + len(new_payload):region_end] = b"\x00" * (
        region_end - (start + 5 + len(new_payload)))
    struct.pack_into(">I", data, 4096 + ((cx & 31) + (cz & 31) * 32) * 4,
                     int(time.time()))
    with open(path, "wb") as handle:
        handle.write(data)
    return True, "ok"

DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)


def read(name):
    path = name if os.path.isabs(name) else os.path.join(JAVA_DIR, name)
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def count_item(rc, p, item):
    return count_items(rc, p).get(item, 0)


def pump(rc, origin, predicate=lambda: False, tries=12, delay=0.03):
    moved = []
    for _ in range(tries):
        body = rc.cmd(f"linepipes run {pos(origin)}")
        match = re.search(r"(\d+) items", body)
        moved.append(int(match.group(1)) if match else 0)
        if predicate():
            break
        time.sleep(delay)
    return moved


def setup_two_source_chain(rc, pipe_block="linepipes:netherite_line_pipe", port_tier="netherite"):
    """Horno (0,100,0) <- S(1,100,0) <- H(2,100,0) <- L(3,100,0), barriles al norte."""
    clean(rc)
    rc.cmd("forceload add -2 -2 8 8")
    blocks = {
        (0, 100, 0): "minecraft:furnace",
        (1, 100, 0): pipe_block,
        (2, 100, 0): pipe_block,
        (3, 100, 0): pipe_block,
        (2, 100, -1): "minecraft:barrel",
        (3, 100, -1): "minecraft:barrel",
    }
    for p, block in blocks.items():
        rc.cmd(f"setblock {pos(p)} {block}")
    for cmd in (
        "linepipes arrow 1 100 0 west out", "linepipes arrow 1 100 0 east in",
        "linepipes arrow 2 100 0 west out", "linepipes arrow 2 100 0 east in",
        "linepipes arrow 2 100 0 north in",
        "linepipes arrow 3 100 0 west out", "linepipes arrow 3 100 0 north in",
        f"linepipes port 1 100 0 west install {port_tier}",
        f"linepipes port 2 100 0 north install {port_tier}",
        f"linepipes port 3 100 0 north install {port_tier}",
    ):
        rc.cmd(cmd)


def clear_source_filters(rc):
    for p in ((2, 100, 0), (3, 100, 0)):
        rc.cmd(f"linepipes port {pos(p)} north extract clear")
        rc.cmd(f"linepipes port {pos(p)} north extract blacklist")
        rc.cmd(f"linepipes port {pos(p)} north extract meta off")


def static_checks(check):
    problems = []
    entity = read("PipeBlockEntity.java")
    for needle in ("extractPriorities = new int[6]", "extractionPriority(Direction direction)",
                   "setExtractionPriority(Direction direction", 'tag.putIntArray("ExtractPriorities"',
                   'tag.contains("ExtractPriorities", Tag.TAG_INT_ARRAY)',
                   "java.util.Arrays.fill(extractPriorities, 0)",
                   "Math.max(0, Math.min(99, priority))"):
        if needle not in entity:
            problems.append(f"PipeBlockEntity sin {needle}")
    menu = read("PortMenu.java")
    for needle in ("DATA_EXTRACT_PRIORITY = 10", "DATA_COUNT = 11",
                   "data.set(DATA_EXTRACT_PRIORITY, pipe.extractionPriority(face))",
                   "public int extractionPriority()", "pipe.setExtractionPriority(face",
                   "BUTTON_PRIORITY_MINUS", "BUTTON_PRIORITY_PLUS"):
        if needle not in menu:
            problems.append(f"PortMenu sin {needle}")
    insert_only = menu[menu.find("private static boolean isInsertOnlyControl"):]
    insert_only = insert_only[:insert_only.find("}")]
    if "BUTTON_PRIORITY_MINUS" in insert_only or "BUTTON_PRIORITY_PLUS" in insert_only:
        problems.append("PortMenu sigue rechazando prioridad en extraccion")
    screen = read("PortScreen.java")
    for needle in ("b -> press(PortMenu.BUTTON_PRIORITY_MINUS)",
                   "b -> press(PortMenu.BUTTON_PRIORITY_PLUS)",
                   "menu.extractionPriority()", "menu.priority()",
                   "linepipes.port.priority", "if (!extracting)"):
        if needle not in screen:
            problems.append(f"PortScreen sin {needle}")
    if screen.count("addRenderableWidget(Button.builder(minus, b -> press(PortMenu.BUTTON_PRIORITY_MINUS))") != 1:
        problems.append("PortScreen no tiene un unico boton de prioridad para ambas vistas")
    command = read("LinePipesCommand.java")
    for needle in ('Commands.literal("extract")', "setPriority(context, true)",
                   "be.setExtractionPriority(direction, value)",
                   "Prioridad de \" + kind + \" de "):
        if needle not in command:
            problems.append(f"LinePipesCommand sin {needle}")
    transit = read("PipeTransit.java")
    for needle in ("higherPrioritySources", "applyHigherPriorityClaims",
                   "otherPriority <= priority", "redstoneDisabled(level, pos, face)",
                   "pipe.extractionPriority(face)", "promisableSpace(sink.handler(), stack, local, key, null)",
                   "stack.copyWithCount(claim)"):
        if needle not in transit:
            problems.append(f"PipeTransit sin {needle}")
    network = read("LineNetwork.java")
    if "port.owner.extractionPriority(port.face)" not in network:
        problems.append("LineNetwork info sin prioridad de extraccion")
    display = read("PipeDisplayData.java")
    for needle in ("PORT_EXTRACT_PRIORITY", "PORT_PRIORITY",
                   "data.putInt(PORT_EXTRACT_PRIORITY, pipe.extractionPriority(face))",
                   "linepipes.jade.port.extract_priority", "linepipes.jade.port.priority"):
        if needle not in display:
            problems.append(f"PipeDisplayData sin {needle}")
    langs = {name: json.loads(open(os.path.join(LANG_DIR, name + ".json"),
                                   encoding="utf-8").read())
             for name in ("en_us", "es_es", "es_mx")}
    for key in ("linepipes.jade.port.priority", "linepipes.jade.port.extract_priority"):
        for lang, data in langs.items():
            if not str(data.get(key, "")).strip():
                problems.append(f"{lang}: falta {key}")
        if langs["es_es"].get(key) != langs["es_mx"].get(key):
            problems.append(f"es_mx != es_es en {key}")
        if langs["es_es"].get(key) == langs["en_us"].get(key):
            problems.append(f"es_es sin traducir {key}")
    props = open(os.path.join(ROOT, "gradle.properties"), encoding="utf-8").read()
    if "mod_version=1.3.2" not in props:
        problems.append("gradle.properties sin mod_version=1.3.2")
    lp = read("LinePipes.java")
    if "LinePipes 1.3.2 listo" not in lp:
        problems.append("LinePipes sin log 1.3.2")
    changelog = open(CHANGELOG_PATH, encoding="utf-8").read()
    if "## [1.3.2]" not in changelog:
        problems.append("CHANGELOG sin [1.3.2]")
    for name in (README_PATH, os.path.join(DOCS_DIR, "COMPILAR.md"),
                 os.path.join(DOCS_DIR, "CONTEXTO.md"),
                 os.path.join(DOCS_DIR, "LINE PIPES - DISENO.md"),
                 os.path.join(DOCS_DIR, "LINE PIPES - PRUEBA.md")):
        if "1.3.2" not in open(name, encoding="utf-8").read():
            problems.append(f"{os.path.basename(name)} sin 1.3.2")
    jar_path = os.path.join(ROOT, "build", "libs", "linepipes-1.3.2.jar")
    jar_ok = os.path.isfile(jar_path)
    if jar_ok:
        with zipfile.ZipFile(jar_path) as archive:
            names = archive.namelist()
            manifest = archive.read("META-INF/MANIFEST.MF").decode("utf-8", errors="replace")
            if "com/connie/linepipes/PipeTransit.class" not in names:
                problems.append("jar sin PipeTransit.class")
            if "Implementation-Version: 1.3.2" not in manifest:
                problems.append("manifest sin Implementation-Version 1.3.2")
    check("1.3.2 estatico: prioridad de extraccion por cara (NBT ExtractPriorities, GUI extraccion, comando extract, Jade, arbitraje por prioridad y apagado redstone), migracion 0, version 1.3.2, docs/CHANGELOG/jar",
          not problems and jar_ok, "; ".join(problems[:12]) + ("" if jar_ok else " falta jar 1.3.2"))


def test_a_prioridad_alta_vacia_primero(rc, check):
    setup_two_source_chain(rc)
    rc.cmd("linepipes priority extract 2 100 0 north 5")
    rc.cmd("linepipes priority extract 3 100 0 north 0")
    rc.cmd("item replace block 2 100 -1 container.0 with minecraft:coal 64")
    rc.cmd("item replace block 3 100 -1 container.0 with minecraft:coal 64")
    time.sleep(0.2)
    samples = []
    max_furnace = 0
    for _ in range(10):
        before = (count_item(rc, (2, 100, -1), "minecraft:coal"),
                  count_item(rc, (3, 100, -1), "minecraft:coal"))
        pump(rc, (1, 100, 0), tries=1)
        after = (count_item(rc, (2, 100, -1), "minecraft:coal"),
                 count_item(rc, (3, 100, -1), "minecraft:coal"))
        furnace = count_item(rc, (0, 100, 0), "minecraft:coal")
        max_furnace = max(max_furnace, furnace)
        samples.append((before, after, furnace))
        if furnace >= 64:
            break
    high_drained_first = (count_item(rc, (2, 100, -1), "minecraft:coal") == 0
                          and count_item(rc, (3, 100, -1), "minecraft:coal") == 64
                          and count_item(rc, (0, 100, 0), "minecraft:coal") == 64)
    low_waited = all(after[1] == 64 for _, after, _ in samples)
    no_oversend = max_furnace <= 64
    first_conserved = (count_item(rc, (2, 100, -1), "minecraft:coal")
                       + count_item(rc, (3, 100, -1), "minecraft:coal")
                       + count_item(rc, (0, 100, 0), "minecraft:coal") == 128)
    # Vaciar el horno: ahora debe entrar el carbon del barril de prioridad 0.
    rc.cmd("item replace block 0 100 0 container.1 with minecraft:air")
    time.sleep(0.1)
    pump(rc, (1, 100, 0),
         lambda: count_item(rc, (3, 100, -1), "minecraft:coal") == 0, tries=10)
    low_after = count_item(rc, (3, 100, -1), "minecraft:coal")
    furnace_after = count_item(rc, (0, 100, 0), "minecraft:coal")
    high_after = count_item(rc, (2, 100, -1), "minecraft:coal")
    second_conserved = high_after + low_after + furnace_after == 64
    ok = high_drained_first and low_waited and no_oversend and low_after == 0 \
        and furnace_after == 64 and first_conserved and second_conserved
    check("1.3.2-a dos barriles de carbon al mismo horno: el de prioridad extraccion 5 se vacia primero; el de 0 permanece intacto hasta que el de 5 se acaba; nunca mas de 64 en el horno y conservacion exacta (128 y luego 64 restantes)",
          ok, f"primero={high_drained_first} espero={low_waited} tope={no_oversend} "
              f"conserva={first_conserved}/{second_conserved} "
              f"final=(H={high_after},L={low_after},horno={furnace_after}) muestras={samples[:4]}")


def test_b_apagado_redstone_sin_item_o_filtro(rc, check):
    # B1: alta prioridad apagada por redstone (senal vanilla sobre el tubo H).
    setup_two_source_chain(rc)
    rc.cmd("linepipes priority extract 2 100 0 north 5")
    rc.cmd("linepipes priority extract 3 100 0 north 0")
    rc.cmd("setblock 2 101 0 minecraft:redstone_block")
    rc.cmd("item replace block 2 100 -1 container.0 with minecraft:coal 64")
    rc.cmd("item replace block 3 100 -1 container.0 with minecraft:coal 64")
    time.sleep(0.2)
    moved = pump(rc, (1, 100, 0),
                 lambda: count_item(rc, (0, 100, 0), "minecraft:coal") == 64, tries=8)
    redstone_ok = (count_item(rc, (2, 100, -1), "minecraft:coal") == 64
                   and count_item(rc, (3, 100, -1), "minecraft:coal") == 0
                   and count_item(rc, (0, 100, 0), "minecraft:coal") == 64
                   and all(m > 0 for m in moved[:2]))
    # B2: alta prioridad sin el item (barril vacio), baja prioridad surte sin huecos.
    setup_two_source_chain(rc)
    rc.cmd("linepipes priority extract 2 100 0 north 5")
    rc.cmd("linepipes priority extract 3 100 0 north 0")
    rc.cmd("item replace block 3 100 -1 container.0 with minecraft:coal 64")
    time.sleep(0.2)
    moved2 = pump(rc, (1, 100, 0),
                  lambda: count_item(rc, (0, 100, 0), "minecraft:coal") == 64, tries=8)
    no_item_ok = (count_item(rc, (2, 100, -1), "minecraft:coal") == 0
                  and count_item(rc, (3, 100, -1), "minecraft:coal") == 0
                  and count_item(rc, (0, 100, 0), "minecraft:coal") == 64
                  and moved2[:2] == [32, 32])
    # B3: filtro del extractor de alta prioridad no deja salir el carbon.
    setup_two_source_chain(rc)
    rc.cmd("linepipes priority extract 2 100 0 north 5")
    rc.cmd("linepipes priority extract 3 100 0 north 0")
    rc.cmd("linepipes port 2 100 0 north extract whitelist")
    rc.cmd("linepipes port 2 100 0 north extract add minecraft:stick")
    rc.cmd("item replace block 2 100 -1 container.0 with minecraft:coal 64")
    rc.cmd("item replace block 3 100 -1 container.0 with minecraft:coal 64")
    time.sleep(0.2)
    pump(rc, (1, 100, 0),
         lambda: count_item(rc, (0, 100, 0), "minecraft:coal") == 64, tries=8)
    filter_ok = (count_item(rc, (2, 100, -1), "minecraft:coal") == 64
                 and count_item(rc, (3, 100, -1), "minecraft:coal") == 0
                 and count_item(rc, (0, 100, 0), "minecraft:coal") == 64)
    ok = redstone_ok and no_item_ok and filter_ok
    check("1.3.2-b con el extractor de prioridad 5 apagado por redstone, sin carbon o con filtro que no lo deja salir, el de prioridad 0 surte sin huecos (32+32 hasta llenar 64) y el de alta prioridad no entrega nada",
          ok, f"redstone={redstone_ok} mov={moved} sinItem={no_item_ok} mov2={moved2} filtro={filter_ok}")


def test_c_tres_extractores_dos_destinos_cruzados(rc, check):
    clean(rc)
    rc.cmd("forceload add -2 -2 8 8")
    center = (0, 100, 0)
    d1, d2 = (-1, 100, 0), (0, 101, 0)
    e1, e2, e3 = (0, 100, -1), (0, 100, 1), (1, 100, 0)
    rc.cmd(f"setblock {pos(center)} linepipes:netherite_line_pipe")
    for p in (d1, d2, e1, e2, e3):
        rc.cmd(f"setblock {pos(p)} minecraft:barrel")
    for cmd in (
        f"linepipes arrow {pos(center)} west out", f"linepipes arrow {pos(center)} up out",
        f"linepipes arrow {pos(center)} north in", f"linepipes arrow {pos(center)} south in",
        f"linepipes arrow {pos(center)} east in",
        f"linepipes port {pos(center)} west install netherite",
        f"linepipes port {pos(center)} up install netherite",
        f"linepipes port {pos(center)} north install netherite",
        f"linepipes port {pos(center)} south install netherite",
        f"linepipes port {pos(center)} east install netherite",
        # Destino oeste: prioridad de insercion 5, solo carbon.
        f"linepipes port {pos(center)} west insert whitelist",
        f"linepipes port {pos(center)} west insert add minecraft:coal",
        f"linepipes priority {pos(center)} west 5",
        # Destino arriba: prioridad de insercion 0, solo hierro.
        f"linepipes port {pos(center)} up insert whitelist",
        f"linepipes port {pos(center)} up insert add minecraft:iron_ingot",
        f"linepipes priority {pos(center)} up 0",
        # Prioridades de extraccion cruzadas: E1(iron)=5, E2(coal)=3, E3(iron)=0.
        f"linepipes priority extract {pos(center)} north 5",
        f"linepipes priority extract {pos(center)} south 3",
        f"linepipes priority extract {pos(center)} east 0",
    ):
        rc.cmd(cmd)
    # Un solo slot libre de 64 en cada barril destino (26 slots con piedra).
    for p in (d1, d2):
        for slot in range(26):
            rc.cmd(f"item replace block {pos(p)} container.{slot} with minecraft:cobblestone 64")
    rc.cmd(f"item replace block {pos(e1)} container.0 with minecraft:iron_ingot 64")
    rc.cmd(f"item replace block {pos(e2)} container.0 with minecraft:coal 64")
    rc.cmd(f"item replace block {pos(e3)} container.0 with minecraft:iron_ingot 64")
    time.sleep(0.2)
    samples = []
    over = False
    for _ in range(8):
        pump(rc, center, tries=1)
        values = (
            count_item(rc, e1, "minecraft:iron_ingot"),
            count_item(rc, e2, "minecraft:coal"),
            count_item(rc, e3, "minecraft:iron_ingot"),
            count_item(rc, d1, "minecraft:coal"),
            count_item(rc, d1, "minecraft:iron_ingot"),
            count_item(rc, d2, "minecraft:iron_ingot"),
            count_item(rc, d2, "minecraft:coal"),
        )
        samples.append(values)
        if values[3] > 64 or values[5] > 64 or values[4] > 0 or values[6] > 0:
            over = True
        time.sleep(0.03)
    final = samples[-1]
    conservation = (final[0] + final[2] + final[5] == 128
                    and final[1] + final[3] == 64
                    and sum(final) == 192)
    first_ok = (final[0] == 0 and final[1] == 0 and final[2] == 64
                and final[3] == 64 and final[4] == 0 and final[5] == 64 and final[6] == 0
                and not over)
    # El hueco del destino de hierro se libera: el extractor de prioridad 0
    # (E3) entra cuando el de prioridad 5 (E1) ya no tiene hierro.
    rc.cmd(f"item replace block {pos(d2)} container.26 with minecraft:air")
    time.sleep(0.1)
    pump(rc, center,
         lambda: count_item(rc, e3, "minecraft:iron_ingot") == 0, tries=6)
    after = (
        count_item(rc, e1, "minecraft:iron_ingot"),
        count_item(rc, e3, "minecraft:iron_ingot"),
        count_item(rc, d1, "minecraft:coal"),
        count_item(rc, d2, "minecraft:iron_ingot"),
        count_item(rc, d1, "minecraft:iron_ingot"),
        count_item(rc, d2, "minecraft:coal"),
    )
    second_ok = (after[0] == 0 and after[1] == 0 and after[2] == 64
                 and after[3] == 64 and after[4] == 0 and after[5] == 0)
    check("1.3.2-c tres extractores y dos destinos con prioridades cruzadas (extraccion 5/3/0 e insercion 5/0 con filtros): E1(5) y E2(3) llenan primero, E3(0) espera y luego ocupa el hueco liberado; sin sobre-envio y conservacion exacta 128 hierro + 64 carbon",
          conservation and first_ok and second_ok,
          f"conservacion={conservation} primero={first_ok} segundo={second_ok} "
          f"sobre={over} final={final} despues={after}")


def test_d_empate_alterna(rc, check):
    setup_two_source_chain(rc, pipe_block="linepipes:line_pipe", port_tier="copper")
    rc.cmd("setblock 0 100 0 minecraft:barrel")
    rc.cmd("linepipes priority extract 2 100 0 north 5")
    rc.cmd("linepipes priority extract 3 100 0 north 5")
    rc.cmd("item replace block 2 100 -1 container.0 with minecraft:iron_ingot 16")
    rc.cmd("item replace block 3 100 -1 container.0 with minecraft:iron_ingot 16")
    time.sleep(0.2)
    sequence = []
    for _ in range(8):
        before = (count_item(rc, (2, 100, -1), "minecraft:iron_ingot"),
                  count_item(rc, (3, 100, -1), "minecraft:iron_ingot"))
        pump(rc, (1, 100, 0), tries=1, delay=0)
        after = (count_item(rc, (2, 100, -1), "minecraft:iron_ingot"),
                 count_item(rc, (3, 100, -1), "minecraft:iron_ingot"))
        winner = 0 if after[0] < before[0] else 1 if after[1] < before[1] else -1
        sequence.append(winner)
        time.sleep(0.015)
    alternating = all(sequence[i] != -1 and sequence[i] != sequence[i - 1]
                      for i in range(1, len(sequence)))
    final = (count_item(rc, (2, 100, -1), "minecraft:iron_ingot"),
             count_item(rc, (3, 100, -1), "minecraft:iron_ingot"),
             count_item(rc, (0, 100, 0), "minecraft:iron_ingot"))
    check("1.3.2-d empate de prioridad de extraccion (5 y 5): los dos extractores alternan 1 a 1 en pulsos sucesivos (round-robin estable, ninguno acapara) y el destino recibe 8",
          alternating and final == (12, 12, 8),
          f"secuencia={sequence} final={final}")


def test_f_prioridad_no_acelera(rc, check):
    setup_two_source_chain(rc, pipe_block="linepipes:line_pipe", port_tier="copper")
    rc.cmd("setblock 0 100 0 minecraft:barrel")
    rc.cmd("linepipes priority extract 2 100 0 north 99")
    rc.cmd("linepipes priority extract 3 100 0 north 0")
    rc.cmd("item replace block 2 100 -1 container.0 with minecraft:iron_ingot 8")
    rc.cmd("item replace block 3 100 -1 container.0 with minecraft:iron_ingot 8")
    time.sleep(0.2)
    first = pump(rc, (1, 100, 0), tries=1, delay=0)
    dest1 = count_item(rc, (0, 100, 0), "minecraft:iron_ingot")
    high_mid = count_item(rc, (2, 100, -1), "minecraft:iron_ingot")
    low_mid = count_item(rc, (3, 100, -1), "minecraft:iron_ingot")
    second = pump(rc, (1, 100, 0), tries=1, delay=0)
    dest2 = count_item(rc, (0, 100, 0), "minecraft:iron_ingot")
    high = count_item(rc, (2, 100, -1), "minecraft:iron_ingot")
    low = count_item(rc, (3, 100, -1), "minecraft:iron_ingot")
    ok = first == [1] and second == [1] and dest1 == 1 and dest2 == 2 \
        and high_mid == 7 and low_mid == 8 and high + low == 14
    check("1.3.2-f la prioridad no acelera: Cobre 1x con prioridad de extraccion 99 sigue moviendo 1 item por pulso (2 pulsos = 2 items); el primer pulso sale del extractor de 99 y la velocidad del tier se respeta",
          ok, f"pulsos={first}/{second} destino={dest1}/{dest2} "
              f"fuentes_medio={high_mid}/{low_mid} final={high}/{low}")


def test_e_persistencia_y_migracion(rc, check):
    rc.cmd(f"forceload add {FAR_CHUNK}")
    rc.cmd(f"setblock {pos(FAR_BARREL)} minecraft:barrel")
    rc.cmd(f"setblock {pos(FAR_PIPE)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(FAR_PIPE)} west install")
    rc.cmd(f"linepipes priority {pos(FAR_PIPE)} west 4")
    rc.cmd(f"linepipes priority {pos(FAR_PIPE)} west extract 6")
    rc.cmd(f"linepipes priority extract {pos(FAR_PIPE)} west 9")
    saved_ins = int_array(rc, FAR_PIPE, "Priorities")
    saved_ext = int_array(rc, FAR_PIPE, "ExtractPriorities")
    rc.cmd("save-all flush")
    time.sleep(0.4)
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    time.sleep(2.2)
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.5)
    loaded_ins = int_array(rc, FAR_PIPE, "Priorities")
    loaded_ext = int_array(rc, FAR_PIPE, "ExtractPriorities")
    info = rc.cmd(f"linepipes info {pos(FAR_PIPE)}")
    save_ok = (len(saved_ins) == 6 and saved_ins[WEST] == 4
               and len(saved_ext) == 6 and saved_ext[WEST] == 9
               and loaded_ins == saved_ins and loaded_ext == saved_ext
               and "prio 4" in info and "prioExtra 9" in info)
    # Simular NBT real de 1.3.1: guardar, descargar el chunk, quitar
    # ExtractPriorities del .mca y recargar (PipeBlockEntity.load sin el campo).
    rc.cmd("save-all flush")
    time.sleep(0.3)
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    time.sleep(2.2)
    edited, edit_note = strip_extract_priorities_from_region(FAR_PIPE)
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.8)
    old_probe = rc.cmd(f"data get block {pos(FAR_PIPE)} ExtractPriorities")
    old_ext = int_array(rc, FAR_PIPE, "ExtractPriorities")
    old_ins = int_array(rc, FAR_PIPE, "Priorities")
    info_old = rc.cmd(f"linepipes info {pos(FAR_PIPE)}")
    jade_old = rc.cmd(f"linepipes jade {pos(FAR_PIPE)} {FAR_PIPE[0] + 0.02} "
                      f"{FAR_PIPE[1] + 0.5} {FAR_PIPE[2] + 0.5} west")
    # El NBT sin el campo no existe en disco; al cargar debe quedar 0 (no crash)
    # y conservar la prioridad de insercion 4.
    migration_ok = (edited and len(old_ins) == 6 and old_ins[WEST] == 4
                    and len(old_ext) == 6 and old_ext[WEST] == 0
                    and "prioExtra 0" in info_old
                    and "Insertion priority: 4" in jade_old
                    and "Extraction priority: 0" in jade_old)
    rc.cmd(f"setblock {pos(FAR_PIPE)} minecraft:air")
    rc.cmd(f"setblock {pos(FAR_BARREL)} minecraft:air")
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    check("1.3.2-e guardar/recargar conserva Priorities (4) y ExtractPriorities (9) por separado; NBT 1.3.1 real sin ExtractPriorities en disco carga sin crash con prioridad de extraccion 0 y conserva la de insercion",
          save_ok and migration_ok,
          f"guardar={saved_ins}/{saved_ext} cargar={loaded_ins}/{loaded_ext} "
          f"edicion={edited}/{edit_note} oldExt={old_ext} oldIns={old_ins} "
          f"infoViejo={info_old!r} jadeViejo={jade_old!r}")


def test_gui_y_jade(rc, bot, check):
    setup_single_port(rc, mode="pull")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west extract add minecraft:iron_ingot")
    rc.cmd(f"linepipes priority {pos((1, 100, 0))} west 2")
    rc.cmd(f"linepipes priority extract {pos((1, 100, 0))} west 5")
    rc.cmd(f"linepipes order {pos((1, 100, 0))} west 6")
    bot_reset(rc, bot)
    opened = bot.cmd("OPEN 1 100 0 4")
    data = opened.get("data", {})
    plus = bot.cmd("BUTTON 9")
    after_plus_ext = int_array(rc, (1, 100, 0), "ExtractPriorities")[WEST]
    after_plus_ins = int_array(rc, (1, 100, 0), "Priorities")[WEST]
    minus = bot.cmd("BUTTON 8")
    after_minus_ext = int_array(rc, (1, 100, 0), "ExtractPriorities")[WEST]
    after_minus_ins = int_array(rc, (1, 100, 0), "Priorities")[WEST]
    order_before = int_array(rc, (1, 100, 0), "Orders")[WEST]
    bot.cmd("BUTTON 10")
    bot.cmd("BUTTON 11")
    order_after = int_array(rc, (1, 100, 0), "Orders")[WEST]
    bot.cmd("CLOSE")
    # Clamp 0..99 en la vista Extraccion.
    rc.cmd(f"linepipes priority extract {pos((1, 100, 0))} west 99")
    bot_reset(rc, bot)
    bot.cmd("OPEN 1 100 0 4")
    clamp_hi = bot.cmd("BUTTON 9")
    hi_val = int_array(rc, (1, 100, 0), "ExtractPriorities")[WEST]
    bot.cmd("CLOSE")
    rc.cmd(f"linepipes priority extract {pos((1, 100, 0))} west 0")
    bot_reset(rc, bot)
    bot.cmd("OPEN 1 100 0 4")
    clamp_lo = bot.cmd("BUTTON 8")
    lo_val = int_array(rc, (1, 100, 0), "ExtractPriorities")[WEST]
    bot.cmd("CLOSE")
    # Dejar 5 / 2 para Jade.
    rc.cmd(f"linepipes priority extract {pos((1, 100, 0))} west 5")
    rc.cmd(f"linepipes priority {pos((1, 100, 0))} west 2")
    time.sleep(0.15)
    jade = rc.cmd("linepipes jade 1 100 0 1.02 100.5 0.5 west")
    jade_ok = all(bit in jade for bit in (
        "Copper Port (Tier 1)", "▲ Extraction", "Insertion priority: 2",
        "Extraction priority: 5", "Filters: 1/3 · whitelist · Iron Ingot"))
    gui_ok = (opened.get("ok") and data.get("0") == 1 and data.get("6") == 2
              and data.get("10") == 5 and data.get("7") == 6
              and plus.get("ok") and plus.get("data", {}).get("10") == 6
              and after_plus_ext == 6 and after_plus_ins == 2
              and minus.get("ok") and minus.get("data", {}).get("10") == 5
              and after_minus_ext == 5 and after_minus_ins == 2
              and order_before == 6 and order_after == 6
              and clamp_hi.get("data", {}).get("10") == 99 and hi_val == 99
              and clamp_lo.get("data", {}).get("10") == 0 and lo_val == 0)
    check("1.3.2 GUI/Jade en vivo: la vista Extraccion muestra y edita prioridad propia 0..99 con botones 8/9 sin tocar Priorities ni Orders; /linepipes jade del puerto muestra Extraction priority: 5 e Insertion priority: 2 junto al modo Extraccion y filtro",
          gui_ok and jade_ok,
          f"gui={gui_ok} data={data} plus={plus.get('data')} minus={minus.get('data')} "
          f"orden={order_before}/{order_after} clamp={hi_val}/{lo_val} jade={jade!r}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    static_checks(check)
    rc = Rcon()
    rc.sock.settimeout(60)
    try:
        test_a_prioridad_alta_vacia_primero(rc, check)
        test_b_apagado_redstone_sin_item_o_filtro(rc, check)
        test_c_tres_extractores_dos_destinos_cruzados(rc, check)
        test_d_empate_alterna(rc, check)
        test_f_prioridad_no_acelera(rc, check)
        test_e_persistencia_y_migracion(rc, check)
        if bot_available():
            bot = PortBot()
            try:
                test_gui_y_jade(rc, bot, check)
            finally:
                bot.close()
        else:
            check("1.3.2 GUI/Jade en vivo", None,
                  "OMITIDA: falta node o tools/bot/node_modules/mineflayer")
    finally:
        try:
            clean(rc)
            rc.cmd("forceload remove -2 -2 8 8")
            rc.cmd(f"forceload remove {FAR_CHUNK}")
        except Exception:
            pass
        rc.sock.close()

    print("\n=== RESUMEN v1.3.2 prioridad extraccion ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note[:2200]}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
