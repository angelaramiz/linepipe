"""Geometria compartida de las tuberias de liquidos con placas metalicas (H8-F9).

Cada grosor es una carcasa cerrada de seccion cuadrada centrada en el bloque:
1x 5.45..10.55, 2x 4.40..11.60, 4x 3.20..12.80, 8x 1.70..14.30 y 16x 0..16
(cubo completo). El nucleo es un cubo de esa seccion; cada brazo conectado
prolonga la misma seccion hasta la cara del bloque (sin tapas internas) y las
placas laterales se proyectan en UV sobre la cara completa del bloque para que
la union sea borde contra borde continua, sin alternar carcasas ni tramos
delgados. Las placas llevan borde perimetral oscuro, centro liso y remaches
claros en la textura 16x16; las bocas de punta son huecos oscuros con marco
grueso por canal (1/2/4/6/9). No hay vidrio, ventanas, canales visibles ni
sellos de slime.

Las tapas de punta (una plantilla por grosor, orientada al sur y rotada en el
cliente para las 6 caras) se activan en bloque aislado (norte/sur) o en la cara
opuesta al unico brazo conectado.
"""

SIDES = ("north", "south", "east", "west", "up", "down")
OPPOSITE = {"north": "south", "south": "north", "west": "east", "east": "west",
            "up": "down", "down": "up"}
NORMALS = {"down": (0, -1, 0), "up": (0, 1, 0), "north": (0, 0, -1),
           "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0)}

# Limites de la seccion cuadrada de cada grosor (pixeles de modelo 0..16).
SHELL = {
    "1x": (5.45, 10.55),
    "2x": (4.40, 11.60),
    "4x": (3.20, 12.80),
    "8x": (1.70, 14.30),
    "16x": (0.0, 16.0),
}
# Rejilla de canales (cols, rows) por grosor: 1, 2, 4, 6 y 9 canales.
GRIDS = {
    "1x": (1, 1),
    "2x": (2, 1),
    "4x": (2, 2),
    "8x": (3, 2),
    "16x": (3, 3),
}
THICKNESSES = ("1x", "2x", "4x", "8x", "16x")

# Profundidades de la tapa de punta (plantilla base orientada al sur, +Z).
TIP_OUT = 0.05
TIP_PLATE_BACK = 0.08
TIP_PLATE_FRONT = 0.04
TIP_MOUTH_BACK = 0.03

# Iconos: (cols, rows, lado_celda, hueco, borde, profundidad) por grosor.
ICON_SPECS = {
    "2x": (2, 1, 4, 1, 1, 3),
    "4x": (2, 2, 4, 1, 1, 3),
    "8x": (3, 2, 3, 1, 1, 3),
    "16x": (3, 3, 3, 1, 1, 3),
}


def r3(value):
    return round(value + 0.0, 3)


def layout(tag):
    """(cols, rows) de canales del grosor, o None si no existe."""
    return GRIDS.get(tag)


def shell_bounds(tag):
    return SHELL[tag]


def tag_for_grid(cols, rows):
    for tag, grid in GRIDS.items():
        if grid == (cols, rows):
            return tag
    raise ValueError(f"rejilla de liquidos desconocida: {cols}x{rows}")


def metrics(cols, rows):
    tag = tag_for_grid(cols, rows)
    lo, hi = SHELL[tag]
    return {
        "tag": tag, "cols": cols, "rows": rows,
        "x0": lo, "x1": hi, "y0": lo, "y1": hi,
        "z0": lo, "z1": hi, "bz0": lo, "bz1": hi,
        "wx": hi - lo, "hy": hi - lo, "wz": hi - lo,
    }


def face_bounds(face, m):
    if face in ("north", "south"):
        return (m["x0"], m["x1"]), (m["y0"], m["y1"])
    if face in ("west", "east"):
        return (m["z0"], m["z1"]), (m["y0"], m["y1"])
    return (m["x0"], m["x1"]), (m["z0"], m["z1"])


def grid_cells(tag):
    """Bocas (u0, u1, v0, v1) centradas en la seccion cuadrada del grosor."""
    lo, hi = SHELL[tag]
    cols, rows = GRIDS[tag]
    width = hi - lo
    scale = width / 16.0
    margin = max(0.5, 1.0 * scale)
    gap = max(0.4, 1.0 * scale)
    cell = min((width - 2.0 * margin - (cols - 1) * gap) / cols,
               (width - 2.0 * margin - (rows - 1) * gap) / rows)
    cell = max(0.8, cell)
    grid_w = cols * cell + (cols - 1) * gap
    grid_h = rows * cell + (rows - 1) * gap
    center = (lo + hi) / 2.0
    u_start = center - grid_w / 2.0
    v_start = center - grid_h / 2.0
    cells = []
    for row in range(rows):
        for col in range(cols):
            u0 = u_start + col * (cell + gap)
            v0 = v_start + row * (cell + gap)
            cells.append((r3(u0), r3(u0 + cell), r3(v0), r3(v0 + cell)))
    return cells


def core_box(tag):
    lo, hi = SHELL[tag]
    return (lo, lo, lo, hi, hi, hi)


def arm_box(tag, face):
    lo, hi = SHELL[tag]
    if face == "north":
        return (lo, lo, 0.0, hi, hi, lo)
    if face == "south":
        return (lo, lo, hi, hi, hi, 16.0)
    if face == "west":
        return (0.0, lo, lo, lo, hi, hi)
    if face == "east":
        return (hi, lo, lo, 16.0, hi, hi)
    if face == "down":
        return (lo, 0.0, lo, hi, lo, hi)
    return (lo, hi, lo, hi, 16.0, hi)  # up


def arm_faces(face):
    axis = ("x" if face in ("east", "west") else
            "y" if face in ("up", "down") else "z")
    if axis == "x":
        return ["north", "south", "up", "down"]
    if axis == "y":
        return ["north", "south", "east", "west"]
    return ["east", "west", "up", "down"]


def tip_geometry(tag):
    """Tapa de punta base orientada al sur: placa + una caja de boca por canal."""
    lo, hi = SHELL[tag]
    outer = 16.0 if hi >= 16.0 else hi + TIP_OUT
    plate = (lo, lo, outer - TIP_PLATE_BACK, hi, hi, outer - TIP_PLATE_FRONT)
    mouths = []
    for u0, u1, v0, v1 in grid_cells(tag):
        mouths.append((u0, v0, outer - TIP_MOUTH_BACK, u1, v1, outer))
    return plate, mouths


# Compatibilidad con generadores/tests historicos de acoples/layouts.
def tip_face_cells(face, cols, rows, m=None):
    return grid_cells(tag_for_grid(cols, rows))


def arm_body_box(face, cols, rows):
    return arm_box(tag_for_grid(cols, rows), face)


def arm_element_counts(face, cols, rows):
    return {"core": 1, "arm": 1, "tip_plate": 1, "tip_mouths": cols * rows}


# --- Iconos (rejilla frontal y proyeccion oblicua) ---------------------------

def icon_layout(tag):
    cols, rows, cell, gap, border, depth = ICON_SPECS[tag]
    fw = cols * cell + (cols - 1) * gap + 2 * border
    fh = rows * cell + (rows - 1) * gap + 2 * border
    total_w = fw + depth
    total_h = fh + depth
    ox = (16 - total_w) // 2
    oy = (16 - total_h) // 2
    x0 = ox
    y0 = oy + depth
    cells = []
    for r in range(rows):
        for c in range(cols):
            cells.append((x0 + border + c * (cell + gap),
                          y0 + border + r * (cell + gap), cell))
    return {
        "cols": cols, "rows": rows, "cell": cell, "gap": gap, "border": border,
        "depth": depth, "front": (x0, y0, fw, fh), "bbox": (ox, oy, total_w, total_h),
        "cells": cells,
    }


def icon_cells(tag):
    return icon_layout(tag)["cells"]


def icon_mask(tag):
    lay = icon_layout(tag)
    x0, y0, fw, fh = lay["front"]
    depth = lay["depth"]
    mask = set()
    for yy in range(y0, y0 + fh):
        for xx in range(x0, x0 + fw):
            mask.add((xx, yy))
    for k in range(1, depth + 1):
        yy = y0 - k
        for xx in range(x0 + k, x0 + fw + k):
            mask.add((xx, yy))
    for k in range(1, depth + 1):
        xx = x0 + fw - 1 + k
        for yy in range(y0 - k, y0 + fh - k):
            mask.add((xx, yy))
    return mask
