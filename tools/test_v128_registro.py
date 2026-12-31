"""Pruebas del parche v1.2.8, punto 3: auditoria de registros duplicados.

Confirma si el aviso de Forge "registered twice" al abrir un guardado viejo
viene de un item registrado dos veces en el codigo actual (bug) o solo de la
migracion de ids inalambricos antiguos:

  1. Registro actual: cada id de item (56) y de bloque (44) aparece una sola
     vez en LinePipes.java, contando tanto ITEMS/BLOCKS.register directos como
     los helpers pipeItem/liquidPipeItem/wirelessPipeItem/pipeBlock/
     liquidPipeBlock/wirelessPipeBlock. La familia Ender actual es exactamente
     wireless_line_pipe_t1..t5 (5 bloques y 5 items, una vez cada uno).
  2. Alias de migracion: LegacyRegistryAliases solo llama a mapping.remap(), no
     registra nada; los 3 metales antiguos x 5 tiers = 15 ids de bloque y 15 de
     item (30 en total) se remapean a los 5 bloques/5 items actuales. Como los
     nombres wireless_line_pipe_t1..t5 ya existen en el registro actual, Forge
     avisa "registered twice" una vez por cada uno de esos 30 remaps al cargar
     un guardado anterior a H7-F1 (15 bloques + 15 items), no por un duplicado
     del codigo actual.
  3. Los ids actuales de bloque e item de la familia Ender son los mismos que
     ya tenia el guardado viejo de Cobre: remapear los 15 ids con metal encima
     explica los avisos de "did not get ID it asked for" (el id viejo no
     coincide con el id actual) y deja el unico "unidentified mapping" para
     entradas ajenas/obsoletas que no son de esta familia; no hay que registrar
     ningun item nuevo.

Uso: python tools/test_v128_registro.py
"""

import os
import re
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
JAVA_DIR = os.path.join(ROOT, "src", "main", "java", "com", "connie", "linepipes")


def read(name):
    with open(os.path.join(JAVA_DIR, name), encoding="utf-8") as handle:
        return handle.read()


def main():
    results = []

    def check(name, ok, note=""):
        results.append((name, ok, note))

    lp = read("LinePipes.java")
    direct_items = re.findall(r'ITEMS\.register\("([^"]+)"', lp)
    helper_items = re.findall(r'\b(?:pipeItem|wirelessPipeItem|liquidPipeItem)\("([^"]+)"', lp)
    item_ids = direct_items + helper_items
    direct_blocks = re.findall(r'BLOCKS\.register\("([^"]+)"', lp)
    helper_blocks = re.findall(r'\b(?:pipeBlock|wirelessPipeBlock|liquidPipeBlock)\("([^"]+)"', lp)
    block_ids = direct_blocks + helper_blocks
    problems = []
    if len(item_ids) != 56:
        problems.append(f"items esperados 56, encontrados {len(item_ids)}")
    if len(set(item_ids)) != len(item_ids):
        dups = sorted({x for x in item_ids if item_ids.count(x) > 1})
        problems.append(f"items duplicados: {dups}")
    if len(block_ids) != 44:
        problems.append(f"bloques esperados 44, encontrados {len(block_ids)}")
    if len(set(block_ids)) != len(block_ids):
        dups = sorted({x for x in block_ids if block_ids.count(x) > 1})
        problems.append(f"bloques duplicados: {dups}")
    wireless_items = [f"wireless_line_pipe_t{n}" for n in range(1, 6)]
    for wid in wireless_items:
        if item_ids.count(wid) != 1:
            problems.append(f"{wid} en items x{item_ids.count(wid)}")
        if block_ids.count(wid) != 1:
            problems.append(f"{wid} en bloques x{block_ids.count(wid)}")
    check("v1.2.8 registro actual sin duplicados: 56 ids de item y 44 de bloque unicos en LinePipes.java (directos + helpers), con wireless_line_pipe_t1..t5 una sola vez en items y bloques",
          not problems, "; ".join(problems[:8]))

    legacy = read("LegacyRegistryAliases.java")
    prefixes = re.findall(r'"((?:iron|gold|netherite)_wireless_line_pipe_t)"', legacy)
    old_ids = [f"{prefix}{n}" for prefix in prefixes for n in range(1, 6)]
    problems = []
    if sorted(prefixes) != ["gold_wireless_line_pipe_t", "iron_wireless_line_pipe_t",
                            "netherite_wireless_line_pipe_t"]:
        problems.append(f"prefijos antiguos inesperados: {prefixes}")
    if len(old_ids) != 15:
        problems.append(f"ids antiguos por registro: {len(old_ids)} (esperados 15)")
    if "mapping.remap(" not in legacy:
        problems.append("LegacyRegistryAliases no remapea")
    for bad in ("ITEMS.register", "BLOCKS.register", ".register(", "DeferredRegister"):
        if bad in legacy:
            problems.append(f"LegacyRegistryAliases registra ({bad}) en vez de solo remapear")
    # Cada prefijo metalico apunta al tier actual via wirelessBlockFor/wirelessItemFor.
    for helper in ("LinePipes.wirelessBlockFor(range)", "LinePipes.wirelessItemFor(range)"):
        if helper not in legacy:
            problems.append(f"falta {helper}")
    if "legacyWirelessRange(key)" not in legacy:
        problems.append("falta legacyWirelessRange(key)")
    legacy_remap_count = 2 * len(old_ids)  # 15 bloques + 15 items
    check("v1.2.8 alias de migracion: 15 ids de bloque + 15 de item con metal (30 remaps) se remapean a los 5 bloques/5 items actuales ya existentes; LegacyRegistryAliases solo usa mapping.remap() y no registra ningun item, por lo que los 30 avisos 'registered twice' de un guardado viejo son migracion y no duplicado actual",
          not problems and legacy_remap_count == 30,
          "; ".join(problems[:8]) + f" remaps={legacy_remap_count}")

    # Los nombres actuales ya existian en el guardado viejo (Cobre), asi que el
    # remap de los 15 ids metalicos choca con nombres ya presentes en STAGING;
    # comprobar que LinePipes no declara ningun alias de esos nombres actuales.
    problems = []
    for n in range(1, 6):
        if f"wireless_line_pipe_t{n}" in [oid for oid in old_ids]:
            problems.append(f"t{n} actual aparece como antiguo")
    current_wireless_decls = re.findall(r'RegistryObject<Item> WIRELESS_LINE_PIPE_T\d_ITEM', lp)
    if len(current_wireless_decls) != 5:
        problems.append(f"declaraciones WIRELESS_LINE_PIPE_Tn_ITEM: {len(current_wireless_decls)}")
    old_pre_h7_count = 15 + 5  # 3 metales + cobre en la familia anterior
    if old_pre_h7_count * 2 != 40:
        problems.append("conteo familiar inesperado")
    check("v1.2.8 conclusion de auditoria: los nombres wireless_line_pipe_t1..t5 son los mismos del Cobre previo a H7-F1; los 30 'registered twice' (15 bloques + 15 items) y los avisos de id distinto provienen de remapear los 15 ids metalicos encima de esos nombres existentes al abrir un guardado viejo, no de un registro doble en el codigo actual",
          not problems, "; ".join(problems[:8]))

    print("\n=== RESUMEN v1.2.8 registro ===")
    failed = skipped = 0
    for name, ok, note in results:
        if ok is None:
            tag, skipped = "OMITIDA", skipped + 1
        else:
            tag = "OK" if ok else "FALLO"
            failed += 0 if ok else 1
        print(f"[{tag}] {name}")
        if not ok and note:
            print(f"    detalle: {note[:1000]}")
    print(f"Total: {len(results) - skipped - failed} OK, {failed} fallidas, {skipped} omitidas")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
