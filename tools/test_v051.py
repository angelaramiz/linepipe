"""Pruebas de la version 0.5.1: idioma es_mx, mods.toml, docs y marcas huerfanas.

Cubre:
  1. Archivos estaticos (sin servidor): es_mx.json con las mismas claves que
     en_us/es_es y texto en espanol de Mexico (sin caer a ingles), mods.toml
     con descripcion actual y enlaces del repositorio, version vigente en
     gradle.properties y su seccion en CHANGELOG, docs/COMPILAR.md sin contrasena RCON en
     texto plano y check_models.py en verde.
  2. En servidor Forge con RCON: una marca valida sigue funcionando; al romper
     un inventario marcado (con /setblock, reemplazo directo de bloque o
     rotura real de jugador con bot mineflayer) y colocar un inventario nuevo
     en la misma posicion, el nuevo empieza sin marca heredada y despacha
     normal. Tambien se prueba una marca sin tubera vecina que se limpia al
     desaparecer el inventario.

Uso: python tools/test_v051.py
Requiere el servidor encendido con RCON en 127.0.0.1:25575 y password prueba123.
La rotura con jugador usa tools/bot/break_block.mjs (node + mineflayer); si no
esta disponible se marca como OMITIDA.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time

from test_linepipes import Rcon, count_items, fill

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
LANG_DIR = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "lang")
TOML_PATH = os.path.join(ROOT, "src", "main", "resources", "META-INF", "mods.toml")
COMPILAR_PATH = os.path.join(ROOT, "docs", "COMPILAR.md")
BOT_DIR = os.path.join(TOOLS, "bot")
BOT_SCRIPT = os.path.join(BOT_DIR, "break_block.mjs")

ARENA_CLEAR = "fill -2 98 -4 10 102 5 minecraft:air"
ARENA_FLOOR = "fill -2 99 -4 10 99 5 minecraft:stone"

PIPE = (1, 100, 0)
SRC = (0, 100, 0)
DST = (2, 100, 0)
ISO_BARREL = (8, 100, 3)
ISO_PIPE = (7, 100, 3)
BOT_BARREL = (5, 100, 3)
BOT_PIPE = (4, 100, 3)
BOT_DST = (3, 100, 3)
BOT_NAME = "LpV051Bot"


def pos(p):
    return f"{p[0]} {p[1]} {p[2]}"


def clean(rc):
    rc.cmd(ARENA_CLEAR)
    rc.cmd(ARENA_FLOOR)
    rc.cmd("kill @e[type=minecraft:item,x=4,y=100,z=0,distance=..40]")
    time.sleep(0.1)


def kill_drops(rc, p=PIPE, radius=8):
    rc.cmd(f"kill @e[type=minecraft:item,x={p[0]},y={p[1]},z={p[2]},distance=..{radius}]")


def moved_in_run(rc, origin):
    body = rc.cmd(f"linepipes run {pos(origin)}")
    match = re.search(r"(\d+) items", body)
    return int(match.group(1)) if match else -1


def run_cycles(rc, origin, times):
    total = 0
    for _ in range(times):
        total += max(0, moved_in_run(rc, origin))
    return total


def info(rc, origin):
    return rc.cmd(f"linepipes info {pos(origin)}")


def line_at(rc, origin, p):
    """Linea de /linepipes info que corresponde a ese inventario."""
    body = info(rc, origin)
    # BlockPos.toShortString() en 1.20.1 devuelve "x, y, z" (sin corchetes).
    stamp = f"{p[0]}, {p[1]}, {p[2]}"
    for line in body.splitlines():
        if stamp in line:
            return line
    return ""


def bot_available():
    if shutil.which("node") is None:
        return False
    return os.path.isfile(BOT_SCRIPT) and os.path.isdir(
        os.path.join(BOT_DIR, "node_modules", "mineflayer"))


def setup_flow(rc, src_block="minecraft:barrel", dst_block="minecraft:barrel"):
    """Tubo unico con fuente al oeste (flecha in) y destino al este (flecha out)."""
    clean(rc)
    rc.cmd(f"setblock {pos(SRC)} {src_block}")
    rc.cmd(f"setblock {pos(DST)} {dst_block}")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    rc.cmd(f"linepipes port {pos(PIPE)} west install")
    rc.cmd(f"linepipes port {pos(PIPE)} east install")
    for p in (SRC, DST):
        rc.cmd(f"linepipes mark {pos(p)} clear")
    time.sleep(0.1)


# ---------------------------------------------------------------------------
# 1. Comprobaciones estaticas (sin servidor)
# ---------------------------------------------------------------------------

def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def test_es_mx_file(check):
    names = ("en_us.json", "es_es.json", "es_mx.json")
    paths = [os.path.join(LANG_DIR, name) for name in names]
    missing = [name for name, path in zip(names, paths) if not os.path.isfile(path)]
    if missing:
        check("es_mx.json existe y tiene las mismas claves que en_us y es_es",
              False, f"faltan: {missing}")
        return
    try:
        en = load_json(paths[0])
        es = load_json(paths[1])
        mx = load_json(paths[2])
    except (OSError, ValueError) as error:
        check("es_mx.json existe y tiene las mismas claves que en_us y es_es",
              False, f"JSON invalido: {error}")
        return
    same_keys = set(mx) == set(en) == set(es)
    non_empty = all(isinstance(v, str) and v.strip() for v in mx.values())
    # Lo unico que puede coincidir con ingles es la marca, los simbolos + y -
    # y texto sin traduccion posible; cualquier frase debe estar en espanol.
    allowed_same = {"itemGroup.linepipes", "linepipes.port.minus", "linepipes.port.plus"}
    # Los valores que solo son marcadores de formato ("%s %s") no se traducen.
    same_as_english = {key for key, value in mx.items()
                       if key in en and en[key] == value
                       and re.sub(r"%\d*\$?[sdif]|[%s<>:/\-+.,()·\s]", "", value)}
    untranslated = same_as_english - allowed_same
    # Palabras clave en espanol de Mexico que no deben caer a ingles.
    mexican_ok = ("tubería" in mx.get("block.linepipes.line_pipe", "").lower()
                  and "conexión" in mx.get("item.linepipes.port", "").lower()
                  and "jalar" in mx.get("linepipes.mode.pull", "").lower()
                  and "extracción" in mx.get("linepipes.port.extract", "").lower()
                  and "prioridad" in mx.get("linepipes.port.priority", "").lower())
    ok = same_keys and non_empty and not untranslated and mexican_ok
    check("es_mx.json existe, tiene las mismas claves que en_us/es_es y traduce todo al espanol",
          ok,
          f"claves_iguales={same_keys} no_vacias={non_empty} "
          f"en_ingles={sorted(untranslated)} claves_mx={len(mx)}")


def test_mods_toml(check):
    if not os.path.isfile(TOML_PATH):
        check("mods.toml: descripcion actual, enlaces de GitHub y sin example.local",
              False, "no existe mods.toml")
        return
    with open(TOML_PATH, encoding="utf-8") as handle:
        text = handle.read()
    lower = text.lower()
    needles = ("flechas", "puerto", "gui", "filtros", "prioridad", "orden", "despachador")
    missing_words = [word for word in needles if word not in lower]
    tracker = 'issueTrackerURL="https://github.com/angelaramiz/linepipe/issues"' in text
    display = 'displayURL="https://github.com/angelaramiz/linepipe"' in text
    no_example = "example.local" not in text
    ok = tracker and display and no_example and not missing_words
    check("mods.toml: descripcion actual (flechas, puerto, GUI, filtros, prioridad, orden, despacho) y enlaces de GitHub",
          ok,
          f"issueTracker={tracker} display={display} sin_example={no_example} "
          f"faltan={missing_words}")


def test_docs_and_version(check):
    problems = []
    with open(COMPILAR_PATH, encoding="utf-8") as handle:
        compilar = handle.read()
    if "<RCON_PASSWORD>" not in compilar:
        problems.append("COMPILAR.md no usa <RCON_PASSWORD>")
    # La contrasena antigua de ejemplo no debe quedar en ningun archivo de docs.
    legacy = "prueba" + "123"
    docs_dir = os.path.join(ROOT, "docs")
    leaks = []
    for folder, _, files in os.walk(docs_dir):
        for name in files:
            path = os.path.join(folder, name)
            try:
                with open(path, encoding="utf-8") as handle:
                    if legacy in handle.read():
                        leaks.append(os.path.relpath(path, ROOT))
            except (OSError, UnicodeDecodeError):
                pass
    if leaks:
        problems.append(f"contrasena RCON en texto plano en {leaks}")
    with open(os.path.join(ROOT, "gradle.properties"), encoding="utf-8") as handle:
        props = handle.read()
    match = re.search(r"^mod_version=(\d+\.\d+\.\d+)\s*$", props, re.M)
    version = match.group(1) if match else None
    if version is None:
        problems.append("gradle.properties no tiene un mod_version SemVer valido")
    with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as handle:
        changelog = handle.read()
    if version and f"## [{version}]" not in changelog:
        problems.append(f"CHANGELOG.md no tiene la seccion [{version}]")
    if "## [0.5.1]" not in changelog:
        problems.append("CHANGELOG.md no conserva la seccion [0.5.1]")
    check("Documentacion y version: <RCON_PASSWORD> en docs (sin contrasena en texto plano), mod_version vigente y CHANGELOG con su seccion e historial [0.5.1]",
          not problems, "; ".join(problems))


def test_check_models_script(check):
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=60)
    body = (result.stdout or "") + (result.stderr or "")
    ok = result.returncode == 0 and "OK:" in (result.stdout or "")
    check("python tools/check_models.py termina OK con la validacion de es_mx.json y mods.toml",
          ok, f"codigo={result.returncode} salida={body.strip()[:400]!r}")


# ---------------------------------------------------------------------------
# 2. Pruebas en servidor: marcas validas y marcas huerfanas
# ---------------------------------------------------------------------------

def test_valid_mark_still_works(rc, check):
    setup_flow(rc)
    rc.cmd(f"linepipes mark {pos(SRC)} output")
    rc.cmd(f"linepipes mark {pos(DST)} output")
    # SRC marcado OUTPUT con flecha IN queda bloqueado como fuente.
    time.sleep(0.1)
    time.sleep(0.1)
    src_line = line_at(rc, PIPE, SRC)
    dst_line = line_at(rc, PIPE, DST)
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    moved_blocked = run_cycles(rc, PIPE, 3)
    dst_blocked = count_items(rc, DST)
    # Al quitar la marca, la cara vuelve a su modo automatico y despacha.
    rc.cmd(f"linepipes mark {pos(SRC)} clear")
    time.sleep(0.1)
    src_after = line_at(rc, PIPE, SRC)
    moved_ok = run_cycles(rc, PIPE, 6)
    dst_ok = count_items(rc, DST)
    src_left = count_items(rc, SRC)
    ok = ("marca output" in src_line and "marca output" in dst_line
          and moved_blocked == 0 and dst_blocked == {}
          and "marca" not in src_after
          and moved_ok >= 1 and src_left == {}
          and dst_ok == {"minecraft:iron_ingot": 4})
    check("Marca valida: /linepipes info la muestra y bloquea la fuente OUTPUT; al limpiarla despacha normal",
          ok, f"src={src_line!r} dst={dst_line!r} bloqueado=({moved_blocked},{dst_blocked}) "
              f"limpio=({moved_ok},{dst_ok}) src_limpio={src_after!r}")


def test_mark_cleared_on_break_and_new_chest(rc, check):
    setup_flow(rc)
    rc.cmd(f"linepipes mark {pos(SRC)} output")
    time.sleep(0.1)
    before = line_at(rc, PIPE, SRC)
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    blocked = run_cycles(rc, PIPE, 3)
    # Romper el barril marcado (sin jugador) y poner un cofre nuevo en la misma posicion.
    rc.cmd(f"setblock {pos(SRC)} minecraft:air")
    time.sleep(0.15)
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    time.sleep(0.2)
    after = line_at(rc, PIPE, SRC)
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    moved = run_cycles(rc, PIPE, 6)
    got = count_items(rc, DST)
    src_left = count_items(rc, SRC)
    ok = ("marca output" in before
          and blocked == 0
          and "marca" not in after
          and moved >= 1 and src_left == {}
          and got == {"minecraft:iron_ingot": 4})
    check("Romper con setblock y poner un cofre nuevo en la misma posicion: no hereda la marca y despacha",
          ok, f"antes={before!r} bloqueado={blocked} despues={after!r} "
              f"movidos={moved} destino={got}")


def test_mark_cleared_on_direct_replacement(rc, check):
    setup_flow(rc)
    rc.cmd(f"linepipes mark {pos(SRC)} output")
    time.sleep(0.1)
    before = line_at(rc, PIPE, SRC)
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    blocked = run_cycles(rc, PIPE, 3)
    # Reemplazo directo del bloque marcado por otro inventario distinto (sin pasar por aire).
    rc.cmd(f"setblock {pos(SRC)} minecraft:chest")
    time.sleep(0.25)
    after = line_at(rc, PIPE, SRC)
    fill(rc, SRC, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    moved = run_cycles(rc, PIPE, 6)
    got = count_items(rc, DST)
    src_left = count_items(rc, SRC)
    ok = ("marca output" in before
          and blocked == 0
          and "marca" not in after
          and moved >= 1 and src_left == {}
          and got == {"minecraft:iron_ingot": 4})
    check("Reemplazo directo de un inventario marcado por otro bloque: la marca vieja no se hereda",
          ok, f"antes={before!r} bloqueado={blocked} despues={after!r} "
              f"movidos={moved} destino={got}")


def test_mark_cleared_without_pipe_neighbor(rc, check):
    # Inventario marcado sin tuberia al lado: la limpieza no depende de un vecino
    # tuberia; la poda periodica / validacion al leer detecta que ya no existe.
    clean(rc)
    rc.cmd(f"setblock {pos(ISO_BARREL)} minecraft:barrel")
    time.sleep(0.1)
    rc.cmd(f"linepipes mark {pos(ISO_BARREL)} input")
    time.sleep(0.1)
    rc.cmd(f"setblock {pos(ISO_BARREL)} minecraft:air")
    time.sleep(0.8)
    rc.cmd(f"setblock {pos(ISO_BARREL)} minecraft:barrel")
    rc.cmd(f"setblock {pos(ISO_PIPE)} linepipes:line_pipe")
    rc.cmd(f"linepipes arrow {pos(ISO_PIPE)} east in")
    rc.cmd(f"linepipes port {pos(ISO_PIPE)} east install")
    time.sleep(0.3)
    line = line_at(rc, ISO_PIPE, ISO_BARREL)
    ok = bool(line) and "marca" not in line
    check("Marca sin tuberia vecina: al desaparecer el inventario y poner uno nuevo ya no hay marca",
          ok, f"linea={line!r}")


def test_mark_cleared_by_player_break(rc, check, name=BOT_NAME):
    if not bot_available():
        check("Rotura real de jugador (bot mineflayer, creativo): el inventario nuevo no hereda la marca",
              None, "OMITIDA: falta node o tools/bot/node_modules/mineflayer")
        return
    clean(rc)
    rc.cmd(f"setblock {pos(BOT_BARREL)} minecraft:barrel")
    rc.cmd(f"setblock {pos(BOT_DST)} minecraft:barrel")
    rc.cmd(f"setblock {pos(BOT_PIPE)} linepipes:line_pipe")
    rc.cmd(f"linepipes arrow {pos(BOT_PIPE)} east in")
    rc.cmd(f"linepipes arrow {pos(BOT_PIPE)} west out")
    rc.cmd(f"linepipes port {pos(BOT_PIPE)} east install")
    rc.cmd(f"linepipes port {pos(BOT_PIPE)} west install")
    time.sleep(0.15)
    rc.cmd(f"linepipes mark {pos(BOT_BARREL)} input")
    time.sleep(0.15)
    before = line_at(rc, BOT_PIPE, BOT_BARREL)
    # El bot se coloca a tres bloques del barril, sobre una barrera, como en test_v031.
    rc.cmd(f"op {name}")
    rc.cmd(f"setblock {BOT_BARREL[0] + 3} {BOT_BARREL[1] - 1} {BOT_BARREL[2]} minecraft:barrier")
    result = subprocess.run(
        ["node", BOT_SCRIPT, "127.0.0.1", "25565", name,
         str(BOT_BARREL[0]), str(BOT_BARREL[1]), str(BOT_BARREL[2]), "creative"],
        cwd=BOT_DIR, capture_output=True, text=True, timeout=90)
    time.sleep(0.5)
    gone = rc.cmd(f"execute if block {pos(BOT_BARREL)} minecraft:barrel")
    broken_ok = result.returncode == 0 and "Test passed" not in gone
    # Poner un barril nuevo en la misma posicion: debe empezar sin marca.
    rc.cmd(f"setblock {pos(BOT_BARREL)} minecraft:barrel")
    time.sleep(0.25)
    after = line_at(rc, BOT_PIPE, BOT_BARREL)
    fill(rc, BOT_BARREL, "minecraft:iron_ingot", 4, 1)
    time.sleep(0.1)
    moved = run_cycles(rc, BOT_PIPE, 6)
    left = count_items(rc, BOT_BARREL)
    got = count_items(rc, BOT_DST)
    ok = ("marca input" in before and broken_ok and "marca" not in after
          and moved >= 1 and left == {}
          and got == {"minecraft:iron_ingot": 4})
    check("Rotura real de jugador (bot mineflayer, creativo): el inventario nuevo no hereda la marca y vuelve a despachar",
          ok, f"antes={before!r} roto={broken_ok} rc={result.returncode} "
              f"salida={result.stdout.strip()[:160]!r} despues={after!r} "
              f"movidos={moved} restante={left} destino={got}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    # Estaticas primero: no necesitan servidor.
    test_es_mx_file(check)
    test_mods_toml(check)
    test_docs_and_version(check)
    test_check_models_script(check)

    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        test_valid_mark_still_works(rc, check)
        test_mark_cleared_on_break_and_new_chest(rc, check)
        test_mark_cleared_on_direct_replacement(rc, check)
        test_mark_cleared_without_pipe_neighbor(rc, check)
        test_mark_cleared_by_player_break(rc, check)
    finally:
        clean(rc)
        rc.cmd(f"deop {BOT_NAME}")
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN v0.5.1 ===")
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
