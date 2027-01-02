"""Pruebas H4-F2 (LinePipes 1.0.0): integracion opcional con Jade.

Cubre:
  1. Estaticas: dependencia compileOnly de Jade 11.13.1+forge (sin empaquetar
     Jade en el jar), plugin @WailaPlugin con IWailaPlugin y registro de
     IServerDataProvider/IBlockComponentProvider, aislamiento de clases Jade
     fuera del nucleo, traducciones y documentacion.
  2. Servidor: /linepipes jade <pos> expone el mismo contrato que Jade envia al
     cliente (metal, grosor, capacidad, oxidacion/encerado y buffer interno)
     con valores reales; si Jade no esta cargado lo indica y el log no tiene
     errores de clases de Jade; si Jade esta instalado confirma la carga del
     plugin en el log.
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

from test_linepipes import Rcon, fill
from test_v050 import clean, pos

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
BUILD_GRADLE = os.path.join(ROOT, "build.gradle")
MODS_TOML = os.path.join(ROOT, "src", "main", "resources", "META-INF", "mods.toml")
PIPE = (1, 100, 0)
SRC = (0, 100, 0)
DST = (2, 100, 0)


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def jade_output(rc, p=PIPE):
    body = rc.cmd(f"linepipes jade {pos(p)}")
    jade_loaded = "Jade cargado: si" in body
    return body, jade_loaded


def server_log():
    candidates = [
        os.path.join(ROOT, "..", "server", "logs", "latest.log"),
        os.path.join(ROOT, "..", "server", "server-h4.log"),
        os.path.join(ROOT, "..", "server", "server-v090.log"),
    ]
    newest = None
    for path in candidates:
        if os.path.isfile(path):
            if newest is None or os.path.getmtime(path) > os.path.getmtime(newest):
                newest = path
    if newest is None:
        return ""
    return read(newest)


def test_static_contract(check):
    problems = []
    gradle = read(BUILD_GRADLE)
    if "https://api.modrinth.com/maven" not in gradle:
        problems.append("build.gradle sin repositorio Modrinth")
    if "compileOnly 'maven.modrinth:jade:11.13.1+forge'" not in gradle:
        problems.append("build.gradle sin compileOnly de Jade 11.13.1+forge")
    for bad in ("implementation 'maven.modrinth:jade", "implementation \"maven.modrinth:jade",
                "include 'maven.modrinth:jade", "jarJar"):
        if bad in gradle:
            problems.append(f"build.gradle empaqueta o declara Jade como {bad}")
    plugin = read(os.path.join(JAVA_DIR, "JadePlugin.java"))
    provider = read(os.path.join(JAVA_DIR, "PipeJadeProvider.java"))
    display = read(os.path.join(JAVA_DIR, "PipeDisplayData.java"))
    for needle in ("@WailaPlugin", "implements IWailaPlugin", "registerBlockDataProvider(PipeJadeProvider.INSTANCE, PipeBlockEntity.class)",
                   "registerBlockComponent(PipeJadeProvider.INSTANCE, PipeBlock.class)"):
        if needle not in plugin:
            problems.append(f"JadePlugin sin {needle}")
    for needle in ("implements IBlockComponentProvider, IServerDataProvider<BlockAccessor>",
                   "appendServerData(CompoundTag data, BlockAccessor accessor)",
                   "appendTooltip(ITooltip tooltip, BlockAccessor accessor, IPluginConfig config)",
                   '"linepipes.jade.metal_thickness"', '"linepipes.jade.capacity"',
                   '"linepipes.jade.state_copper_waxed"', '"linepipes.jade.held"',
                   '"linepipes.jade.blocked"'):
        if needle not in provider:
            problems.append(f"PipeJadeProvider sin {needle}")
    if "snownee." in display:
        problems.append("PipeDisplayData no debe depender de clases Jade")
    # Solo los dos archivos del plugin pueden importar snownee.jade.
    for name in os.listdir(JAVA_DIR):
        if not name.endswith(".java") or name in ("JadePlugin.java", "PipeJadeProvider.java"):
            continue
        source = read(os.path.join(JAVA_DIR, name))
        if "snownee.jade" in source or "JadePlugin" in source or "PipeJadeProvider" in source:
            problems.append(f"{name} referencia clases de Jade")
    toml = read(MODS_TOML)
    if 'modId="jade"' not in toml or 'mandatory=false' not in toml[toml.find('modId="jade"'):toml.find('modId="jade"') + 200]:
        problems.append("mods.toml sin dependencia opcional de Jade")
    # Traducciones del HUD en los 3 idiomas.
    for lang in ("en_us", "es_es", "es_mx"):
        data = json.loads(read(os.path.join(ASSETS, "lang", lang + ".json")))
        for key in ("linepipes.jade.metal_thickness", "linepipes.jade.capacity",
                    "linepipes.jade.state_copper", "linepipes.jade.state_copper_waxed",
                    "linepipes.jade.state_active", "linepipes.jade.held",
                    "linepipes.jade.blocked", "linepipes.jade.port.waiting",
                    "linepipes.oxidation.none", "linepipes.oxidation.exposed",
                    "linepipes.oxidation.weathered", "linepipes.oxidation.oxidized"):
            if key not in data or not str(data[key]).strip():
                problems.append(f"{lang}: falta {key}")
    # El jar compilado no contiene clases de Jade.
    jars = sorted(glob.glob(os.path.join(ROOT, "build", "libs", "linepipes-*.jar")))
    jars = [j for j in jars if not j.endswith("-sources.jar")]
    if jars:
        with zipfile.ZipFile(jars[-1]) as archive:
            names = archive.namelist()
            bundled = [n for n in names if n.startswith("snownee/jade/")]
            if bundled:
                problems.append(f"el jar empaqueta clases Jade: {bundled[:3]}")
            if "com/connie/linepipes/JadePlugin.class" not in names or "com/connie/linepipes/PipeJadeProvider.class" not in names:
                problems.append("el jar no contiene las clases opcionales de Jade")
    readme = read(os.path.join(ROOT, "README.md")).lower()
    diseno = read(os.path.join(ROOT, "docs", "LINE PIPES - DISENO.md")).lower()
    for label, text in (("README", readme), ("DISENO", diseno)):
        for needle in ("jade", "11.13.1", "buffer", "grosor", "oxidaci"):
            if needle not in text:
                problems.append(f"{label} sin '{needle}'")
        if "opcional" not in text:
            problems.append(f"{label} sin mencionar que Jade es opcional")
    check("H4-F2 estatico: Jade 11.13.1+forge solo compileOnly (sin clases Jade en el jar), plugin @WailaPlugin con proveedor servidor/cliente, nucleo aislado, traducciones en 3 idiomas y docs",
          not problems, "; ".join(problems[:8]))


def test_server_tooltip_data(rc, check):
    problems = []
    clean(rc)
    # Caso Cobre 2x expuesto y encerado con buffer sembrado 5/8.
    rc.cmd(f"setblock {pos(SRC)} minecraft:barrel")
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe_2x[oxidation=exposed,waxed=true]")
    rc.cmd(f"setblock {pos(DST)} minecraft:barrel")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east in")
    rc.cmd(f"linepipes port {pos(PIPE)} west install copper")
    rc.cmd(f"linepipes port {pos(PIPE)} east install copper")
    rc.cmd(f"data merge block {pos(PIPE)} {{Buffer:[{{id:\"minecraft:iron_ingot\",Count:5b}}]}}")
    time.sleep(0.08)
    copper, jade_loaded_1 = jade_output(rc, PIPE)
    copper_ok = ("Metal: copper" in copper and "Grosor: 2x" in copper
                 and "Capacidad: 4 items/ciclo, 4 items/s" in copper
                 and "Estado: oxidacion exposed, encerada" in copper
                 and "Buffer" not in copper and "Transito: 5 items" in copper
                 and "Retenido: 5x minecraft:iron_ingot (destino lleno)" in copper
                 and "Puertos: 2" in copper)
    # Caso Netherita 8x: metal, grosor, capacidad 256/ciclo 512/s, estado activo y buffer 0/32.
    rc.cmd(f"setblock {pos(PIPE)} linepipes:netherite_line_pipe_8x")
    rc.cmd(f"linepipes arrow {pos(PIPE)} west in")
    rc.cmd(f"linepipes arrow {pos(PIPE)} east out")
    rc.cmd(f"linepipes port {pos(PIPE)} west install netherite")
    rc.cmd(f"linepipes port {pos(PIPE)} east install netherite")
    time.sleep(0.08)
    netherite, jade_loaded_2 = jade_output(rc, PIPE)
    netherite_ok = ("Metal: netherite" in netherite and "Grosor: 8x" in netherite
                    and "Capacidad: 256 items/ciclo, 512 items/s" in netherite
                    and "Estado: activa" in netherite
                    and "Buffer" not in netherite and "Retenido" not in netherite
                    and "Transito: 0 items" in netherite and "Puertos: 2" in netherite)
    # Caso Cobre 1x oxidado con panal (sin oxidacion activa) para estado/velocidad.
    rc.cmd(f"setblock {pos(PIPE)} linepipes:line_pipe[oxidation=oxidized,waxed=false]")
    time.sleep(0.08)
    oxidized, jade_loaded_3 = jade_output(rc, PIPE)
    ox_ok = ("Metal: copper" in oxidized and "Grosor: 1x" in oxidized
             and "Capacidad: 1 items/ciclo, 0.25 items/s" in oxidized
             and "Estado: oxidacion oxidized, sin encerar" in oxidized
             and "Buffer" not in oxidized and "Retenido" not in oxidized)
    if not (copper_ok and netherite_ok and ox_ok):
        problems.append(f"copper={copper!r} netherite={netherite!r} oxidized={oxidized!r}")
    check("H4-F2 datos de HUD 1.3.1: el contrato de Jade expone metal, grosor, capacidad y estado sin la linea fija de Buffer interno; muestra Retenido solo si hay N>0 y bloqueados solo si >0",
          not problems, "; ".join(problems[:4]))
    return jade_loaded_1 or jade_loaded_2 or jade_loaded_3


def test_load_with_and_without_jade(rc, jade_loaded, check):
    problems = []
    body, _ = jade_output(rc, PIPE)
    if jade_loaded:
        if "Jade cargado: si" not in body:
            problems.append("el comando no detecta Jade cargado")
        log = server_log()
        if log and "com.connie.linepipes.JadePlugin" not in log and "JadePlugin" not in log:
            problems.append("log sin carga del plugin JadePlugin")
    else:
        if "Jade cargado: no" not in body:
            problems.append("sin Jade el comando no informa 'Jade cargado: no'")
    log = server_log()
    if log:
        for needle in ("NoClassDefFoundError: snownee/jade", "ClassNotFoundException: snownee.jade",
                       "NoClassDefFoundError: snownee.jade"):
            if needle in log:
                problems.append(f"log con error de clase Jade: {needle}")
        if "LinePipes" not in log or "listo:" not in log:
            problems.append("log sin carga correcta de LinePipes")
    check("H4-F2 carga aislada: sin Jade el mod carga y responde sin errores de clases Jade; con Jade instalado el plugin se registra y aparece en el log",
          not problems, "; ".join(problems[:4]))


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static_contract(check)

    rc = Rcon()
    rc.cmd("forceload add -2 -2 10 8")
    try:
        jade_loaded = test_server_tooltip_data(rc, check)
        test_load_with_and_without_jade(rc, jade_loaded, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove -2 -2 10 8")

    print("\n=== RESUMEN H4-F2 ===")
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
