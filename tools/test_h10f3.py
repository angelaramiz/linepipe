"""H10-F3 (H9-F3): redstone y cables de senal entre compuertas Netherite.

Cubre:
- Estatico: SignalCableBlock/Item registrados, SignalCables con BFS iterativo,
  conjunto de visitados y tope de nodos (ciclos no bloquean), condicion
  CABLE_SIGNAL solo permitida en Netherita, recursos 16x16/modelo/receta/loot/
  idiomas y check_models.py en verde.
- Comportamiento: una compuerta Netherite se activa con redstone y emite
  redstone (lampara vanilla); los cables llevan la senal de una compuerta a
  otra; romper un cable del medio corta la senal y volver a ponerlo la
  restaura; un ciclo de cables y compuertas con realimentacion no bloquea el
  servidor y responde rapido; retirar los cables apaga el ciclo.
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
from test_linepipes import Rcon
from test_v050 import clean, pos

JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "linepipes")
DATA = os.path.join(ROOT, "src", "main", "resources", "data", "linepipes")
LANG_DIR = os.path.join(ASSETS, "lang")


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


def wait_for(fn, timeout=3.0, step=0.08):
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return True
        time.sleep(step)
    return fn()


def static_checks(check):
    problems = []
    block = read("SignalCableBlock.java")
    for needle in ("onPlace", "onRemove", "neighborChanged", "SignalCables.onCableChanged"):
        if needle not in block:
            problems.append(f"SignalCableBlock sin {needle}")
    impl = read("SignalCablesImpl.java")
    for needle in ("MAX_CABLE_NODES = 4096", "ArrayDeque<BlockPos>", "Set<BlockPos> seen",
                   "while (!queue.isEmpty() && seen.size() < MAX_CABLE_NODES)",
                   "if (!seen.add(cable))", "outgoingSignal", "supportsCables()"):
        if needle not in impl:
            problems.append(f"SignalCablesImpl sin {needle}")
    engine = read("GateEngine.java")
    if "case CABLE_SIGNAL" not in engine or "SignalCables.receivesSignal" not in engine:
        problems.append("GateEngine sin condicion CABLE_SIGNAL")
    command = read("LinePipesCommand.java")
    if "type == GateCondition.Type.CABLE_SIGNAL" not in command:
        problems.append("comando no limita CABLE_SIGNAL a Netherita")
    pip = read("LinePipes.java")
    for needle in ('"signal_cable"', "SIGNAL_CABLE_ITEM", "SignalCableBlock"):
        if needle not in pip:
            problems.append(f"LinePipes sin {needle}")
    # check_models en verde
    result = subprocess.run([sys.executable, os.path.join(TOOLS, "check_models.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=180)
    if result.returncode != 0 or "OK:" not in (result.stdout or ""):
        problems.append("check_models fallo: " + (result.stdout or result.stderr)[-160:])
    check("H10-F3 estatico: cable registrado, BFS acotado con visitados, CABLE_SIGNAL solo Netherita y check_models OK",
          not problems, "; ".join(problems[:8]))

    asset_problems = []
    png_path = os.path.join(ASSETS, "textures", "block", "signal_cable.png")
    if not os.path.isfile(png_path):
        asset_problems.append("falta textura signal_cable.png")
    else:
        try:
            w, h, _ = decode_png(png_path)
            if (w, h) != (16, 16):
                asset_problems.append(f"signal_cable.png mide {w}x{h}")
        except Exception as exc:
            asset_problems.append(f"signal_cable.png invalido: {exc}")
    model = os.path.join(ASSETS, "models", "h10", "signal_cable.json")
    if not os.path.isfile(model) or len(json.load(open(model, encoding="utf-8")).get("elements", [])) != 7:
        asset_problems.append("modelo h10/signal_cable.json ausente o sin 7 elementos")
    state = os.path.join(ASSETS, "blockstates", "signal_cable.json")
    if not os.path.isfile(state):
        asset_problems.append("falta blockstate signal_cable")
    item_model = os.path.join(ASSETS, "models", "item", "signal_cable.json")
    if not os.path.isfile(item_model):
        asset_problems.append("falta modelo item signal_cable")
    recipe = os.path.join(DATA, "recipes", "signal_cable.json")
    if not os.path.isfile(recipe) or json.load(open(recipe, encoding="utf-8")).get("result", {}).get("item") != "linepipes:signal_cable":
        asset_problems.append("receta signal_cable ausente o inesperada")
    loot = os.path.join(DATA, "loot_tables", "blocks", "signal_cable.json")
    if not os.path.isfile(loot):
        asset_problems.append("falta loot table signal_cable")
    langs = {name: json.load(open(os.path.join(LANG_DIR, name + ".json"), encoding="utf-8"))
             for name in ("en_us", "es_es", "es_mx")}
    for key in ("block.linepipes.signal_cable", "item.linepipes.signal_cable", "linepipes.tooltip.signal_cable"):
        for lang_name, data in langs.items():
            if not data.get(key):
                asset_problems.append(f"{lang_name} sin {key}")
    if langs["es_es"].get("block.linepipes.signal_cable") == langs["en_us"].get("block.linepipes.signal_cable"):
        asset_problems.append("signal_cable sin traducir en es_es")
    check("H10-F3 recursos: textura 16x16, modelo de 7 elementos, blockstate, item model, receta, loot y traducciones",
          not asset_problems, "; ".join(asset_problems[:8]))


def test_cable_signal_and_cut(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 24 104 24 minecraft:air")
    a, b = (10, 100, 10), (14, 100, 10)
    lever = (10, 101, 10)
    lamp = (14, 101, 10)
    rc.cmd(f"setblock {pos(a)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(b)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(lever)} minecraft:lever[face=floor,facing=north,powered=true]")
    rc.cmd(f"setblock {pos(lamp)} minecraft:redstone_lamp")
    time.sleep(0.15)
    rc.cmd(f"linepipes gate {pos(a)} north install netherite")
    rc.cmd(f"linepipes gate {pos(a)} north condition 0 redstone_in 1")
    rc.cmd(f"linepipes gate {pos(a)} north action emit_redstone 15")
    rc.cmd(f"linepipes gate {pos(b)} north install netherite")
    rc.cmd(f"linepipes gate {pos(b)} north condition 0 cable_signal 1")
    rc.cmd(f"linepipes gate {pos(b)} north action emit_redstone 9")
    time.sleep(0.3)
    a_on = gate_bool(rc, a, "north", "Active") and gate_int(rc, a, "north", "Output") == 15
    b_off = not gate_bool(rc, b, "north", "Active") and gate_int(rc, b, "north", "Output") == 0
    # Three cables between A and B.
    for x in (11, 12, 13):
        rc.cmd(f"setblock {x} 100 10 linepipes:signal_cable")
    time.sleep(0.4)
    b_on = gate_bool(rc, b, "north", "Active") and gate_int(rc, b, "north", "Output") == 9
    lamp_reply = rc.cmd("execute if block 14 101 10 minecraft:redstone_lamp[lit=true]")
    lamp_lit = "passed" in lamp_reply.lower() and "failed" not in lamp_reply.lower()
    # Break the middle cable: signal must be cut.
    rc.cmd("setblock 12 100 10 minecraft:air")
    time.sleep(0.4)
    cut = not gate_bool(rc, b, "north", "Active") and gate_int(rc, b, "north", "Output") == 0
    lamp_off_reply = rc.cmd("execute if block 14 101 10 minecraft:redstone_lamp[lit=false]")
    lamp_off = "passed" in lamp_off_reply.lower() and "failed" not in lamp_off_reply.lower()
    # Restore cable: signal returns.
    rc.cmd("setblock 12 100 10 linepipes:signal_cable")
    time.sleep(0.4)
    restored = gate_bool(rc, b, "north", "Active") and gate_int(rc, b, "north", "Output") == 9
    check("H10-F3 cables llevan la senal de una compuerta Netherite a otra, emitir enciende lampara y cortar el cable corta la senal",
          a_on and b_off and b_on and lamp_lit and cut and lamp_off and restored,
          f"a={a_on} boff={b_off} bon={b_on} lit={lamp_lit} cut={cut} lampoff={lamp_off} restored={restored}")

    # Desactivar redstone de A apaga B y la lampara.
    rc.cmd(f"setblock {pos(lever)} minecraft:lever[face=floor,facing=north,powered=false]")
    time.sleep(0.4)
    off_chain = (not gate_bool(rc, a, "north", "Active")
                 and gate_int(rc, a, "north", "Output") == 0
                 and not gate_bool(rc, b, "north", "Active"))
    check("H10-F3 apagar la entrada de redstone de la compuerta emisora apaga la cadena por cable",
          off_chain, f"off_chain={off_chain}")

    # CABLE_SIGNAL rechazado en tiers menores.
    rc.cmd(f"linepipes gate {pos(a)} south install copper")
    reply = rc.cmd(f"linepipes gate {pos(a)} south condition 0 cable_signal 1")
    nbt = rc.cmd(f"data get block {pos(a)} Gates.south.Conditions")
    rejected = ("cable_signal" not in nbt) and ("invalida" in reply.lower() or "invalid" in reply.lower())
    check("H10-F3 la condicion cable_signal solo se acepta en compuertas Netherite",
          rejected, f"reply={reply[:120]} nbt={nbt[:120]}")


def test_cable_cycle_nonblocking(rc, check):
    clean(rc)
    rc.cmd("forceload add 0 0 32 32")
    rc.cmd("fill 0 99 0 24 104 24 minecraft:air")
    a, b, c = (10, 100, 10), (14, 100, 10), (12, 100, 12)
    rc.cmd(f"setblock {pos(a)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(b)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos(c)} linepipes:line_pipe")
    rc.cmd(f"setblock {pos((12, 101, 12))} minecraft:lever[face=floor,facing=north,powered=true]")
    time.sleep(0.15)
    rc.cmd(f"linepipes gate {pos(a)} north install netherite")
    rc.cmd(f"linepipes gate {pos(a)} north condition 0 cable_signal 1")
    rc.cmd(f"linepipes gate {pos(a)} north action emit_redstone 15")
    rc.cmd(f"linepipes gate {pos(b)} north install netherite")
    rc.cmd(f"linepipes gate {pos(b)} north condition 0 cable_signal 1")
    rc.cmd(f"linepipes gate {pos(b)} north action emit_redstone 15")
    rc.cmd(f"linepipes gate {pos(c)} north install netherite")
    rc.cmd(f"linepipes gate {pos(c)} north condition 0 redstone_in 1")
    rc.cmd(f"linepipes gate {pos(c)} north action emit_redstone 15")
    # Two parallel cable paths + vertical links form a closed loop with the three pipes.
    cables = [(11, 100, 10), (12, 100, 10), (13, 100, 10),
              (11, 100, 11), (12, 100, 11), (13, 100, 11)]
    for x, y, z in cables:
        rc.cmd(f"setblock {x} {y} {z} linepipes:signal_cable")
    time.sleep(0.4)
    t0 = time.time()
    outputs = []
    for _ in range(12):
        outputs.append((gate_int(rc, a, "north", "Output"), gate_int(rc, b, "north", "Output"),
                        gate_int(rc, c, "north", "Output")))
    elapsed = time.time() - t0
    active_cycle = all(o == (15, 15, 15) for o in outputs)
    # Break both middle loop cables: A/B lose both C and each other, turn off.
    rc.cmd("setblock 12 100 10 minecraft:air")
    rc.cmd("setblock 12 100 11 minecraft:air")
    time.sleep(0.5)
    cycle_cut = (not gate_bool(rc, a, "north", "Active")
                 and not gate_bool(rc, b, "north", "Active")
                 and gate_bool(rc, c, "north", "Active"))
    check("H10-F3 ciclo de cables/compuertas con realimentacion no bloquea el servidor (12 consultas < 4 s) y al cortar el cable se apaga",
          active_cycle and elapsed < 4.0 and cycle_cut,
          f"outputs={outputs[:2]} elapsed={elapsed:.2f}s cycle_cut={cycle_cut}")


def main():
    rc = Rcon()
    results = []

    def check(name, ok, note=""):
        results.append((name, bool(ok)))
        print(("[OK] " if ok else "[FALLO] ") + name + (f" :: {note}" if (note and not ok) else ""), flush=True)

    static_checks(check)
    test_cable_signal_and_cut(rc, check)
    test_cable_cycle_nonblocking(rc, check)
    ok = sum(1 for _, passed in results if passed)
    print(f"Total: {ok}/{len(results)} comprobaciones OK, {len(results) - ok} fallidas")
    rc.cmd("forceload remove 0 0 32 32")
    rc.sock.close()
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
