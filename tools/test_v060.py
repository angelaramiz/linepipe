"""Pruebas de la version 0.6.0: render por Direction, modo por flecha y GUI unica.

Cubre:
  1. Sin servidor: mapeo de las 6 direcciones del renderizador a su cara
     geometrica (check_models.py), vista unica de PortScreen/PortMenu con
     layout dentro de margenes en en_us/es_es/es_mx, encabezado con elipsis,
     traducciones con las mismas claves y version/documentacion 0.6.0.
  2. En servidor Forge con RCON (y bot mineflayer para llave y GUI):
     - la flecha decide el modo del puerto (in=extraccion, out=insercion),
       pausado (off) sigue gris con aspa;
     - girar la flecha con la llave actualiza Visuals al instante (ambar<->azul)
       y el despacho cambia de sentido;
     - la GUI muestra solo la vista activa (45 casillas: 9 filtro + 36 jugador),
       botones de la vista activa, prioridad/orden solo en insercion, rechazo de
       controles de la otra vista y shift-clic (QUICK_MOVE) no toca filtros;
     - los filtros de extraccion e insercion se conservan por separado al
       alternar el modo, y al quitar el puerto o romper el tubo caen todos los
       objetos de ambos filtros sin perdida ni duplicacion.

Uso: python tools/test_v060.py
Requiere el servidor encendido con RCON en 127.0.0.1:25575 y password prueba123.
"""

import json
import os
import re
import subprocess
import sys
import time

from test_linepipes import Rcon, count_items, fill
from test_v050 import (
    PortBot, bot_available, bot_reset, clean, setup_single_port, filter_items,
    player_items, int_array, port_bytes, drops, kill_drops, pos, give_bot,
    run_cycles, BOT_NAME, PIPE, SRC, WEST, EAST, DOWN, UP, NORTH, SOUTH,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
LANG_DIR = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "lang")
RENDERER_JAVA = os.path.join(JAVA_DIR, "PipePortRenderer.java")
PORT_MENU_JAVA = os.path.join(JAVA_DIR, "PortMenu.java")
PORT_SCREEN_JAVA = os.path.join(JAVA_DIR, "PortScreen.java")
CHANGELOG_PATH = os.path.join(ROOT, "CHANGELOG.md")
README_PATH = os.path.join(ROOT, "README.md")
DOCS_DIR = os.path.join(ROOT, "docs")

NONE, EXTRACT, INSERT, BOTH, OFF = range(5)
DST = (2, 100, 0)
ALL_DIRS = {"DOWN", "UP", "NORTH", "SOUTH", "WEST", "EAST"}

# Ancho conservador de la fuente por defecto de Minecraft (incluye separacion).
def text_width(text):
    total = 0
    for char in text:
        if char == " ":
            total += 4
        elif char in "il.,:;'|!()[]":
            total += 4
        elif char == "·":
            total += 5
        else:
            total += 6
    return total


def ellipsize(text, max_width):
    """Espejo de PortScreen.ellipsize para comprobar el resultado esperado."""
    if text_width(text) <= max_width:
        return text
    dots = "..."
    if text_width(dots) >= max_width:
        return dots
    for end in range(len(text), 0, -1):
        candidate = text[:end].rstrip() + dots
        if text_width(candidate) <= max_width:
            return candidate
    return dots


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def visuals(rc, p=PIPE):
    body = rc.cmd(f"data get block {pos(p)} Visuals")
    return [int(v) for v in re.findall(r"(\d+)[bB]", body)]


def arrow_is(rc, face_name, value, p=PIPE):
    reply = rc.cmd(f"execute if block {pos(p)} linepipes:line_pipe[{face_name}_arrow={value}]")
    return "passed" in reply.lower() and "failed" not in reply.lower()


def filter_flag(rc, p, face_name, side, key):
    body = rc.cmd(f"data get block {pos(p)} PortFilters.{face_name}.{side}.{key}")
    return "1b" in body


def setup_two_barrels(rc, west_arrow="in", east_arrow="out"):
    """Tubo unico entre dos barriles con puertos en oeste y este."""
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west {west_arrow}")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east {east_arrow}")
    rc.cmd(f"linepipes port {pos(PIPE)} west install")
    rc.cmd(f"linepipes port {pos(PIPE)} east install")
    for p in (SRC, DST):
        rc.cmd(f"linepipes mark {pos(p)} clear")
    time.sleep(0.1)


def give_wrench(rc, bot):
    bot_reset(rc, bot)
    rc.cmd(f"item replace entity {BOT_NAME} container.8 with linepipes:pipe_wrench 1")
    bot.cmd("HAND 8")
    time.sleep(0.15)


# ---------------------------------------------------------------------------
# 1. Comprobaciones estaticas (sin servidor)
# ---------------------------------------------------------------------------

def test_renderer_mapping_and_check_models(check):
    source = read(RENDERER_JAVA)
    no_ordinal = not re.search(r"\.ordinal\s*\(\s*\)", source)
    maps_ok = ("SOCKETS.get(direction)" in source
               and '"port_3d_" + direction.getName()' in source
               and "PipeGeoModels.render(" in source)
    puts = {"SOCKETS": set(re.findall(r"SOCKETS\.put\(Direction\.(\w+)", source))}
    six_each = puts["SOCKETS"] == ALL_DIRS
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=60)
    output = (result.stdout or "") + (result.stderr or "")
    ok = (no_ordinal and maps_ok and six_each and result.returncode == 0
          and "OK:" in output and "renderizador" in output)
    check("Renderizador: 6 direcciones por Direction sin ordinal(), boca 3D por direccion y check_models.py valida la cara geometrica de cada una",
          ok, f"sin_ordinal={no_ordinal} get={maps_ok} seis={six_each} "
              f"rc={result.returncode} salida={output.strip()[:240]!r}")


def test_single_view_layout_and_ellipsis(check):
    menu_src = read(PORT_MENU_JAVA)
    screen_src = read(PORT_SCREEN_JAVA)
    consts = {name: int(value) for name, value in
              re.findall(r"public static final int (\w+) = (\d+);", menu_src)}
    margin = int(re.search(r"HEADER_MARGIN\s*=\s*(\d+)", screen_src).group(1))
    W, H = consts["PANEL_W"], consts["PANEL_H"]

    # Rejilla dinamica por tier: 1x3, 2x3, 3x3 y 3x5 (filas x columnas).
    tier_shapes = {"copper": (1, 3), "iron": (2, 3), "gold": (3, 3), "netherite": (3, 5)}
    slot_fit = []
    grid_ok = ("EXTRACT_X" not in consts and "INSERT_X" not in consts
               and "PortFilter active = extracting ? extract : insert;" in menu_src
               and "portTier.filterSlots()" in menu_src
               and "portTier.filterCols()" in menu_src
               and "filterGridX()" in menu_src)
    for tier, (rows, cols) in tier_shapes.items():
        slots = rows * cols
        grid_w = cols * 18 - 2
        grid_left = (W - grid_w) // 2
        grid_right = grid_left + grid_w
        grid_bottom = consts["FILTER_Y"] + (rows - 1) * 18 + 16
        if not (grid_left >= margin and grid_right <= W - margin
                and abs((grid_left + grid_right) / 2.0 - W / 2.0) <= 1.0
                and grid_bottom <= consts["CONTROL_PRIORITY_Y"]):
            slot_fit.append(tier)
        grid_ok = grid_ok and slots in (3, 6, 9, 15)
    main_controls, order_controls = screen_src.split("if (!extracting)", 1)
    screen_single = ("if (!extracting)" in screen_src
                     and main_controls.count("addRenderableWidget(Button.builder") == 5
                     and order_controls.count("addRenderableWidget(Button.builder") == 2
                     and "CONTROL_PRIORITY_Y" in main_controls
                     and "linepipes.port.tier_line" in screen_src
                     and "menu.effectiveSpeed()" in screen_src
                     and "menu.portTier().label()" in screen_src
                     and "menu.extractionPriority()" in screen_src
                     and "DATA_EXTRACT_PRIORITY = 10" in menu_src)

    # Rectangulos: todos dentro del panel con margen >= 8 px y sin solaparse.
    button_left = consts["BUTTON_X"]
    button_right = button_left + consts["BUTTON_WIDTH"]
    inv_right = consts["INV_X"] + 8 * 18 + 16
    controls_right = consts["CONTROL_PLUS_X"] + consts["CONTROL_BUTTON_SIZE"]
    inside = (button_left >= margin and button_right <= W - margin
              and consts["FILTER_Y"] >= margin
              and consts["INV_X"] >= margin and inv_right <= W - margin
              and consts["CONTROL_PLUS_X"] >= margin and controls_right <= W - margin
              and consts["HOTBAR_Y"] + 16 <= H - margin)
    rows = [
        ("titulo", 6, 14),
        ("tier", consts["TIER_Y"], consts["TIER_Y"] + 8),
        ("contexto", consts["CONTEXT_Y"], consts["CONTEXT_Y"] + 8),
        ("modo", consts["MODE_Y"], consts["MODE_Y"] + 8),
        ("boton1", consts["ROW1_Y"], consts["ROW1_Y"] + consts["BUTTON_HEIGHT"]),
        ("boton2", consts["ROW2_Y"], consts["ROW2_Y"] + consts["BUTTON_HEIGHT"]),
        ("boton3", consts["ROW3_Y"], consts["ROW3_Y"] + consts["BUTTON_HEIGHT"]),
        ("filtro_label", consts["FILTER_LABEL_Y"], consts["FILTER_LABEL_Y"] + 8),
        ("filtro_slots", consts["FILTER_Y"], consts["FILTER_Y"] + 2 * 18 + 16),
        ("prioridad", consts["CONTROL_PRIORITY_Y"],
         consts["CONTROL_PRIORITY_Y"] + consts["CONTROL_BUTTON_SIZE"]),
        ("orden", consts["CONTROL_ORDER_Y"], consts["CONTROL_ORDER_Y"] + consts["CONTROL_BUTTON_SIZE"]),
        ("inv_label", consts["INV_Y"] - 12, consts["INV_Y"] - 4),
        ("inv_slots", consts["INV_Y"], consts["INV_Y"] + 2 * 18 + 16),
        ("hotbar", consts["HOTBAR_Y"], consts["HOTBAR_Y"] + 16),
    ]
    overlap = [name for index, (name, start, end) in enumerate(rows[1:], start=1)
               if start < rows[index - 1][2]]
    footer = rows[-1][2] <= H - margin

    # Textos de las 3 traducciones: caben en botones/etiquetas con margen.
    langs = {name: load_json(os.path.join(LANG_DIR, name + ".json"))
             for name in ("en_us", "es_es", "es_mx")}
    button_keys = ("linepipes.port.extract.on", "linepipes.port.extract.off",
                   "linepipes.port.insert.on", "linepipes.port.insert.off",
                   "linepipes.port.whitelist", "linepipes.port.blacklist",
                   "linepipes.port.meta.on", "linepipes.port.meta.off")
    heading_keys = ("linepipes.port.mode.extract", "linepipes.port.mode.insert",
                    "linepipes.port.filter.extract", "linepipes.port.filter.insert")
    control_keys = ("linepipes.port.priority", "linepipes.port.order")
    too_wide = []
    for lang_name, lang in langs.items():
        for key in button_keys:
            if text_width(lang[key]) > consts["BUTTON_WIDTH"] - 16:
                too_wide.append(f"{lang_name}:{key}")
        for key in heading_keys:
            if text_width(lang[key]) > W - 2 * 12:
                too_wide.append(f"{lang_name}:{key}")
        for key in control_keys:
            if text_width(lang[key]) > consts["CONTROL_MINUS_X"] - consts["BUTTON_X"] - 6:
                too_wide.append(f"{lang_name}:{key}")
        tier_line = lang["linepipes.port.tier_line"]
        for tier_key in ("linepipes.tier.copper", "linepipes.tier.iron",
                         "linepipes.tier.gold", "linepipes.tier.netherite"):
            for speed in (2, 8, 32, 64):
                text = tier_line % (lang[tier_key], speed)
                if text_width(text) > W - 2 * margin:
                    too_wide.append(f"{lang_name}:{key}")
    texts_fit = not too_wide

    # Encabezado con elipsis: el texto largo se recorta con "..." y cabe.
    header_max = W - 2 * margin
    samples = {
        "en_us": "Face: down · Inventory: Shulker Box",
        "es_es": "Cara: abajo · Inventario: Caja de shulker",
        "es_mx": "Cara: abajo · Inventario: Caja de shulker",
    }
    ellipsis_ok = ('ELLIPSIS = "..."' in screen_src and "ellipsize(" in screen_src
                   and "plainSubstrByWidth" not in screen_src
                   and "imageWidth - 2 * HEADER_MARGIN" in screen_src
                   and all(text_width(text) > header_max for text in samples.values())
                   and all(ellipsize(text, header_max).endswith("...")
                           and text_width(ellipsize(text, header_max)) <= header_max
                           for text in samples.values()))
    ok = (grid_ok and not slot_fit and screen_single and inside and not overlap
          and footer and texts_fit and ellipsis_ok)
    check("GUI de vista unica: rejillas por tier centradas, layout dentro de margenes en en_us/es_es/es_mx, sin solapes y encabezado con elipsis '...'",
          ok, f"rejilla={grid_ok} fuera={slot_fit} pantalla={screen_single} dentro={inside} "
              f"solapes={overlap} pie={footer} anchos={too_wide} elipsis={ellipsis_ok}")


def test_translations_v060(check):
    en = load_json(os.path.join(LANG_DIR, "en_us.json"))
    es = load_json(os.path.join(LANG_DIR, "es_es.json"))
    mx = load_json(os.path.join(LANG_DIR, "es_mx.json"))
    same_keys = set(en) == set(es) == set(mx)
    new_keys = ("linepipes.port.mode.extract", "linepipes.port.mode.insert",
                "linepipes.port.filter.extract", "linepipes.port.filter.insert",
                "linepipes.message.arrow_mode")
    present = all(key in en and key in es and key in mx for key in new_keys)
    non_empty = all(isinstance(lang[key], str) and lang[key].strip()
                    for lang in (en, es, mx) for key in lang)
    translated = all(es[key] != en[key] and mx[key] != en[key] for key in new_keys)
    mexican = ("Extracción" in mx["linepipes.port.mode.extract"]
               and "Inserción" in mx["linepipes.port.mode.insert"]
               and "extracción" in mx["linepipes.port.filter.extract"])
    ok = same_keys and present and non_empty and translated and mexican
    check("Traducciones 0.6.0: en_us/es_es/es_mx con las mismas claves, claves nuevas de modo/filtro no vacias y traducidas",
          ok, f"claves={same_keys} nuevas={present} no_vacias={non_empty} "
              f"traducidas={translated} mx={mexican} total={len(mx)}")


def test_version_and_docs(check):
    problems = []
    props = read(os.path.join(ROOT, "gradle.properties"))
    match = re.search(r"^mod_version=(\d+\.\d+\.\d+)\s*$", props, re.M)
    version = match.group(1) if match else None
    if version is None:
        problems.append("gradle.properties sin mod_version SemVer valido")
    changelog = read(CHANGELOG_PATH)
    if version and f"## [{version}]" not in changelog:
        problems.append(f"CHANGELOG sin [{version}]")
    if "## [0.6.0]" not in changelog:
        problems.append("CHANGELOG perdio [0.6.0]")
    if "## [0.5.1]" not in changelog:
        problems.append("CHANGELOG perdio [0.5.1]")
    if version and version not in read(README_PATH):
        problems.append(f"README sin {version}")
    for name in ("COMPILAR.md", "CONTEXTO.md", "LINE PIPES - DISENO.md", "LINE PIPES - PRUEBA.md"):
        path = os.path.join(DOCS_DIR, name)
        if not os.path.isfile(path) or (version and version not in read(path)):
            problems.append(f"docs/{name} sin {version}")
    compilar = read(os.path.join(DOCS_DIR, "COMPILAR.md"))
    if "test_v060.py" not in compilar:
        problems.append("COMPILAR.md no lista test_v060.py")
    if "<RCON_PASSWORD>" not in compilar:
        problems.append("COMPILAR.md sin <RCON_PASSWORD>")
    check("Version y documentacion vigente: gradle.properties, CHANGELOG con historial [0.5.1]/[0.6.0], README y docs actualizados",
          not problems, "; ".join(problems))


# ---------------------------------------------------------------------------
# 2. Pruebas en servidor: modo por flecha, Visuals y llave
# ---------------------------------------------------------------------------

def test_arrow_mode_and_visuals(rc, check):
    setup_single_port(rc, mode="push")
    v_out = visuals(rc)[WEST]
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    v_in = visuals(rc)[WEST]
    in_arrow = arrow_is(rc, "west", "in")
    rc.cmd(f"linepipes mode {pos(PIPE)} west off")
    v_off = visuals(rc)[WEST]
    rc.cmd(f"linepipes mode {pos(PIPE)} west pull")
    v_pull = visuals(rc)[WEST]
    pull_arrow = arrow_is(rc, "west", "in")
    rc.cmd(f"linepipes mode {pos(PIPE)} west push")
    v_push = visuals(rc)[WEST]
    push_arrow = arrow_is(rc, "west", "out")
    rc.cmd(f"linepipes mode {pos(PIPE)} west auto")
    v_auto = visuals(rc)[WEST]
    auto_arrow = arrow_is(rc, "west", "out")
    info = rc.cmd(f"linepipes info {pos(PIPE)}")
    ok = (v_out == INSERT and v_in == EXTRACT and in_arrow
          and v_off == OFF and v_pull == EXTRACT and pull_arrow
          and v_push == INSERT and push_arrow
          and v_auto == INSERT and auto_arrow
          and "modo push" in info)
    check("Modo por flecha: puerto out=insert(2), flecha in=extract(1), off=off(4); pull/push giran la flecha",
          ok, f"out={v_out} in={v_in} off={v_off} pull={v_pull} push={v_push} auto={v_auto} "
              f"flechas={in_arrow}/{pull_arrow}/{push_arrow}/{auto_arrow} info={info!r}")


def test_wrench_flips_arrow_and_visual(rc, bot, check):
    setup_single_port(rc, mode="push")
    give_wrench(rc, bot)
    before = visuals(rc)[WEST]
    use1 = bot.cmd(f"USE {pos(PIPE)} {WEST}")
    after1 = visuals(rc)[WEST]
    arrow1 = arrow_is(rc, "west", "in")
    use2 = bot.cmd(f"USE {pos(PIPE)} {WEST}")
    after2 = visuals(rc)[WEST]
    arrow2 = arrow_is(rc, "west", "out")
    rc.cmd(f"linepipes mode {pos(PIPE)} west off")
    paused_before = visuals(rc)[WEST]
    use3 = bot.cmd(f"USE {pos(PIPE)} {WEST}")
    paused_arrow = arrow_is(rc, "west", "in")
    paused_after = visuals(rc)[WEST]
    rc.cmd(f"linepipes mode {pos(PIPE)} west auto")
    resumed = visuals(rc)[WEST]
    ok = (before == INSERT and after1 == EXTRACT and arrow1 and use1.get("ok")
          and after2 == INSERT and arrow2 and use2.get("ok")
          and paused_before == OFF and paused_arrow and paused_after == OFF
          and resumed == EXTRACT and use3.get("ok"))
    check("Llave en cara con puerto: in<->out cambia Visuals al instante (ambar<->azul); pausado sigue off",
          ok, f"visuals={before}->{after1}->{after2} pausa={paused_before}/{paused_after}->{resumed} "
              f"flechas={arrow1}/{arrow2}/{paused_arrow} be={use1.get('beUpdates')}/{use2.get('beUpdates')}/{use3.get('beUpdates')}")


# ---------------------------------------------------------------------------
# 3. Pruebas en servidor: GUI de vista unica
# ---------------------------------------------------------------------------

def test_gui_extraction_single_view(rc, bot, check):
    setup_single_port(rc, mode="pull")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(PIPE)} west insert add minecraft:gold_ingot")
    rc.cmd(f"linepipes priority {pos(PIPE)} west 2")
    bot_reset(rc, bot)
    opened = bot.cmd(f"OPEN {pos(PIPE)} {WEST}")
    data = opened.get("data", {})
    slots = opened.get("slots", {})
    toggle_off = bot.cmd("BUTTON 0")
    v_paused = visuals(rc)[WEST]
    data_off = toggle_off.get("data", {})
    toggle_on = bot.cmd("BUTTON 0")
    v_active = visuals(rc)[WEST]
    data_on = toggle_on.get("data", {})
    bot.cmd("BUTTON 2")
    extract_white = filter_flag(rc, PIPE, "west", "Extract", "Whitelist")
    insert_white = filter_flag(rc, PIPE, "west", "Insert", "Whitelist")
    bot.cmd("BUTTON 3")
    extract_meta = filter_flag(rc, PIPE, "west", "Extract", "MatchNbt")
    insert_meta = filter_flag(rc, PIPE, "west", "Insert", "MatchNbt")
    bot.cmd("BUTTON 1")  # control de insercion: no visible en extraccion
    plus_extract = bot.cmd("BUTTON 9")  # prioridad extraccion +
    extract_plus = int_array(rc, PIPE, "ExtractPriorities")[WEST]
    insert_plus = int_array(rc, PIPE, "Priorities")[WEST]
    minus_extract = bot.cmd("BUTTON 8")  # prioridad extraccion -
    extract_minus = int_array(rc, PIPE, "ExtractPriorities")[WEST]
    insert_minus = int_array(rc, PIPE, "Priorities")[WEST]
    order_before = int_array(rc, PIPE, "Orders")[WEST]
    bot.cmd("BUTTON 10")  # orden -: control solo de insercion
    bot.cmd("BUTTON 11")
    order_after = int_array(rc, PIPE, "Orders")[WEST]
    cross_visual = visuals(rc)[WEST]
    extract_items = filter_items(rc, PIPE, "west", "Extract")
    insert_items = filter_items(rc, PIPE, "west", "Insert")
    bot.cmd("CLOSE")
    ok = (opened.get("ok") and opened.get("slotCount") == 39
          and data.get("0") == 1 and data.get("1") == 0
          and data.get("6") == 2 and data.get("10") == 0
          and slots == {"0": "iron_ingot x1"}
          and toggle_off.get("ok") and data_off.get("0") == 0 and v_paused == OFF
          and toggle_on.get("ok") and data_on.get("0") == 1 and v_active == EXTRACT
          and extract_white is False and insert_white is True
          and extract_meta is True and insert_meta is False
          and plus_extract.get("ok") and plus_extract.get("data", {}).get("10") == 1
          and extract_plus == 1 and insert_plus == 2
          and minus_extract.get("ok") and minus_extract.get("data", {}).get("10") == 0
          and extract_minus == 0 and insert_minus == 2
          and order_before == order_after
          and cross_visual == EXTRACT
          and extract_items == [("minecraft:iron_ingot", 1)]
          and insert_items == [("minecraft:gold_ingot", 1)])
    check("GUI extraccion: solo vista Extraccion (39 casillas con el puerto de cobre, filtro extraccion visible), botones 0/2/3, prioridad extraccion 8/9 separada de insercion y rechazo de controles de insercion/orden",
          ok, f"slotCount={opened.get('slotCount')} data={data} slots={slots} "
              f"pausa={data_off.get('0')}/{v_paused} activo={data_on.get('0')}/{v_active} "
              f"white={extract_white}/{insert_white} meta={extract_meta}/{insert_meta} "
              f"prioExtra={extract_plus}/{extract_minus} prioIns={insert_plus}/{insert_minus} "
              f"orden={order_before}/{order_after} cruzado={cross_visual} filtros={extract_items}/{insert_items}")


def test_gui_insertion_single_view(rc, bot, check):
    setup_single_port(rc, mode="push")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(PIPE)} west insert add minecraft:gold_ingot")
    rc.cmd(f"linepipes priority {pos(PIPE)} west 5")
    rc.cmd(f"linepipes order {pos(PIPE)} west 7")
    bot_reset(rc, bot)
    give_bot(rc, "minecraft:diamond", 3, 9)
    time.sleep(0.2)
    opened = bot.cmd(f"OPEN {pos(PIPE)} {WEST}")
    data = opened.get("data", {})
    slots = opened.get("slots", {})
    shifted = bot.cmd("SHIFT minecraft:diamond")
    slots_shift = shifted.get("slots", {})
    insert_after = filter_items(rc, PIPE, "west", "Insert")
    extract_after = filter_items(rc, PIPE, "west", "Extract")
    back = bot.cmd("SHIFT_AT 1")
    insert_back = filter_items(rc, PIPE, "west", "Insert")
    inv_back = player_items(rc)
    bot.cmd("BUTTON 4")
    insert_white = filter_flag(rc, PIPE, "west", "Insert", "Whitelist")
    extract_white = filter_flag(rc, PIPE, "west", "Extract", "Whitelist")
    bot.cmd("BUTTON 5")
    insert_meta = filter_flag(rc, PIPE, "west", "Insert", "MatchNbt")
    extract_meta = filter_flag(rc, PIPE, "west", "Extract", "MatchNbt")
    bot.cmd("BUTTON 9")
    prio_plus = int_array(rc, PIPE, "Priorities")[WEST]
    bot.cmd("BUTTON 10")
    order_minus = int_array(rc, PIPE, "Orders")[WEST]
    bot.cmd("BUTTON 8")
    prio_minus = int_array(rc, PIPE, "Priorities")[WEST]
    bot.cmd("BUTTON 11")
    order_plus = int_array(rc, PIPE, "Orders")[WEST]
    bot.cmd("BUTTON 0")  # control de extraccion: no visible en insercion
    bot.cmd("BUTTON 2")
    bot.cmd("BUTTON 3")
    cross_visual = visuals(rc)[WEST]
    cross_extract_white = filter_flag(rc, PIPE, "west", "Extract", "Whitelist")
    cross_extract_meta = filter_flag(rc, PIPE, "west", "Extract", "MatchNbt")
    bot.cmd("BUTTON 1")
    v_paused = visuals(rc)[WEST]
    data_off = bot.cmd("STATE").get("data", {})
    bot.cmd("BUTTON 1")
    v_active = visuals(rc)[WEST]
    data_on = bot.cmd("STATE").get("data", {})
    bot.cmd("CLOSE")
    ok = (opened.get("ok") and opened.get("slotCount") == 39
          and data.get("0") == 0 and data.get("1") == 1
          and data.get("6") == 5 and data.get("7") == 7
          and slots.get("0") == "gold_ingot x1" and "1" not in slots
          and slots.get("3") == "diamond x3"
          and shifted.get("ok") and shifted.get("changed")
          and slots_shift.get("1") is None and slots_shift.get("0") == "gold_ingot x1"
          and slots_shift.get("3") is None and slots_shift.get("30") == "diamond x3"
          and insert_after == [("minecraft:gold_ingot", 1)]
          and extract_after == [("minecraft:iron_ingot", 1)]
          and back.get("ok") and not back.get("changed")
          and insert_back == [("minecraft:gold_ingot", 1)]
          and inv_back.get("minecraft:diamond") == 3
          and insert_white is False and extract_white is True
          and insert_meta is True and extract_meta is False
          and prio_plus == 6 and order_minus == 6 and prio_minus == 5 and order_plus == 7
          and cross_visual == INSERT and cross_extract_white is True and cross_extract_meta is False
          and v_paused == OFF and data_off.get("1") == 0
          and v_active == INSERT and data_on.get("1") == 1)
    check("GUI insercion: unica columna, botones 1/4/5 y prioridad/orden 8..11, rechazo de extraccion, shift-clic mueve inventario<->hotbar sin tocar el filtro fantasma",
          ok, f"slotCount={opened.get('slotCount')} data={data} slots={slots} shift={slots_shift} "
              f"insert={insert_after}/{insert_back} extract={extract_after}/{extract_after} inv={inv_back} "
              f"flags={insert_white}/{extract_white}/{insert_meta}/{extract_meta} "
              f"prio={prio_plus}/{prio_minus} orden={order_minus}/{order_plus} "
              f"cruzado={cross_visual}/{cross_extract_white}/{cross_extract_meta} pausa={v_paused}/{data_off.get('1')}->{v_active}/{data_on.get('1')}")


def test_quickmove_visible_filter_full(rc, bot, check):
    setup_single_port(rc, mode="pull")
    three = ("minecraft:iron_ingot", "minecraft:gold_ingot", "minecraft:copper_ingot")
    for item in three:
        rc.cmd(f"linepipes port {pos(PIPE)} west extract add {item}")
    bot_reset(rc, bot)
    give_bot(rc, "minecraft:netherite_ingot", 2, 9)
    time.sleep(0.2)
    bot.cmd(f"OPEN {pos(PIPE)} {WEST}")
    shifted = bot.cmd("SHIFT minecraft:netherite_ingot")
    slots = shifted.get("slots", {})
    extract_after = filter_items(rc, PIPE, "west", "Extract")
    insert_after = filter_items(rc, PIPE, "west", "Insert")
    bot.cmd("CLOSE")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west out")
    opened2 = bot.cmd(f"OPEN {pos(PIPE)} {WEST}")
    shifted2 = bot.cmd("SHIFT minecraft:netherite_ingot")
    insert_after2 = filter_items(rc, PIPE, "west", "Insert")
    extract_after2 = filter_items(rc, PIPE, "west", "Extract")
    inv_after2 = player_items(rc)
    bot.cmd("CLOSE")
    slots2 = shifted2.get("slots") or {}
    ok = (shifted.get("changed") and slots.get("3") is None
          and slots.get("30") == "netherite_ingot x2"
          and len(extract_after) == 3 and insert_after == []
          and opened2.get("ok") and shifted2.get("changed")
          and slots2.get("3") == "netherite_ingot x2" and slots2.get("30") is None
          and "0" not in slots2
          and insert_after2 == []
          and len(extract_after2) == 3
          and inv_after2.get("minecraft:netherite_ingot") == 2)
    check("Shift-clic con filtro visible lleno (3/3) o tras girar la flecha mueve solo inventario<->hotbar, sin usar el filtro oculto ni meter items a filtros",
          ok, f"extraccion_llena={len(extract_after)} insert1={insert_after} slots={slots} "
              f"insert2={insert_after2} extract2={len(extract_after2)} inv={inv_after2}")


# ---------------------------------------------------------------------------
# 4. Pruebas en servidor: despacho por flecha/llave y filtros
# ---------------------------------------------------------------------------

def test_dispatch_follows_arrows_via_wrench(rc, bot, check):
    setup_two_barrels(rc, west_arrow="out", east_arrow="out")
    fill(rc, SRC, "minecraft:iron_ingot", 3, 1)
    time.sleep(0.1)
    moved0 = run_cycles(rc, PIPE, 4)
    src0, dst0 = count_items(rc, SRC), count_items(rc, DST)
    give_wrench(rc, bot)
    use1 = bot.cmd(f"USE {pos(PIPE)} {WEST}")
    v1 = visuals(rc)
    run_cycles(rc, PIPE, 10)
    time.sleep(0.3)
    src1, dst1 = count_items(rc, SRC), count_items(rc, DST)
    use2 = bot.cmd(f"USE {pos(PIPE)} {WEST}")
    rc.cmd(f"item replace block {pos(DST)} container.1 with minecraft:copper_ingot 2")
    time.sleep(0.1)
    moved2 = run_cycles(rc, PIPE, 4)
    src2, dst2 = count_items(rc, SRC), count_items(rc, DST)
    use3 = bot.cmd(f"USE {pos(PIPE)} {EAST}")
    v3 = visuals(rc)
    run_cycles(rc, PIPE, 12)
    time.sleep(0.3)
    src3, dst3 = count_items(rc, SRC), count_items(rc, DST)
    ok = (moved0 == 0 and src0 == {"minecraft:iron_ingot": 3} and dst0 == {}
          and use1.get("ok") and v1[WEST] == EXTRACT and v1[EAST] == INSERT
          and src1 == {} and dst1 == {"minecraft:iron_ingot": 3}
          and use2.get("ok") and moved2 == 0
          and src2 == {} and dst2 == {"minecraft:iron_ingot": 3, "minecraft:copper_ingot": 2}
          and use3.get("ok") and v3[WEST] == INSERT and v3[EAST] == EXTRACT
          and dst3 == {} and src3 == {"minecraft:iron_ingot": 3, "minecraft:copper_ingot": 2})
    check("Despacho por modo de flecha con la llave: oeste in saca de SRC a DST; ambas out no mueven; este in devuelve todo a SRC",
          ok, f"fase0=({moved0},{src0},{dst0}) v1={v1[WEST]}/{v1[EAST]} fase1=({src1},{dst1}) "
              f"v2=({moved2},{src2},{dst2}) v3={v3[WEST]}/{v3[EAST]} fase3=({src3},{dst3})")


def test_paused_port_across_wrench(rc, bot, check):
    setup_two_barrels(rc, west_arrow="in", east_arrow="out")
    rc.cmd(f"linepipes mode {pos(PIPE)} west off")
    fill(rc, SRC, "minecraft:iron_ingot", 2, 1)
    time.sleep(0.1)
    moved0 = run_cycles(rc, PIPE, 4)
    v_paused = visuals(rc)[WEST]
    src0 = count_items(rc, SRC)
    give_wrench(rc, bot)
    use1 = bot.cmd(f"USE {pos(PIPE)} {WEST}")
    v_after_wrench = visuals(rc)[WEST]
    arrow_after = arrow_is(rc, "west", "out")
    moved1 = run_cycles(rc, PIPE, 4)
    rc.cmd(f"linepipes mode {pos(PIPE)} west auto")
    v_auto = visuals(rc)[WEST]
    moved2 = run_cycles(rc, PIPE, 4)
    use2 = bot.cmd(f"USE {pos(PIPE)} {WEST}")
    v_active = visuals(rc)[WEST]
    arrow_in = arrow_is(rc, "west", "in")
    run_cycles(rc, PIPE, 8)
    time.sleep(0.3)
    src_end, dst_end = count_items(rc, SRC), count_items(rc, DST)
    ok = (moved0 == 0 and v_paused == OFF and src0 == {"minecraft:iron_ingot": 2}
          and use1.get("ok") and v_after_wrench == OFF and arrow_after and moved1 == 0
          and v_auto == INSERT and moved2 == 0
          and use2.get("ok") and v_active == EXTRACT and arrow_in
          and src_end == {} and dst_end == {"minecraft:iron_ingot": 2})
    check("Puerto pausado (off) sigue gris al girar la flecha; al reactivar manda la flecha nueva y el despacho cambia",
          ok, f"pausa={v_paused}/{v_after_wrench} flecha_out={arrow_after} auto={v_auto} "
              f"activo={v_active} flecha_in={arrow_in} final=({src_end},{dst_end})")


def test_filters_preserved_and_dispatch(rc, check):
    setup_two_barrels(rc, west_arrow="in", east_arrow="out")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract meta on")
    rc.cmd(f"linepipes port {pos(PIPE)} west insert add minecraft:copper_ingot")
    rc.cmd(f"linepipes port {pos(PIPE)} west insert blacklist")
    rc.cmd(f"linepipes port {pos(PIPE)} east insert add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(PIPE)} east extract add minecraft:emerald")
    before = (filter_items(rc, PIPE, "west", "Extract"), filter_items(rc, PIPE, "west", "Insert"),
              filter_items(rc, PIPE, "east", "Extract"), filter_items(rc, PIPE, "east", "Insert"))
    # Alternar flechas (modo por flecha) ida y vuelta y comprobar que nada se pierde.
    rc.cmd(f"linepipes arrow {pos(PIPE)} west out")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    after = (filter_items(rc, PIPE, "west", "Extract"), filter_items(rc, PIPE, "west", "Insert"),
             filter_items(rc, PIPE, "east", "Extract"), filter_items(rc, PIPE, "east", "Insert"))
    flags = (filter_flag(rc, PIPE, "west", "Extract", "MatchNbt"),
             filter_flag(rc, PIPE, "west", "Insert", "Whitelist"))
    rc.cmd(f"item replace block {pos(SRC)} container.0 with minecraft:iron_ingot 3")
    rc.cmd(f"item replace block {pos(SRC)} container.1 with minecraft:copper_ingot 2")
    time.sleep(0.1)
    run_cycles(rc, PIPE, 10)
    time.sleep(0.2)
    src_mid, dst_mid = count_items(rc, SRC), count_items(rc, DST)
    # Cambiar de sentido: west out (insertar a SRC con filtro de insercion copper), east in
    # (extraer de DST con filtro de extraccion east emerald: no debe sacar hierro).
    rc.cmd(f"linepipes arrow {pos(PIPE)} west out")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east in")
    run_cycles(rc, PIPE, 6)
    time.sleep(0.2)
    src_rev, dst_rev = count_items(rc, SRC), count_items(rc, DST)
    # Volver al sentido original: el hierro de DST no sale por east (filtro emerald),
    # pero SRC conserva su hierro y el cobre quedo bloqueado por el filtro de extraccion west.
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    run_cycles(rc, PIPE, 6)
    time.sleep(0.2)
    src_end, dst_end = count_items(rc, SRC), count_items(rc, DST)
    ok = (before == after
          and before[0] == [("minecraft:iron_ingot", 1)]
          and before[1] == [("minecraft:copper_ingot", 1)]
          and before[2] == [("minecraft:emerald", 1)]
          and before[3] == [("minecraft:iron_ingot", 1)]
          and flags == (True, False)
          and src_mid == {"minecraft:copper_ingot": 2} and dst_mid == {"minecraft:iron_ingot": 3}
          and src_rev == {"minecraft:copper_ingot": 2} and dst_rev == {"minecraft:iron_ingot": 3}
          and src_end == {"minecraft:copper_ingot": 2} and dst_end == {"minecraft:iron_ingot": 3})
    check("Filtros de extraccion e insercion se conservan al alternar la flecha y cada modo aplica su propio filtro en el despacho",
          ok, f"antes={before} despues={after} flags={flags} "
              f"ida=({src_mid},{dst_mid}) vuelta=({src_rev},{dst_rev}) final=({src_end},{dst_end})")


def test_drops_both_filters_after_switch(rc, bot, check):
    setup_single_port(rc, mode="pull")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract meta on")
    rc.cmd(f"linepipes port {pos(PIPE)} west insert add minecraft:gold_ingot")
    rc.cmd(f"linepipes port {pos(PIPE)} west insert blacklist")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west out")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    bot_reset(rc, bot, x=4.5, z=0.5)
    kill_drops(rc)
    removed = bot.cmd(f"REMOVE {pos(PIPE)} {WEST}")
    time.sleep(0.3)
    player = player_items(rc)
    ground = drops(rc, PIPE, radius=5)
    ports = port_bytes(rc, PIPE)
    left_extract = filter_items(rc, PIPE, "west", "Extract")
    left_insert = filter_items(rc, PIPE, "west", "Insert")
    def total(sources, item):
        return sum(source.get(item, 0) for source in sources)
    ok_remove = (removed.get("ok") and ports[WEST] == "0b"
                 and player.get("linepipes:port") == 1
                 and total([player, ground], "minecraft:iron_ingot") == 0
                 and total([player, ground], "minecraft:gold_ingot") == 0
                 and total([player, ground], "linepipes:port") == 1
                 and "linepipes:port" not in ground
                 and left_extract == [] and left_insert == [])
    # Reinstalar, volver a llenar ambos filtros, alternar y romper el tubo.
    rc.cmd(f"linepipes port {pos(PIPE)} west install")
    rc.cmd(f"linepipes port {pos(PIPE)} west extract add minecraft:iron_ingot")
    rc.cmd(f"linepipes port {pos(PIPE)} west insert add minecraft:gold_ingot")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west out")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    before_break_player = player_items(rc)
    kill_drops(rc)
    rc.cmd(f"setblock {pos(PIPE)} minecraft:air")
    time.sleep(0.3)
    ground2 = drops(rc, PIPE, radius=5)
    player2 = player_items(rc)
    # H8-F6: al romper la tuberia el puerto y ambos filtros NO caen ni se
    # destruyen; quedan en el bloque suelto loose_attachment de la posicion.
    loose = "passed" in rc.cmd(f"execute if block {pos(PIPE)} linepipes:loose_attachment").lower()
    loose_ports = port_bytes(rc, PIPE)[WEST] == "1b"
    gained = {key: player2.get(key, 0) - before_break_player.get(key, 0)
              for key in set(player2) | set(before_break_player)}
    ok_break = (loose and loose_ports and ground2.get("linepipes:port", 0) == 0
                and all(gained.get(key, 0) == 0
                        for key in ("linepipes:port", "minecraft:iron_ingot", "minecraft:gold_ingot"))
                and player2.get("linepipes:port") == 1)
    ok = ok_remove and ok_break
    check("Drops tras alternar modo: quitar puerto devuelve el puerto y tira ambos filtros; romper el tubo (H8-F6) conserva puerto y filtros en loose_attachment sin soltar nada",
          ok, f"quitar=({ports[WEST]},{player},{ground},{left_extract},{left_insert}) "
              f"romper=({ground2},{player2},loose={loose},ports={loose_ports})")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    # Estaticas primero.
    test_renderer_mapping_and_check_models(check)
    test_single_view_layout_and_ellipsis(check)
    test_translations_v060(check)
    test_version_and_docs(check)

    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        test_arrow_mode_and_visuals(rc, check)
        test_filters_preserved_and_dispatch(rc, check)
        if bot_available():
            bot = PortBot()
            try:
                test_wrench_flips_arrow_and_visual(rc, bot, check)
                test_gui_extraction_single_view(rc, bot, check)
                test_gui_insertion_single_view(rc, bot, check)
                test_quickmove_visible_filter_full(rc, bot, check)
                test_dispatch_follows_arrows_via_wrench(rc, bot, check)
                test_paused_port_across_wrench(rc, bot, check)
                test_drops_both_filters_after_switch(rc, bot, check)
            finally:
                bot.close()
        else:
            skipped = [
                "Llave en cara con puerto: in<->out cambia Visuals al instante (ambar<->azul); pausado sigue off",
                "GUI extraccion: solo vista Extraccion (39 casillas con el puerto de cobre, filtro extraccion visible), botones 0/2/3 y rechazo de controles de insercion",
                "GUI insercion: unica columna, botones 1/4/5 y prioridad/orden 8..11, rechazo de extraccion, shift-clic a casilla visible y vuelta",
                "Filtro visible lleno (3/3) no usa el filtro oculto; al girar la flecha a insercion el mismo shift-clic usa la casilla 0 y conserva extraccion",
                "Despacho por modo de flecha con la llave: oeste in saca de SRC a DST; ambas out no mueven; este in devuelve todo a SRC",
                "Puerto pausado (off) sigue gris al girar la flecha; al reactivar manda la flecha nueva y el despacho cambia",
                "Drops tras alternar modo: quitar puerto devuelve el puerto y tira ambos filtros; romper el tubo tira puerto y ambos filtros sin duplicar",
            ]
            for name in skipped:
                check(name, None, "OMITIDA: falta node o tools/bot/node_modules/mineflayer")
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN v0.6.0 ===")
    failed = 0
    skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag = "OMITIDA"
            skipped += 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}" + (f" {note}" if note and not ok else ""))
        if not ok and note:
            print(f"    detalle: {note}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
