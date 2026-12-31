"""v1.2.8 parte 2 punto 3: clic derecho separado puerto vs tuberia.

  - Clic en el collar del puerto (items normales y Ender) abre PortMenu.
  - Clic en el cuerpo/brazos de una tuberia normal no abre GUI (nada/info).
  - Clic en el cuerpo/brazos de una Ender abre su GUI EnderMenu.
  - El hit-test del puerto manda: solo el collar es puerto, el resto es tuberia.
"""

import json
import os
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from test_linepipes import Rcon  # noqa: E402
from test_v050 import PortBot, bot_available, bot_reset, clean, pos  # noqa: E402

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def test_static(check):
    problems = []
    pipe = read("PipeBlock.java")
    wireless = read("WirelessPipeBlock.java")
    if "pointed.isPort() ? pointed.direction() : null" not in pipe:
        problems.append("PipeBlock.use no limita el puerto a pointed.isPort()")
    if 'Component.translatable("linepipes.message.no_port")' not in pipe:
        pass
    if "openEnderScreen" not in wireless or "!pointed.isPort()" not in wireless:
        problems.append("WirelessPipeBlock.use no separa cuerpo (GUI Ender) de puerto")
    if "openEnderScreen" not in pipe:
        problems.append("PipeBlock sin openEnderScreen")
    check("v1.2.8-2 clic separado estatico: PipeBlock solo abre puerto con pointed.isPort(); WirelessPipeBlock abre Ender en el cuerpo",
          not problems, "; ".join(problems))


def open_dir(bot, p, face):
    return bot.cmd(f"OPEN {pos(p)} {face}")


def title(result):
    return json.dumps(result.get("title") or {})


def test_normal_pipe(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:chest")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:line_pipe")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install iron")
    time.sleep(0.25)
    bot_reset(rc, bot, x=3.5, z=0.5)
    # Cuerpo/cara sin puerto: no abre nada.
    body = open_dir(bot, (1, 100, 0), 0)
    bot.cmd("CLOSE")
    # Collar del puerto oeste: abre PortMenu.
    port = open_dir(bot, (1, 100, 0), 4)
    bot.cmd("CLOSE")
    ok = (not body.get("ok") and port.get("ok")
          and "container.linepipes.port" in title(port))
    check("Punto 3 tuberia normal: clic derecho en el cuerpo no abre GUI; clic derecho en el collar del puerto abre PortMenu",
          ok, f"body={body.get('ok')} port={port.get('ok')} title={title(port)}")


def test_ender_pipe(rc, bot, check):
    clean(rc)
    rc.cmd(f"setblock {pos((0, 100, 0))} minecraft:chest")
    rc.cmd(f"setblock {pos((1, 100, 0))} linepipes:wireless_line_pipe_t2")
    rc.cmd(f"linepipes arrow {pos((1, 100, 0))} west in")
    rc.cmd(f"linepipes port {pos((1, 100, 0))} west install iron")
    time.sleep(0.25)
    bot_reset(rc, bot, x=3.5, z=0.5)
    port = open_dir(bot, (1, 100, 0), 4)
    bot.cmd("CLOSE")
    body = open_dir(bot, (1, 100, 0), 0)
    win = bot.cmd("WINDOW")
    data = win.get("data") or {}
    bot.cmd("CLOSE")
    ok = (port.get("ok") and "container.linepipes.port" in title(port)
          and body.get("ok") and "linepipes.ender.gui.title" in title(body)
          and win.get("ok") and "0" in data and "1" in data)
    check("Punto 3 tuberia Ender: clic en el cuello del puerto abre PortMenu; clic en el cuerpo abre EnderMenu con datos de frecuencia/visibilidad",
          ok, f"port={port.get('ok')}/{title(port)} body={body.get('ok')}/{title(body)} win={win}")


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    test_static(check)
    if bot_available():
        rc = Rcon()
        bot = PortBot()
        try:
            test_normal_pipe(rc, bot, check)
            test_ender_pipe(rc, bot, check)
        finally:
            bot.close()
            clean(rc)
            rc.sock.close()
    else:
        check("Punto 3 bot", None, "OMITIDA: falta mineflayer")

    print("\n=== RESUMEN v1.2.8 clic separado ===")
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
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
