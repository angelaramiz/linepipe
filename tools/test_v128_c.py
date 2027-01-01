"""Prueba v1.2.8 bug C (ronda 1 y ronda 2): filtros fantasma y migracion.

- Ronda 1: filtros solo de referencia; quitar la entrada no devuelve nada;
  romper tuberia, romper el puerto suelto o desinstalar nunca tira el item del
  filtro; los filtros antiguos devuelven sus items reales una sola vez.
- Ronda 2: clicked() de PortMenu resuelve todos los ClickType sobre indices de
  filtro del lado servidor sin tocar cursor/inventario (PICKUP, SWAP, CLONE,
  THROW, QUICK_MOVE, PICKUP_ALL, QUICK_CRAFT) y quickMoveStack() no mueve
  items hacia/desde filtros (desde v1.2.9 mueve solo inventario <-> hotbar).
  Prueba de todos los ClickType y de creativo.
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

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ARENA = "fill -6 95 -3 6 105 3 minecraft:air"


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def clean(rc):
    for _ in range(4):
        rc.cmd(ARENA)
        rc.cmd(ARENA + " replace linepipes:loose_attachment")
        rc.cmd("kill @e[type=minecraft:item,x=0,y=100,z=0,distance=..80]")
        time.sleep(0.28)
    rc.cmd(ARENA + " replace linepipes:loose_attachment")
    rc.cmd("kill @e[type=minecraft:item,x=0,y=100,z=0,distance=..80]")
    time.sleep(0.2)


def has_drop(rc, p, item, radius=6):
    """True si hay una entidad de objeto cuyo Item.id (nivel superior) es item."""
    body = rc.cmd(
        f'execute if entity @e[type=minecraft:item,nbt={{Item:{{id:"{item}"}}}},'
        f'x={p[0]},y={p[1]},z={p[2]},distance=..{radius}]')
    return "passed" in body.lower()


def test_c_filters(rc, bot, check):
    clean(rc)
    rc.cmd("setblock 2 99 0 minecraft:stone")
    pipe = (1, 100, 0)
    chest = (0, 100, 0)
    rc.cmd(f"setblock {pos(chest)} minecraft:chest")
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(pipe)} west install iron")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd("gamemode survival LpGuiBot")
    rc.cmd(f"tp {BOT_NAME} 2.5 100 0.5 90 0")
    rc.cmd(f"clear {BOT_NAME}")
    time.sleep(0.3)
    give_bot(rc, "minecraft:diamond", 5, 9)
    time.sleep(0.25)
    before = player_items(rc)
    opened = bot.cmd(f"OPEN {pos(pipe)} 4")
    # La entrada se crea por comando; el clic con cursor vacio la borra sin
    # devolver nada al jugador (filtro de referencia).
    rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:diamond")
    time.sleep(0.2)
    entries_before_click = filter_items(rc, pipe, "west", "Extract")
    clicked = bot.cmd("CLICK_AT 0")
    entries_after_click = filter_items(rc, pipe, "west", "Extract")
    after_click = player_items(rc)
    rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:diamond")
    time.sleep(0.2)
    bot.cmd("CLOSE")
    time.sleep(0.2)
    # Alejarse para que el bot en supervivencia no recoja los drops de la prueba.
    rc.cmd(f"tp {BOT_NAME} 2.5 110 20.5")
    entries_saved = filter_items(rc, pipe, "west", "Extract")
    nbt = rc.cmd(f"data get block {pos(pipe)} PortFilters.west.Extract")
    # Romper la tuberia: el puerto pasa al bloque suelto y NUNCA cae un diamante.
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..10]")
    rc.cmd(f"setblock {pos(pipe)} minecraft:air")
    time.sleep(0.45)
    loose = rc.cmd(f"execute if block {pos(pipe)} linepipes:loose_attachment")
    loose_filter = filter_items(rc, pipe, "west", "Extract")
    loose_has_diamond = has_drop(rc, pipe, "minecraft:diamond")
    # Romper tambien el bloque suelto: suelta el puerto, nunca un diamante.
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..10]")
    rc.cmd(f"setblock {pos(pipe)} minecraft:air")
    time.sleep(0.4)
    after_loose_diamond = has_drop(rc, pipe, "minecraft:diamond")
    after_loose_port = has_drop(rc, pipe, "linepipes:iron_port")
    # Desinstalar puerto de una tuberia nueva con filtro: tampoco cae el item.
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(pipe)} west install iron")
    rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:diamond")
    time.sleep(0.2)
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..10]")
    rc.cmd(f"linepipes port {pos(pipe)} west remove")
    time.sleep(0.3)
    uninstall_diamond = has_drop(rc, pipe, "minecraft:diamond")
    uninstall_port = has_drop(rc, pipe, "linepipes:iron_port")
    ok = (opened.get("ok") and before.get("minecraft:diamond") == 5
          and entries_before_click == [("minecraft:diamond", 1)]
          and clicked.get("ok") and entries_after_click == []
          and after_click.get("minecraft:diamond") == 5
          and entries_saved == [("minecraft:diamond", 1)]
          and "Reference: 1b" in nbt
          and "passed" in loose
          and ("minecraft:diamond", 1) in loose_filter
          and not loose_has_diamond
          and not after_loose_diamond and after_loose_port
          and not uninstall_diamond and uninstall_port)
    check("C: filtro por GUI es referencia (clic vacio solo borra sin tocar inventario) y romper/suelto/desinstalar nunca tira el item",
          ok, f"before={before} entries={entries_before_click}/{entries_after_click} "
              f"click_inv={after_click} saved={entries_saved} "
              f"loose={loose!r} loose_filter={loose_filter} loose_diamond={loose_has_diamond} "
              f"after_loose_diamond={after_loose_diamond} after_loose_port={after_loose_port} "
              f"uninstall_diamond={uninstall_diamond} uninstall_port={uninstall_port} nbt={nbt[:160]!r}")


def setup_click_fixture(rc, creative=False):
    clean(rc)
    rc.cmd("setblock 2 99 0 minecraft:stone")
    pipe = (1, 100, 0)
    chest = (0, 100, 0)
    rc.cmd(f"setblock {pos(chest)} minecraft:chest")
    rc.cmd(f"setblock {pos(pipe)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(pipe)} west install iron")
    rc.cmd(f"linepipes arrow {pos(pipe)} west in")
    rc.cmd(f"linepipes port {pos(pipe)} west extract clear")
    rc.cmd(f"linepipes port {pos(pipe)} west extract add minecraft:iron_ingot")
    rc.cmd("gamemode creative LpGuiBot" if creative else "gamemode survival LpGuiBot")
    rc.cmd(f"tp {BOT_NAME} 2.5 100 0.5 90 0")
    rc.cmd(f"clear {BOT_NAME}")
    give_bot(rc, "minecraft:diamond", 5, 9)   # menu slot 6 = inventario principal 0
    rc.cmd(f"item replace entity {BOT_NAME} hotbar.0 with minecraft:gold_ingot 16")
    time.sleep(0.3)
    return pipe


def reset_filter(rc, pipe, item="minecraft:iron_ingot"):
    rc.cmd(f"linepipes port {pos(pipe)} west extract clear")
    rc.cmd(f"linepipes port {pos(pipe)} west extract add {item}")
    time.sleep(0.14)


def test_c_click_types(rc, bot, check):
    """Recorre cada ClickType de Minecraft sobre un indice de filtro."""
    pipe = setup_click_fixture(rc, creative=False)
    baseline = player_items(rc)
    opened = bot.cmd(f"OPEN {pos(pipe)} 4")
    results = {}
    # PICKUP con cursor vacio: limpia el filtro y no toca inventario.
    reset_filter(rc, pipe)
    r = bot.cmd("CLICK_MODE 0 0 0")
    results["pickup_empty"] = (filter_items(rc, pipe, "west", "Extract") == []
                               and player_items(rc) == baseline)
    # PICKUP con diamante real en cursor sobre filtro con hierro: guarda copia
    # de 1 en el filtro y no modifica cursor/inventario (antes el diamante
    # desaparecia y aparecia 1 lingote de hierro en la hotbar).
    reset_filter(rc, pipe)
    bot.cmd("CLICK_AT 6 0")                # recoge los 5 diamantes al cursor
    bot.cmd("CLICK_MODE 0 0 0")            # clic izquierdo sobre filtro 0
    mid_filter = filter_items(rc, pipe, "west", "Extract")
    mid_drop = player_items(rc)
    bot.cmd("CLICK_AT 6 0")                # devuelve el cursor a su slot
    inv_after_pickup = player_items(rc)
    results["pickup_carried"] = (
        mid_filter == [("minecraft:diamond", 1)]
        and mid_drop == {"minecraft:gold_ingot": 16}   # los 5 diamantes siguen en el cursor
        and inv_after_pickup == baseline
        and "minecraft:iron_ingot" not in inv_after_pickup)
    # SWAP (tecla numerica 1-9 / F): no-op sobre el filtro, no gasta hotbar.
    reset_filter(rc, pipe)
    r = bot.cmd("CLICK_MODE 0 0 2")
    results["swap"] = (filter_items(rc, pipe, "west", "Extract")
                       == [("minecraft:iron_ingot", 1)]
                       and player_items(rc) == baseline
                       and (r.get("slots") or {}).get("33") == "gold_ingot x16")
    # QUICK_MOVE desde inventario: no-op (no mueve items al filtro).
    reset_filter(rc, pipe)
    bot.cmd("SHIFT minecraft:diamond")
    results["quick_move_inventory"] = (
        filter_items(rc, pipe, "west", "Extract") == [("minecraft:iron_ingot", 1)]
        and player_items(rc) == baseline)
    # QUICK_MOVE sobre el filtro: borra la entrada sin tocar el inventario.
    bot.cmd("CLICK_MODE 0 0 1")
    results["quick_move_filter"] = (
        filter_items(rc, pipe, "west", "Extract") == [] and player_items(rc) == baseline)
    # THROW (Q), PICKUP_ALL (doble clic) y QUICK_CRAFT (arrastre) son no-op.
    reset_filter(rc, pipe)
    bot.cmd("CLICK_MODE 0 0 4")
    results["throw"] = (filter_items(rc, pipe, "west", "Extract")
                        == [("minecraft:iron_ingot", 1)]
                        and player_items(rc) == baseline)
    bot.cmd("CLICK_MODE 0 0 6")
    results["pickup_all"] = (filter_items(rc, pipe, "west", "Extract")
                             == [("minecraft:iron_ingot", 1)]
                             and player_items(rc) == baseline)
    bot.cmd("CLICK_MODE 0 0 5")
    bot.cmd("CLICK_MODE 0 1 5")
    bot.cmd("CLICK_MODE 0 2 5")
    results["quick_craft"] = (filter_items(rc, pipe, "west", "Extract")
                              == [("minecraft:iron_ingot", 1)]
                              and player_items(rc) == baseline)
    # CLONE en supervivencia tampoco toca el filtro por paquete manual.
    bot.cmd("CLICK_MODE 0 2 3")
    results["clone_survival"] = (filter_items(rc, pipe, "west", "Extract")
                                 == [("minecraft:iron_ingot", 1)]
                                 and player_items(rc) == baseline)
    bot.cmd("CLOSE")
    time.sleep(0.2)
    final_inv = player_items(rc)
    drops_after = drops(rc, pipe, radius=6)
    ok = (opened.get("ok") and all(results.values())
          and final_inv == baseline and drops_after == {})
    check("C r2 ClickType: PICKUP guarda/borra copia, QUICK_MOVE sobre filtro borra, y SWAP/CLONE/THROW/PICKUP_ALL/QUICK_CRAFT son no-op; inventario identico sin perdida ni duplicado",
          ok, f"baseline={baseline} caso={results} final={final_inv} drops={drops_after} slots={opened.get('slotCount')}")


def test_c_click_types_creative(rc, bot, check):
    pipe = setup_click_fixture(rc, creative=True)
    baseline = player_items(rc)
    opened = bot.cmd(f"OPEN {pos(pipe)} 4")
    # CLONE (clic central en creativo) con filtro ocupado y hotbar con oro:
    # no-op, no crea items al cursor ni duplica nada.
    reset_filter(rc, pipe)
    r = bot.cmd("CLICK_MODE 0 2 3")
    after_clone = filter_items(rc, pipe, "west", "Extract")
    inv_clone = player_items(rc)
    clone_ok = (after_clone == [("minecraft:iron_ingot", 1)]
                and inv_clone == baseline
                and (r.get("slots") or {}).get("33") == "gold_ingot x16")
    # CLONE con hotbar vacia sobre filtro ocupado tampoco duplica.
    for slot in range(9):
        rc.cmd(f"item replace entity {BOT_NAME} hotbar.{slot} with minecraft:air")
    time.sleep(0.25)
    baseline_empty_hotbar = player_items(rc)
    r2 = bot.cmd("CLICK_MODE 0 2 3")
    after_clone2 = filter_items(rc, pipe, "west", "Extract")
    bot.cmd("CLOSE")
    time.sleep(0.25)
    final_inv = player_items(rc)
    drops_after = drops(rc, pipe, radius=6)
    creative_ok = (after_clone2 == [("minecraft:iron_ingot", 1)]
                   and after_clone2 == after_clone
                   and final_inv == baseline_empty_hotbar
                   and drops_after == {})
    # Restaurar supervivencia para no afectar pruebas siguientes.
    rc.cmd(f"gamemode survival {BOT_NAME}")
    ok = opened.get("ok") and clone_ok and creative_ok
    check("C r2 creativo: CLONE sobre un filtro es no-op y no duplica items al cursor ni al inventario",
          ok, f"baseline={baseline} clone={after_clone} inv_clone={inv_clone} clone_ok={clone_ok} "
              f"sin_hotbar={baseline_empty_hotbar} after={after_clone2} final={final_inv} drops={drops_after} r2={r2.get('changed')}")


def test_c_migration(rc, check):
    clean(rc)
    p = (20, 100, 20)
    rc.cmd("forceload add 18 18 24 24")
    rc.cmd(f"setblock {pos(p)} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos(p)} west install iron")
    time.sleep(0.2)
    # Inyecta un filtro antiguo (sin Reference) con un item real.
    tag = '{west:{Extract:{Items:[{Slot:0b,id:"minecraft:diamond",Count:3b}],Whitelist:1b,MatchNbt:0b},Insert:{Items:[],Whitelist:1b,MatchNbt:0b}}}'
    rc.cmd("kill @e[type=minecraft:item,x=20,y=100,z=20,distance=..8]")
    rc.cmd(f"data merge block {pos(p)} {{PortFilters:{tag}}}")
    rc.cmd(f"data remove block {pos(p)} PortFilters.west.Extract.Reference")
    rc.cmd(f"data remove block {pos(p)} PortFilters.west.Insert.Reference")
    time.sleep(0.8)
    migrated = drops(rc, p, radius=8)
    rc.cmd("kill @e[type=minecraft:item,x=20,y=100,z=20,distance=..8]")
    # Segunda recarga: ya no debe soltar nada otra vez.
    rc.cmd("forceload remove 18 18 24 24")
    time.sleep(0.6)
    rc.cmd("forceload add 18 18 24 24")
    time.sleep(1.2)
    again = drops(rc, p, radius=8)
    nbt = rc.cmd(f"data get block {pos(p)} PortFilters.west.Extract")
    ok = (migrated.get("minecraft:diamond", 0) >= 1 and again == {}
          and "Reference: 1b" in nbt and "Items: []" in nbt)
    check("C migracion: items reales de un filtro antiguo se devuelven una sola vez y el filtro queda como referencia",
          ok, f"migrated={migrated} again={again} nbt={nbt[:200]!r}")
    rc.cmd("forceload remove 18 18 24 24")


def static_checks(check):
    net = read("LineNetwork.java")
    menu = read("PortMenu.java")
    pipe = read("PipeBlockEntity.java")
    problems = []
    if "seenHandlers" in net:
        problems.append("LineNetwork sigue usando seenHandlers")
    if "stack.shrink(1)" in menu:
        problems.append("PortMenu sigue gastando el item del jugador")
    if "ReferenceFilterSlot" not in menu:
        problems.append("PortMenu sin slot de referencia")
    for needle in ("void clicked(int slotId, int button, ClickType clickType, Player player)",
                   "case PICKUP", "case QUICK_MOVE", "case SWAP", "case CLONE",
                   "case THROW", "case PICKUP_ALL", "case QUICK_CRAFT",
                   "instanceof ServerLevel",
                   "quickMoveStack(Player player, int index)",
                   "slot == null || !slot.hasItem() || slot instanceof ReferenceFilterSlot",
                   "index < playerStart || index >= playerEnd",
                   "moveItemStackTo(stack, hotbarStart, playerEnd, false)",
                   "moveItemStackTo(stack, playerStart, hotbarStart, false)",
                   "public boolean mayPickup(Player player) {\n            return false;",
                   "public boolean mayPlace(ItemStack stack) {\n            return false;"):
        if needle not in menu:
            problems.append(f"PortMenu sin {needle[:40]}")
    if "moveIntoFilter" in menu:
        problems.append("PortMenu sigue moviendo items al filtro por quickMoveStack")
    if 'tag.putBoolean("Reference", true)' not in read("PortFilter.java"):
        problems.append("PortFilter no marca Reference")
    if "Containers.dropItemStack" in pipe[pipe.find("public void dropFilters"):pipe.find("public void dropFilters") + 1200]:
        problems.append("dropFilters sigue tirando items")
    check("v1.2.8 C estatico: filtros de referencia sin gastar inventario y sin drops al romper",
          not problems, "; ".join(problems))


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    rc.cmd("forceload add -6 -3 6 3")
    try:
        static_checks(check)
        if bot_available():
            bot = PortBot()
            try:
                test_c_filters(rc, bot, check)
                test_c_click_types(rc, bot, check)
                test_c_click_types_creative(rc, bot, check)
            finally:
                bot.close()
        else:
            check("C: filtro por GUI", None, "OMITIDA: falta mineflayer")
            check("C r2 ClickType filtros", None, "OMITIDA: falta mineflayer")
            check("C r2 creativo", None, "OMITIDA: falta mineflayer")
        test_c_migration(rc, check)
    finally:
        clean(rc)
        rc.cmd("forceload remove -6 -3 6 3")

    print("\n=== RESUMEN v1.2.8 C ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag = "OMITIDA"
            skipped += 1
        else:
            tag = "OK" if ok else "FALLO"
            if not ok:
                failed += 1
        print(f"[{tag}] {name}" + (f" {note}" if note and not ok else ""))
        if not ok and note:
            print(f"    detalle: {note}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
