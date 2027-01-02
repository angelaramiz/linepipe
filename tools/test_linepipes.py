"""Prueba automatica de LinePipes en el servidor Forge de prueba.

Uso: python tools\\test_linepipes.py
Requiere el servidor encendido con RCON en 127.0.0.1:25575 y password prueba123.
"""

import os
import re
import socket
import struct
import sys
import time

HOST = "127.0.0.1"
PORT = int(os.environ.get("LINEPIPES_RCON_PORT", "25575"))
PASSWORD = "prueba123"


class Rcon:
    def __init__(self):
        deadline = time.time() + 120
        while True:
            try:
                self.sock = socket.create_connection((HOST, PORT), timeout=20)
                break
            except OSError:
                if time.time() > deadline:
                    raise SystemExit("RCON no responde: enciende el servidor primero")
                time.sleep(2)
        self.sock.sendall(self._pack(1, 3, PASSWORD))
        _, _, auth = self._read()
        if "failed" in auth.lower():
            raise SystemExit("RCON: autenticacion fallida")
        self.next_id = 2

    @staticmethod
    def _pack(req_id, kind, body):
        payload = struct.pack("<ii", req_id, kind) + body.encode("utf-8") + b"\x00\x00"
        return struct.pack("<i", len(payload)) + payload

    def _read(self):
        raw_len = self.sock.recv(4)
        if len(raw_len) < 4:
            raise ConnectionError("conexion cerrada")
        length = struct.unpack("<i", raw_len)[0]
        data = b""
        while len(data) < length:
            chunk = self.sock.recv(length - len(data))
            if not chunk:
                raise ConnectionError("conexion cortada")
            data += chunk
        req_id, kind = struct.unpack("<ii", data[:8])
        return req_id, kind, data[8:-2].decode("utf-8", errors="replace")

    def cmd(self, command):
        self.sock.sendall(self._pack(self.next_id, 2, command))
        _, _, body = self._read()
        self.next_id += 1
        return body.strip()


def count_items(rc, pos):
    """Devuelve {item: cantidad} de un cofre."""
    body = rc.cmd(f"data get block {pos[0]} {pos[1]} {pos[2]} Items")
    counts = {}
    for match in re.finditer(r'id:\s*"([^"]+)"[^}]*?Count:\s*(\d+)b', body):
        counts[match.group(1)] = counts.get(match.group(1), 0) + int(match.group(2))
    return counts


def reset(rc):
    rc.cmd("forceload add -2 -2 8 8")
    for _ in range(2):
        rc.cmd("fill -2 99 -2 8 101 4 minecraft:air")
        time.sleep(0.12)
    rc.cmd("setblock 0 100 0 minecraft:chest")
    rc.cmd("setblock 2 100 1 minecraft:chest")
    rc.cmd("setblock 3 100 1 minecraft:chest")
    rc.cmd("setblock 1 100 0 linepipes:line_pipe")
    rc.cmd("setblock 2 100 0 linepipes:line_pipe")
    rc.cmd("setblock 3 100 0 linepipes:line_pipe")
    # Flechas en sentido este: cada brazo oeste apunta hacia dentro de su union
    # y cada brazo este sigue hacia fuera, asi la linea lleva de la fuente a A/B.
    for x in (1, 2, 3):
        rc.cmd(f"linepipes arrow {x} 100 0 west in")
    # Puertos instalados en las caras que tocan los cofres (sin puerto no hay flujo).
    rc.cmd("linepipes port 1 100 0 west install")
    rc.cmd("linepipes port 2 100 0 south install")
    rc.cmd("linepipes port 3 100 0 south install")
    time.sleep(0.3)


def fill(rc, pos, item, amount, slots, start=0):
    for index in range(start, start + slots):
        chunk = min(64, amount)
        if chunk <= 0:
            break
        rc.cmd(f"item replace block {pos[0]} {pos[1]} {pos[2]} container.{index} with {item} {chunk}")
        amount -= chunk


def run_cycles(rc, times=90):
    total = 0
    for _ in range(times):
        body = rc.cmd("linepipes run 1 100 0")
        match = re.search(r"(\d+) items", body)
        if match:
            total += int(match.group(1))
        time.sleep(0.05)
    return total


def show(title, rc, positions):
    print(f"\n{title}")
    for name, pos in positions.items():
        print(f"  {name}: {count_items(rc, pos)}")


def main():
    rc = Rcon()
    results = []

    # --- Prueba 1: secuencia, se llena la estacion cercana primero
    reset(rc)
    rc.cmd("linepipes mode 1 100 0 west pull")
    rc.cmd("linepipes mode 2 100 0 south push")
    rc.cmd("linepipes mode 3 100 0 south push")
    rc.cmd("linepipes order 2 100 0 south 0")
    rc.cmd("linepipes order 3 100 0 south 1")
    rc.cmd("linepipes filter 2 100 0 south clear")
    rc.cmd("linepipes filter 3 100 0 south clear")
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 64, 1)
    moved = run_cycles(rc)
    a = count_items(rc, (2, 100, 1))
    b = count_items(rc, (3, 100, 1))
    show("Prueba 1: secuencia de estaciones", rc, {"fuente": (0, 100, 0),
                                                  "estacion A": (2, 100, 1),
                                                  "estacion B": (3, 100, 1)})
    ok = a.get("minecraft:iron_ingot", 0) == 64 and b.get("minecraft:iron_ingot", 0) == 0
    results.append(("Secuencia: A se llena antes que B", ok, f"movidos {moved}"))

    # --- Prueba 2: filtros por estacion
    reset(rc)
    rc.cmd("linepipes mode 1 100 0 west pull")
    rc.cmd("linepipes mode 2 100 0 south push")
    rc.cmd("linepipes mode 3 100 0 south push")
    rc.cmd("linepipes filter 2 100 0 south clear")
    rc.cmd("linepipes filter 3 100 0 south clear")
    rc.cmd("linepipes filter 2 100 0 south add minecraft:copper_ingot")
    fill(rc, (0, 100, 0), "minecraft:copper_ingot", 32, 1, 0)
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 32, 1, 1)
    run_cycles(rc)
    a = count_items(rc, (2, 100, 1))
    b = count_items(rc, (3, 100, 1))
    show("Prueba 2: filtro de cobre en A", rc, {"fuente": (0, 100, 0),
                                                "estacion A": (2, 100, 1),
                                                "estacion B": (3, 100, 1)})
    ok = (a.get("minecraft:copper_ingot", 0) == 32
          and a.get("minecraft:iron_ingot", 0) == 0
          and b.get("minecraft:iron_ingot", 0) == 32)
    results.append(("Filtro: cobre a A, hierro a B", ok, ""))

    # --- Prueba 3: backpressure, estaciones llenas
    reset(rc)
    rc.cmd("linepipes mode 1 100 0 west pull")
    rc.cmd("linepipes mode 2 100 0 south push")
    rc.cmd("linepipes mode 3 100 0 south push")
    fill(rc, (2, 100, 1), "minecraft:cobblestone", 64 * 27, 27)
    fill(rc, (3, 100, 1), "minecraft:cobblestone", 64 * 27, 27)
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 64, 1)
    moved = run_cycles(rc, 10)
    source = count_items(rc, (0, 100, 0))
    show("Prueba 3: sin espacio no se saca nada", rc, {"fuente": (0, 100, 0)})
    results.append(("Backpressure: fuente intacta", source.get("minecraft:iron_ingot", 0) == 64,
                    f"movidos {moved}"))

    # --- Prueba 4: prioridad gana a la distancia
    reset(rc)
    rc.cmd("linepipes mode 1 100 0 west pull")
    rc.cmd("linepipes mode 2 100 0 south push")
    rc.cmd("linepipes mode 3 100 0 south push")
    rc.cmd("linepipes filter 2 100 0 south clear")
    rc.cmd("linepipes filter 3 100 0 south clear")
    rc.cmd("linepipes priority 3 100 0 south 5")
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 32, 1)
    run_cycles(rc)
    a = count_items(rc, (2, 100, 1))
    b = count_items(rc, (3, 100, 1))
    show("Prueba 4: prioridad 5 en B", rc, {"estacion A": (2, 100, 1),
                                            "estacion B": (3, 100, 1)})
    ok = b.get("minecraft:iron_ingot", 0) == 32 and a.get("minecraft:iron_ingot", 0) == 0
    results.append(("Prioridad: B gana a A", ok, ""))

    # --- Prueba 5: filtro por etiqueta
    reset(rc)
    rc.cmd("linepipes mode 1 100 0 west pull")
    rc.cmd("linepipes mode 2 100 0 south push")
    rc.cmd("linepipes mode 3 100 0 south push")
    rc.cmd("linepipes filter 2 100 0 south clear")
    rc.cmd("linepipes filter 3 100 0 south clear")
    rc.cmd("linepipes filter 2 100 0 south add #forge:ingots")
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 16, 1)
    run_cycles(rc)
    a = count_items(rc, (2, 100, 1))
    show("Prueba 5: etiqueta #forge:ingots", rc, {"estacion A": (2, 100, 1)})
    results.append(("Etiqueta: hierro aceptado por #forge:ingots",
                    a.get("minecraft:iron_ingot", 0) == 16, ""))

    # --- Prueba 6: una estacion llena deriva a la siguiente
    reset(rc)
    rc.cmd("linepipes mode 1 100 0 west pull")
    rc.cmd("linepipes mode 2 100 0 south push")
    rc.cmd("linepipes mode 3 100 0 south push")
    rc.cmd("linepipes filter 2 100 0 south clear")
    rc.cmd("linepipes filter 3 100 0 south clear")
    fill(rc, (2, 100, 1), "minecraft:cobblestone", 64 * 27, 27)
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 48, 1)
    run_cycles(rc)
    b = count_items(rc, (3, 100, 1))
    show("Prueba 6: A llena, B recibe", rc, {"estacion A": (2, 100, 1),
                                              "estacion B": (3, 100, 1)})
    results.append(("Overflow: A llena, B recibe 48", b.get("minecraft:iron_ingot", 0) == 48, ""))

    # --- Prueba 7: info de la red
    body = rc.cmd("linepipes info 1 100 0")
    print("\nPrueba 7: info de la red")
    print(body)
    results.append(("Info responde", "Red de" in body, ""))

    # --- Prueba 8: sin tocar modos, auto usa las flechas: fuente IN, salidas OUT
    reset(rc)
    fill(rc, (0, 100, 0), "minecraft:iron_ingot", 64, 1)
    run_cycles(rc, 90)
    source = count_items(rc, (0, 100, 0))
    a = count_items(rc, (2, 100, 1))
    show("Prueba 8: modos auto por defecto", rc, {"fuente": (0, 100, 0),
                                                  "estacion A": (2, 100, 1),
                                                  "estacion B": (3, 100, 1)})
    got = a.get("minecraft:iron_ingot", 0)
    other = count_items(rc, (3, 100, 1)).get("minecraft:iron_ingot", 0)
    left = source.get("minecraft:iron_ingot", 0)
    ok = got + other > 0 and (left + got + other) == 64 and left < 64
    results.append(("Auto: reparte de la fuente llena a las vacias", ok,
                    f"fuente {left}, A {got}, B {other}"))

    print("\n=== RESUMEN ===")
    failed = 0
    for name, ok, note in results:
        print(f"[{'OK' if ok else 'FALLO'}] {name} {note}")
        failed += 0 if ok else 1
    rc.cmd("forceload remove -2 -2 8 8")
    rc.sock.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
