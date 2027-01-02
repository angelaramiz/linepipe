"""H10-F1 (H9-F1): compuerta instalable y cuatro tiers por metal.

Cubre:
- Contrato estatico: GateTier (Cobre 1 condicion; Hierro 2 + AND/OR; Oro 4 +
  temporizador y latch; Netherita 8 + NOT y cables), GateState NBT en
  PipeBlockEntity ("Gates"), GateItem, GateMenu/GateScreen, recursos (iconos
  16x16, modelos de item, recetas y traducciones en los 3 idiomas).
- Instalacion por comando en los 4 tiers, limite de condiciones por tier,
  rechazo de segunda compuerta en la misma cara.
- Instalacion/retiro con el item usando bot mineflayer (sin duplicar items),
  apertura de la GUI de la compuerta con mano vacia y retiro con Shift.
- Configuracion (condicion, umbral, accion, filtro fantasma) persistente al
  guardar y recargar el chunk.
"""

import json
import os
import re
import shutil
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from check_models import decode_png
from test_linepipes import Rcon
from test_v050 import (BOT_NAME, PortBot, bot_available, bot_reset, clean, drops,
                       give_bot, player_items, pos)

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
RECIPES = os.path.join(ROOT, "src", "main", "resources", "data", "linepipes", "recipes")
LANG_DIR = os.path.join(ASSETS, "lang")
FAR_PIPE = (3204, 100, 3204)
FAR_CHUNK = "3200 3200"


def read(name):
    path = os.path.join(JAVA_DIR, name)
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def static_checks(check):
    problems = []
    tier = read("GateTier.java")
    for needle in ('COPPER("copper", 1, false, false, false, false',
                   'IRON("iron", 2, true, false, false, false',
                   'GOLD("gold", 4, true, true, true, false',
                   'NETHERITE("netherite", 8, true, true, true, true'):
        if needle not in tier:
            problems.append(f"GateTier sin {needle}")
    pip = read("PipeBlockEntity.java")
    for needle in ("GateState[] gates", "installGate(", "uninstallGate(", "removeGate(",
                   "dropGates(", 'tag.put("Gates"', 'tag.getCompound("Gates")'):
        if needle not in pip:
            problems.append(f"PipeBlockEntity sin {needle}")
    gate = read("GateItem.java")
    for needle in ("useOn(", "pipe.installGate(face, tier)", "getAbilities().instabuild",
                   "openGateScreen"):
        if needle not in gate:
            problems.append(f"GateItem sin {needle}")
    pipe = read("PipeBlock.java")
    for needle in ("hasGate(gateFace)", "uninstallGate(level, gateFace, player)",
                   "openGateScreen(serverPlayer, pos, gateFace)"):
        if needle not in pipe:
            problems.append(f"PipeBlock sin {needle}")
    menu = read("GateMenu.java")
    for needle in ("clickMenuButton", "ReferenceFilterSlot", "stillValid", "quickMoveStack"):
        if needle not in menu:
            problems.append(f"GateMenu sin {needle}")
    screen = read("GateScreen.java")
    for needle in ("updateButtons", "renderBg", "BUTTON_CONDITION_BASE"):
        if needle not in screen:
            problems.append(f"GateScreen sin {needle}")
    cmd = read("LinePipesCommand.java")
    for needle in ('literal("gate")', "gateInstall", "gateRemove", "gateInfo", "gateFilter"):
        if needle not in cmd:
            problems.append(f"Command sin {needle}")
    check("H10-F1 estatico: GateTier 4 tiers con limites 1/2/4/8, Gates en NBT, GateItem, GUI, comando y PipeBlock",
          not problems, "; ".join(problems[:8]))

    asset_problems = []
    langs = {name: json.load(open(os.path.join(LANG_DIR, name + ".json"), encoding="utf-8"))
             for name in ("en_us", "es_es", "es_mx")}
    for metal in ("copper", "iron", "gold", "netherite"):
        png_path = os.path.join(ASSETS, "textures", "item", metal + "_gate.png")
        if not os.path.isfile(png_path):
            asset_problems.append(f"falta textura {metal}_gate.png")
        else:
            try:
                w, h, _ = decode_png(png_path)
                if (w, h) != (16, 16):
                    asset_problems.append(f"{metal}_gate.png mide {w}x{h}")
            except Exception as exc:
                asset_problems.append(f"{metal}_gate.png invalido: {exc}")
        model = os.path.join(ASSETS, "models", "item", metal + "_gate.json")
        if not os.path.isfile(model):
            asset_problems.append(f"falta modelo item {metal}_gate")
        else:
            data = json.load(open(model, encoding="utf-8"))
            if data.get("parent") != "minecraft:item/generated" \
                    or data.get("textures", {}).get("layer0") != f"linepipes:item/{metal}_gate":
                asset_problems.append(f"modelo item {metal}_gate inesperado")
        recipe = os.path.join(RECIPES, metal + "_gate.json")
        if not os.path.isfile(recipe):
            asset_problems.append(f"falta receta {metal}_gate")
        else:
            data = json.load(open(recipe, encoding="utf-8"))
            if data.get("result", {}).get("item") != f"linepipes:{metal}_gate":
                asset_problems.append(f"receta {metal}_gate resultado inesperado")
        for key in (f"item.linepipes.{metal}_gate", f"linepipes.gate_tier.{metal}"):
            for lang_name, data in langs.items():
                if not data.get(key):
                    asset_problems.append(f"{lang_name} sin {key}")
        if langs["es_es"].get(f"item.linepipes.{metal}_gate") == langs["en_us"].get(f"item.linepipes.{metal}_gate"):
            asset_problems.append(f"{metal}_gate sin traducir al espanol")
    if set(langs["en_us"]) != set(langs["es_es"]) or set(langs["en_us"]) != set(langs["es_mx"]):
        asset_problems.append("claves de idioma distintas entre en_us/es_es/es_mx")
    check("H10-F1 recursos: 4 iconos 16x16, modelos item, recetas y traducciones en en_us/es_es/es_mx",
          not asset_problems, "; ".join(asset_problems[:8]))


def gate_nbt(rc, p, face):
    body = rc.cmd(f"data get block {pos(p)} Gates.{face}")
    return body


def condition_count(rc, p, face):
    body = rc.cmd(f"data get block {pos(p)} Gates.{face}.Conditions")
    return len(re.findall(r"Threshold:", body))


def wait_until(fn, timeout=2.5, step=0.08):
    end = time.time() + timeout
    while time.time() < end:
        value = fn()
        if value:
            return value
        time.sleep(step)
    return fn()


def test_commands_tiers_limits(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 16 16")
    pipe = (10, 100, 10)
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    time.sleep(0.1)
    faces = {"north": "copper", "south": "iron", "east": "gold", "west": "netherite"}
    limits = {"north": 1, "south": 2, "east": 4, "west": 8}
    ok = True
    detail = []
    for face, tier in faces.items():
        rc.cmd(f"linepipes gate {pos(pipe)} {face} install {tier}")
        body = rc.cmd(f"linepipes gate {pos(pipe)} {face} info")
        nbt = gate_nbt(rc, pipe, face)
        count = condition_count(rc, pipe, face)
        good = (tier in nbt and tier in body and count == limits[face])
        detail.append(f"{face}:{tier}:{count}")
        ok = ok and good
    check("H10-F1 cuatro tiers instalables por comando con sus limites de condiciones (1/2/4/8)",
          ok, ",".join(detail) + " nbt=" + str(gate_nbt(rc, pipe, "south"))[:180])

    # Segunda compuerta en la misma cara rechazada sin alterar la existente.
    before = gate_nbt(rc, pipe, "north")
    reply = rc.cmd(f"linepipes gate {pos(pipe)} north install iron")
    after = gate_nbt(rc, pipe, "north")
    check("H10-F1 rechaza una segunda compuerta en la misma cara sin cambiar la instalada",
          before == after and ("ya tiene" in reply or "compuerta" in reply.lower()),
          f"reply={reply[:120]}")

    # Indice fuera del tier rechazado: en cobre no existe condicion 1.
    reply = rc.cmd(f"linepipes gate {pos(pipe)} north condition 1 redstone_in 3")
    nbt = gate_nbt(rc, pipe, "north")
    check("H10-F1 el servidor respeta el limite de condiciones del tier Cobre",
          condition_count(rc, pipe, "north") == 1 and "fuera del limite" in reply.lower(),
          f"reply={reply[:100]} nbt={nbt[:160]}")

    # Retiro: devuelve exactamente un item del tier y no duplica en intentos repetidos.
    rc.cmd(f"kill @e[type=minecraft:item,x=10,y=100,z=10,distance=..8]")
    reply = rc.cmd(f"linepipes gate {pos(pipe)} north remove")
    time.sleep(0.25)
    dropped = drops(rc, pipe, 6)
    reply2 = rc.cmd(f"linepipes gate {pos(pipe)} north remove")
    time.sleep(0.25)
    dropped2 = drops(rc, pipe, 6)
    check("H10-F1 quitar una compuerta devuelve su item una sola vez sin duplicar",
          dropped.get("linepipes:copper_gate") == 1 and dropped2 == dropped
          and "no tiene" in reply2.lower(),
          f"drops={dropped} drops2={dropped2} reply2={reply2[:100]}")

    # Quitar la tuberia con compuertas devuelve cada compuerta una vez.
    rc.cmd(f"kill @e[type=minecraft:item,x=10,y=100,z=10,distance=..8]")
    rc.cmd(f"setblock {pos(pipe)} minecraft:air")
    time.sleep(0.3)
    dropped = drops(rc, pipe, 6)
    expected = {"linepipes:iron_gate": 1, "linepipes:gold_gate": 1,
                "linepipes:netherite_gate": 1}
    check("H10-F1 romper la tuberia devuelve las compuertas instaladas sin duplicar items",
          all(dropped.get(k, 0) == v for k, v in expected.items())
          and all(v == expected.get(k, 0) for k, v in dropped.items()),
          f"drops={dropped}")
    rc.cmd(f"kill @e[type=minecraft:item,x=10,y=100,z=10,distance=..8]")


def test_gate_ui_bot(rc, check):
    if not bot_available():
        check("H10-F1 bot mineflayer disponible para instalar/retirar con el item", False, "sin bot")
        return
    clean(rc)
    rc.cmd("forceload add 0 0 16 16")
    pipe = (1, 100, 0)
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    time.sleep(0.1)
    bot = PortBot()
    try:
        bot_reset(rc, bot, x=3.5, z=2.5)
        give_bot(rc, "linepipes:iron_gate", 2, slot=8)
        time.sleep(0.2)
        bot.cmd("HAND 8")
        used = bot.cmd(f"USE {pos(pipe)} 5")  # EAST
        time.sleep(0.2)
        nbt = gate_nbt(rc, pipe, "east")
        inv = player_items(rc)
        check("H10-F1 instalar compuerta con el item desde el jugador consume 1 y crea Gates.east",
              "iron" in nbt and inv.get("linepipes:iron_gate", 0) == 1,
              f"nbt={nbt[:160]} inv={inv} used={used}")

        # Abrir GUI con mano vacia sobre la cara con compuerta.
        bot.cmd("HAND 8")
        rc.cmd(f"clear {BOT_NAME} linepipes:iron_gate")
        time.sleep(0.15)
        opened = bot.cmd(f"OPEN {pos(pipe)} 5")
        time.sleep(0.15)
        title = json.dumps(opened.get("title", {}), ensure_ascii=False)
        bot.cmd("CLOSE")
        check("H10-F1 mano vacia sobre la cara con compuerta abre la GUI de la compuerta",
              opened.get("ok") and ("Compuerta" in title or "gate" in title.lower()),
              f"opened={str(opened)[:220]}")

        # Retirar con Shift + clic derecho y mano vacia: el item va al inventario.
        rc.cmd(f"clear {BOT_NAME}")
        time.sleep(0.15)
        bot.cmd("HAND 8")
        bot.cmd(f"REMOVE {pos(pipe)} 5")
        time.sleep(0.25)
        inv_after = player_items(rc)
        nbt_after = gate_nbt(rc, pipe, "east")
        check("H10-F1 Shift+clic con mano vacia retira la compuerta y devuelve 1 item al jugador",
              inv_after.get("linepipes:iron_gate", 0) == 1 and "Gate" not in nbt_after
              or inv_after.get("linepipes:iron_gate", 0) == 1 and "Tier" not in nbt_after,
              f"inv={inv_after} nbt={nbt_after[:160]}")
    finally:
        bot.close()


def test_persistence_config(rc, check):
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.1)
    rc.cmd(f"setblock {pos(FAR_PIPE)} linepipes:iron_line_pipe")
    time.sleep(0.15)
    rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north install copper")
    rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north condition 0 redstone_in 7")
    rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north action emit_redstone 9")
    rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north filter minecraft:diamond 0")
    saved = gate_nbt(rc, FAR_PIPE, "north")
    saved_info = rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north info")
    rc.cmd("save-all flush")
    time.sleep(0.5)
    rc.cmd(f"forceload remove {FAR_CHUNK}")
    time.sleep(2.3)
    rc.cmd(f"forceload add {FAR_CHUNK}")
    time.sleep(0.6)
    loaded = gate_nbt(rc, FAR_PIPE, "north")
    loaded_info = rc.cmd(f"linepipes gate {pos(FAR_PIPE)} north info")
    ok = ("Threshold: 7" in loaded and "Power: 9" in loaded
          and "minecraft:diamond" in loaded and "Tier: \"copper\"" in loaded
          and "redstone" in loaded_info.lower() and "Threshold: 7" in saved)
    check("H10-F1 configuracion de compuerta (condicion, umbral, accion y filtro fantasma) persiste al recargar el chunk",
          ok, f"saved={saved[:180]} loaded={loaded[:180]} info={loaded_info[:120]}")
    rc.cmd(f"setblock {pos(FAR_PIPE)} minecraft:air")
    rc.cmd(f"forceload remove {FAR_CHUNK}")


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, bool(ok)))
        print(("[OK] " if ok else "[FALLO] ") + name + (f" :: {note}" if (note and not ok) else ""), flush=True)

    static_checks(check)
    test_commands_tiers_limits(rc, check)
    test_gate_ui_bot(rc, check)
    test_persistence_config(rc, check)
    ok = sum(1 for _, passed in results if passed)
    print(f"Total: {ok}/{len(results)} comprobaciones OK, {len(results) - ok} fallidas")
    rc.cmd(f"forceload remove 0 0 16 16")
    rc.sock.close()
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
