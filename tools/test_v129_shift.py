"""v1.2.9 punto 1: shift-clic (QUICK_MOVE) en el GUI del puerto.

- quickMoveStack mueve stacks entre inventario principal (27) y hotbar (9)
  del jugador, sin perdida ni duplicado (incluye fusion parcial 40+30).
- Nunca mete items a un filtro de referencia ni los saca de ahi.
- QUICK_MOVE sobre un filtro lo borra sin tocar el inventario (regla v1.2.8).
- Matriz completa de ClickType sobre filtros (PICKUP, QUICK_MOVE, SWAP, CLONE,
  THROW, PICKUP_ALL, QUICK_CRAFT): inventario identico, sin drops.
"""

import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon  # noqa: E402
from test_v050 import (BOT_NAME, PortBot, bot_available, drops, filter_items,  # noqa: E402
                       give_bot, player_items, pos)
from test_v128_c import clean, setup_click_fixture  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def test_static(check):
    menu = read("PortMenu.java")
    problems = []
    for needle in ("int playerStart = filterSlots();",
                   "int hotbarStart = playerStart + 27;",
                   "int playerEnd = hotbarStart + 9;",
                   "if (index < playerStart || index >= playerEnd)",
                   "slot == null || !slot.hasItem() || slot instanceof ReferenceFilterSlot",
                   "moveItemStackTo(stack, hotbarStart, playerEnd, false)",
                   "moveItemStackTo(stack, playerStart, hotbarStart, false)"):
        if needle not in menu:
            problems.append(f"PortMenu sin {needle}")
    if "moveIntoFilter" in menu:
        problems.append("PortMenu conserva moveIntoFilter")
    if "case QUICK_MOVE" not in menu or "writeFilterSlot(slotId, ItemStack.EMPTY)" not in menu:
        problems.append("clicked no borra el filtro con QUICK_MOVE")
    check("v1.2.9-1 estatico: quickMoveStack restaura inventario principal <-> hotbar y excluye siempre filtros de referencia",
          not problems, "; ".join(problems[:6]))


def test_shift_inventory_hotbar(rc, bot, check):
    """Fusion parcial 40+30: mueve 34 al stack de hotbar, deja 6; vuelta conserva 70."""
    clean(rc)
    rc.cmd("setblock 2 99 0 minecraft:stone")
    pipe = (1, 100, 0)
    chest = (0, 100, 0)
    rc.cmd(f"setblock {pos(chest)} minecraft:chest")
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(pipe)} west install copper")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes port {pos(pipe)} west extract clear")
    rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:diamond")
    rc.cmd(f"gamemode survival {BOT_NAME}")
    rc.cmd(f"tp {BOT_NAME} 2.5 100 0.5 90 0")
    rc.cmd(f"clear {BOT_NAME}")
    time.sleep(0.25)
    # container.9 = primer slot del inventario principal (menu slot 3 con cobre).
    # container.0 = primer slot de la hotbar (menu slot 30 con cobre).
    rc.cmd(f"item replace entity {BOT_NAME} container.9 with minecraft:iron_ingot 40")
    rc.cmd(f"item replace entity {BOT_NAME} container.0 with minecraft:iron_ingot 30")
    rc.cmd(f"item replace entity {BOT_NAME} container.10 with minecraft:gold_ingot 16")
    time.sleep(0.25)
    baseline = player_items(rc)
    bot.cmd("HAND 8")  # mano vacia para abrir la GUI aunque la hotbar tenga items
    opened = bot.cmd(f"OPEN {pos(pipe)} 4")
    # Shift-clic en main slot 0 (menu 3) hacia hotbar: 30 -> 64 (mueve 34), quedan 6.
    shifted = bot.cmd("SHIFT_AT 3")
    slots1 = shifted.get("slots", {})
    extract1 = filter_items(rc, pipe, "west", "Extract")
    insert1 = filter_items(rc, pipe, "west", "Insert")
    inv1 = player_items(rc)
    # Shift-clic en hotbar (menu 30) de vuelta a main: 64 -> main 6+58=64 y 6 al siguiente hueco.
    back = bot.cmd("SHIFT_AT 30")
    slots2 = back.get("slots", {})
    extract2 = filter_items(rc, pipe, "west", "Extract")
    insert2 = filter_items(rc, pipe, "west", "Insert")
    inv2 = player_items(rc)
    # Shift-clic en un filtro vacio nunca mete items del inventario al filtro.
    rc.cmd(f"linepipes port {pos(pipe)} west extract clear")
    time.sleep(0.12)
    bot.cmd(f"CLOSE")
    opened2 = bot.cmd(f"OPEN {pos(pipe)} 4")
    bot.cmd("SHIFT_AT 3")
    extract3 = filter_items(rc, pipe, "west", "Extract")
    inv3 = player_items(rc)
    bot.cmd("CLOSE")
    ground = drops(rc, pipe, radius=5)
    ok = (opened.get("ok") and shifted.get("ok") and shifted.get("changed")
          and slots1.get("3") is None
          and slots1.get("30") == "iron_ingot x64" and slots1.get("31") == "iron_ingot x6"
          and slots1.get("0") == "diamond x1" and "1" not in slots1
          and extract1 == [("minecraft:diamond", 1)] and insert1 == []
          and inv1 == baseline
          and back.get("ok") and back.get("changed")
          and slots2.get("30") is None and slots2.get("31") == "iron_ingot x6"
          and slots2.get("3") == "iron_ingot x64"
          and slots2.get("4") == "gold_ingot x16"
          and extract2 == [("minecraft:diamond", 1)] and insert2 == []
          and inv2 == baseline
          and opened2.get("ok") and extract3 == [] and inv3 == baseline
          and ground == {})
    check("v1.2.9-1 shift-clic: main->hotbar con fusion parcial (40+30 -> 64+6 en hotbar), vuelta de 64+6 desde hotbar a main y filtro vacio nunca recibe; total 70 hierro + 16 oro intacto, filtros intactos, sin drops",
          ok, f"shift={slots1} back={slots2} inv={baseline}/{inv1}/{inv2}/{inv3} "
              f"filtros={extract1}/{extract2}/{extract3} insert={insert1}/{insert2} drops={ground}")


def test_clicktype_matrix_filter(rc, bot, check):
    pipe = setup_click_fixture(rc, creative=False)
    baseline = player_items(rc)
    bot.cmd("HAND 8")
    opened = bot.cmd(f"OPEN {pos(pipe)} 4")
    results = {}

    def reset_filter():
        rc.cmd(f"linepipes port {pos(pipe)} west extract clear")
        rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:iron_ingot")
        time.sleep(0.14)

    # PICKUP con cursor vacio: borra el filtro, inventario intacto.
    reset_filter()
    bot.cmd("CLICK_MODE 0 0 0")
    results["PICKUP_vacio"] = (filter_items(rc, pipe, "west", "Extract") == []
                               and player_items(rc) == baseline)
    # PICKUP con diamante en cursor sobre filtro de hierro: copia 1, cursor conserva 5.
    reset_filter()
    bot.cmd("CLICK_AT 6 0")
    bot.cmd("CLICK_MODE 0 0 0")
    mid_filter = filter_items(rc, pipe, "west", "Extract")
    mid_inv = player_items(rc)
    bot.cmd("CLICK_AT 6 0")
    results["PICKUP_cursor"] = (
        mid_filter == [("minecraft:diamond", 1)]
        and mid_inv == {"minecraft:gold_ingot": 16}
        and player_items(rc) == baseline
        and "minecraft:iron_ingot" not in player_items(rc))
    # QUICK_MOVE sobre filtro: borra el filtro, inventario identico.
    reset_filter()
    bot.cmd("CLICK_MODE 0 0 1")
    results["QUICK_MOVE_filtro"] = (filter_items(rc, pipe, "west", "Extract") == []
                                    and player_items(rc) == baseline)
    # QUICK_MOVE desde inventario principal (menu 6, diamantes) -> hotbar (34, porque 33 tiene oro): filtro intacto.
    reset_filter()
    r_qm = bot.cmd("SHIFT_AT 6")
    results["QUICK_MOVE_inv"] = (
        (r_qm.get("slots") or {}).get("6") is None
        and (r_qm.get("slots") or {}).get("34") == "diamond x5"
        and (r_qm.get("slots") or {}).get("33") == "gold_ingot x16"
        and filter_items(rc, pipe, "west", "Extract") == [("minecraft:iron_ingot", 1)]
        and player_items(rc) == baseline)
    bot.cmd("SHIFT_AT 34")  # devolver diamantes a main
    # SWAP (teclas 1-9 / F): no-op sobre filtro.
    reset_filter()
    r_swap = bot.cmd("CLICK_MODE 0 0 2")
    results["SWAP"] = (filter_items(rc, pipe, "west", "Extract") == [("minecraft:iron_ingot", 1)]
                       and player_items(rc) == baseline
                       and (r_swap.get("slots") or {}).get("33") == "gold_ingot x16")
    # CLONE en supervivencia: no-op.
    reset_filter()
    bot.cmd("CLICK_MODE 0 2 3")
    results["CLONE_survival"] = (filter_items(rc, pipe, "west", "Extract") == [("minecraft:iron_ingot", 1)]
                                 and player_items(rc) == baseline)
    # THROW (Q): no-op, sin drops.
    reset_filter()
    bot.cmd("CLICK_MODE 0 0 4")
    results["THROW"] = (filter_items(rc, pipe, "west", "Extract") == [("minecraft:iron_ingot", 1)]
                        and player_items(rc) == baseline)
    # PICKUP_ALL (doble clic): no-op sobre filtro.
    reset_filter()
    bot.cmd("CLICK_MODE 0 0 6")
    results["PICKUP_ALL"] = (filter_items(rc, pipe, "west", "Extract") == [("minecraft:iron_ingot", 1)]
                             and player_items(rc) == baseline)
    # QUICK_CRAFT (arrastre): no-op sobre filtro.
    reset_filter()
    bot.cmd("CLICK_MODE 0 0 5")
    bot.cmd("CLICK_MODE 0 1 5")
    bot.cmd("CLICK_MODE 0 2 5")
    results["QUICK_CRAFT"] = (filter_items(rc, pipe, "west", "Extract") == [("minecraft:iron_ingot", 1)]
                              and player_items(rc) == baseline)
    # QUICK_MOVE sobre filtro con inventario lleno de otros items: sigue borrando sin tocar nada.
    reset_filter()
    bot.cmd("CLICK_MODE 0 0 1")
    final_inv = player_items(rc)
    bot.cmd("CLOSE")
    time.sleep(0.2)
    drops_after = drops(rc, pipe, radius=6)
    ok = (opened.get("ok") and all(results.values()) and final_inv == baseline
          and drops_after == {})
    check("v1.2.9-1 matriz completa ClickType sobre filtro (PICKUP vacio/cursor, QUICK_MOVE borra, SWAP, CLONE, THROW, PICKUP_ALL, QUICK_CRAFT no-op) y QUICK_MOVE de inventario a hotbar sin tocar filtro: inventario identico sin drops",
          ok, f"baseline={baseline} casos={results} mid_cursor={mid_filter}/{mid_inv} "
              f"final={final_inv} drops={drops_after}")


def test_clicktype_matrix_creative(rc, bot, check):
    pipe = setup_click_fixture(rc, creative=True)
    baseline = player_items(rc)
    bot.cmd("HAND 8")
    opened = bot.cmd(f"OPEN {pos(pipe)} 4")
    rc.cmd(f"linepipes port {pos(pipe)} west extract clear")
    rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:iron_ingot")
    time.sleep(0.14)
    r = bot.cmd("CLICK_MODE 0 2 3")  # CLONE
    after = filter_items(rc, pipe, "west", "Extract")
    inv = player_items(rc)
    # En creativo QUICK_MOVE tambien mueve solo inventario <-> hotbar.
    shifted = bot.cmd("SHIFT_AT 6")
    slots = shifted.get("slots") or {}
    after_shift = filter_items(rc, pipe, "west", "Extract")
    inv2 = player_items(rc)
    bot.cmd("CLOSE")
    time.sleep(0.2)
    drops_after = drops(rc, pipe, radius=6)
    ok = (opened.get("ok") and after == [("minecraft:iron_ingot", 1)]
          and inv == baseline and (r.get("slots") or {}).get("33") == "gold_ingot x16"
          and shifted.get("ok") and slots.get("6") is None
          and slots.get("33") == "gold_ingot x16"
          and after_shift == [("minecraft:iron_ingot", 1)]
          and inv2 == baseline and drops_after == {})
    rc.cmd(f"gamemode survival {BOT_NAME}")
    check("v1.2.9-1 creativo: CLONE sobre filtro sigue siendo no-op sin duplicar y QUICK_MOVE solo mueve inventario <-> hotbar",
          ok, f"baseline={baseline} clone={after}/{inv} shift={slots} after_shift={after_shift} "
              f"inv2={inv2} drops={drops_after}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static(check)
    if bot_available():
        rc = Rcon()
        bot = PortBot()
        try:
            test_shift_inventory_hotbar(rc, bot, check)
            test_clicktype_matrix_filter(rc, bot, check)
            test_clicktype_matrix_creative(rc, bot, check)
        finally:
            bot.close()
            clean(rc)
            rc.cmd(f"gamemode survival {BOT_NAME}")
            rc.sock.close()
    else:
        for name in ("shift-clic inventario/hotbar", "matriz ClickType filtros", "creativo CLONE"):
            check("v1.2.9-1 " + name, None, "OMITIDA: falta mineflayer")

    print("\n=== RESUMEN v1.2.9 punto 1 (shift-clic GUI) ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note[:1600]}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
