"""H10-F6 (H9-F6): terminal de red de solo lectura con buscador.

Cubre:
- Estatico: NetworkTerminalBlock sin inventario, TerminalScanner con
  deduplicacion de cofre doble (ChestBlock/ChestType) e inventarios repetidos,
  TerminalMenu sin casillas y clicked/quickMoveStack no-op, TerminalScreen con
  EditBox de busqueda y filtrado, comando /linepipes terminal, recursos
  (texturas 16x16, modelo h10, blockstate de 4 caras, receta, loot, idiomas)
  y check_models.py en verde.
- Integracion: lista items y cantidades de dos cofres conectados por puertos;
  no modifica nada; cofre doble cuenta una sola vez; dos puertos al mismo
  cofre cuentan una sola vez; terminal sin tuberia sale vacio; la terminal no
  tiene BlockEntity/inventario y una tolva encima no mueve items; GUI real con
  bot (titulo y cero casillas, clics no mueven items).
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

from check_models import decode_png
from test_linepipes import Rcon, count_items, fill
from test_v050 import PortBot, bot_available, bot_reset, clean, pos

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
DATA = os.path.join(ROOT, "src", "main", "resources", "data", "linepipes")
LANG_DIR = os.path.join(ASSETS, "lang")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def parse_terminal(body):
    counts = {}
    for match in re.finditer(r"-\s+(minecraft:[a-z0-9_]+)\s+x(\d+)", body):
        counts[match.group(1)] = counts.get(match.group(1), 0) + int(match.group(2))
    return counts


def static_checks(check):
    problems = []
    block = read("NetworkTerminalBlock.java")
    for needle in ("extends HorizontalDirectionalBlock", "TerminalScanner.scan(server, pos)",
                   "NetworkHooks.openScreen", "FACING"):
        if needle not in block:
            problems.append(f"NetworkTerminalBlock sin {needle}")
    if "BlockEntity" in block or "ITEM_HANDLER" in block:
        problems.append("NetworkTerminalBlock no debe exponer inventario")
    scan = read("TerminalScanner.java")
    for needle in ("visitedInventories", "visitedPipes", "inventoryKey(", "ChestBlock",
                   "ChestType.SINGLE", "ForgeCapabilities.ITEM_HANDLER", "allLoadedPipesInNetwork",
                   "getStackInSlot", "out.sort"):
        if needle not in scan:
            problems.append(f"TerminalScanner sin {needle}")
    menu = read("TerminalMenu.java")
    for needle in ("clicked(int slotId", "quickMoveStack(Player player, int index)", "return ItemStack.EMPTY",
                   "stillValid", "readEntries"):
        if needle not in menu:
            problems.append(f"TerminalMenu sin {needle}")
    if "addSlot(" in menu:
        problems.append("TerminalMenu no debe tener casillas")
    screen = read("TerminalScreen.java")
    for needle in ("EditBox searchBox", "filtered()", "mouseScrolled", "keyPressed",
                   "getHoverName().getString()", "renderItem"):
        if needle not in screen:
            problems.append(f"TerminalScreen sin {needle}")
    cmd = read("LinePipesCommand.java")
    for needle in ('literal("terminal")', "terminalInfo", "TerminalScanner.scan"):
        if needle not in cmd:
            problems.append(f"Command sin {needle}")
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=180)
    if result.returncode != 0 or "OK:" not in (result.stdout or ""):
        problems.append("check_models fallo: " + (result.stdout or result.stderr)[-160:])
    check("H10-F6 estatico: terminal sin inventario, escaner con dedupe de cofre doble/puertos, menu sin casillas, GUI con buscador, comando y check_models OK",
          not problems, "; ".join(problems[:8]))

    asset_problems = []
    for name in ("network_terminal_top", "network_terminal_side", "network_terminal_front"):
        png_path = os.path.join(ASSETS, "textures", "block", name + ".png")
        if not os.path.isfile(png_path):
            asset_problems.append(f"falta textura {name}.png")
        else:
            try:
                w, h, _ = decode_png(png_path)
                if (w, h) != (16, 16):
                    asset_problems.append(f"{name}.png mide {w}x{h}")
            except Exception as exc:
                asset_problems.append(f"{name}.png invalido: {exc}")
    model = os.path.join(ASSETS, "models", "h10", "network_terminal.json")
    if not os.path.isfile(model) or json.load(open(model, encoding="utf-8")).get("parent") != "minecraft:block/orientable":
        asset_problems.append("modelo h10/network_terminal.json ausente o inesperado")
    state_path = os.path.join(ASSETS, "blockstates", "network_terminal.json")
    state = json.load(open(state_path, encoding="utf-8")) if os.path.isfile(state_path) else {}
    if len(state.get("variants", {})) != 4:
        asset_problems.append("blockstate network_terminal sin 4 variantes de facing")
    if not os.path.isfile(os.path.join(ASSETS, "models", "item", "network_terminal.json")):
        asset_problems.append("falta modelo item network_terminal")
    recipe = os.path.join(DATA, "recipes", "network_terminal.json")
    if not os.path.isfile(recipe) or json.load(open(recipe, encoding="utf-8")).get("result", {}).get("item") != "linepipes:network_terminal":
        asset_problems.append("receta network_terminal ausente o inesperada")
    if not os.path.isfile(os.path.join(DATA, "loot_tables", "blocks", "network_terminal.json")):
        asset_problems.append("falta loot table network_terminal")
    langs = {name: json.load(open(os.path.join(LANG_DIR, name + ".json"), encoding="utf-8"))
             for name in ("en_us", "es_es", "es_mx")}
    for key in ("block.linepipes.network_terminal", "container.linepipes.network_terminal",
                "linepipes.terminal.title", "linepipes.terminal.search",
                "linepipes.terminal.readonly", "linepipes.terminal.empty",
                "linepipes.terminal.no_results"):
        for lang_name, data in langs.items():
            if not data.get(key):
                asset_problems.append(f"{lang_name} sin {key}")
    if langs["es_es"].get("linepipes.terminal.title") == langs["en_us"].get("linepipes.terminal.title"):
        asset_problems.append("terminal sin traducir en es_es")
    check("H10-F6 recursos: 3 texturas 16x16, modelo orientable, blockstate 4 caras, item, receta, loot y traducciones",
          not asset_problems, "; ".join(asset_problems[:8]))


def setup_network(rc):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 24 104 24 minecraft:air")
    chest_a, p1, p2, chest_b, term = (10, 100, 10), (11, 100, 10), (12, 100, 10), (13, 100, 10), (11, 100, 11)
    for p, b in ((chest_a, "minecraft:chest"), (p1, "linepipes:iron_line_pipe"),
                 (p2, "linepipes:iron_line_pipe"), (chest_b, "minecraft:chest"),
                 (term, "linepipes:network_terminal")):
        rc.cmd(f"setblock {pos(p)} {b}")
    time.sleep(0.15)
    rc.cmd(f"linepipes port {pos(p1)} west install iron")
    rc.cmd(f"linepipes port {pos(p2)} east install iron")
    rc.cmd(f"linepipes arrow {pos(p1)} east out")
    rc.cmd(f"linepipes arrow {pos(p2)} west in")
    time.sleep(0.15)
    return chest_a, p1, p2, chest_b, term


def test_terminal_listing_and_dedupe(rc, check):
    chest_a, p1, p2, chest_b, term = setup_network(rc)
    fill(rc, chest_a, "minecraft:iron_ingot", 10, 1)
    rc.cmd("item replace block 10 100 10 container.1 with minecraft:diamond 5")
    fill(rc, chest_b, "minecraft:iron_ingot", 20, 1)
    rc.cmd("item replace block 13 100 10 container.1 with minecraft:gold_ingot 3")
    time.sleep(0.25)
    body = rc.cmd(f"linepipes terminal {pos(term)}")
    counts = parse_terminal(body)
    expected = {"minecraft:iron_ingot": 30, "minecraft:diamond": 5, "minecraft:gold_ingot": 3}
    unchanged = (count_items(rc, chest_a) == {"minecraft:iron_ingot": 10, "minecraft:diamond": 5}
                 and count_items(rc, chest_b) == {"minecraft:iron_ingot": 20, "minecraft:gold_ingot": 3})
    check("H10-F6 terminal lista items y cantidades de los cofres conectados por puertos sin modificar nada",
          counts == expected and unchanged and "3 tipos" in body,
          f"body={body[:300]} counts={counts} unchanged={unchanged}")

    # Dos puertos al mismo cofre: agregar tercer tubo al sur del cofre B conectado a la red.
    rc.cmd("setblock 13 100 11 linepipes:iron_line_pipe")
    rc.cmd("setblock 12 100 11 linepipes:iron_line_pipe")
    time.sleep(0.12)
    rc.cmd("linepipes port 13 100 11 north install iron")
    rc.cmd("linepipes arrow 13 100 11 north out")
    rc.cmd("linepipes arrow 13 100 11 west in")
    rc.cmd("linepipes arrow 12 100 11 east out")
    time.sleep(0.2)
    body2 = rc.cmd(f"linepipes terminal {pos(term)}")
    counts2 = parse_terminal(body2)
    check("H10-F6 dos puertos al mismo cofre cuentan una sola vez",
          counts2 == expected, f"counts2={counts2} body={body2[:260]}")

    # Cofre doble: rehacer el escenario con cofre doble (13,10) + (14,10).
    rc.cmd("fill 0 99 0 24 104 24 minecraft:air")
    time.sleep(0.1)
    pa, p2 = (11, 100, 10), (12, 100, 10)
    rc.cmd(f"setblock {pos(pa)} linepipes:iron_line_pipe")
    rc.cmd(f"setblock {pos(p2)} linepipes:iron_line_pipe")
    rc.cmd("setblock 13 100 10 minecraft:chest[facing=north,type=left]")
    rc.cmd("setblock 14 100 10 minecraft:chest[facing=north,type=right]")
    rc.cmd(f"setblock {pos((11, 100, 11))} linepipes:network_terminal")
    time.sleep(0.2)
    rc.cmd(f"linepipes arrow {pos(p2)} west in")
    rc.cmd(f"linepipes arrow {pos(p2)} east out")
    rc.cmd(f"linepipes port {pos(p2)} east install iron")
    time.sleep(0.25)
    chest_info = rc.cmd("data get block 13 100 10")
    chest14_info = rc.cmd("data get block 14 100 10")
    rc.cmd("item replace block 13 100 10 container.0 with minecraft:iron_ingot 20")
    rc.cmd("item replace block 14 100 10 container.0 with minecraft:iron_ingot 7")
    time.sleep(0.25)
    body3 = rc.cmd(f"linepipes terminal 11 100 11")
    counts3 = parse_terminal(body3)
    check("H10-F6 cofre doble conectado por un puerto (capacidad combinada) cuenta una sola vez: 20+7=27 lingotes",
          counts3.get("minecraft:iron_ingot") == 27 and counts3.get("minecraft:diamond") is None,
          f"counts3={counts3} body={body3[:260]} chest13={chest_info[:120]} chest14={chest14_info[:80]}")

    # Terminal sin tuberia y sin BlockEntity; tolva encima no mueve nada.
    rc.cmd("setblock 5 100 5 linepipes:network_terminal")
    rc.cmd("setblock 5 101 5 minecraft:hopper[enabled=true,facing=down]")
    rc.cmd("item replace block 5 101 5 container.0 with minecraft:diamond 4")
    time.sleep(1.2)
    empty_body = rc.cmd("linepipes terminal 5 100 5")
    hopper_body = rc.cmd("data get block 5 101 5 Items")
    be_body = rc.cmd("data get block 5 100 5")
    no_inventory = ("0 tipos" in empty_body and "minecraft:diamond" in hopper_body
                    and "block entity" in be_body.lower() or "entidad" in be_body.lower())
    check("H10-F6 terminal sin tuberia sale vacia, no tiene BlockEntity/inventario y una tolva encima no mueve items",
          "0 tipos" in empty_body and "minecraft:diamond" in hopper_body
          and ("no block entity" in be_body.lower() or "not a block entity" in be_body.lower()
               or "no es una" in be_body.lower() or "block entity" in be_body.lower()),
          f"empty={empty_body[:100]} hopper={hopper_body[:120]} be={be_body[:160]}")


def test_terminal_gui_bot(rc, check):
    if not bot_available():
        check("H10-F6 bot mineflayer disponible para la GUI de terminal", False, "sin bot")
        return
    chest_a, p1, p2, chest_b, term = setup_network(rc)
    fill(rc, chest_a, "minecraft:iron_ingot", 10, 1)
    rc.cmd("item replace block 10 100 10 container.1 with minecraft:diamond 5")
    time.sleep(0.2)
    bot = PortBot()
    try:
        bot_reset(rc, bot, x=11.5, z=12.8)
        bot.cmd("HAND 8")
        # Mirar/abrir terminal en (11,100,11) desde el sur (cara sur = 3).
        opened = bot.cmd(f"OPEN {pos(term)} 3")
        time.sleep(0.3)
        slots = opened.get("slots")
        slot_count = len(slots) if isinstance(slots, list) else 0
        title = json.dumps(opened.get("title", {}), ensure_ascii=False)
        # Clic sobre el area de la lista no debe mover nada.
        before_inv = count_items(rc, chest_a)
        bot.cmd("CLICK_AT 0 0")
        time.sleep(0.2)
        after_inv = count_items(rc, chest_a)
        bot.cmd("CLOSE")
        title_ok = ("container.linepipes.network_terminal" in title or "Network" in title
                    or "Terminal" in title)
        check("H10-F6 GUI real de terminal se abre sin casillas de inventario y los clics no mueven items",
              opened.get("ok") and title_ok and slot_count == 0
              and before_inv == {"minecraft:iron_ingot": 10, "minecraft:diamond": 5}
              and before_inv == after_inv,
              f"opened={str(opened)[:260]} slots={slot_count} before={before_inv} after={after_inv}")
    finally:
        bot.close()


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, bool(ok)))
        print(("[OK] " if ok else "[FALLO] ") + name + (f" :: {note}" if (note and not ok) else ""), flush=True)

    static_checks(check)
    test_terminal_listing_and_dedupe(rc, check)
    test_terminal_gui_bot(rc, check)
    ok = sum(1 for _, passed in results if passed)
    print(f"Total: {ok}/{len(results)} comprobaciones OK, {len(results) - ok} fallidas")
    rc.cmd("forceload remove 0 0 32 32")
    rc.sock.close()
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
