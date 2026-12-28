"""Geometria compartida de los haces de tubos de las tuberias de liquidos.

Cada grosor de liquido (2x..16x) es un haz de N tubos individuales (1, 2, 4, 6
o 9) de tamano constante: TUBE px de ancho, separados por GAP px de aire. El
nucleo es una jaula con ventanas de vidrio por celda (una por tubo en cada
cara) y una rejilla de marco metalico; los brazos son haces de N tubos
paralelos con su vidrio, tapa, marco en las 4 esquinas y collar cerca de la
punta, mas 8 elementos de marco por tubo. El 1x conserva la geometria legada
del tubo unico actual.

Uso: importado por gen_liquid.py, check_models.py y test_h6f1.py.
"""

SIDES = ("north", "south", "east", "west", "up", "down")

TUBE = 4.2
GAP = 1.0
PITCH = TUBE + GAP
FRAME = 0.78
GLASS_INSET = 0.45
RIB_OVERLAP = 0.25
COLLAR_BULGE = 0.08

# Disposicion (columnas x filas) del haz de cada grosor; 1x es legado.
BUNDLES = {
    "2x": (2, 1),
    "4x": (2, 2),
    "8x": (3, 2),
    "16x": (3, 3),
}

# Ajustes minimos por cara para que las caras de caras distintas del nucleo
# nunca queden coplanares (sin z-fighting): margen del grid u, margen del grid
# v, profundidad inicial d y relleno del panel de vidrio.
CORE_FACE = {
    "north": {"mu": 0.0, "mv": 0.0, "d0": 0.0, "pad": 0.06},
    "south": {"mu": 0.0, "mv": 0.0, "d0": 0.0, "pad": 0.06},
    "west": {"mu": 0.023, "mv": 0.012, "d0": 0.031, "pad": 0.10},
    "east": {"mu": 0.023, "mv": 0.012, "d0": 0.031, "pad": 0.10},
    "down": {"mu": 0.008, "mv": 0.007, "d0": 0.053, "pad": 0.14},
    "up": {"mu": 0.008, "mv": 0.007, "d0": 0.053, "pad": 0.14},
}

# Perfiles de profundidad (desde la cara exterior hacia dentro) en px.
DEPTH_V = (0.0, 0.68)
DEPTH_H = (0.04, 0.64)
DEPTH_GLASS = (0.35, 0.60)
DEPTH_PLATE = (0.0, 0.62)
PLATE_INSET = 0.011
PLATE_SEAM = 0.005
H_BORDER_INSET = 0.03
H_END_INSET = 0.30

# Iconos: (cols, rows, ancho_celda, alto_celda, hueco)
ICON_SPECS = {
    "2x": (2, 1, 6, 6, 2),
    "4x": (2, 2, 6, 6, 2),
    "8x": (3, 2, 4, 4, 1),
    "16x": (3, 3, 4, 4, 1),
}


def r3(value):
    return round(value + 0.0, 3)


def layout(tag):
    return BUNDLES.get(tag)


def metrics(cols, rows):
    wx = cols * TUBE + (cols - 1) * GAP
    hy = rows * TUBE + (rows - 1) * GAP
    wz = wx
    return {
        "cols": cols,
        "rows": rows,
        "wx": wx,
        "hy": hy,
        "wz": wz,
        "x0": 8.0 - wx / 2.0,
        "x1": 8.0 + wx / 2.0,
        "y0": 8.0 - hy / 2.0,
        "y1": 8.0 + hy / 2.0,
        "z0": 8.0 - wz / 2.0,
        "z1": 8.0 + wz / 2.0,
        "bz0": 8.0 - hy / 2.0,
        "bz1": 8.0 + hy / 2.0,
    }


def face_bounds(face, m):
    """Rango local (u, v) de la cara del nucleo."""
    if face in ("north", "south"):
        return (m["x0"], m["x1"]), (m["y0"], m["y1"])
    if face in ("west", "east"):
        return (m["z0"], m["z1"]), (m["y0"], m["y1"])
    return (m["x0"], m["x1"]), (m["z0"], m["z1"])


def _scale(raw, start, total, margin):
    if margin == 0.0:
        return raw
    # raw esta en coordenadas absolutas del eje local; start = inicio del tramo.
    return start + margin + (raw - start) * (total - 2.0 * margin) / total


def face_grid(face, m):
    """Devuelve (u_map, v_map) de la cara del nucleo y el tramo de banda v."""
    U0, U1 = face_bounds(face, m)[0]
    V0, V1 = face_bounds(face, m)[1]
    cfg = CORE_FACE[face]
    mu, mv = cfg["mu"], cfg["mv"]
    u_span = U1 - U0

    def u_map(raw):
        return _scale(raw, U0, u_span, mu)

    banded = face in ("up", "down") and m["rows"] < m["cols"]
    if banded:
        base, end = m["bz0"], m["bz1"]
        span = end - base
    else:
        base, end = V0, V1
        span = end - base

    def v_map(raw):
        return _scale(raw, base, span, mv)

    return u_map, v_map, base, end, banded


def core_cells(cols, rows):
    """Celdas (tubos) por cara en coordenadas locales SIN escalar.

    Devuelve dict face -> lista de (u0, u1, v0, v1) en el espacio base de la
    cara (x/y/z sin los margenes minimos de CORE_FACE).
    """
    m = metrics(cols, rows)
    result = {}
    for face in SIDES:
        U0, U1 = face_bounds(face, m)[0]
        if face in ("north", "south", "west", "east"):
            V0 = m["y0"]
        else:
            V0 = m["bz0"]
        cells = []
        for j in range(rows):
            for i in range(cols):
                cells.append((U0 + i * PITCH, U0 + i * PITCH + TUBE,
                              V0 + j * PITCH, V0 + j * PITCH + TUBE))
        result[face] = cells
    return result


def core_elements(cols, rows):
    """Especificacion de elementos del nucleo en coordenadas locales (u,v,d).

    Cada spec: {"kind": glass|vrib|hrib|plate, "face": cara,
                "u": (u0,u1), "v": (v0,v1), "d": (d0,d1)}.
    """
    m = metrics(cols, rows)
    specs = []
    for face in SIDES:
        cfg = CORE_FACE[face]
        U0, U1 = face_bounds(face, m)[0]
        V0, V1 = face_bounds(face, m)[1]
        u_map, v_map, base, end, banded = face_grid(face, m)
        d0 = cfg["d0"]
        pad = cfg["pad"]
        cell_us = [(U0 + i * PITCH, U0 + i * PITCH + TUBE) for i in range(cols)]
        cell_vs = [(base + j * PITCH, base + j * PITCH + TUBE) for j in range(rows)]

        # Bandas verticales (U): borde izquierdo, huecos, borde derecho.
        u_bands = [(U0, U0 + FRAME)]
        for k in range(1, cols):
            u_bands.append((cell_us[k - 1][1] - RIB_OVERLAP,
                            cell_us[k][0] + RIB_OVERLAP))
        u_bands.append((U1 - FRAME, U1))

        # Bandas horizontales (V): borde, huecos, borde.
        v_bands = [(base + H_BORDER_INSET, base + FRAME)]
        for k in range(1, rows):
            v_bands.append((cell_vs[k - 1][1] - RIB_OVERLAP,
                            cell_vs[k][0] + RIB_OVERLAP))
        v_bands.append((end - FRAME, end - H_BORDER_INSET))

        # 1) Paneles metalicos de las bandas delantera/trasera (solo U/D con filas<cols).
        if banded:
            plate_u = (u_map(U0), u_map(U1))
            v_a = v_map(base)
            v_b = v_map(end)
            specs.append({"kind": "plate", "face": face, "u": plate_u,
                          "v": (V0 + PLATE_INSET, v_a - PLATE_SEAM),
                          "d": (d0 + DEPTH_PLATE[0], d0 + DEPTH_PLATE[1])})
            specs.append({"kind": "plate", "face": face, "u": plate_u,
                          "v": (v_b + PLATE_SEAM, V1 - PLATE_INSET),
                          "d": (d0 + DEPTH_PLATE[0], d0 + DEPTH_PLATE[1])})

        # 2) Costillas verticales V: recorren toda la banda (o todo V si no hay bandas).
        for ub in u_bands:
            specs.append({"kind": "vrib", "face": face,
                          "u": (u_map(ub[0]), u_map(ub[1])),
                          "v": (v_map(base), v_map(end)),
                          "d": (d0 + DEPTH_V[0], d0 + DEPTH_V[1])})

        # 3) Costillas horizontales H: entre los bordes de las costillas V.
        for vb in v_bands:
            specs.append({"kind": "hrib", "face": face,
                          "u": (u_map(U0 + H_END_INSET), u_map(U1 - H_END_INSET)),
                          "v": (v_map(vb[0]), v_map(vb[1])),
                          "d": (d0 + DEPTH_H[0], d0 + DEPTH_H[1])})

        # 4) Ventanas de vidrio: una por celda/tubo.
        for cu in cell_us:
            for cv in cell_vs:
                specs.append({"kind": "glass", "face": face,
                              "u": (u_map(cu[0] + pad), u_map(cu[1] - pad)),
                              "v": (v_map(cv[0] + pad), v_map(cv[1] - pad)),
                              "d": (d0 + DEPTH_GLASS[0], d0 + DEPTH_GLASS[1])})
    return specs


def place_local(face, u, v, d, m):
    """Convierte un rango local (u, v, d) de una cara en (x0,y0,z0,x1,y1,z1)."""
    u0, u1 = min(u), max(u)
    v0, v1 = min(v), max(v)
    d0, d1 = min(d), max(d)
    if face == "north":
        return (u0, v0, m["z0"] + d0, u1, v1, m["z0"] + d1)
    if face == "south":
        return (u0, v0, m["z1"] - d1, u1, v1, m["z1"] - d0)
    if face == "west":
        return (m["x0"] + d0, v0, u0, m["x0"] + d1, v1, u1)
    if face == "east":
        return (m["x1"] - d1, v0, u0, m["x1"] - d0, v1, u1)
    if face == "down":
        return (u0, m["y0"] + d0, v0, u1, m["y0"] + d1, v1)
    # up
    return (u0, m["y1"] - d1, v0, u1, m["y1"] - d0, v1)


def arm_axis(face):
    """(indice de eje x=0,y=1,z=2, signo, ejes (u,v) locales)."""
    if face == "north":
        return 2, -1, (0, 1)
    if face == "south":
        return 2, 1, (0, 1)
    if face == "west":
        return 0, -1, (2, 1)
    if face == "east":
        return 0, 1, (2, 1)
    if face == "down":
        return 1, -1, (0, 2)
    return 1, 1, (0, 2)


def arm_cells(face, cols, rows):
    """Celdas (tubos) del brazo en el plano perpendicular, en coordenadas xyz."""
    m = metrics(cols, rows)
    axis, sign, (ua, va) = arm_axis(face)
    if face in ("north", "south"):
        u_start, v_start = m["x0"], m["y0"]
    elif face in ("west", "east"):
        u_start, v_start = m["z0"], m["y0"]
    else:
        u_start, v_start = m["x0"], m["bz0"]
    cells = []
    for j in range(rows):
        for i in range(cols):
            u0 = u_start + i * PITCH
            v0 = v_start + j * PITCH
            cells.append((u0, u0 + TUBE, v0, v0 + TUBE))
    return axis, sign, ua, va, cells


def arm_depth(face, cols, rows):
    """Distancia desde la cara del bloque al borde exterior del nucleo."""
    m = metrics(cols, rows)
    if face == "north":
        return m["z0"]
    if face == "south":
        return 16.0 - m["z1"]
    if face == "west":
        return m["x0"]
    if face == "east":
        return 16.0 - m["x1"]
    if face == "down":
        return m["y0"]
    return 16.0 - m["y1"]


def arm_frame_fractions(ce):
    """Proporciones (como el tubo 1x) de postes y collar a lo largo del brazo."""
    near = r3(ce * 0.203)
    far = r3(ce * 0.883)
    c0 = r3(ce * 0.05)
    c1 = r3(ce * 0.233)
    return near, far, c0, c1


def arm_posts(face, cols, rows, ce):
    """4 postes de esquina por tubo: lista de cajas xyz."""
    axis, sign, ua, va, cells = arm_cells(face, cols, rows)
    near, far, _, _ = arm_frame_fractions(ce)
    boxes = []
    for (u0, u1, v0, v1) in cells:
        corners = ((u0, u0 + FRAME, v0, v0 + FRAME),
                   (u1 - FRAME, u1, v0, v0 + FRAME),
                   (u0, u0 + FRAME, v1 - FRAME, v1),
                   (u1 - FRAME, u1, v1 - FRAME, v1))
        for cu0, cu1, cv0, cv1 in corners:
            lo = [0.0, 0.0, 0.0]
            hi = [0.0, 0.0, 0.0]
            lo[ua], hi[ua] = cu0, cu1
            lo[va], hi[va] = cv0, cv1
            if sign < 0:
                lo[axis], hi[axis] = near, far
            else:
                lo[axis], hi[axis] = 16.0 - far, 16.0 - near
            boxes.append(tuple(lo + hi))
    return boxes


def arm_collars(face, cols, rows, ce):
    """Collar de 4 barras por tubo cerca de la punta: lista de cajas xyz."""
    axis, sign, ua, va, cells = arm_cells(face, cols, rows)
    _, _, c0, c1 = arm_frame_fractions(ce)
    boxes = []
    for (u0, u1, v0, v1) in cells:
        b = COLLAR_BULGE
        bars = (
            # (u0,u1,v0,v1, inicio_extra, fin_extra)
            ((u0 - b, u1 + b), (v0 - b, v0 + 0.60), 0.0, 0.0),          # arriba
            ((u0 - b, u1 + b), (v1 - 0.60, v1 + b), 0.0, 0.0),          # abajo
            ((u0 - 0.06, u0 + 0.52), (v0 + 0.50, v1 - 0.50), 0.02, 0.02),  # izq
            ((u1 - 0.52, u1 + 0.06), (v0 + 0.50, v1 - 0.50), 0.02, 0.02),  # der
        )
        for ur, vr, e0, e1 in bars:
            lo = [0.0, 0.0, 0.0]
            hi = [0.0, 0.0, 0.0]
            lo[ua], hi[ua] = ur
            lo[va], hi[va] = vr
            a0 = c0 + e0
            a1 = c1 - e1
            if sign < 0:
                lo[axis], hi[axis] = a0, a1
            else:
                lo[axis], hi[axis] = 16.0 - a1, 16.0 - a0
            boxes.append(tuple(lo + hi))
    return boxes


def arm_glass(face, cols, rows, ce):
    """Un prisma de vidrio por tubo: lista de cajas xyz."""
    axis, sign, ua, va, cells = arm_cells(face, cols, rows)
    boxes = []
    for (u0, u1, v0, v1) in cells:
        lo = [0.0, 0.0, 0.0]
        hi = [0.0, 0.0, 0.0]
        lo[ua], hi[ua] = u0 + GLASS_INSET, u1 - GLASS_INSET
        lo[va], hi[va] = v0 + GLASS_INSET, v1 - GLASS_INSET
        if sign < 0:
            lo[axis], hi[axis] = 0.0, ce
        else:
            lo[axis], hi[axis] = 16.0 - ce, 16.0
        boxes.append(tuple(lo + hi))
    return boxes


def icon_layout(tag):
    """Devuelve (cols, rows, cw, ch, gap, x0, y0) del icono del grosor dado."""
    cols, rows, cw, ch, gap = ICON_SPECS[tag]
    width = cols * cw + (cols - 1) * gap
    height = rows * ch + (rows - 1) * gap
    return cols, rows, cw, ch, gap, (16 - width) // 2, (16 - height) // 2


def icon_cells(tag):
    """Lista de (x0, y0, cw, ch) de cada tubo del icono."""
    cols, rows, cw, ch, gap, x0, y0 = icon_layout(tag)
    cells = []
    for j in range(rows):
        for i in range(cols):
            cells.append((x0 + i * (cw + gap), y0 + j * (ch + gap), cw, ch))
    return cells
