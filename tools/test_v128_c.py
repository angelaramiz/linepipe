"""Prueba v1.2.8 ronda 1 bug C: filtros solo de referencia y migracion.

Shift-clic y clic guardan copia sin gastar el inventario; quitar la entrada no
devuelve nada; romper tuberia, romper el puerto suelto o desinstalar nunca
tira el item del filtro; los filtros antiguos devuelven sus items reales una
sola vez.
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
    shifted = bot.cmd("SHIFT minecraft:diamond")
    after_shift = player_items(rc)
    entries_after_shift = filter_items(rc, pipe, "west", "Extract")
    # Clic con cursor vacio sobre la casilla 0 borra la entrada y no devuelve nada.
    clicked = bot.cmd("CLICK_AT 0")
    entries_after_click = filter_items(rc, pipe, "west", "Extract")
    after_click = player_items(rc)
    bot.cmd("SHIFT minecraft:diamond")
    bot.cmd("CLOSE")
    time.sleep(0.2)
    entries_saved = filter_items(rc, pipe, "west", "Extract")
    nbt = rc.cmd(f"data get block {pos(pipe)} PortFilters.west.Extract")
    # Romper la tuberia: el puerto pasa al bloque suelto y NUNCA cae un diamante.
    rc.cmd("kill @e[type=minecraft:item,x=1,y=100,z=0,distance=..10]")
    rc.cmd(f"setblock {pos(pipe)} minecraft:air")
    time.sleep(0.45)
    loose = rc.cmd(f"execute if block {pos(pipe)} linepipes:loose_attachment")
    loose_filter = filter_items(rc, pipe, "west", "Extract")
    # Los port items llevan el filtro de referencia en su NBT: se comprueba
    # Item.id de nivel superior, no cualquier id del texto NBT.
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
    ok = (opened.get("ok") and shifted.get("ok") and before.get("minecraft:diamond") == 5
          and after_shift.get("minecraft:diamond") == 5
          and ("minecraft:diamond", 1) in entries_after_shift
          and clicked.get("ok") and entries_after_click == []
          and after_click.get("minecraft:diamond") == 5
          and ("minecraft:diamond", 1) in entries_saved
          and "Reference: 1b" in nbt
          and "passed" in loose
          and ("minecraft:diamond", 1) in loose_filter
          and not loose_has_diamond
          and not after_loose_diamond and after_loose_port
          and not uninstall_diamond and uninstall_port)
    check("C: filtro por GUI guarda copia sin tocar el inventario, quitar solo borra, y romper/suelto/desinstalar nunca tira el item",
          ok, f"before={before} after_shift={after_shift} entries={entries_after_shift} "
              f"after_click={entries_after_click} click_inv={after_click} saved={entries_saved} "
              f"loose={loose!r} loose_filter={loose_filter} loose_diamond={loose_has_diamond} "
              f"after_loose_diamond={after_loose_diamond} after_loose_port={after_loose_port} "
              f"uninstall_diamond={uninstall_diamond} uninstall_port={uninstall_port} nbt={nbt[:160]!r}")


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
            finally:
                bot.close()
        else:
            check("C: filtro por GUI", None, "OMITIDA: falta mineflayer")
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
