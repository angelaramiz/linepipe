"""H10-F4 (H9-F4): condicion de nivel por item o liquido (idea AE2).

Cubre:
- Estatico: condiciones ITEM_ABOVE/ITEM_BELOW y TANK_PERCENT_ABOVE/BELOW,
  contador por filtro fantasma de la compuerta con respaldo en los filtros
  fantasma del puerto, slots ReferenceFilterSlot que no consumen, claves en
  los 3 idiomas y check_models.py en verde.
- Integracion: "hay mas de N de este item en el cofre" (> y <), respaldo del
  filtro del puerto cuando el filtro de la compuerta esta vacio, y no se
  consume ni pierde ningun item al configurar el filtro (comando).
- Nivel de tanque con umbral editable desde la GUI real (botones -/+) y
  frontera estricta > X %.
- Filtro fantasma en la GUI real con bot mineflayer: recoger 5 diamantes,
  clic en la casilla fantasma (guarda 1 de referencia), devolver los 5 al
  inventario; el jugador conserva los 5 diamantes.
"""

import json
import os
import re
import subprocess
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon, count_items, fill
from test_v050 import (BOT_NAME, PortBot, bot_available, bot_reset, clean, give_bot,
                       player_items, pos)

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
LANG_DIR = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes", "lang")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def gate_bool(rc, p, face, key):
    body = rc.cmd(f"data get block {pos(p)} Gates.{face}.{key}")
    tail = body.rsplit(":", 1)[-1].strip().lower()
    return tail.startswith("1b") or tail.startswith("true")


def gate_int(rc, p, face, key):
    body = rc.cmd(f"data get block {pos(p)} Gates.{face}.{key}")
    m = re.search(r"(-?\d+)\s*$", body.strip())
    return int(m.group(1)) if m else -999


def cond_threshold(rc, p, face, index=0):
    body = rc.cmd(f"data get block {pos(p)} Gates.{face}.Conditions[{index}].Threshold")
    m = re.search(r"(-?\d+)\s*$", body.strip())
    return int(m.group(1)) if m else -999


def wait_until(fn, timeout=3.0, step=0.08):
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return True
        time.sleep(step)
    return fn()


def static_checks(check):
    problems = []
    cond = read("GateCondition.java")
    for needle in ('ITEM_ABOVE("item_above"', 'ITEM_BELOW("item_below"',
                   'TANK_PERCENT_ABOVE("tank_above"', 'TANK_PERCENT_BELOW("tank_below"'):
        if needle not in cond:
            problems.append(f"GateCondition sin {needle}")
    engine = read("GateEngine.java")
    for needle in ("case ITEM_ABOVE", "case ITEM_BELOW", "pipe.insertFilter(face).getItem(0)",
                   "pipe.extractFilter(face).getItem(0)", "ItemStack.isSameItemSameTags(stack, filter)",
                   "count > threshold", "count < threshold"):
        if needle not in engine:
            problems.append(f"GateEngine sin {needle}")
    menu = read("GateMenu.java")
    for needle in ("ReferenceFilterSlot", "GateState.FILTER_SLOTS", "case PICKUP",
                   "slot.filter().setItem", "writeFilterSlot"):
        if needle not in menu:
            problems.append(f"GateMenu sin {needle}")
    state = read("GateState.java")
    for needle in ("new PortFilter(", "setFilterItem", "single.setCount(1)", "filterItem()"):
        if needle not in state:
            problems.append(f"GateState sin {needle}")
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=180)
    if result.returncode != 0 or "OK:" not in (result.stdout or ""):
        problems.append("check_models fallo: " + (result.stdout or result.stderr)[-160:])
    check("H10-F4 estatico: condiciones item_above/item_below/tank_above/tank_below, filtro fantasma compartido y check_models OK",
          not problems, "; ".join(problems[:8]))

    lang_problems = []
    langs = {name: json.load(open(os.path.join(LANG_DIR, name + ".json"), encoding="utf-8"))
             for name in ("en_us", "es_es", "es_mx")}
    for key in ("linepipes.gate.condition.item_above", "linepipes.gate.condition.item_below",
                "linepipes.gate.condition.tank_above", "linepipes.gate.condition.tank_below",
                "linepipes.gate.filter"):
        for lang_name, data in langs.items():
            if not data.get(key):
                lang_problems.append(f"{lang_name} sin {key}")
    if "%s" not in langs["en_us"].get("linepipes.gate.condition.item_above", "") \
            or "%s" not in langs["es_es"].get("linepipes.gate.condition.item_below", ""):
        lang_problems.append("textos de item_above/item_below sin marcador de umbral")
    if langs["es_es"].get("linepipes.gate.condition.item_below") == langs["en_us"].get("linepipes.gate.condition.item_below"):
        lang_problems.append("item_below sin traducir")
    check("H10-F4 traducciones de condiciones en en_us/es_es/es_mx con umbral formateado",
          not lang_problems, "; ".join(lang_problems[:6]))


def test_item_level_conditions(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 24 24")
    rc.cmd("fill 0 99 0 10 104 10 minecraft:air")
    pipe, barrel = (2, 100, 2), (3, 100, 2)
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(barrel)} minecraft:barrel")
    time.sleep(0.12)
    rc.cmd(f"linepipes gate {pos(pipe)} east install copper")
    rc.cmd(f"linepipes gate {pos(pipe)} east condition 0 item_above 10")
    rc.cmd(f"linepipes gate {pos(pipe)} east action emit_redstone 15")
    rc.cmd(f"linepipes gate {pos(pipe)} east filter minecraft:diamond 0")
    fill(rc, barrel, "minecraft:diamond", 10, 1)
    time.sleep(0.35)
    ten_inactive = not gate_bool(rc, pipe, "east", "Active")
    rc.cmd(f"item replace block 3 100 2 container.0 with minecraft:diamond 11")
    time.sleep(0.35)
    eleven_active = gate_bool(rc, pipe, "east", "Active")
    still_11 = count_items(rc, barrel).get("minecraft:diamond", 0) == 11
    # Cambiar a item_below 10: con 11 inactivo; con 9 activo.
    rc.cmd(f"linepipes gate {pos(pipe)} east condition 0 item_below 10")
    time.sleep(0.35)
    below_11 = not gate_bool(rc, pipe, "east", "Active")
    rc.cmd(f"item replace block 3 100 2 container.0 with minecraft:diamond 9")
    time.sleep(0.35)
    below_9 = gate_bool(rc, pipe, "east", "Active")
    check("H10-F4 condicion hay mas/menos de N de este item en el cofre (frontera estricta, sin consumir el item)",
          ten_inactive and eleven_active and still_11 and below_11 and below_9,
          f"10<={ten_inactive} 11>={eleven_active} keep={still_11} 11<{below_11} 9<{below_9}")

    # Respaldo: filtro de la compuerta vacio, usa el filtro fantasma del puerto.
    rc.cmd(f"linepipes gate {pos(pipe)} east filter clear")
    rc.cmd(f"linepipes gate {pos(pipe)} east condition 0 item_above 5")
    rc.cmd(f"linepipes port {pos(pipe)} east install iron")
    rc.cmd(f"linepipes port {pos(pipe)} east insert add minecraft:diamond")
    rc.cmd(f"item replace block 3 100 2 container.0 with minecraft:diamond 9")
    time.sleep(0.4)
    fallback_active = gate_bool(rc, pipe, "east", "Active")
    rc.cmd(f"linepipes port {pos(pipe)} east insert clear")
    rc.cmd(f"item replace block 3 100 2 container.0 with minecraft:iron_ingot 9")
    time.sleep(0.4)
    fallback_off = not gate_bool(rc, pipe, "east", "Active")
    check("H10-F4 si la compuerta no tiene filtro usa el mismo filtro fantasma del puerto de esa cara",
          fallback_active and fallback_off,
          f"fallback_active={fallback_active} off={fallback_off}")


def test_tank_gui_threshold_and_ghost_filter(rc, check):
    if not bot_available():
        check("H10-F4 bot mineflayer disponible", False, "sin bot")
        return
    clean(rc)
    rc.cmd("forceload add 0 0 24 24")
    rc.cmd("fill 0 99 0 10 104 10 minecraft:air")
    pipe = (1, 100, 0)
    tank = (0, 100, 0)
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(tank)} linepipes:test_tank")
    time.sleep(0.12)
    rc.cmd(f"linepipes gate {pos(pipe)} east install copper")
    rc.cmd(f"linepipes gate {pos(pipe)} east condition 0 tank_above 40")
    rc.cmd(f"linepipes gate {pos(pipe)} east action emit_redstone 15")
    # tanque oeste: agua 16000 + lava 16000 = 50 % del total.
    rc.cmd(f"linepipes tank fill {pos(tank)} minecraft:water 16000")
    rc.cmd(f"linepipes tank fill {pos(tank)} minecraft:lava 16000")
    time.sleep(0.35)
    tank_gate_west = pipe  # la condicion mira la cara de la compuerta (east no toca tanque)
    # Mover compuerta a la cara oeste para mirar el tanque.
    rc.cmd(f"linepipes gate {pos(pipe)} east remove")
    rc.cmd(f"linepipes gate {pos(pipe)} west install copper")
    rc.cmd(f"linepipes gate {pos(pipe)} west condition 0 tank_above 40")
    rc.cmd(f"linepipes gate {pos(pipe)} west action emit_redstone 15")
    time.sleep(0.35)
    tank_active = gate_bool(rc, pipe, "west", "Active")

    bot = PortBot()
    try:
        bot_reset(rc, bot, x=3.5, z=0.5)
        # Filtro fantasma: 5 diamantes en la primera casilla del inventario.
        give_bot(rc, "minecraft:diamond", 5, slot=9)
        time.sleep(0.2)
        bot.cmd("HAND 8")
        opened = bot.cmd(f"OPEN {pos(pipe)} 4")  # WEST = 4
        time.sleep(0.15)
        # menu slot 0..3 = filtros fantasma; slot 4 = primer slot del inventario.
        c1 = bot.cmd("CLICK_AT 4 0")
        c2 = bot.cmd("CLICK_AT 0 0")
        c3 = bot.cmd("CLICK_AT 4 0")
        time.sleep(0.15)
        filter_nbt = rc.cmd(f"data get block {pos(pipe)} Gates.west.Filter.Items")
        inv_after = player_items(rc)
        ghost_ok = ("minecraft:diamond" in filter_nbt and "Count: 1b" in filter_nbt
                    and inv_after.get("minecraft:diamond", 0) == 5)
        # Boton + umbral de la condicion 0 (tank_above): 40 -> 45 -> 50.
        b1 = bot.cmd(f"BUTTON {100 + 2}")
        time.sleep(0.15)
        th1 = cond_threshold(rc, pipe, "west", 0)
        b2 = bot.cmd(f"BUTTON {102}")
        time.sleep(0.2)
        th2 = cond_threshold(rc, pipe, "west", 0)
        active_at_50 = gate_bool(rc, pipe, "west", "Active")
        bot.cmd("CLOSE")
        check("H10-F4 GUI: filtro fantasma guarda 1 de referencia sin consumir los 5 diamantes y boton + sube el umbral del tanque (40->45->50)",
              opened.get("ok") and ghost_ok and th1 == 45 and th2 == 50 and tank_active and not active_at_50,
              f"opened={opened.get('ok')} filter={filter_nbt[:100]} inv={inv_after} th={th1}/{th2} tank={tank_active} at50={active_at_50}")
    finally:
        bot.close()


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, bool(ok)))
        print(("[OK] " if ok else "[FALLO] ") + name + (f" :: {note}" if (note and not ok) else ""), flush=True)

    static_checks(check)
    test_item_level_conditions(rc, check)
    test_tank_gui_threshold_and_ghost_filter(rc, check)
    ok = sum(1 for _, passed in results if passed)
    print(f"Total: {ok}/{len(results)} comprobaciones OK, {len(results) - ok} fallidas")
    rc.cmd("forceload remove 0 0 24 24")
    rc.sock.close()
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
