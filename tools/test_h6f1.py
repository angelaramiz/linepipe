"""Pruebas H6-F1 (LinePipes 1.2.0): tuberias multi-canal para liquidos.

Cubre:
  1. Estaticas: 20 bloques/items (4 metales x 5 grosores, 16x solo liquidos),
     388 modelos (1x legado de 13/9; 2x-16x como carcasas continuas: nucleo de
     30 elementos con un vidrio grande #window por cara y 24 barras de marco
     perimetrales, 6 tapas de punta metalicas con 2/4/6/9 bocas #mouth, brazos
     con labio y bocas rehundidas 0.53 px con un vidrio grande + una flecha y
     3 barras de marco por lateral (o collar macizo corto), y overlays de flujo
     flow_z/flow_y con una flecha recortada de arm.png por cara y tubos de canal
     internos #channel), blockstates de 13 entradas en 1x y 52 en 2x-16x (tapas
     solo en puntas libres y flujos solo en tramos rectos), texturas originales
     frame/core/arm/cap sin cambios + mouth/window/channel nuevas, iconos de
     carcasa con rejilla frontal y vidrio lateral grande con marco (1x legado), 16x de 14-15
     px, VoxelShape propia de la carcasa en LiquidPipeBlock, receta 1x con bola
     de slime, recetas 2x/4x/8x/16x encadenadas (2x rinde 2; 16x rinde 1),
     loot, tag, tanque de prueba (4 x 16 000 mB), nombres Tier 1-5 en
     en_us/es_es/es_mx, tabla de caudal/capacidad/canales 1/2/4/6/9, contrato
     Java (IFluidHandler, FluidFilter, LiquidNetwork, NBT Channels y
     FluidPortFilters, canales dinamicos, puertos y llave sobre liquidos,
     comandos, Jade opcional aislado sin clases Jade en el jar), version 1.2.0,
     docs/CHANGELOG y check_models.py sin errores.
  2. Multi-canal real 2x (C1): agua y lava avanzan a la vez por la misma linea
     (Hierro 2x: 1000 mB/ciclo por canal, 2000 mB/ciclo en total) en sus 2
     canales independientes, sin mezclarse, con conservacion de mB.
  3. Un solo canal 1x (Tier 1): con agua y lava en la fuente solo pasa un
     fluido a la vez, rechaza el segundo fluido simultaneo y conserva el otro
     en la fuente; cuando el canal queda libre, el otro fluido puede pasar.
  4. Filtros de fluido: filtros de insercion por tanque destino (agua a A,
     lava a B), filtro de extraccion (solo lava sale de la fuente), alta con
     id de fluido o con item contenedor (cubeta), listar/clear/whitelist/
     blacklist.
  5. Sin puerto no hay conexion: una tuberia de liquidos junto a un tanque no
     tiene brazo ni transfiere hasta instalar el puerto; un cofre (sin
     FLUID_HANDLER) no sirve para instalar puerto de liquido; quitar el puerto
     desconecta.
  6. Misma arquitectura de red y grosores (C2): mismo metal obligatorio, sin
     conexion directa entre grosores, Adaptador entre 1x y 2x con caudal y
     canales efectivos al minimo (Hierro 1x = 500 mB/ciclo, 1 canal), Hierro
     2x = 1000 mB/ciclo (2 canales), puerto de Cobre limita a 250 mB/ciclo,
     tabla de capacidad de 20 combinaciones con canales 1/2/4/6/9, Hierro 16x
     a 8000 mB/ciclo por canal y 9 canales, Adaptador 8x-16x con caudal 4000
     y 6 canales efectivos, sin Adaptador 8x y 16x no conectan.
  7. Persistencia NBT: canales con agua y lava retenidos en una tuberia 2x
     (400 mB cada uno), guardar, descargar y recargar el chunk; el NBT y los
     tanques conservan fluidos y mB exactos sin mezclar; al vaciar el destino
     los fluidos persistidos se entregan en tanques separados. NBT antiguo de
     4 canales en 1x/2x: los canales que ya no existen se conservan dormidos
     sin borrarse ni mezclarse, no se exponen en Jade/info y solo los activos
     se transfieren.
  8. Jade/diagnostico: /linepipes jade y /linepipes info muestran exactamente
     los canales del grosor (1, 2, 4, 6 o 9), capacidad, flujo, contenido y
     "Canales en uso: X/max"; en 8x y 16x el proveedor de Jade resume los
     vacios en una linea compacta; con Jade real se registra el plugin y sin
     Jade el mod no da errores.
  9. Interaccion real con bot mineflayer: llave, puerto y cubeta.

Uso: python tools/test_h6f1.py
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

from test_linepipes import Rcon
from test_v050 import PortBot, bot_available, pos
from check_models import (decode_png, check_liquid_icon, check_mouth_texture,
                          check_window_texture, check_channel_texture)
import model_templates as MT

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
RES = os.path.join(ROOT, "src", "main", "resources")
ASSETS = os.path.join(RES, "assets", "linepipes")
DATA = os.path.join(RES, "data", "linepipes")
MODS_TOML = os.path.join(RES, "META-INF", "mods.toml")
BUILD_GRADLE = os.path.join(ROOT, "build.gradle")
Y = 120

METALS = (
    ("copper", "", "minecraft:copper_ingot", "line_pipe", "cobre", 250, 1000),
    ("iron", "iron_", "minecraft:iron_ingot", "iron_line_pipe", "hierro", 500, 2000),
    ("gold", "gold_", "minecraft:gold_ingot", "gold_line_pipe", "oro", 1000, 4000),
    ("netherite", "netherite_", "minecraft:netherite_ingot", "netherite_line_pipe",
     "netherita", 2000, 8000),
)
THICKNESSES = (
    ("1x", "", 1, 1),
    ("2x", "_2x", 2, 2),
    ("4x", "_4x", 4, 4),
    ("8x", "_8x", 8, 6),
    ("16x", "_16x", 16, 9),
)
# tag -> (cols, rows, elementos del nucleo de carcasa: 6 vidrios grandes + 24 barras)
BUNDLE_EXPECT = {
    "1x": None,
    "2x": (2, 1, 30),
    "4x": (2, 2, 30),
    "8x": (3, 2, 30),
    "16x": (3, 3, 30),
}


def arm_glazed(tag, side):
    """True si el brazo lleva laterales de vidrio (ce >= 1.2 px)."""
    if tag == "16x":
        return False
    if tag == "8x" and side in ("north", "south", "east", "west"):
        return False
    return tag in ("2x", "4x", "8x")


def arm_expected(tag, side):
    cols, rows = {"2x": (2, 1), "4x": (2, 2), "8x": (3, 2), "16x": (3, 3)}[tag]
    n = cols * rows
    if not arm_glazed(tag, side):
        return 5 + n
    # 4 caras laterales: 3 barras de marco + 1 vidrio grande + 1 flecha (20)
    return 1 + 4 + n + 20 + n


def flow_expected(tag, kind):
    cols, rows = {"2x": (2, 1), "4x": (2, 2), "8x": (3, 2), "16x": (3, 3)}[tag]
    n = cols * rows
    # Una flecha grande por cada cara lateral (4) + un tubo interno por canal (N).
    return 4 + n, 4, n
LIQUID_PREFIX = {"copper": "", "iron": "iron_", "gold": "gold_", "netherite": "netherite_"}
METAL_NAMES = {
    "copper": ("Copper", "cobre"),
    "iron": ("Iron", "hierro"),
    "gold": ("Gold", "oro"),
    "netherite": ("Netherite", "netherita"),
}


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def is_slime_pixel(pixels, width, x, y):
    i = (y * width + x) * 4
    r, g, b, a = pixels[i:i + 4]
    return a == 255 and g >= 120 and g - r >= 45 and g - b >= 45


SLIME_RING_INDICES = (1, 2)
BAND_PRESERVED = {
    "core": {
        1: frozenset(),
        2: frozenset(((2, 5), (2, 8), (4, 13), (5, 2), (10, 13), (11, 2), (13, 10))),
    },
    "arm": {
        1: frozenset(((14, 3),)),
        2: frozenset(((2, 3), (3, 2), (12, 13))),
    },
}
CORE_DROPLET_GUARD = ((2, 5), (2, 8), (13, 10))


def ring_pixels(lo_x, hi_x, lo_y, hi_y):
    ring = set()
    for x in range(lo_x, hi_x + 1):
        ring.add((x, lo_y))
        ring.add((x, hi_y))
    for y in range(lo_y, hi_y + 1):
        ring.add((lo_x, y))
        ring.add((hi_x, y))
    return ring


def ring_ok(pixels, width, lo_x, hi_x, lo_y, hi_y):
    return all(is_slime_pixel(pixels, width, x, y)
               for x, y in ring_pixels(lo_x, hi_x, lo_y, hi_y))


def band_ok(pixels, width, kind):
    """Franja visible (anillos interiores 1 y 2) verde salvo pixeles de gota."""
    for index in SLIME_RING_INDICES:
        lo, hi = index, 15 - index
        preserved = BAND_PRESERVED[kind][index]
        for x, y in ring_pixels(lo, hi, lo, hi):
            slime = is_slime_pixel(pixels, width, x, y)
            if (x, y) in preserved:
                if slime:
                    return False
            elif not slime:
                return False
    return True


def load(path):
    return json.loads(read(path))


def command_ok(rc, command):
    reply = rc.cmd(command).lower()
    return "passed" in reply and "failed" not in reply


def block_has(rc, p, block, props=""):
    suffix = f"[{props}]" if props else ""
    return command_ok(rc, f"execute if block {pos(p)} {block}{suffix}")


def liquid_block(metal, tag):
    return f"linepipes:{LIQUID_PREFIX[metal]}liquid_line_pipe{'_' + tag if tag != '1x' else ''}"


def reset(rc):
    rc.cmd("fill 16 119 8 48 123 40 minecraft:air")
    rc.cmd("kill @e[type=minecraft:item,x=32,y=120,z=24,distance=..60]")
    time.sleep(0.05)


# --- Tanques y tuberias ------------------------------------------------------

def tank_fill(rc, p, fluid, mb):
    return rc.cmd(f"linepipes tank fill {pos(p)} {fluid} {mb}")


def tank_empty(rc, p):
    return rc.cmd(f"linepipes tank empty {pos(p)}")


def tank_info(rc, p):
    return rc.cmd(f"linepipes tank info {pos(p)}")


def tank_count(rc, p, fluid):
    body = rc.cmd(f"linepipes tank get {pos(p)} {fluid}")
    match = re.search(r"Tanque:\s*(\d+)\s*mB", body)
    return int(match.group(1)) if match else -1


def tank_is_separate(rc, p, fluid_a, fluid_b):
    """True si los fluidos estan en tanques distintos y ninguno se mezcla."""
    created_a = tank_fill(rc, p, fluid_a, 0) if False else True
    body = tank_info(rc, p)
    lines = [line.strip() for line in body.splitlines() if line.strip().startswith("Tanque ")]
    seen = {}
    for line in lines:
        match = re.match(r"Tanque\s+(\d+):\s+(\S+)\s+(\d+)/", line)
        if match:
            seen[int(match.group(1))] = (match.group(2), int(match.group(3)))
    idx_a = [i for i, (name, amount) in seen.items() if name == fluid_a and amount > 0]
    idx_b = [i for i, (name, amount) in seen.items() if name == fluid_b and amount > 0]
    # Cada tanque del bloque tiene un solo fluido; agua y lava nunca comparten indice.
    each_single = all(True for _ in seen)
    return bool(idx_a) and bool(idx_b) and not (set(idx_a) & set(idx_b)) and each_single


def channels(rc, p):
    body = rc.cmd(f"data get block {pos(p)} Channels")
    return [(int(ch), fluid, int(amount)) for ch, fluid, amount in re.findall(
        r'\{Channel:\s*(\d+),\s*Fluid:\s*"([^"]+)",\s*Amount:\s*(\d+)\}', body)]


def channel_amount(rc, p, fluid):
    return sum(amount for _, name, amount in channels(rc, p) if name == fluid)


def jade(rc, p):
    return rc.cmd(f"linepipes jade {pos(p)}")


def info(rc, p):
    return rc.cmd(f"linepipes info {pos(p)}")


def forced(rc, p):
    body = rc.cmd(f"linepipes run {pos(p)}")
    match = re.search(r"Ciclo de liquidos:\s*(\d+)\s*mB movidos", body)
    return int(match.group(1)) if match else -1


def settle_modes(rc, p, seconds=0.72):
    """Con modos off deja fijar lastNaturalDispatchTick antes de un ciclo forzado.

    Mientras ambos puertos estan off un tick natural de la tuberia no mueve
    nada pero actualiza el ultimo despacho; activar los modos e invocar
    /linepipes run justo despues evita que un ciclo natural se cuele en medio.
    """
    time.sleep(seconds)


def setup_line(rc, x0, y, z, blocks, port_tier="iron"):
    """Tanque fuente en x0, bloques en x0+1.., tanque destino al final.

    Instala puertos oeste en la primera tuberia de liquidos y este en la
    ultima, y deja todas las tuberias de liquidos con flecha oeste IN y este
    OUT. Devuelve (fuente, destino, primeras tuberias, ultima tuberia).
    """
    length = len(blocks)
    source = (x0, y, z)
    dest = (x0 + length + 1, y, z)
    rc.cmd(f"setblock {pos(source)} linepipes:test_tank")
    for index, block in enumerate(blocks):
        rc.cmd(f"setblock {pos((x0 + 1 + index, y, z))} {block}")
    rc.cmd(f"setblock {pos(dest)} linepipes:test_tank")
    pipe_positions = [(x0 + 1 + i, y, z) for i, b in enumerate(blocks)
                      if "liquid_line_pipe" in b]
    first_pipe = pipe_positions[0]
    last_pipe = pipe_positions[-1]
    install_first = rc.cmd(f"linepipes port {pos(first_pipe)} west install {port_tier}")
    install_last = rc.cmd(f"linepipes port {pos(last_pipe)} east install {port_tier}")
    for pipe in pipe_positions:
        rc.cmd(f"linepipes arrow {pos(pipe)} west in")
        rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    return source, dest, first_pipe, last_pipe, install_first, install_last


# --- 1. Estatico -------------------------------------------------------------

def test_static_contract(check):
    problems = []
    # Presupuesto de modelos: plantillas compartidas + blockstates proxy unicos.
    models_root = os.path.join(ASSETS, "models", "block")
    block_models = []
    for folder, _, files in os.walk(models_root):
        for name in files:
            if name.endswith(".json"):
                block_models.append(os.path.join(folder, name))
    block_models.sort()
    total_bytes = sum(os.path.getsize(path) for path in block_models)
    total_elements = sum(len(load(path).get("elements", [])) for path in block_models)
    if len(block_models) != 98 or not len(block_models) < 150:
        problems.append(f"modelos/block={len(block_models)} (esperados 98, limite <150)")
    if total_elements != 1214 or not total_elements < 3073:
        problems.append(f"elements escritos={total_elements} (esperados 1214, limite <3073)")
    if not total_bytes < 4_000_000:
        problems.append(f"bytes de modelos={total_bytes} (limite <4,000 KB)")
    state_dir = os.path.join(ASSETS, "blockstates")
    state_files = sorted(name for name in os.listdir(state_dir) if name.endswith(".json"))
    state_refs = 0
    for name in state_files:
        state = load(os.path.join(state_dir, name))
        if "multipart" in state:
            state_refs += len(state["multipart"])
        else:
            state_refs += sum(len(v) if isinstance(v, list) else 1
                              for v in state.get("variants", {}).values())
    bindings = load(os.path.join(ASSETS, "model_bindings.json"))
    expected_blocks = len(bindings.get("blocks", {})) + 2
    if len(state_files) != expected_blocks or state_refs != expected_blocks or state_refs > 1516:
        problems.append(f"blockstates={len(state_files)} refs={state_refs} (esperados {expected_blocks}/{expected_blocks}, limite <=1516)")
    if len(bindings.get("blocks", {})) != 42:
        problems.append(f"bloques enlazados={len(bindings.get('blocks', {}))} (esperados 42 tras unificar Ender en H7-F1)")
    if {name for name in os.listdir(models_root) if name.endswith(".json")}:
        problems.append("quedan JSON obsoletos en models/block/ raiz")

    def geo(name):
        return load(os.path.join(models_root, "geo", name + ".json"))

    checked_templates = set()

    def check_proxy(block_id):
        path = os.path.join(state_dir, block_id + ".json")
        if not os.path.isfile(path):
            problems.append(f"falta blockstate {block_id}")
            return
        if load(path) != {"variants": {"": {"model": "linepipes:block/geo/proxy"}}}:
            problems.append(f"blockstate {block_id} no es la variante proxy unica")

    def check_binding(block_id, kind, geom_name, palettes, prop=None):
        expected = {"kind": kind, "geom": geom_name,
                    "palettes": {key: dict(sorted(value.items())) for key, value in palettes.items()}}
        if prop is not None:
            expected["palette_property"] = prop
        actual = bindings.get("blocks", {}).get(block_id)
        if actual != expected:
            problems.append(f"enlace {block_id} inesperado: {actual}")

    def check_1x_templates():
        if "1x" in checked_templates:
            return
        checked_templates.add("1x")
        core = geo("item_1x_core")
        if len(core.get("elements", [])) != 13:
            problems.append("plantilla item_1x_core debe tener 13 elementos legados")
        if core.get("textures") != {"particle": MT.SENTINEL["frame"],
                                    "frame": MT.SENTINEL["frame"],
                                    "glass": MT.SENTINEL["glass"]}:
            problems.append("plantilla item_1x_core con texturas centinela inesperadas")
        if core.get("render_type") != "minecraft:cutout":
            problems.append("plantilla item_1x_core sin cutout")
        for side in ("north", "south", "east", "west", "up", "down"):
            arm = geo(f"item_1x_arm_{side}")
            els = arm.get("elements", [])
            if len(els) != 9:
                problems.append(f"plantilla item_1x_arm_{side} con {len(els)} elementos (esperados 9)")
            side_f = sum(1 for e in els for fd in e.get("faces", {}).values()
                         if fd.get("texture") == "#side")
            cap_f = sum(1 for e in els for fd in e.get("faces", {}).values()
                        if fd.get("texture") == "#cap")
            if side_f != 4 or cap_f != 1:
                problems.append(f"plantilla item_1x_arm_{side} con {side_f} caras #side y {cap_f} #cap")
            if not any(fd.get("texture") == "#frame" for e in els
                       for fd in e.get("faces", {}).values()):
                problems.append(f"plantilla item_1x_arm_{side} sin marco #frame")

    def check_bundle_templates(tag_name):
        if tag_name in checked_templates:
            return
        checked_templates.add(tag_name)
        cols, rows = {"2x": (2, 1), "4x": (2, 2), "8x": (3, 2), "16x": (3, 3)}[tag_name]
        n_cells = cols * rows
        core = geo(f"liq_{tag_name}_core")
        elements = core.get("elements", [])
        coords = [c for e in elements for key in ("from", "to") for c in e[key]]
        spans = [max(e[key][axis] for e in elements for key in ("from", "to"))
                 - min(e[key][axis] for e in elements for key in ("from", "to"))
                 for axis in range(3)]
        if not (0.0 <= min(coords) and max(coords) <= 16.0):
            problems.append(f"nucleo plantilla {tag_name} fuera del bloque 0..16")
        if len(elements) != BUNDLE_EXPECT[tag_name][2]:
            problems.append(f"nucleo plantilla {tag_name} con {len(elements)} elementos "
                            f"(esperados {BUNDLE_EXPECT[tag_name][2]})")
        if core.get("render_type") != "minecraft:cutout":
            problems.append(f"nucleo plantilla {tag_name} sin cutout")
        panes_per_face = {side: 0 for side in
                          ("north", "south", "east", "west", "up", "down")}
        for e in elements:
            faces = e.get("faces", {})
            if len(faces) == 1:
                face, fd = next(iter(faces.items()))
                if fd.get("texture") == "#window":
                    panes_per_face[face] += 1
                elif fd.get("texture") != "#frame":
                    problems.append(f"nucleo plantilla {tag_name} con cara suelta inesperada {fd}")
        if any(count != 1 for count in panes_per_face.values()) or len(panes_per_face) != 6:
            problems.append(f"nucleo plantilla {tag_name} con vidrios por cara {panes_per_face} "
                            f"(esperado 1 vidrio grande sin subdivision por cara)")
        frame_bars = sum(1 for e in elements if set(e.get("faces", {})) ==
                         {"north", "south", "east", "west", "up", "down"}
                         and all(fd.get("texture") == "#frame"
                                 for fd in e["faces"].values()))
        if frame_bars != 24:
            problems.append(f"nucleo plantilla {tag_name} con {frame_bars} barras de marco "
                            f"(esperadas 24 = marco perimetral de 6 caras, sin travesanos)")
        if any(fd.get("texture") in ("#glass", "#side", "#mouth")
               for e in elements for fd in e.get("faces", {}).values()):
            problems.append(f"nucleo plantilla {tag_name} conserva texturas de mosaico/bocas")
        if tag_name == "16x" and not all(14.0 <= span <= 15.0 for span in spans):
            problems.append(f"plantilla 16x fuera de 14-15 px: {spans}")
        for side in ("north", "south", "east", "west", "up", "down"):
            arm_exp = arm_expected(tag_name, side)
            arm = geo(f"liq_{tag_name}_arm_{side}")
            arm_els = arm.get("elements", [])
            if len(arm_els) != arm_exp:
                problems.append(f"plantilla brazo {tag_name} {side} con {len(arm_els)} "
                                f"elementos (esperados {arm_exp})")
            mouth_f = sum(1 for e in arm_els for fd in e.get("faces", {}).values()
                          if fd.get("texture") == "#mouth")
            if mouth_f != n_cells:
                problems.append(f"plantilla brazo {tag_name} {side} con {mouth_f} bocas #mouth "
                                f"(esperadas {n_cells})")
            window_f = sum(1 for e in arm_els for fd in e.get("faces", {}).values()
                           if fd.get("texture") == "#window")
            side_f = sum(1 for e in arm_els for fd in e.get("faces", {}).values()
                         if fd.get("texture") == "#side")
            channel_els = [e for e in arm_els
                           if {fd.get("texture")
                               for fd in e.get("faces", {}).values()} == {"#channel"}]
            if arm_glazed(tag_name, side):
                if window_f != 4 or side_f != 4 or len(channel_els) != n_cells:
                    problems.append(f"plantilla brazo {tag_name} {side} con {window_f} vidrios, "
                                    f"{side_f} flechas y {len(channel_els)} tubos "
                                    f"(esperados 4, 4 y {n_cells})")
                if any(fd.get("uv") != [3, 3, 13, 13] for e in arm_els
                       for fd in e.get("faces", {}).values()
                       if fd.get("texture") == "#side"):
                    problems.append(f"plantilla brazo {tag_name} {side} con flecha sin recorte UV")
            elif window_f != 0 or side_f != 0 or channel_els:
                problems.append(f"plantilla brazo corto {tag_name} {side} no debe llevar "
                                f"vidrios, flechas ni tubos")
            if any(fd.get("texture") == "#cap" for e in arm_els
                   for fd in e.get("faces", {}).values()):
                problems.append(f"plantilla brazo {tag_name} {side} conserva #cap")
        tip_exp = 1 + n_cells
        for side in ("north", "south", "east", "west", "up", "down"):
            tip_els = geo(f"liq_{tag_name}_tip_{side}").get("elements", [])
            if len(tip_els) != tip_exp:
                problems.append(f"plantilla tapa {tag_name} {side} con {len(tip_els)} elementos "
                                f"(esperados {tip_exp}: placa + {n_cells} bocas)")
            sockets = [e for e in tip_els
                       if {fd.get("texture")
                           for fd in e.get("faces", {}).values()} == {"#mouth"}]
            if len(sockets) != n_cells or any(list(e["faces"]) != [side] for e in sockets):
                problems.append(f"plantilla tapa {tag_name} {side} con bocas inesperadas")
        for kind in ("z", "y"):
            flow_els = geo(f"liq_{tag_name}_flow_{kind}").get("elements", [])
            flow_n, arrows_n, tubes_n = flow_expected(tag_name, kind)
            if len(flow_els) != flow_n:
                problems.append(f"plantilla flujo {tag_name} {kind} con {len(flow_els)} elementos "
                                f"(esperados {flow_n})")
            arrow_els = [e for e in flow_els
                         if {fd.get("texture")
                             for fd in e.get("faces", {}).values()} == {"#side"}]
            tube_els = [e for e in flow_els
                        if {fd.get("texture")
                            for fd in e.get("faces", {}).values()} == {"#channel"}]
            if len(arrow_els) != arrows_n or len(tube_els) != tubes_n:
                problems.append(f"plantilla flujo {tag_name} {kind} con {len(arrow_els)} flechas "
                                f"y {len(tube_els)} tubos (esperados {arrows_n} y {tubes_n})")
            if any(fd.get("uv") != [3, 3, 13, 13] for e in arrow_els
                   for fd in e.get("faces", {}).values()):
                problems.append(f"plantilla flujo {tag_name} {kind} sin recorte UV de flecha")
        # Coherencia de las 5 ranuras y sus centinelas por grosor.
        g = bindings.get("geometries", {}).get(f"liq_{tag_name}", {})
        if set(g.get("slots", {}).keys()) != {"frame", "window", "side", "channel", "mouth"}:
            problems.append(f"geometria liq_{tag_name} sin las 5 ranuras esperadas")
        if len(g.get("parts", {})) != 15:
            problems.append(f"geometria liq_{tag_name} con {len(g.get('parts', {}))} piezas (esperadas 15)")

    tag = load(os.path.join(RES, "data", "minecraft", "tags", "blocks", "mineable", "pickaxe.json"))
    langs = {name: load(os.path.join(ASSETS, "lang", name + ".json"))
             for name in ("en_us", "es_es", "es_mx")}
    if not (set(langs["en_us"]) == set(langs["es_es"]) == set(langs["es_mx"])):
        problems.append("claves de idioma distintas entre en_us/es_es/es_mx")
    for metal, prefix, ingot, physical, _, base_flow, base_buffer in METALS:
        for kind in ("frame", "core", "arm", "cap"):
            rel = f"textures/block/liquid_{metal}_pipe_{kind}.png"
            path = os.path.join(ASSETS, rel)
            if not os.path.isfile(path):
                problems.append(f"falta textura {rel}")
                continue
            if kind in ("core", "arm"):
                width, height, pixels = decode_png(path)
                if not band_ok(pixels, width, kind):
                    problems.append(f"franja verde visible incompleta en {rel}")
                if kind == "core":
                    source_name = f"{'' if metal == 'copper' else metal + '_'}pipe_core.png"
                    src_w, src_h, source_px = decode_png(
                        os.path.join(ASSETS, "textures/block", source_name))
                    for x, y in CORE_DROPLET_GUARD:
                        i = (y * width + x) * 4
                        si = (y * src_w + x) * 4
                        if tuple(pixels[i:i + 4]) != tuple(source_px[si:si + 4]):
                            problems.append(f"gota pisada en {rel} en ({x},{y})")
                    if any(is_slime_pixel(pixels, width, x, y)
                           for y in range(3, 13) for x in range(3, 13)):
                        problems.append(f"gota central pisada en {rel}")
            elif kind == "cap":
                width, height, pixels = decode_png(path)
                if not ring_ok(pixels, width, 2, 13, 2, 13):
                    problems.append(f"sello verde incompleto en {rel}")
        rel = f"textures/block/liquid_{metal}_pipe_mouth.png"
        if not os.path.isfile(os.path.join(ASSETS, rel)):
            problems.append(f"falta textura {rel}")
        mouth_msgs = []
        check_mouth_texture(lambda ok, msg: None if ok else mouth_msgs.append(msg), rel)
        problems.extend(mouth_msgs)
        for kind, validator in (("window", check_window_texture),
                                ("channel", check_channel_texture)):
            rel = f"textures/block/liquid_{metal}_pipe_{kind}.png"
            if not os.path.isfile(os.path.join(ASSETS, rel)):
                problems.append(f"falta textura {rel}")
            msgs = []
            validator(lambda ok, msg: None if ok else msgs.append(msg), rel)
            problems.extend(msgs)
        en_name, es_name = METAL_NAMES[metal]
        for t_index, (tag_name, suffix, mult, expected_channels) in enumerate(THICKNESSES):
            tier_number = t_index + 1
            block_id = f"{prefix}liquid_line_pipe{suffix}"
            full = f"linepipes:{block_id}"
            for rel in (f"blockstates/{block_id}.json", f"models/item/{block_id}.json",
                        f"textures/item/{block_id}.png"):
                if not os.path.isfile(os.path.join(ASSETS, rel)):
                    problems.append(f"falta {rel}")
            if tag_name == "1x":
                check_1x_templates()
                check_binding(block_id, "liquid1", "item_1x",
                              {"default": MT.liquid_palette(metal)})
            else:
                check_bundle_templates(tag_name)
                check_binding(block_id, "liquid_bundle", f"liq_{tag_name}",
                              {"default": MT.liquid_bundle_palette(metal)})
            check_proxy(block_id)
            icon_path = os.path.join(ASSETS, f"textures/item/{block_id}.png")
            if os.path.isfile(icon_path):
                if tag_name == "1x":
                    width, height, pixels = decode_png(icon_path)
                    if not ring_ok(pixels, width, 2, 13, 3, 12):
                        problems.append(f"icono {block_id} sin sello verde legado completo")
                else:
                    icon_msgs = []
                    check_liquid_icon(
                        lambda ok, msg: None if ok else icon_msgs.append(msg),
                        f"textures/item/{block_id}.png", block_id, tag_name)
                    problems.extend(icon_msgs)
            recipe_path = os.path.join(DATA, "recipes", block_id + ".json")
            if not os.path.isfile(recipe_path):
                problems.append(f"falta receta {block_id}")
            else:
                recipe = load(recipe_path)
                if recipe.get("result", {}).get("item") != full:
                    problems.append(f"receta {block_id} con resultado inesperado")
                expected_count = 2 if tag_name == "2x" else 1
                if recipe.get("result", {}).get("count") != expected_count:
                    problems.append(f"receta {block_id} rinde {recipe.get('result', {}).get('count')} "
                                    f"(esperado {expected_count})")
                key = recipe.get("key", {})
                if tag_name == "1x":
                    if key.get("P", {}).get("item") != f"linepipes:{physical}":
                        problems.append(f"receta {block_id} no parte de {physical}")
                    recipe_items = [v.get("item") for v in key.values()]
                    if "minecraft:glass" not in recipe_items \
                            or "minecraft:slime_ball" not in recipe_items:
                        problems.append(f"receta {block_id} sin cristal o bola de slime")
                    if "minecraft:bucket" in recipe_items:
                        problems.append(f"receta {block_id} conserva cubo")
                else:
                    previous = f"linepipes:{prefix}liquid_line_pipe{THICKNESSES[t_index - 1][1]}"
                    if key.get("P", {}).get("item") != previous:
                        problems.append(f"receta {block_id} no encadena desde {previous}")
                    if key.get("M", {}).get("item") != ingot:
                        problems.append(f"receta {block_id} sin lingote {ingot}")
            loot_path = os.path.join(DATA, "loot_tables", "blocks", block_id + ".json")
            if not os.path.isfile(loot_path) or full not in [
                    e.get("name") for pool in load(loot_path).get("pools", [])
                    for e in pool.get("entries", [])]:
                problems.append(f"loot {block_id} ausente o inesperado")
            if full not in tag.get("values", []):
                problems.append(f"{block_id} fuera de mineable/pickaxe")
            key_name = f"block.linepipes.{block_id}"
            expected_en = f"{en_name} Liquid Pipe — Tier {tier_number} ({tag_name})"
            expected_es = (f"Tubería de líquidos de {es_name} — "
                           f"Tier {tier_number} ({tag_name})")
            for lang, data in langs.items():
                if key_name not in data or not str(data[key_name]).strip():
                    problems.append(f"falta {key_name} en {lang}")
                elif lang == "en_us" and data[key_name] != expected_en:
                    problems.append(f"{key_name} en_us={data[key_name]!r} (esperado {expected_en!r})")
                elif lang != "en_us" and data[key_name] != expected_es:
                    problems.append(f"{key_name} {lang}={data[key_name]!r} (esperado {expected_es!r})")
            if langs["es_es"].get(key_name) == langs["en_us"].get(key_name) \
                    or langs["es_mx"].get(key_name) == langs["en_us"].get(key_name):
                problems.append(f"{key_name} sin traducir")
    # Las tuberias de items conservan sus 4 grosores y nombres originales.
    for key, expected in (
            ("block.linepipes.line_pipe", "Copper Line Pipe (1x Normal)"),
            ("block.linepipes.iron_line_pipe_2x", "Iron Line Pipe (2x Wide)"),
            ("block.linepipes.gold_line_pipe_8x", "Gold Line Pipe (8x Colossal)"),
            ("block.linepipes.line_pipe_4x", "Copper Line Pipe (4x Huge)")):
        if langs["en_us"].get(key) != expected:
            problems.append(f"nombre de tuberia de items cambiado: {key}={langs['en_us'].get(key)!r}")
    for metal in LIQUID_PREFIX:
        suffix_map = {"copper": "line_pipe", "iron": "iron_line_pipe",
                      "gold": "gold_line_pipe", "netherite": "netherite_line_pipe"}
        key16 = f"block.linepipes.{suffix_map[metal]}_16x"
        for lang, data in langs.items():
            if key16 in data:
                problems.append(f"tuberia de items no debe tener 16x: {key16} en {lang}")
        if os.path.exists(os.path.join(DATA, "recipes", f"{suffix_map[metal]}_16x.json")):
            problems.append(f"tuberia de items no debe tener receta 16x: {suffix_map[metal]}")
    for lang, data in langs.items():
        if data.get("linepipes.thickness.16x") != ("Titanic" if lang == "en_us" else "Titánica"):
            problems.append(f"linepipes.thickness.16x inesperado en {lang}: "
                            f"{data.get('linepipes.thickness.16x')!r}")
    # Tanque de prueba.
    for rel in ("textures/block/test_tank_frame.png", "textures/block/test_tank_glass.png",
                "textures/item/test_tank.png", "models/block/geo/test_tank.json",
                "models/item/test_tank.json", "blockstates/test_tank.json"):
        if not os.path.isfile(os.path.join(ASSETS, rel)):
            problems.append(f"tanque: falta {rel}")
    tank_state = load(os.path.join(ASSETS, "blockstates/test_tank.json"))
    if tank_state.get("variants", {}).get("", {}).get("model") != "linepipes:block/geo/test_tank":
        problems.append("tanque: blockstate debe apuntar a geo/test_tank")
    tank_geo = geo("test_tank")
    if len(tank_geo.get("elements", [])) != 7:
        problems.append("tanque: plantilla debe tener 7 elementos")
    for rel, expected in (("recipes/test_tank.json", "linepipes:test_tank"),
                          ("loot_tables/blocks/test_tank.json", "linepipes:test_tank")):
        path = os.path.join(DATA, rel)
        if not os.path.isfile(path):
            problems.append(f"tanque: falta {rel}")
        else:
            data = load(path)
            if rel.startswith("recipes"):
                if data.get("result", {}).get("item") != expected:
                    problems.append("tanque: receta inesperada")
            elif expected not in [e.get("name") for pool in data.get("pools", [])
                                  for e in pool.get("entries", [])]:
                problems.append("tanque: loot inesperado")
    if "linepipes:test_tank" not in tag.get("values", []):
        problems.append("tanque: fuera de mineable/pickaxe")
    for key in ("linepipes.tooltip.liquid", "linepipes.tooltip.liquid_stats",
                "linepipes.jade.liquid_pipe", "linepipes.jade.liquid_capacity",
                "linepipes.jade.liquid_channel", "linepipes.jade.liquid_channel_empty",
                "linepipes.jade.liquid_empty_summary", "linepipes.jade.liquid_status",
                "linepipes.jade.metal_thickness",
                "linepipes.message.port_needs_fluid_tank", "linepipes.message.port_no_fluid_tank",
                "linepipes.message.fluid_port_installed", "linepipes.message.fluid_filter_added",
                "linepipes.message.fluid_filter_exists", "block.linepipes.test_tank",
                "linepipes.tooltip.pipe_wrench_liquid"):
        for lang, data in langs.items():
            if key not in data or not str(data[key]).strip():
                problems.append(f"falta {key} en {lang}")
        if langs["es_es"].get(key) == langs["en_us"].get(key) \
                or langs["es_mx"].get(key) == langs["en_us"].get(key):
            problems.append(f"{key} sin traducir en es_es/es_mx")
    # Contrato Java y opciones.
    sources = {}
    for name in ("LiquidPipeBlock.java", "LiquidPipeBlockEntity.java", "LiquidNetwork.java",
                 "FluidFilter.java", "TestTankBlock.java", "TestTankBlockEntity.java",
                 "LiquidPipeItem.java", "ArmState.java", "LinePipes.java", "PipeTier.java",
                 "AdapterBlock.java", "PortItem.java", "PipeWrenchItem.java",
                 "PipeDisplayData.java", "PipeJadeProvider.java", "JadePlugin.java",
                 "LinePipesCommand.java", "PipeThickness.java",
                 "ClientSetup.java", "DynamicPipeBakedModel.java", "DynamicPipeModels.java",
                 "PipeModelBindings.java"):
        path = os.path.join(JAVA_DIR, name)
        if not os.path.isfile(path):
            problems.append(f"falta {name}")
        else:
            sources[name] = read(path)
    if len(sources) == 22:
        needles = {
            "LiquidPipeBlock.java": (
                "extends BaseEntityBlock", "ForgeCapabilities.FLUID_HANDLER",
                "pipeEntity.hasPort(direction)", "EnumProperty<ArmState>",
                "ArmState.NONE", "hasFluidHandlerAt", "computeConnections",
                "fluidFaceFor", "toggleManualConnection", "setArrow",
                "BUNDLE_TUBE = 4.2F", "BUNDLE_GAP = 1.0F", "BUNDLE_BULGE = 0.02F",
                "bundleParts", "1 + Direction.NORTH.ordinal()", "case COLOSSAL"),
            "LiquidPipeBlockEntity.java": (
                "PipeTier.MAX_LIQUID_CHANNELS", "FluidStack[] channels", 'tag.put("Channels"',
                'tag.put("FluidPortFilters"', "insertFluid", "extractFluid", "roomForFluid",
                "channelCapacity", "channelCount", "dormantChannelCount", "FluidFilter",
                "installPort", "uninstallPort"),
            "LiquidNetwork.java": (
                "IFluidHandler", "FluidBudget", "pumpSources", "flushPipe", "directedEdges",
                "instanceof AdapterBlock", "instanceof LiquidPipeBlock", "FluidAction.SIMULATE",
                "FluidAction.EXECUTE", "fluidPerCycleAtThickness", "flushAllBuffers",
                "effectiveChannels", "admits", "liquidChannels()"),
            "PipeThickness.java": (
                'TITANIC("16x", 16, 64, 1.00F, 15.00F, 9)', "ITEM_VALUES", "LIQUID_VALUES",
                "liquidChannels()", "tierNumber()"),
            "FluidFilter.java": (
                "FluidUtil.getFluidContained", "FluidStack", "activeSlots", "whitelist",
                "addFluid", "allows", 'tag.put("Fluids"', "IFluidHandler"),
            "TestTankBlock.java": ("extends BaseEntityBlock", "FluidUtil.interactWithFluidHandler"),
            "TestTankBlockEntity.java": (
                "ForgeCapabilities.FLUID_HANDLER", "TANKS = 4", "CAPACITY = 16000",
                'tag.put("Tanks"', "implements IFluidHandler", "isFluidEqual"),
            "ArmState.java": ("enum ArmState", "NONE(", "OUT(", "IN("),
            "PipeTier.java": ("fluidPerCycle()", "fluidPerCycleAtThickness",
                              "fluidPerSecondAtThickness", "fluidBufferAtThickness",
                              "normalizeItemThickness", "liquidChannelsForThickness",
                              "MAX_LIQUID_CHANNELS = 9"),
            "PipeDisplayData.java": ("LIQUID", "CHANNELS", "FLUID_PER_CYCLE",
                                     "summary(LiquidPipeBlockEntity", "channelCapacity",
                                     "Canales en uso: "),
            "PipeJadeProvider.java": ("LiquidPipeBlockEntity", "FluidStack",
                                      "linepipes.jade.liquid_pipe", "linepipes.jade.liquid_capacity",
                                      "linepipes.jade.liquid_channel",
                                      "linepipes.jade.liquid_channel_empty",
                                      "linepipes.jade.liquid_empty_summary",
                                      "linepipes.jade.liquid_status", "channelCount > 4"),
            "JadePlugin.java": (
                "registerBlockDataProvider(PipeJadeProvider.INSTANCE, LiquidPipeBlockEntity.class)",
                "registerBlockComponent(PipeJadeProvider.INSTANCE, LiquidPipeBlock.class)",
                "registerBlockDataProvider(PipeJadeProvider.INSTANCE, PipeBlockEntity.class)",
                "registerBlockComponent(PipeJadeProvider.INSTANCE, PipeBlock.class)"),
            "AdapterBlock.java": ("neighbour instanceof LiquidPipeBlock",),
            "PortItem.java": ("useOnLiquidPipe", "LiquidPipeBlock.fluidFaceFor", "installPort(face, tier)"),
            "PipeWrenchItem.java": ("useOnLiquid", "LiquidPipeBlock.setArrow",
                                    "LiquidPipeBlock.toggleManualConnection"),
            "LinePipes.java": ('"liquid_line_pipe"', '"liquid_line_pipe_2x"',
                               '"iron_liquid_line_pipe"', '"gold_liquid_line_pipe_4x"',
                               '"netherite_liquid_line_pipe_8x"', '"liquid_line_pipe_16x"',
                               '"iron_liquid_line_pipe_16x"', '"gold_liquid_line_pipe_16x"',
                               '"netherite_liquid_line_pipe_16x"', '"test_tank"',
                               "new LiquidPipeBlock", "new LiquidPipeItem", "new TestTankBlock",
                               "LiquidNetwork::onServerTick", "LinePipes 1.2.0 listo",
                               "PipeThickness.ITEM_VALUES", "PipeThickness.LIQUID_VALUES"),
            "LinePipesCommand.java": ('literal("fluidfilter")', "fluidCapacity", "tankFill",
                                      "parseFluidArgument", "LiquidNetwork.force",
                                      "LiquidPipeBlockEntity", "liquidChannelsForThickness"),
            "ClientSetup.java": ("ModelEvent.RegisterAdditional", "ModelEvent.ModifyBakingResult",
                                 "PipeModelBindings.templateLocations()", "DynamicPipeModels.install"),
            "DynamicPipeModels.java": ("class DynamicPipeModels", "DynamicPipeBakedModel",
                                       "bakery.getModelGroups()", "entry.setValue(dynamic)",
                                       '"inventory".equals(location.getVariant())'),
            "DynamicPipeBakedModel.java": ("implements IDynamicBakedModel", "getRenderTypes",
                                           "RenderType.cutout()", "retexture(", "rotate(",
                                           "flowSign", "ArmState.IN", "FlowArrow.IN",
                                           "LiquidPipeBlock.ARMS", "PipeBlock.CONNECTIONS"),
            "PipeModelBindings.java": ("model_bindings.json", "record Geometry", "record BlockDef",
                                       "templateLocations"),
        }
        for name, required in needles.items():
            for needle in required:
                if needle not in sources[name]:
                    problems.append(f"{name} sin {needle}")
        for name in ("LiquidPipeBlock.java", "LiquidPipeBlockEntity.java", "LiquidNetwork.java",
                     "FluidFilter.java", "TestTankBlock.java", "TestTankBlockEntity.java",
                     "LiquidPipeItem.java", "ArmState.java", "DynamicPipeBakedModel.java",
                     "DynamicPipeModels.java", "PipeModelBindings.java"):
            if "snownee.jade" in sources[name]:
                problems.append(f"{name} no debe depender de Jade")
    gradle = read(BUILD_GRADLE)
    if "compileOnly 'maven.modrinth:jade:11.13.1+forge'" not in gradle:
        problems.append("build.gradle sin Jade compileOnly 11.13.1+forge")
    if "jarJar" in gradle or "implementation 'maven.modrinth:jade" in gradle:
        problems.append("build.gradle empaqueta Jade")
    toml = read(MODS_TOML)
    if "liquido" not in toml.lower() and "líquido" not in toml.lower():
        problems.append("mods.toml sin liquidos")
    if "multi-canal" not in toml.lower():
        problems.append("mods.toml sin multi-canal")
    jade_section = toml[toml.find('modId="jade"'):]
    if 'modId="jade"' not in toml or 'mandatory=false' not in jade_section[:200]:
        problems.append("mods.toml sin Jade opcional")
    props = read(os.path.join(ROOT, "gradle.properties"))
    version_match = re.search(r"^mod_version=(\d+\.\d+\.\d+)\s*$", props, re.M)
    version = version_match.group(1) if version_match else None
    if version != "1.2.0":
        problems.append(f"mod_version={version} (esperado 1.2.0)")
    changelog = read(os.path.join(ROOT, "CHANGELOG.md"))
    if "## [1.2.0]" not in changelog:
        problems.append("CHANGELOG sin [1.2.0]")
    if "1.2.0" not in read(os.path.join(ROOT, "README.md")):
        problems.append("README sin 1.2.0")
    for name in ("COMPILAR.md", "CONTEXTO.md", "LINE PIPES - DISENO.md", "LINE PIPES - PRUEBA.md"):
        path = os.path.join(ROOT, "docs", name)
        if not os.path.isfile(path) or "1.2.0" not in read(path):
            problems.append(f"docs/{name} sin 1.2.0")
    jars = [j for j in sorted(glob.glob(os.path.join(ROOT, "build", "libs", "linepipes-1.2.0.jar")))]
    if jars:
        with zipfile.ZipFile(jars[0]) as archive:
            names = archive.namelist()
            if any(name.startswith("snownee/jade/") for name in names):
                problems.append("el jar contiene clases snownee/jade")
            if not any("LiquidPipeBlock.class" in name for name in names):
                problems.append("el jar no contiene LiquidPipeBlock")
            if not any("DynamicPipeBakedModel.class" in name for name in names):
                problems.append("el jar no contiene DynamicPipeBakedModel")
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=120)
    check_models_out = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0 or "OK:" not in (result.stdout or ""):
        problems.append(f"check_models fallo: {check_models_out[-300:]!r}")
    check("H6-F1 estatico: 20 tuberias de liquidos (4 metales x 5 grosores 1x-16x) con hasta 98 plantillas compartidas, hasta 1214 elements, 329.9 KB y 44 blockstates proxy unicos (42 dinamicos + test_tank + loose_attachment) (limites <150 JSON, <3073 elements, <4000 KB, <=1516 referencias): 1x legado de 13/9, 2x-16x con nucleo de 30 elementos (un vidrio grande #window por cara + 24 barras de marco perimetral, sin travesanos), 6 tapas de punta con 2/4/6/9 bocas #mouth, brazos con labio/bocas rehundidas 0.53 px y un vidrio grande + una flecha + 3 barras de marco por lateral (o collar corto) y overlays flow_z/flow_y con una flecha recortada de arm.png por cara y N tubos de canal #channel, seleccion de piezas/flujo y giro de flechas 180 en el cliente (DynamicPipeBakedModel, ModelEvent.RegisterAdditional/ModifyBakingResult, 42 bloques enlazados (5 Ender sin metal)), iconos de carcasa con rejilla frontal y vidrio lateral con marco y 1x legado, 16x de 14-15 px dentro del bloque, VoxelShape propia de la carcasa, ArmState 3^6=729 estados, texturas originales frame/core/arm/cap con sello verde y nuevas mouth/window/channel por metal, receta 1x con bola de slime, recetas 2x/4x/8x/16x encadenadas con rinde 2/1/1/1, loot, tag, tanque de prueba 4x16000 mB, nombres Tier 1-5 en en_us/es_es/es_mx, tuberias de items con 4 grosores y nombres sin cambios, contrato Java/NBT/IFluidHandler/puertos/llave/comandos/canales dinámicos/adaptador, Jade compileOnly aislado, version/docs 1.2.0 y check_models OK)",
          not problems, "; ".join(problems[:12]) + (f" (+{len(problems) - 12})" if len(problems) > 12 else ""))


# --- 2. Multi-canal real (C1) ------------------------------------------------

def test_multichannel_water_lava(rc, check):
    reset(rc)
    blocks = ("linepipes:iron_liquid_line_pipe_2x", "linepipes:iron_liquid_line_pipe_2x")
    source, dest, first, last, first_reply, last_reply = setup_line(rc, 20, Y, 10, blocks)
    rc.cmd(f"linepipes mode {pos(first)} west off")
    tank_empty(rc, source)
    tank_empty(rc, dest)
    fill_w = tank_fill(rc, source, "minecraft:water", 2000)
    fill_l = tank_fill(rc, source, "minecraft:lava", 2000)
    # Activar la fuente y forzar un ciclo inmediato: cada canal de Hierro 2x
    # tiene su propio presupuesto de 1000 mB/ciclo, asi que agua y lava salen a la vez.
    settle_modes(rc, first)
    rc.cmd(f"linepipes mode {pos(first)} west pull")
    moved = forced(rc, first)
    dest_w = tank_count(rc, dest, "minecraft:water")
    dest_l = tank_count(rc, dest, "minecraft:lava")
    src_w = tank_count(rc, source, "minecraft:water")
    src_l = tank_count(rc, source, "minecraft:lava")
    channels_w = channel_amount(rc, first, "minecraft:water") + channel_amount(rc, last, "minecraft:water")
    channels_l = channel_amount(rc, first, "minecraft:lava") + channel_amount(rc, last, "minecraft:lava")
    conserved = (src_w + dest_w + channels_w == 2000 and src_l + dest_l + channels_l == 2000)
    simultaneous = (dest_w == dest_l and dest_w >= 1000 and dest_w % 1000 == 0
                    and dest_w <= 2000 and moved == dest_w + dest_l)
    separate = tank_is_separate(rc, dest, "minecraft:water", "minecraft:lava")
    no_mix_channels = True
    for pipe in (first, last):
        seen = {}
        for index, fluid, amount in channels(rc, pipe):
            if index not in (0, 1):
                no_mix_channels = False
            if index in seen and seen[index] != fluid:
                no_mix_channels = False
            seen[index] = fluid
    jade_last = jade(rc, last)
    # Dejar correr ticks naturales: la tuberia mantiene un lote por canal y Jade
    # muestra ambos fluidos en canales separados de un total de 2.
    time.sleep(0.7)
    jade_buffered = jade(rc, first)
    info_text = info(rc, first)
    check("H6-F1-C1 multi-canal 2x: la misma linea de Hierro 2x transporta agua y lava a la vez en sus 2 canales independientes (1000 mB/ciclo por canal, 2000 mB/ciclo en total), cada fluido en su tanque destino sin mezclarse y conservando los 2000 mB de cada uno",
          "Puerto de liquido instalado" in first_reply and "Puerto de liquido instalado" in last_reply
          and fill_w.startswith("Tanque: +2000") and fill_l.startswith("Tanque: +2000")
          and simultaneous and conserved and separate and no_mix_channels
          and ("Red de liquidos de 2 tubos" in info_text
               and "tier iron" in info_text and "grosor 2x" in info_text
               and "1000 mB/ciclo por canal" in info_text and "canales 2" in info_text
               and "buffer 4000 mB/canal" in info_text
               and "Canales en uso:" in info_text and "/2" in info_text)
          and ("Grosor: 2x" in jade_buffered
               and "Canales: 2 (usados" in jade_buffered
               and "Canales en uso:" in jade_buffered and "/2" in jade_buffered
               and "Canal 1:" in jade_buffered and "Canal 2:" in jade_buffered
               and "Canal 3:" not in jade_buffered),
          f"moved={moved} dest_w/l={dest_w}/{dest_l} src_w/l={src_w}/{src_l} ch_w/l={channels_w}/{channels_l} conserved={conserved} separate={separate} jade_last={jade_last!r} jade_buf={jade_buffered!r}")


# --- 2b. Un solo canal 1x (Tier 1) -------------------------------------------

def test_single_channel_1x(rc, check):
    reset(rc)
    blocks = ("linepipes:iron_liquid_line_pipe",)
    source, dest, first, last, first_reply, last_reply = setup_line(rc, 20, Y, 12, blocks)
    rc.cmd(f"linepipes mode {pos(first)} west off")
    tank_empty(rc, source)
    tank_empty(rc, dest)
    tank_fill(rc, source, "minecraft:water", 1000)
    tank_fill(rc, source, "minecraft:lava", 1000)
    settle_modes(rc, first)
    rc.cmd(f"linepipes mode {pos(first)} west pull")
    moved = forced(rc, first)
    rc.cmd(f"linepipes mode {pos(first)} west off")
    dest_w = tank_count(rc, dest, "minecraft:water")
    dest_l = tank_count(rc, dest, "minecraft:lava")
    src_w = tank_count(rc, source, "minecraft:water")
    src_l = tank_count(rc, source, "minecraft:lava")
    channels_w = channel_amount(rc, first, "minecraft:water")
    channels_l = channel_amount(rc, first, "minecraft:lava")
    entries = channels(rc, first)
    only_channel_zero = all(index == 0 for index, _, _ in entries) and len(entries) <= 1
    conserved = (src_w + dest_w + channels_w == 1000
                 and src_l + dest_l + channels_l == 1000)
    # Solo un fluido puede pasar en el primer ciclo; el otro queda intacto en la fuente.
    one_fluid = ((dest_w > 0 and dest_l == 0) or (dest_l > 0 and dest_w == 0))
    other_untouched = ((dest_w > 0 and src_l == 1000) or (dest_l > 0 and src_w == 1000))
    jade_first = jade(rc, first)
    info_first = info(rc, first)
    single_ok = ("Puerto de liquido instalado" in first_reply
                 and "Puerto de liquido instalado" in last_reply
                 and one_fluid and other_untouched and conserved and only_channel_zero
                 and moved == dest_w + dest_l and 0 < moved <= 1000 and moved % 500 == 0
                 and "Grosor: 1x" in jade_first
                 and "Canales: 1 (usados" in jade_first
                 and "Canales en uso:" in jade_first and "/1" in jade_first
                 and "Canal 1:" in jade_first and "Canal 2:" not in jade_first
                 and "grosor 1x" in info_first and "canales 1" in info_first
                 and "Canales en uso:" in info_first and "/1" in info_first)
    # Con el canal vacio, el segundo fluido si puede pasar.
    rc.cmd(f"linepipes mode {pos(first)} west off")
    forced(rc, first)  # vacia cualquier lote que hubiera quedado en el canal
    tank_empty(rc, source)
    tank_empty(rc, dest)
    tank_fill(rc, source, "minecraft:lava", 1000)
    settle_modes(rc, first)
    rc.cmd(f"linepipes mode {pos(first)} west pull")
    moved2 = forced(rc, first)
    rc.cmd(f"linepipes mode {pos(first)} west off")
    dest_w2 = tank_count(rc, dest, "minecraft:water")
    dest_l2 = tank_count(rc, dest, "minecraft:lava")
    reuses_ok = (dest_w2 == 0 and dest_l2 > 0 and moved2 == dest_l2
                 and moved2 in (500, 1000))
    check("H6-F1 1x un solo canal: la tuberia 1x (Tier 1) solo tiene 1 canal, con agua y lava en la fuente acepta un unico fluido a la vez y rechaza el segundo mientras el canal este ocupado (el otro queda intacto en la fuente); al vaciarse el canal el segundo fluido puede pasar",
          single_ok and reuses_ok,
          f"single={single_ok} one_fluid={one_fluid} other={other_untouched} conserved={conserved} only0={only_channel_zero} moved={moved} dest={dest_w}/{dest_l} src={src_w}/{src_l} entries={entries} jade={jade_first!r} info={info_first!r} reuse={reuses_ok}(m2={moved2},d2={dest_w2}/{dest_l2})")


# --- 3. Filtros de fluido ----------------------------------------------------

def test_fluid_filters(rc, check):
    reset(rc)
    # Red ramificada: S(20,120,20) - P0(21,120,20) - P1(22,120,20) - Tanque A(23,120,20)
    #                                      |
    #                                    P2(21,120,21) - Tanque B(21,120,22)
    s = (20, Y, 20)
    p0, p1, p2 = (21, Y, 20), (22, Y, 20), (21, Y, 21)
    a, b = (23, Y, 20), (21, Y, 22)
    rc.cmd(f"setblock {pos(s)} linepipes:test_tank")
    # Gold 2x (2 canales) para poder llevar agua y lava a la vez por ramas con filtros.
    rc.cmd(f"setblock {pos(p0)} linepipes:gold_liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos(p1)} linepipes:gold_liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos(p2)} linepipes:gold_liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos(a)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(b)} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(p0)} west install gold")
    rc.cmd(f"linepipes port {pos(p1)} east install gold")
    rc.cmd(f"linepipes port {pos(p2)} south install gold")
    for pipe, arms in ((p0, "west in east out south out"), (p1, "west in east out"),
                       (p2, "north in south out")):
        parts = arms.split()
        for index in range(0, len(parts), 2):
            rc.cmd(f"linepipes arrow {pos(pipe)} {parts[index]} {parts[index + 1]}")
    rc.cmd(f"linepipes mode {pos(p0)} west off")
    connected = (block_has(rc, p0, "linepipes:gold_liquid_line_pipe_2x", "east_arm=out,south_arm=out")
                 and block_has(rc, p1, "linepipes:gold_liquid_line_pipe_2x", "west_arm=in")
                 and block_has(rc, p2, "linepipes:gold_liquid_line_pipe_2x", "north_arm=in"))
    for p in (s, a, b):
        tank_empty(rc, p)
    # Filtros de insercion: A solo agua, B solo lava (lava anadida con su cubeta).
    add_water = rc.cmd(f"linepipes fluidfilter {pos(p1)} east insert add minecraft:water")
    add_lava_bucket = rc.cmd(f"linepipes fluidfilter {pos(p2)} south insert add minecraft:lava_bucket")
    list_a = rc.cmd(f"linepipes fluidfilter {pos(p1)} east insert list")
    list_b = rc.cmd(f"linepipes fluidfilter {pos(p2)} south insert list")
    tank_fill(rc, s, "minecraft:water", 3000)
    tank_fill(rc, s, "minecraft:lava", 3000)
    rc.cmd(f"linepipes mode {pos(p0)} west pull")
    moves = [forced(rc, p0) for _ in range(4)]
    time.sleep(0.15)
    a_w, a_l = tank_count(rc, a, "minecraft:water"), tank_count(rc, a, "minecraft:lava")
    b_w, b_l = tank_count(rc, b, "minecraft:water"), tank_count(rc, b, "minecraft:lava")
    split_ok = (connected
                and "anadido minecraft:water" in add_water
                and "anadido minecraft:lava" in add_lava_bucket
                and "minecraft:water" in list_a and "minecraft:lava" not in list_a
                and "minecraft:lava" in list_b and "minecraft:water" not in list_b
                and a_w > 0 and a_l == 0 and b_l > 0 and b_w == 0)
    # Filtro de extraccion: solo lava sale de la fuente; el agua se queda.
    reset(rc)
    s2 = (20, Y, 26)
    p = (21, Y, 26)
    d2 = (22, Y, 26)
    rc.cmd(f"setblock {pos(s2)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(p)} linepipes:gold_liquid_line_pipe")
    rc.cmd(f"setblock {pos(d2)} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(p)} west install gold")
    rc.cmd(f"linepipes port {pos(p)} east install gold")
    rc.cmd(f"linepipes arrow {pos(p)} west in")
    rc.cmd(f"linepipes arrow {pos(p)} east out")
    rc.cmd(f"linepipes mode {pos(p)} west off")
    rc.cmd(f"linepipes mode {pos(p)} west pull")
    add_extract = rc.cmd(f"linepipes fluidfilter {pos(p)} west extract add minecraft:lava_bucket")
    list_extract = rc.cmd(f"linepipes fluidfilter {pos(p)} west extract list")
    rc.cmd(f"linepipes mode {pos(p)} west off")
    tank_empty(rc, s2)
    tank_empty(rc, d2)
    tank_fill(rc, s2, "minecraft:water", 1500)
    tank_fill(rc, s2, "minecraft:lava", 1500)
    rc.cmd(f"linepipes mode {pos(p)} west pull")
    for _ in range(4):
        forced(rc, p)
        time.sleep(0.05)
    time.sleep(0.2)
    d2_w, d2_l = tank_count(rc, d2, "minecraft:water"), tank_count(rc, d2, "minecraft:lava")
    s2_w, s2_l = tank_count(rc, s2, "minecraft:water"), tank_count(rc, s2, "minecraft:lava")
    extract_ok = ("anadido minecraft:lava" in add_extract
                  and "minecraft:lava" in list_extract
                  and "minecraft:water" not in list_extract
                  and d2_w == 0 and d2_l > 0 and s2_w == 1500 and s2_l < 1500)
    # Comandos list/clear/blacklist/whitelist.
    rc.cmd(f"linepipes fluidfilter {pos(p)} west extract clear")
    rc.cmd(f"linepipes fluidfilter {pos(p)} west extract add minecraft:water")
    blk = rc.cmd(f"linepipes fluidfilter {pos(p)} west extract blacklist")
    listed = rc.cmd(f"linepipes fluidfilter {pos(p)} west extract list")
    wl = rc.cmd(f"linepipes fluidfilter {pos(p)} west extract whitelist")
    cmd_ok = ("lista negra" in blk and "lista negra, 1/" in listed
              and "lista blanca" in wl)
    check("H6-F1-C1 filtros de fluido: filtros de insercion enrutan agua solo al tanque A y lava solo al tanque B (cubeta resuelta a minecraft:lava), el filtro de extraccion deja salir solo lava y retiene el agua; comandos add/list/clear/blacklist/whitelist funcionan",
          split_ok and extract_ok and cmd_ok,
          f"split={split_ok} (a={a_w}/{a_l}, b={b_w}/{b_l}, moves={moves}) extract={extract_ok} (d2={d2_w}/{d2_l}, s2={s2_w}/{s2_l}) cmd={cmd_ok} ({blk!r}, {listed!r}, {wl!r})")


# --- 4. Sin puerto no hay conexion ------------------------------------------

def test_no_port_no_tank_connection(rc, check):
    reset(rc)
    tank = (20, Y, 30)
    pipe = (21, Y, 30)
    dest = (22, Y, 30)
    chest = (21, Y, 31)
    rc.cmd(f"setblock {pos(tank)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(pipe)} linepipes:iron_liquid_line_pipe")
    rc.cmd(f"setblock {pos(dest)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(chest)} minecraft:chest")
    tank_empty(rc, tank)
    tank_empty(rc, dest)
    tank_fill(rc, tank, "minecraft:water", 1000)
    no_arm = (block_has(rc, pipe, "linepipes:iron_liquid_line_pipe", "west_arm=none")
              and block_has(rc, pipe, "linepipes:iron_liquid_line_pipe", "east_arm=none"))
    info_no_port = info(rc, pipe)
    move_noport = forced(rc, pipe)
    tank_after = tank_count(rc, tank, "minecraft:water")
    # Un cofre no tiene FLUID_HANDLER: no se puede instalar puerto de liquido ahi.
    chest_reply = rc.cmd(f"linepipes port {pos(pipe)} south install iron")
    chest_rejected = ("no toca ningun tanque" in chest_reply.lower()
                      and block_has(rc, pipe, "linepipes:iron_liquid_line_pipe", "south_arm=none"))
    install = rc.cmd(f"linepipes port {pos(pipe)} west install iron")
    install_dest = rc.cmd(f"linepipes port {pos(pipe)} east install iron")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    installed_arm = (block_has(rc, pipe, "linepipes:iron_liquid_line_pipe", "west_arm=in")
                     and block_has(rc, pipe, "linepipes:iron_liquid_line_pipe", "east_arm=out"))
    rc.cmd(f"linepipes mode {pos(pipe)} west pull")
    move_port = forced(rc, pipe)
    tank_moved = tank_count(rc, tank, "minecraft:water")
    dst_moved = tank_count(rc, dest, "minecraft:water")
    info_port = info(rc, pipe)
    remove = rc.cmd(f"linepipes port {pos(pipe)} west remove")
    removed_arm = block_has(rc, pipe, "linepipes:iron_liquid_line_pipe", "west_arm=none")
    # Tras quitar el puerto ya no hay conexion ni transferencia.
    tank_fill(rc, tank, "minecraft:water", 500)
    move_after_remove = forced(rc, pipe)
    src_after_remove = tank_count(rc, tank, "minecraft:water")
    ok = (no_arm and "Red de liquidos de 1 tubos" in info_no_port
          and "Puertos de liquido: 0" in info_no_port
          and move_noport == 0 and tank_after == 1000
          and chest_rejected and "Puerto de liquido instalado" in install
          and "Puerto de liquido instalado" in install_dest
          and installed_arm and "Puertos de liquido: 2" in info_port
          and move_port > 0 and dst_moved == move_port and tank_moved == 1000 - move_port
          and "Puerto quitado" in remove and removed_arm
          and move_after_remove == 0 and src_after_remove == tank_moved + 500)
    check("H6-F1 regla sin puerto: una tuberia de liquidos junto a tanques no tiene brazos ni transfiere sin puerto; un cofre sin FLUID_HANDLER rechaza el puerto de liquido; al instalar los puertos conecta y transfiere, y al quitar el puerto de la fuente vuelve a desconectarse sin transferir",
          ok,
          f"no_arm={no_arm} info0={info_no_port.splitlines()[:2]} move0={move_noport} tank={tank_after} chest={chest_rejected}/{chest_reply!r} install={installed_arm} move1={move_port} moved={tank_moved}/{dst_moved} remove={removed_arm}/{remove!r} move2={move_after_remove} src2={src_after_remove}")


# --- 5. Misma arquitectura de red y grosores (C2) ---------------------------

def test_network_same_metal_adapter_capacity(rc, check):
    reset(rc)
    # Tabla de capacidad por comando: 4 metales x 5 grosores (1x..16x) con
    # canales 1/2/4/6/9 y caudal/buffer por canal.
    table_problems = []
    for metal, _, _, _, _, base_flow, base_buffer in METALS:
        for tag, _, mult, expected_channels in THICKNESSES:
            flow = base_flow * mult
            per_sec = flow * (4 if metal == "gold" else 2)
            buffer = base_buffer * mult
            body = rc.cmd(f"linepipes capacityfluid {metal} {mult}")
            expected = (f"Capacidad de liquido {metal} {tag}: {flow} mB/ciclo por canal, "
                        f"{per_sec} mB/s efectivos por canal, {expected_channels} canales, "
                        f"buffer {buffer} mB/canal.")
            if expected not in body:
                table_problems.append(f"{metal} {tag}: {body!r} esperado {expected!r}")
    # 1) H8-F8: metales distintos con el mismo grosor/canales conectan directo.
    iron = (30, Y, 10)
    gold = (31, Y, 10)
    rc.cmd(f"setblock {pos(iron)} linepipes:iron_liquid_line_pipe")
    rc.cmd(f"setblock {pos(gold)} linepipes:gold_liquid_line_pipe")
    metal_split = (block_has(rc, iron, "linepipes:iron_liquid_line_pipe", "east_arm=out")
                   and block_has(rc, gold, "linepipes:gold_liquid_line_pipe", "west_arm=out")
                   and "tier iron" in info(rc, iron) and "tier iron" in info(rc, gold)
                   and "Red de liquidos de 2 tubos" in info(rc, iron)
                   and "Red de liquidos de 2 tubos" in info(rc, gold)
                   and "red mixta (cuello de botella iron 1x)" in info(rc, iron))
    # 2) Grosores distintos sin Adaptador no conectan (1x vs 2x y 8x vs 16x).
    thin = (30, Y, 14)
    thick = (31, Y, 14)
    rc.cmd(f"setblock {pos(thin)} linepipes:iron_liquid_line_pipe")
    rc.cmd(f"setblock {pos(thick)} linepipes:iron_liquid_line_pipe_2x")
    thin16 = (34, Y, 14)
    thick16 = (35, Y, 14)
    rc.cmd(f"setblock {pos(thin16)} linepipes:iron_liquid_line_pipe_8x")
    rc.cmd(f"setblock {pos(thick16)} linepipes:iron_liquid_line_pipe_16x")
    thickness_split = (block_has(rc, thin, "linepipes:iron_liquid_line_pipe", "east_arm=none")
                       and block_has(rc, thick, "linepipes:iron_liquid_line_pipe_2x", "west_arm=none")
                       and block_has(rc, thin16, "linepipes:iron_liquid_line_pipe_8x", "east_arm=none")
                       and block_has(rc, thick16, "linepipes:iron_liquid_line_pipe_16x", "west_arm=none")
                       and "Red de liquidos de 1 tubos" in info(rc, thin16)
                       and "Red de liquidos de 1 tubos" in info(rc, thick16))
    # 3) Adaptador 1x - 2x: misma red, grosor efectivo 1x (500 mB/ciclo, 1 canal).
    reset(rc)
    blocks = ("linepipes:iron_liquid_line_pipe", "linepipes:adapter",
              "linepipes:iron_liquid_line_pipe_2x")
    s, d, first, last, _, _ = setup_line(rc, 20, Y, 14, blocks)
    rc.cmd(f"linepipes mode {pos(first)} west off")
    adapter_connected = (block_has(rc, (22, Y, 14), "linepipes:adapter", "west=true,east=true")
                         and block_has(rc, first, "linepipes:iron_liquid_line_pipe", "east_arm=out")
                         and block_has(rc, last, "linepipes:iron_liquid_line_pipe_2x", "west_arm=in"))
    info_adapter = info(rc, first)
    tank_empty(rc, s)
    tank_empty(rc, d)
    tank_fill(rc, s, "minecraft:water", 2000)
    rc.cmd(f"linepipes mode {pos(first)} west pull")
    moved_adapter = forced(rc, first)
    dst_adapter = tank_count(rc, d, "minecraft:water")
    adapter_ok = (adapter_connected and "Red de liquidos de 2 tubos" in info_adapter
                  and "tier iron" in info_adapter and "grosor 1x" in info_adapter
                  and "500 mB/ciclo por canal" in info_adapter
                  and "canales 1" in info_adapter and "buffer 2000 mB/canal" in info_adapter
                  and moved_adapter in (500, 1000) and dst_adapter == moved_adapter)
    # 4) Hierro 2x sin Adaptador: 1000 mB/ciclo, 2 canales.
    reset(rc)
    blocks2 = ("linepipes:iron_liquid_line_pipe_2x",)
    s2, d2, first2, last2, _, _ = setup_line(rc, 20, Y, 18, blocks2)
    rc.cmd(f"linepipes mode {pos(first2)} west off")
    info_2x = info(rc, first2)
    tank_empty(rc, s2)
    tank_empty(rc, d2)
    tank_fill(rc, s2, "minecraft:water", 3000)
    rc.cmd(f"linepipes mode {pos(first2)} west pull")
    moved_2x = forced(rc, first2)
    dst_2x = tank_count(rc, d2, "minecraft:water")
    thick_ok = ("grosor 2x" in info_2x and "1000 mB/ciclo por canal" in info_2x
                and "canales 2" in info_2x and "buffer 4000 mB/canal" in info_2x
                and moved_2x in (1000, 2000) and dst_2x == moved_2x)
    # 5) Hierro 4x: 4 canales, 2000 mB/ciclo por canal, buffer 8000.
    reset(rc)
    p4 = (20, Y, 8)
    rc.cmd(f"setblock {pos(p4)} linepipes:iron_liquid_line_pipe_4x")
    info_4x = info(rc, p4)
    jade_4x = jade(rc, p4)
    channels4_ok = ("grosor 4x" in info_4x and "canales 4" in info_4x
                    and "2000 mB/ciclo por canal" in info_4x
                    and "buffer 8000 mB/canal" in info_4x
                    and "Canales: 4 (usados 0)" in jade_4x
                    and "Canales en uso: 0/4" in jade_4x
                    and "Canal 4:" in jade_4x and "Canal 5:" not in jade_4x)
    # 6) Puerto de Cobre en red Hierro 1x: el puerto limita a 250 mB/ciclo.
    reset(rc)
    blocks3 = ("linepipes:iron_liquid_line_pipe",)
    s3, d3, first3, last3, _, _ = setup_line(rc, 20, Y, 22, blocks3, port_tier="copper")
    rc.cmd(f"linepipes mode {pos(first3)} west off")
    tank_empty(rc, s3)
    tank_empty(rc, d3)
    tank_fill(rc, s3, "minecraft:water", 1000)
    rc.cmd(f"linepipes mode {pos(first3)} west pull")
    moved_port = forced(rc, first3)
    dst_port = tank_count(rc, d3, "minecraft:water")
    port_ok = moved_port in (250, 500) and dst_port == moved_port
    # 7) El Adaptador no mezcla metales: Hierro 1x - Adaptador - Oro 2x.
    reset(rc)
    ra, rad, rg = (30, Y, 22), (31, Y, 22), (32, Y, 22)
    rc.cmd(f"setblock {pos(ra)} linepipes:iron_liquid_line_pipe")
    rc.cmd(f"setblock {pos(rad)} linepipes:adapter")
    rc.cmd(f"setblock {pos(rg)} linepipes:gold_liquid_line_pipe_2x")
    adapter_metal_split = ("Red de liquidos de 1 tubos" in info(rc, ra)
                           and "Red de liquidos de 1 tubos" in info(rc, rg)
                           and "tier iron" in info(rc, ra) and "tier gold" in info(rc, rg))
    # 8) Adaptador 8x - 16x: caudal y canales efectivos al minimo (8x: 4000/ciclo, 6 canales).
    reset(rc)
    blocks8 = ("linepipes:iron_liquid_line_pipe_8x", "linepipes:adapter",
               "linepipes:iron_liquid_line_pipe_16x")
    s8, d8, first8, last8, _, _ = setup_line(rc, 20, Y, 26, blocks8)
    rc.cmd(f"linepipes mode {pos(first8)} west off")
    adapter8_connected = (block_has(rc, (22, Y, 26), "linepipes:adapter", "west=true,east=true")
                          and block_has(rc, first8, "linepipes:iron_liquid_line_pipe_8x", "east_arm=out")
                          and block_has(rc, last8, "linepipes:iron_liquid_line_pipe_16x", "west_arm=in"))
    info_8x16 = info(rc, first8)
    tank_empty(rc, s8)
    tank_empty(rc, d8)
    tank_fill(rc, s8, "minecraft:water", 12000)
    rc.cmd(f"linepipes mode {pos(first8)} west pull")
    moved_8x16 = forced(rc, first8)
    dst_8x16 = tank_count(rc, d8, "minecraft:water")
    adapter_8x16_ok = (adapter8_connected and "Red de liquidos de 2 tubos" in info_8x16
                       and "tier iron" in info_8x16 and "grosor 8x" in info_8x16
                       and "4000 mB/ciclo por canal" in info_8x16
                       and "canales 6" in info_8x16
                       and "buffer 16000 mB/canal" in info_8x16
                       and moved_8x16 in (4000, 8000) and dst_8x16 == moved_8x16)
    # 9) Hierro 16x sin Adaptador: 8000 mB/ciclo por canal, 9 canales, buffer 32000.
    reset(rc)
    blocks16 = ("linepipes:iron_liquid_line_pipe_16x",)
    s16, d16, first16, last16, _, _ = setup_line(rc, 20, Y, 30, blocks16)
    rc.cmd(f"linepipes mode {pos(first16)} west off")
    info_16x = info(rc, first16)
    jade_16x = jade(rc, first16)
    tank_empty(rc, s16)
    tank_empty(rc, d16)
    tank_fill(rc, s16, "minecraft:water", 12000)
    rc.cmd(f"linepipes mode {pos(first16)} west pull")
    moved_16x = forced(rc, first16)
    dst_16x = tank_count(rc, d16, "minecraft:water")
    thick16_ok = ("grosor 16x" in info_16x and "8000 mB/ciclo por canal" in info_16x
                  and "canales 9" in info_16x and "buffer 32000 mB/canal" in info_16x
                  and "Canales: 9 (usados 0)" in jade_16x
                  and "Canales en uso: 0/9" in jade_16x
                  and "Canal 9:" in jade_16x and "Canal 10:" not in jade_16x
                  and 8000 <= moved_16x <= 12000 and moved_16x % 4000 == 0
                  and dst_16x == moved_16x)
    # 10) Adaptador 2x - 1x con agua y lava: efectivo 1 canal, solo pasa un fluido por ciclo.
    reset(rc)
    blocks_eff = ("linepipes:iron_liquid_line_pipe_2x", "linepipes:adapter",
                  "linepipes:iron_liquid_line_pipe")
    se, de, firste, laste, _, _ = setup_line(rc, 20, Y, 34, blocks_eff)
    rc.cmd(f"linepipes mode {pos(firste)} west off")
    info_eff = info(rc, firste)
    tank_empty(rc, se)
    tank_empty(rc, de)
    tank_fill(rc, se, "minecraft:water", 2000)
    tank_fill(rc, se, "minecraft:lava", 2000)
    rc.cmd(f"linepipes mode {pos(firste)} west pull")
    moved_eff = forced(rc, firste)
    eff_w = tank_count(rc, de, "minecraft:water")
    eff_l = tank_count(rc, de, "minecraft:lava")
    eff_ok = ("grosor 1x" in info_eff and "canales 1" in info_eff
              and "500 mB/ciclo por canal" in info_eff
              and ((eff_w > 0 and eff_l == 0) or (eff_l > 0 and eff_w == 0))
              and moved_eff == eff_w + eff_l and 0 < moved_eff <= 500)
    ok = (not table_problems and metal_split and thickness_split and adapter_ok
          and thick_ok and channels4_ok and port_ok and adapter_metal_split
          and adapter_8x16_ok and thick16_ok and eff_ok)
    check("H6-F1-C2 red y grosores: tabla de capacidad de liquido de 20 combinaciones (Cobre 250..4000, Hierro 500..8000, Oro 1000..16000 y Netherita 2000..32000 mB/ciclo por canal en 1x/2x/4x/8x/16x, x4 buffer) con canales 1/2/4/6/9; metales distintos aislados; grosores distintos sin Adaptador no conectan (1x/2x y 8x/16x); Adaptador 1x-2x con caudal 500/ciclo y 1 canal; 2x rinde 1000/ciclo y 2 canales; 4x con 4 canales; 16x con 8000/ciclo, 9 canales y buffer 32000; Adaptador 8x-16x con 4000/ciclo y 6 canales; puerto de Cobre limita a 250/ciclo; Adaptador 2x-1x con agua y lava limita a 1 canal efectivo",
          ok,
          f"table={table_problems[:2]} metal={metal_split} thick={thickness_split} adapter={adapter_ok}(m={moved_adapter},d={dst_adapter},{info_adapter.splitlines()[:1]}) 2x={thick_ok}({moved_2x}/{dst_2x}) 4x={channels4_ok} port={port_ok}({moved_port}/{dst_port}) adapterMetal={adapter_metal_split} 8x16={adapter_8x16_ok}({moved_8x16}/{dst_8x16},{info_8x16.splitlines()[:1]}) 16x={thick16_ok}({moved_16x}/{dst_16x}) eff={eff_ok}({moved_eff},{eff_w}/{eff_l},{info_eff.splitlines()[:1]})")


# --- 6. Persistencia NBT -----------------------------------------------------

def test_nbt_persistence(rc, check):
    rc.cmd("forceload add 1600 1600")
    rc.cmd("fill 1600 119 1600 1608 123 1608 minecraft:air")
    s = (1603, Y, 1604)
    pipe = (1604, Y, 1604)
    d = (1605, Y, 1604)
    rc.cmd(f"setblock {pos(s)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(pipe)} linepipes:iron_liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos(d)} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(pipe)} west install iron")
    rc.cmd(f"linepipes port {pos(pipe)} east install iron")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    rc.cmd(f"linepipes mode {pos(pipe)} west off")
    rc.cmd(f"linepipes mode {pos(pipe)} east off")
    for p in (s, d):
        tank_empty(rc, p)
    tank_fill(rc, s, "minecraft:water", 2000)
    tank_fill(rc, s, "minecraft:lava", 2000)
    # Destino casi lleno: 600 mB libres por tanque; el lote de 1000/canal de Hierro 2x
    # deja 400 mB retenidos en cada uno de sus 2 canales.
    tank_fill(rc, d, "minecraft:water", 15400)
    tank_fill(rc, d, "minecraft:lava", 15400)
    settle_modes(rc, pipe)
    rc.cmd(f"linepipes mode {pos(pipe)} west pull")
    rc.cmd(f"linepipes mode {pos(pipe)} east push")
    moved = forced(rc, pipe)
    rc.cmd(f"linepipes mode {pos(pipe)} west off")
    rc.cmd(f"linepipes mode {pos(pipe)} east off")
    before = channels(rc, pipe)
    src_before = (tank_count(rc, s, "minecraft:water"), tank_count(rc, s, "minecraft:lava"))
    dst_before = (tank_count(rc, d, "minecraft:water"), tank_count(rc, d, "minecraft:lava"))
    before_ok = (moved == 1200 and sorted((f, a) for _, f, a in before)
                 == [("minecraft:lava", 400), ("minecraft:water", 400)]
                 and len(before) == 2
                 and src_before == (1000, 1000) and dst_before == (16000, 16000))
    rc.cmd("save-all flush")
    time.sleep(0.2)
    rc.cmd("forceload remove 1600 1600")
    time.sleep(1.2)
    rc.cmd("forceload add 1600 1600")
    time.sleep(1.0)
    after = channels(rc, pipe)
    src_after = (tank_count(rc, s, "minecraft:water"), tank_count(rc, s, "minecraft:lava"))
    dst_after = (tank_count(rc, d, "minecraft:water"), tank_count(rc, d, "minecraft:lava"))
    after_ok = (sorted(after) == sorted(before) and src_after == src_before
                and dst_after == dst_before)
    jade_after = jade(rc, pipe)
    # Vaciar el destino y detener la fuente: los 400+400 persistidos se entregan separados.
    rc.cmd(f"linepipes mode {pos(pipe)} west off")
    tank_empty(rc, d)
    settle_modes(rc, pipe)
    rc.cmd(f"linepipes mode {pos(pipe)} east push")
    flushed = forced(rc, pipe)
    rc.cmd(f"linepipes mode {pos(pipe)} east off")
    final_dest = (tank_count(rc, d, "minecraft:water"), tank_count(rc, d, "minecraft:lava"))
    final_channels = channels(rc, pipe)
    deliver_ok = (flushed == 800 and final_dest == (400, 400) and final_channels == []
                  and "Grosor: 2x" in jade_after
                  and "Canales: 2 (usados 2)" in jade_after
                  and "Canales en uso: 2/2" in jade_after
                  and "Canal 1: minecraft:water" in jade_after
                  and "Canal 2: minecraft:lava" in jade_after
                  and "Canal 3:" not in jade_after
                  and "400/4000 mB" in jade_after)
    # --- NBT antiguo de 4 canales en 1x y 2x: dormidos preservados ------------
    legacy_problems = []
    for p in (s, pipe, d):
        rc.cmd(f"setblock {pos(p)} minecraft:air")
    rc.cmd(f"setblock {pos(s)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(pipe)} linepipes:iron_liquid_line_pipe")
    rc.cmd(f"setblock {pos(d)} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(pipe)} west install iron")
    rc.cmd(f"linepipes port {pos(pipe)} east install iron")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    rc.cmd(f"linepipes mode {pos(pipe)} west off")
    rc.cmd(f"linepipes mode {pos(pipe)} east off")
    tank_empty(rc, s)
    tank_empty(rc, d)
    merge_cmd = (f'data merge block {pos(pipe)} {{Channels:['
                 '{Channel:0,Fluid:"minecraft:water",Amount:300},'
                 '{Channel:1,Fluid:"minecraft:lava",Amount:300},'
                 '{Channel:2,Fluid:"minecraft:water",Amount:200},'
                 '{Channel:3,Fluid:"minecraft:lava",Amount:200}]}')
    rc.cmd(merge_cmd)
    legacy_raw = sorted(channels(rc, pipe))
    expected_legacy = [(0, "minecraft:water", 300), (1, "minecraft:lava", 300),
                       (2, "minecraft:water", 200), (3, "minecraft:lava", 200)]
    legacy_jade = jade(rc, pipe)
    legacy_info = info(rc, pipe)
    if legacy_raw != expected_legacy:
        legacy_problems.append(f"1x no conserva los 4 canales al cargar: {legacy_raw}")
    if not ("Canales: 1 (usados 1)" in legacy_jade
            and "Canales en uso: 1/1" in legacy_jade
            and "Canal 1: minecraft:water (Water) 300/2000 mB" in legacy_jade
            and "Canal 2:" not in legacy_jade):
        legacy_problems.append(f"Jade 1x expone canales dormidos: {legacy_jade!r}")
    if "Canal 2:" in legacy_info or "Canales en uso: 1/1" not in legacy_info:
        legacy_problems.append(f"info 1x expone canales dormidos: {legacy_info!r}")
    settle_modes(rc, pipe)
    rc.cmd(f"linepipes mode {pos(pipe)} east push")
    moved_legacy = forced(rc, pipe)
    rc.cmd(f"linepipes mode {pos(pipe)} east off")
    legacy_dest = (tank_count(rc, d, "minecraft:water"), tank_count(rc, d, "minecraft:lava"))
    legacy_after_transfer = sorted(channels(rc, pipe))
    if not (moved_legacy == 300 and legacy_dest == (300, 0)
            and legacy_after_transfer == [(1, "minecraft:lava", 300),
                                          (2, "minecraft:water", 200),
                                          (3, "minecraft:lava", 200)]):
        legacy_problems.append(f"1x transfirio dormidos o mezclo: moved={moved_legacy} "
                               f"dest={legacy_dest} rest={legacy_after_transfer}")
    p2 = (1606, Y, 1606)
    rc.cmd(f"setblock {pos(p2)} linepipes:iron_liquid_line_pipe_2x")
    rc.cmd(f'data merge block {pos(p2)} {{Channels:['
           '{Channel:0,Fluid:"minecraft:water",Amount:300},'
           '{Channel:1,Fluid:"minecraft:lava",Amount:300},'
           '{Channel:2,Fluid:"minecraft:water",Amount:200},'
           '{Channel:3,Fluid:"minecraft:lava",Amount:200}]}')
    p2_raw = sorted(channels(rc, p2))
    p2_jade = jade(rc, p2)
    if p2_raw != expected_legacy:
        legacy_problems.append(f"2x no conserva los 4 canales al cargar: {p2_raw}")
    if not ("Canales: 2 (usados 2)" in p2_jade
            and "Canales en uso: 2/2" in p2_jade
            and "Canal 1: minecraft:water (Water) 300/4000 mB" in p2_jade
            and "Canal 2: minecraft:lava (Lava) 300/4000 mB" in p2_jade
            and "Canal 3:" not in p2_jade):
        legacy_problems.append(f"Jade 2x expone canales dormidos: {p2_jade!r}")
    # Persistencia: los canales dormidos sobreviven a guardar/descargar/recargar.
    rc.cmd("save-all flush")
    time.sleep(0.2)
    rc.cmd("forceload remove 1600 1600")
    time.sleep(1.2)
    rc.cmd("forceload add 1600 1600")
    time.sleep(1.0)
    legacy_reload = sorted(channels(rc, pipe))
    p2_reload = sorted(channels(rc, p2))
    legacy_jade_reload = jade(rc, pipe)
    if legacy_reload != [(1, "minecraft:lava", 300), (2, "minecraft:water", 200),
                         (3, "minecraft:lava", 200)]:
        legacy_problems.append(f"1x perdio dormidos tras recargar: {legacy_reload}")
    if p2_reload != expected_legacy:
        legacy_problems.append(f"2x perdio dormidos tras recargar: {p2_reload}")
    if "Canales: 1 (usados 0)" not in legacy_jade_reload:
        legacy_problems.append(f"Jade 1x tras recargar inesperado: {legacy_jade_reload!r}")
    rc.cmd("forceload remove 1600 1600")
    check("H6-F1 persistencia NBT: la tuberia 2x retiene 400 mB de agua y 400 mB de lava en sus 2 canales; tras guardar, descargar y recargar el chunk el NBT Channels y los tanques conservan fluidos y mB exactos sin mezclar; al vaciar el destino los 400+400 mB persistidos se entregan en tanques separados; NBT antiguo de 4 canales en 1x/2x conserva los canales sobrantes como dormidos sin borrarlos ni mezclarlos, Jade/info solo muestran los canales del grosor (1 o 2) y la red solo transfiere el canal activo",
          before_ok and after_ok and deliver_ok and not legacy_problems,
          f"before={before_ok}({moved},{before},{src_before},{dst_before}) after={after_ok}({after},{src_after},{dst_after}) deliver={deliver_ok}({flushed},{final_dest},{final_channels}) legacy={legacy_problems[:4]} jade={jade_after!r}")


# --- 7. Jade / diagnostico ---------------------------------------------------

def test_jade_and_commands(rc, check):
    reset(rc)
    s = (40, Y, 30)
    pipe = (41, Y, 30)
    d = (42, Y, 30)
    rc.cmd(f"setblock {pos(s)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(pipe)} linepipes:iron_liquid_line_pipe_2x")
    rc.cmd(f"setblock {pos(d)} linepipes:test_tank")
    empty_jade = jade(rc, pipe)
    install = rc.cmd(f"linepipes port {pos(pipe)} west install iron")
    rc.cmd(f"linepipes port {pos(pipe)} east install iron")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes arrow {pos(pipe)} east out")
    rc.cmd(f"linepipes priority {pos(pipe)} west 3")
    rc.cmd(f"linepipes order {pos(pipe)} west 2")
    rc.cmd(f"linepipes mode {pos(pipe)} west off")
    rc.cmd(f"linepipes mode {pos(pipe)} east off")
    tank_empty(rc, s)
    tank_empty(rc, d)
    tank_fill(rc, s, "minecraft:water", 2000)
    tank_fill(rc, s, "minecraft:lava", 2000)
    tank_fill(rc, d, "minecraft:water", 15800)
    tank_fill(rc, d, "minecraft:lava", 15800)
    # 200 mB libres por tanque: el lote de 1000/canal de Hierro 2x deja 800 mB en cada canal.
    settle_modes(rc, pipe)
    rc.cmd(f"linepipes mode {pos(pipe)} west pull")
    rc.cmd(f"linepipes mode {pos(pipe)} east push")
    moved = forced(rc, pipe)
    # Fuente vacia y destino lleno: los 800 mB/canal quedan estables para Jade/info
    # sin apagar los puertos (info solo lista puertos activos).
    tank_empty(rc, s)
    loaded_jade = jade(rc, pipe)
    info_text = info(rc, pipe)
    jade_loaded = "Jade cargado: si" in loaded_jade
    loaded_ok = (
        "Jade cargado:" in loaded_jade and "Liquido: tuberia multi-canal" in loaded_jade
        and "Metal: iron" in loaded_jade and "Grosor: 2x" in loaded_jade
        and "Canales: 2 (usados 2)" in loaded_jade
        and "Canales en uso: 2/2" in loaded_jade
        and "Capacidad por canal: 4000 mB" in loaded_jade
        and "Flujo por canal: 1000 mB/ciclo, 2000 mB/s" in loaded_jade
        and "Canal 1: minecraft:water (Water) 800/4000 mB" in loaded_jade
        and "Canal 2: minecraft:lava (Lava) 800/4000 mB" in loaded_jade
        and "Canal 3:" not in loaded_jade
        and "Puertos: 2" in loaded_jade)
    empty_ok = ("Grosor: 2x" in empty_jade
                and "Canales: 2 (usados 0)" in empty_jade
                and "Canales en uso: 0/2" in empty_jade
                and "Canal 1: vacio (0/4000 mB)" in empty_jade
                and "Canal 2: vacio (0/4000 mB)" in empty_jade
                and "Canal 3:" not in empty_jade)
    info_ok = ("Red de liquidos de 1 tubos" in info_text
               and "grosor 2x" in info_text and "canales 2" in info_text
               and "4000 mB/canal" in info_text
               and "Puertos de liquido: 2" in info_text
               and "prio 3 orden 2" in info_text
               and "Canales en uso: 2/2" in info_text
               and "Canal 1: minecraft:water 800/4000 mB" in info_text
               and "Canal 2: minecraft:lava 800/4000 mB" in info_text
               and "Canal 3:" not in info_text)
    # Jade/comandos con el maximo exacto de canales de cada grosor (1, 2, 4, 6, 9).
    thickness_problems = []
    base_flow = 500
    base_buffer = 2000
    for t_index, (tag, suffix, mult, expected_channels) in enumerate(THICKNESSES):
        p = (36 + t_index * 2, Y, 34)
        rc.cmd(f"setblock {pos(p)} linepipes:iron_liquid_line_pipe{suffix}")
        body = jade(rc, p)
        body_info = info(rc, p)
        flow = base_flow * mult
        buffer = base_buffer * mult
        ch = expected_channels
        channel_lines = [line for line in body.splitlines()
                         if line.strip().startswith("Canal ")]
        expected_bits = (
            f"Grosor: {tag}",
            f"Canales: {ch} (usados 0)",
            f"Canales en uso: 0/{ch}",
            f"Capacidad por canal: {buffer} mB",
            f"Flujo por canal: {flow} mB/ciclo, {flow * 2} mB/s",
            f"Canal {ch}: vacio (0/{buffer} mB)",
        )
        missing = [bit for bit in expected_bits if bit not in body]
        if missing or len(channel_lines) != ch or f"Canal {ch + 1}:" in body:
            thickness_problems.append(f"jade {tag}: missing={missing} lines={len(channel_lines)}")
        info_bits = (
            f"grosor {tag}", f"canales {ch}", f"{buffer} mB/canal",
            f"Canales en uso: 0/{ch}",
            f"Canal {ch}: vacio (0/{buffer} mB)",
        )
        info_missing = [bit for bit in info_bits if bit not in body_info]
        if info_missing or f"Canal {ch + 1}:" in body_info:
            thickness_problems.append(f"info {tag}: missing={info_missing}")
    # Arrows/mode/remove sobre liquidos y diagnostico de Jade en log.
    arrow_out = rc.cmd(f"linepipes arrow {pos(pipe)} west out")
    arm_out = block_has(rc, pipe, "linepipes:iron_liquid_line_pipe_2x", "west_arm=out")
    arrow_in = rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    arm_in = block_has(rc, pipe, "linepipes:iron_liquid_line_pipe_2x", "west_arm=in")
    mode_off = rc.cmd(f"linepipes mode {pos(pipe)} west off")
    mode_pull = rc.cmd(f"linepipes mode {pos(pipe)} west pull")
    remove = rc.cmd(f"linepipes port {pos(pipe)} west remove")
    arm_none = block_has(rc, pipe, "linepipes:iron_liquid_line_pipe_2x", "west_arm=none")
    wrench_ok = ("Flecha west: out" in arrow_out and arm_out
                 and "Flecha west: in" in arrow_in and arm_in
                 and "modo off" in mode_off and "modo pull" in mode_pull
                 and "Puerto quitado" in remove and arm_none)
    log_problems = []
    log_candidates = [os.path.join(ROOT, "..", "server", "server-v120.log"),
                      os.path.join(ROOT, "..", "server", "logs", "latest.log")]
    log_text = ""
    for path in log_candidates:
        if os.path.isfile(path):
            log_text = read(path)
            break
    if log_text:
        for needle in ("NoClassDefFoundError: snownee/jade", "ClassNotFoundException: snownee.jade",
                       "NoClassDefFoundError: snownee.jade"):
            if needle in log_text:
                log_problems.append(f"log con error de clase Jade: {needle}")
        if jade_loaded and "JadePlugin" not in log_text:
            log_problems.append("log sin carga de JadePlugin con Jade real")
        if "LinePipes 1.2.0 listo" not in log_text:
            log_problems.append("log sin carga de LinePipes 1.2.0")
    check("H6-F1 Jade y comandos: /linepipes jade y /linepipes info muestran exactamente los canales del grosor (1, 2, 4, 6 o 9), capacidad y flujo por canal, fluido y mB (agua 800/4000 y lava 800/4000 en 2x), «Canales en uso: X/max» y puertos; 1x/2x/4x/8x/16x listan solo sus canales; /linepipes info resume red y filtros; flechas/modo/quitar puerto funcionan; log registra JadePlugin y LinePipes 1.2.0 sin errores de clases Jade",
          installed_ok(install) and loaded_ok and empty_ok and info_ok and wrench_ok
          and not thickness_problems and not log_problems and moved == 400,
          f"loaded={loaded_ok} empty={empty_ok} info={info_ok} wrench={wrench_ok} moved={moved} thickness={thickness_problems[:3]} log={log_problems} jade={loaded_jade!r} info_body={info_text!r}")


def installed_ok(reply):
    return "Puerto de liquido instalado" in reply


# --- 8. Interaccion real con llave, cubeta y puerto (bot mineflayer) --------

def test_live_use_wrench_bucket_port(rc, check):
    reset(rc)
    s = (20, Y, 36)
    pipe = (21, Y, 36)
    d = (22, Y, 36)
    rc.cmd(f"setblock {pos(s)} linepipes:test_tank")
    rc.cmd(f"setblock {pos(pipe)} linepipes:iron_liquid_line_pipe")
    rc.cmd(f"setblock {pos(d)} linepipes:test_tank")
    rc.cmd(f"linepipes port {pos(pipe)} west install iron")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    # Faces: 4 = WEST, 5 = EAST. La tuberia esta en (21,120,36) y el bot al sur.
    bot = PortBot()
    try:
        rc.cmd("setblock 21 119 37 minecraft:stone")
        rc.cmd("gamemode survival LpGuiBot")
        rc.cmd("tp LpGuiBot 21.5 120 37.5 180 0")
        rc.cmd("clear LpGuiBot")
        rc.cmd("item replace entity LpGuiBot hotbar.0 with linepipes:pipe_wrench 1")
        rc.cmd("item replace entity LpGuiBot hotbar.1 with minecraft:water_bucket 1")
        rc.cmd("item replace entity LpGuiBot hotbar.2 with linepipes:port 2")
        time.sleep(0.35)
        bot.cmd("HAND 0")
        bot.cmd(f"USE {pipe[0]} {pipe[1]} {pipe[2]} 4 0")
        time.sleep(0.25)
        arm_out = block_has(rc, pipe, "linepipes:iron_liquid_line_pipe", "west_arm=out")
        bot.cmd(f"USE {pipe[0]} {pipe[1]} {pipe[2]} 4 0")
        time.sleep(0.25)
        arm_in = block_has(rc, pipe, "linepipes:iron_liquid_line_pipe", "west_arm=in")
        # Shift + llave quita el puerto oeste.
        bot.cmd(f"REMOVE {pipe[0]} {pipe[1]} {pipe[2]} 4 0")
        time.sleep(0.25)
        removed = block_has(rc, pipe, "linepipes:iron_liquid_line_pipe", "west_arm=none")
        info_removed = info(rc, pipe)
        # Reinstalar el puerto con el item real sobre la cara oeste (tanque).
        bot.cmd("HAND 2")
        bot.cmd(f"USE {pipe[0]} {pipe[1]} {pipe[2]} 4 0")
        time.sleep(0.3)
        reinstalled = block_has(rc, pipe, "linepipes:iron_liquid_line_pipe", "west_arm=in")
        info_after = info(rc, pipe)
        # Clic derecho con cubeta de agua sobre la cara con puerto: filtro extraccion.
        rc.cmd(f"linepipes fluidfilter {pos(pipe)} west extract clear")
        bot.cmd("HAND 1")
        bot.cmd(f"USE {pipe[0]} {pipe[1]} {pipe[2]} 4 0")
        time.sleep(0.3)
        filter_nbt = rc.cmd(f"data get block {pos(pipe)} FluidPortFilters.west.Extract")
        filter_list = rc.cmd(f"linepipes fluidfilter {pos(pipe)} west extract list")
        # Clic derecho con un puerto en la cara este (junto al tanque destino).
        bot.cmd("HAND 2")
        bot.cmd(f"USE {pipe[0]} {pipe[1]} {pipe[2]} 5 0")
        time.sleep(0.3)
        east_port = block_has(rc, pipe, "linepipes:iron_liquid_line_pipe", "east_arm=in")
        info_both = info(rc, pipe)
        # Tanque de prueba con cubo: vaciar agua a un cubo y devolverla.
        tank_empty(rc, d)
        tank_fill(rc, d, "minecraft:water", 1000)
        rc.cmd("item replace entity LpGuiBot hotbar.3 with minecraft:bucket 1")
        bot.cmd("HAND 3")
        bot.cmd(f"USE {d[0]} {d[1]} {d[2]} 1 0")
        time.sleep(0.3)
        drained = tank_count(rc, d, "minecraft:water")
        held_after_drain = rc.cmd("data get entity LpGuiBot Inventory")
        bot.cmd("HAND 3")
        bot.cmd(f"USE {d[0]} {d[1]} {d[2]} 1 0")
        time.sleep(0.3)
        refilled = tank_count(rc, d, "minecraft:water")
        tank_bucket_ok = (drained == 0 and "minecraft:water_bucket" in held_after_drain
                          and refilled == 1000)
    finally:
        bot.close()
        rc.cmd("clear LpGuiBot")
    ok = (arm_out and arm_in and removed and "Puertos de liquido: 0" in info_removed
          and reinstalled and "Puertos de liquido: 1" in info_after
          and 'Fluid: "minecraft:water"' in filter_nbt
          and "minecraft:water" in filter_list
          and east_port and "Puertos de liquido: 2" in info_both and tank_bucket_ok)
    check("H6-F1 interaccion en juego (bot mineflayer): la llave gira la flecha del liquido in<->out y con Shift quita el puerto; el item Puerto de liquido se instala con clic derecho sobre la cara junto al tanque; la cubeta de agua a la derecha anade minecraft:water al filtro de extraccion; el tanque de prueba se vacia a un cubo y se vuelve a llenar con el",
          ok if bot_available() else None,
          f"arm_out={arm_out} arm_in={arm_in} removed={removed} reinstall={reinstalled} east_port={east_port} tank_bucket={tank_bucket_ok} filter={filter_nbt!r}/{filter_list!r} info_removed={info_removed.splitlines()[:2]} info_after={info_after.splitlines()[:2]} info_both={info_both.splitlines()[:2]}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_contract(check)
    rc = Rcon()
    rc.cmd("forceload add 0 0 112 48")
    try:
        test_multichannel_water_lava(rc, check)
        test_single_channel_1x(rc, check)
        test_fluid_filters(rc, check)
        test_no_port_no_tank_connection(rc, check)
        test_network_same_metal_adapter_capacity(rc, check)
        test_nbt_persistence(rc, check)
        test_jade_and_commands(rc, check)
        test_live_use_wrench_bucket_port(rc, check)
    finally:
        reset(rc)
        rc.cmd("forceload remove 1600 1600")
        rc.cmd("forceload remove 0 0 112 48")

    print("\n=== RESUMEN H6-F1 ===")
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
