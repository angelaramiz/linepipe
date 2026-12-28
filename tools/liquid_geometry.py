"""Geometria compartida de las carcasas de vidrio con marco (liquidos 2x-16x).

Cada tramo es un solo prisma del metal del tier con el envolvente actual del
haz: 2x 9.4x4.2, 4x 9.4x9.4, 8x 14.6x9.4 y 16x 14.6x14.6 px. Las caras
laterales son ventanas de vidrio transparente (core.png en el nucleo,
arm.png con flecha en los brazos) con marco metalico (frame.png) de bordes y
travesanos y sello verde de slime (en las propias texturas de vidrio). Las
puntas muestran una rejilla de bocas oscuras (mouth.png: marco, anillo fino de
slime y hueco) colocada en un receso; las bocas de los brazos quedan ocultas
al unir dos tramos del mismo grosor porque van 0.53 px dentro del labio.

El nucleo es una carcasa de seis caras enrejadas con vidrio. Las tapas de
punta (una por cara) se activan por multipart en puntas libres: bloque aislado
(norte/sur) o tramo recto con un solo brazo (punta opuesta). Los modelos de
flujo (flow_z / flow_y) superponen flechas recortadas de arm.png sobre los
paneles laterales y canales internos de vidrio visibles a traves del cristal;
se activan en tramos rectos y en el bloque aislado, con rotacion de blockstate.

Uso: importado por gen_liquid.py, check_models.py y test_h6f1.py.
"""

SIDES = ("north", "south", "east", "west", "up", "down")
OPPOSITE = {"north": "south", "south": "north", "west": "east", "east": "west",
            "up": "down", "down": "up"}
NORMALS = {"down": (0, -1, 0), "up": (0, 1, 0), "north": (0, 0, -1),
           "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0)}

TUBE = 4.2
GAP = 1.0
PITCH = TUBE + GAP

BUNDLES = {
    "2x": (2, 1),
    "4x": (2, 2),
    "8x": (3, 2),
    "16x": (3, 3),
}

# Marco metalico y paneles de vidrio de las caras del nucleo.
FRAME = 0.70
RIB_OVERLAP = 0.25
H_END_INSET = 0.30
H_BORDER_INSET = 0.03
V_RIB_DEPTH = (0.0, 0.66)
H_RIB_DEPTH = (0.04, 0.62)
GLASS_RECESS = 0.35
GLASS_PANEL_THICKNESS = 0.25
MAX_ARROW = 4.6
ARROW_FACTOR = 0.90
ARROW_PLANE = GLASS_RECESS - 0.03
ARROW_UV = (3, 3, 13, 13)  # recorte cuadrado de la flecha de arm.png, sin slime

# Margenes minimos por cara para que no haya caras coplanares entre caras.
CORE_FACE = {
    "north": {"mu": 0.0, "mv": 0.0, "d0": 0.0, "pad": 0.06},
    "south": {"mu": 0.0, "mv": 0.0, "d0": 0.0, "pad": 0.06},
    "west": {"mu": 0.023, "mv": 0.012, "d0": 0.031, "pad": 0.10},
    "east": {"mu": 0.023, "mv": 0.012, "d0": 0.031, "pad": 0.10},
    "down": {"mu": 0.008, "mv": 0.007, "d0": 0.053, "pad": 0.14},
    "up": {"mu": 0.008, "mv": 0.007, "d0": 0.053, "pad": 0.14},
}

# Canales internos visibles a traves del vidrio.
INNER_TUBE = 2.4
INNER_SEAT = (TUBE - INNER_TUBE) / 2.0
INNER_CORE_MARGIN = 0.45

# Bocas de punta (tapas del nucleo y placas de los brazos).
MOUTH_CELL = 3.9
MOUTH_SEAT = (TUBE - MOUTH_CELL) / 2.0
MOUTH_DEPTH = 0.55
RIM = 0.45
RIM_LIP = 0.01
RIM_AXIS_OVERLAP = 0.08
RIM_BAR_DELTA = 0.015
SOCKET_PROUD = 0.02
SOCKET_EMBED = 0.03

# Tapa de punta del nucleo (placa metalica que cubre la cara de vidrio).
TIP_PLATE_LIP = 0.02
TIP_PLATE_FRONT = 0.03   # sobresale 0.03 px por delante del plano del nucleo
TIP_PLATE_BACK = 0.022   # se entierra 0.022 px (distinto de los 0.03 del marco)
TIP_SOCKET_FRONT = 0.05  # las bocas sobresalen 0.05 px (0.02 sobre la placa)
TIP_SOCKET_BACK = 0.008

# Brazos: tramo recto con labio y, si hay largo suficiente, laterales de vidrio.
ARM_GLASS_MIN = 1.2     # ce < 1.2 -> collar macizo corto (16x y 8x horizontal)
ARM_BACKING = 0.12
ARM_POST_START_EXTRA = 0.01
ARM_INNER_START_EXTRA = 0.18
ARM_INNER_END_EXTRA = 0.10

# Iconos: (cols, rows, lado_celda, hueco, borde, profundidad)
ICON_SPECS = {
    "2x": (2, 1, 4, 1, 1, 3),
    "4x": (2, 2, 4, 1, 1, 3),
    "8x": (3, 2, 3, 1, 1, 3),
    "16x": (3, 3, 3, 1, 1, 3),
}

FACE_CORNERS = {
    "down": [(-1, -1, 1), (-1, -1, -1), (1, -1, -1), (1, -1, 1)],
    "up": [(-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)],
    "north": [(1, 1, -1), (1, -1, -1), (-1, -1, -1), (-1, 1, -1)],
    "south": [(-1, 1, 1), (-1, -1, 1), (1, -1, 1), (1, 1, 1)],
    "west": [(-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)],
    "east": [(1, 1, 1), (1, -1, 1), (1, -1, -1), (1, 1, -1)],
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
        "cols": cols, "rows": rows,
        "wx": wx, "hy": hy, "wz": wz,
        "x0": 8.0 - wx / 2.0, "x1": 8.0 + wx / 2.0,
        "y0": 8.0 - hy / 2.0, "y1": 8.0 + hy / 2.0,
        "z0": 8.0 - wz / 2.0, "z1": 8.0 + wz / 2.0,
        "bz0": 8.0 - hy / 2.0, "bz1": 8.0 + hy / 2.0,
    }


def core_box(cols, rows):
    m = metrics(cols, rows)
    return (m["x0"], m["y0"], m["z0"], m["x1"], m["y1"], m["z1"])


def face_bounds(face, m):
    if face in ("north", "south"):
        return (m["x0"], m["x1"]), (m["y0"], m["y1"])
    if face in ("west", "east"):
        return (m["z0"], m["z1"]), (m["y0"], m["y1"])
    return (m["x0"], m["x1"]), (m["z0"], m["z1"])


def face_axis_map(face):
    """(indice_u, indice_v, indice_dentro, signo_cara) para place_local."""
    if face in ("north", "south"):
        return 0, 1, 2
    if face in ("west", "east"):
        return 2, 1, 0
    return 0, 2, 1


def place_local(face, u, v, d, m):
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
    return (u0, m["y1"] - d1, v0, u1, m["y1"] - d0, v1)


# --- Rotaciones de flecha ----------------------------------------------------

def corner_pos(face, lo, hi, index):
    corner = FACE_CORNERS[face][index]
    return tuple(hi[k] if corner[k] > 0 else lo[k] for k in range(3))


def texture_up(face, lo, hi, rotation):
    top, bottom = [], []
    for i in range(4):
        j = (i + rotation // 90) % 4
        (top if j in (0, 3) else bottom).append(corner_pos(face, lo, hi, i))
    return tuple(sum(p[k] for p in top) / 2.0 - sum(p[k] for p in bottom) / 2.0
                 for k in range(3))


def rotation_for_direction(face, lo, hi, direction):
    best_dot = None
    best_rot = 0
    for rot in (0, 90, 180, 270):
        up = texture_up(face, lo, hi, rot)
        dot = sum(up[k] * direction[k] for k in range(3))
        if best_dot is None or dot > best_dot:
            best_dot = dot
            best_rot = rot
    return best_rot


# --- Nucleo: carcasa de seis caras con vidrio enrejado -----------------------

def face_maps(face, cols, rows, m=None):
    m = m or metrics(cols, rows)
    (U0, U1), (V0, V1) = face_bounds(face, m)
    cfg = CORE_FACE[face]
    mu, mv = cfg["mu"], cfg["mv"]

    def u_map(raw):
        if mu == 0.0:
            return raw
        return U0 + mu + (raw - U0) * ((U1 - U0) - 2.0 * mu) / (U1 - U0)

    def v_map(raw):
        if mv == 0.0:
            return raw
        return V0 + mv + (raw - V0) * ((V1 - V0) - 2.0 * mv) / (V1 - V0)

    return u_map, v_map


def place_plane(face, plane, u, v, d):
    """Caja (x0,y0,z0,x1,y1,z1) en una cara de plano exterior 'plane'."""
    u0, u1 = min(u), max(u)
    v0, v1 = min(v), max(v)
    d0, d1 = min(d), max(d)
    if face == "north":
        return (u0, v0, plane + d0, u1, v1, plane + d1)
    if face == "south":
        return (u0, v0, plane - d1, u1, v1, plane - d0)
    if face == "east":
        return (plane - d1, v0, u0, plane - d0, v1, u1)
    if face == "west":
        return (plane + d0, v0, u0, plane + d1, v1, u1)
    if face == "up":
        return (u0, plane - d1, v0, u1, plane - d0, v1)
    return (u0, plane + d0, v0, u1, plane + d1, v1)  # down


def framed_face_specs(face, U0, U1, V0, V1, d0, mu, mv, skip=()):
    """Un vidrio grande por cara con marco perimetral (sin travesanos).

    Devuelve specs locales {"kind": vrib|hrib|glass, "face", "u", "v", "d"}.
    skip puede incluir "u_lo", "u_hi", "v_lo", "v_hi" para omitir el borde de
    ese lado (brazos: el lado del nucleo, para que el vidrio continue hasta el).
    """
    def u_map(raw):
        if mu == 0.0:
            return raw
        return U0 + mu + (raw - U0) * ((U1 - U0) - 2.0 * mu) / (U1 - U0)

    def v_map(raw):
        if mv == 0.0:
            return raw
        return V0 + mv + (raw - V0) * ((V1 - V0) - 2.0 * mv) / (V1 - V0)

    specs = []
    if "u_lo" not in skip:
        specs.append({"kind": "vrib", "face": face,
                      "u": (u_map(U0), u_map(U0 + FRAME)),
                      "v": (v_map(V0), v_map(V1)),
                      "d": (d0 + V_RIB_DEPTH[0], d0 + V_RIB_DEPTH[1])})
    if "u_hi" not in skip:
        specs.append({"kind": "vrib", "face": face,
                      "u": (u_map(U1 - FRAME), u_map(U1)),
                      "v": (v_map(V0), v_map(V1)),
                      "d": (d0 + V_RIB_DEPTH[0], d0 + V_RIB_DEPTH[1])})
    h_u0 = U0 + (H_END_INSET if "u_lo" not in skip else 0.0)
    h_u1 = U1 - (H_END_INSET if "u_hi" not in skip else 0.0)
    if "v_lo" not in skip:
        specs.append({"kind": "hrib", "face": face,
                      "u": (u_map(h_u0), u_map(h_u1)),
                      "v": (v_map(V0 + H_BORDER_INSET), v_map(V0 + FRAME)),
                      "d": (d0 + H_RIB_DEPTH[0], d0 + H_RIB_DEPTH[1])})
    if "v_hi" not in skip:
        specs.append({"kind": "hrib", "face": face,
                      "u": (u_map(h_u0), u_map(h_u1)),
                      "v": (v_map(V1 - FRAME), v_map(V1 - H_BORDER_INSET)),
                      "d": (d0 + H_RIB_DEPTH[0], d0 + H_RIB_DEPTH[1])})
    pu0 = U0 + (FRAME if "u_lo" not in skip else 0.0)
    pu1 = U1 - (FRAME if "u_hi" not in skip else 0.0)
    pv0 = V0 + (FRAME if "v_lo" not in skip else 0.0)
    pv1 = V1 - (FRAME if "v_hi" not in skip else 0.0)
    specs.append({"kind": "glass", "face": face,
                  "u": (u_map(pu0), u_map(pu1)),
                  "v": (v_map(pv0), v_map(pv1)),
                  "d": (d0 + GLASS_RECESS, d0 + GLASS_RECESS + GLASS_PANEL_THICKNESS)})
    return specs


def core_elements(cols, rows):
    """Carcasa del nucleo: un vidrio grande con marco perimetral en cada cara."""
    m = metrics(cols, rows)
    specs = []
    for face in SIDES:
        cfg = CORE_FACE[face]
        (U0, U1), (V0, V1) = face_bounds(face, m)
        specs.extend(framed_face_specs(face, U0, U1, V0, V1, cfg["d0"],
                                       cfg["mu"], cfg["mv"]))
    return specs


def core_pane_opening(face, cols, rows):
    """(u0, u1, v0, v1, d_plano) del unico vidrio de una cara del nucleo."""
    m = metrics(cols, rows)
    cfg = CORE_FACE[face]
    (U0, U1), (V0, V1) = face_bounds(face, m)
    u_map, v_map = face_maps(face, cols, rows, m)
    return (u_map(U0 + FRAME), u_map(U1 - FRAME),
            v_map(V0 + FRAME), v_map(V1 - FRAME),
            cfg["d0"] + GLASS_RECESS)


def arrow_size(open_u, open_v):
    return round(max(0.8, min(MAX_ARROW, ARROW_FACTOR * min(open_u, open_v))), 3)


def core_glass_pane_centers(face, cols, rows):
    """Centro (u, v, d_plano) del vidrio grande de una cara."""
    u0, u1, v0, v1, d_plane = core_pane_opening(face, cols, rows)
    return [((u0 + u1) / 2.0, (v0 + v1) / 2.0, d_plane)]


def core_arrow_layout(face, cols, rows, direction):
    """Una flecha por cara lateral, centrada en el vidrio grande."""
    m = metrics(cols, rows)
    cfg = CORE_FACE[face]
    u0, u1, v0, v1, _ = core_pane_opening(face, cols, rows)
    uc, vc = (u0 + u1) / 2.0, (v0 + v1) / 2.0
    size = arrow_size(u1 - u0, v1 - v0)
    u = (uc - size / 2.0, uc + size / 2.0)
    v = (vc - size / 2.0, vc + size / 2.0)
    d0 = cfg["d0"] + ARROW_PLANE
    box = place_local(face, u, v, (d0, d0 + 0.02), m)
    rot = rotation_for_direction(face, box[:3], box[3:], direction)
    return [(box, rot)]


def tip_face_cells(face, cols, rows, m=None):
    """Rejilla de bocas de la punta: N/S y E/W en toda la cara; U/D en banda."""
    m = m or metrics(cols, rows)
    (U0, _), (V0, _) = face_bounds(face, m)
    if face in ("up", "down"):
        V0 = m["bz0"]
    cells = []
    for j in range(rows):
        for i in range(cols):
            cu = U0 + i * PITCH
            cv = V0 + j * PITCH
            cells.append((cu, cu + TUBE, cv, cv + TUBE))
    return cells


def inner_tubes(flow_axis, cols, rows):
    """Prismas de canal interno visibles a traves del vidrio (eje z o y)."""
    m = metrics(cols, rows)
    boxes = []
    if flow_axis == "z":
        for j in range(rows):
            for i in range(cols):
                cu = m["x0"] + i * PITCH
                cv = m["y0"] + j * PITCH
                boxes.append((cu + INNER_SEAT, cv + INNER_SEAT,
                              m["z0"] + INNER_CORE_MARGIN,
                              cu + TUBE - INNER_SEAT, cv + TUBE - INNER_SEAT,
                              m["z1"] - INNER_CORE_MARGIN))
    else:
        for cu0, cu1, cv0, cv1 in arm_cells("up", cols, rows):
            boxes.append((cu0 + INNER_SEAT, m["y0"] + INNER_CORE_MARGIN,
                          cv0 + INNER_SEAT,
                          cu1 - INNER_SEAT, m["y1"] - INNER_CORE_MARGIN,
                          cv1 - INNER_SEAT))
    return boxes


def flow_elements(flow_axis, cols, rows):
    """Especificacion del overlay de flujo: flechas #side + tubos #glass.

    flow_axis == "z": flechas sobre E/W/U/D apuntando +Z. Se rota con y=0/90/
    180/270 para tubos en Z o X. flow_axis == "y": flechas sobre N/S/E/W
    apuntando +Y (se rota x=180 para -Y).
    """
    arrows = []
    if flow_axis == "z":
        for face in ("east", "west", "up", "down"):
            for box, rot in core_arrow_layout(face, cols, rows, (0, 0, 1)):
                arrows.append({"face": face, "box": box, "rotation": rot})
    else:
        for face in ("north", "south", "east", "west"):
            for box, rot in core_arrow_layout(face, cols, rows, (0, 1, 0)):
                arrows.append({"face": face, "box": box, "rotation": rot})
    return {"arrows": arrows, "tubes": inner_tubes(flow_axis, cols, rows)}


# --- Tapas de punta del nucleo ----------------------------------------------

def tip_plate_box(face, cols, rows):
    m = metrics(cols, rows)
    (U0, U1), (V0, V1) = face_bounds(face, m)
    return place_local(face, (U0 - TIP_PLATE_LIP, U1 + TIP_PLATE_LIP),
                       (V0 - TIP_PLATE_LIP, V1 + TIP_PLATE_LIP),
                       (-TIP_PLATE_FRONT, TIP_PLATE_BACK), m)


def tip_socket_boxes(face, cols, rows):
    """Bocas de la tapa de punta (rejilla de canales de la cara, sin cambios)."""
    m = metrics(cols, rows)
    boxes = []
    for cu0, cu1, cv0, cv1 in tip_face_cells(face, cols, rows, m):
        u0 = cu0 + MOUTH_SEAT
        v0 = cv0 + MOUTH_SEAT
        boxes.append(place_local(face, (u0, u0 + MOUTH_CELL), (v0, v0 + MOUTH_CELL),
                                 (-TIP_SOCKET_FRONT, TIP_SOCKET_BACK), m))
    return boxes


# --- Brazos -------------------------------------------------------------------

def arm_axis(face):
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


def arm_counts(face, cols, rows):
    """(n_u, n_v) de canales en la seccion del brazo segun sus ejes (ua, va)."""
    if face in ("north", "south", "west", "east"):
        return cols, rows
    return cols, rows


def arm_cross(face, cols, rows):
    m = metrics(cols, rows)
    if face in ("north", "south"):
        return m["x0"], m["x1"], m["y0"], m["y1"]
    if face in ("west", "east"):
        return m["z0"], m["z1"], m["y0"], m["y1"]
    return m["x0"], m["x1"], m["bz0"], m["bz1"]


def arm_cells(face, cols, rows):
    u0, _, v0, _ = arm_cross(face, cols, rows)
    cells = []
    for j in range(rows):
        for i in range(cols):
            cu = u0 + i * PITCH
            cv = v0 + j * PITCH
            cells.append((cu, cu + TUBE, cv, cv + TUBE))
    return cells


def arm_depth(face, cols, rows):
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


def arm_is_glazed(face, cols, rows):
    return arm_depth(face, cols, rows) >= ARM_GLASS_MIN


def _axis_range(sign, near_boundary, deep):
    if sign < 0:
        return (near_boundary, deep)
    return (16.0 - deep, 16.0 - near_boundary)


def _box(ua, va, axis, ur, vr, ar):
    lo = [0.0, 0.0, 0.0]
    hi = [0.0, 0.0, 0.0]
    lo[ua], hi[ua] = ur
    lo[va], hi[va] = vr
    lo[axis], hi[axis] = ar
    return tuple(lo + hi)


def arm_body_box(face, cols, rows):
    """Cuerpo macizo de los brazos cortos (ce < 1.2): placa/colar metalico."""
    axis, sign, (ua, va) = arm_axis(face)
    U0, U1, V0, V1 = arm_cross(face, cols, rows)
    ce = arm_depth(face, cols, rows)
    a0, a1 = _axis_range(sign, MOUTH_DEPTH, ce)
    return _box(ua, va, axis, (U0, U1), (V0, V1), (a0, a1))


def arm_backing_box(face, cols, rows):
    """Placa de fondo de bocas de los brazos con laterales de vidrio."""
    axis, sign, (ua, va) = arm_axis(face)
    U0, U1, V0, V1 = arm_cross(face, cols, rows)
    a0, a1 = _axis_range(sign, MOUTH_DEPTH, MOUTH_DEPTH + ARM_BACKING)
    return _box(ua, va, axis, (U0, U1), (V0, V1), (a0, a1))


def arm_socket_boxes(face, cols, rows):
    axis, sign, (ua, va) = arm_axis(face)
    near = MOUTH_DEPTH - SOCKET_PROUD
    deep = MOUTH_DEPTH + SOCKET_EMBED
    a0, a1 = _axis_range(sign, near, deep)
    boxes = []
    for cu0, cu1, cv0, cv1 in arm_cells(face, cols, rows):
        u0 = cu0 + MOUTH_SEAT
        v0 = cv0 + MOUTH_SEAT
        boxes.append(_box(ua, va, axis, (u0, u0 + MOUTH_CELL), (v0, v0 + MOUTH_CELL), (a0, a1)))
    return boxes


def arm_rim_boxes(face, cols, rows):
    axis, sign, (ua, va) = arm_axis(face)
    U0, U1, V0, V1 = arm_cross(face, cols, rows)
    a0, a1 = _axis_range(sign, RIM_LIP, MOUTH_DEPTH + RIM_AXIS_OVERLAP)

    def box(ur, vr, ar):
        return _box(ua, va, axis, ur, vr, ar)

    top = box((U0 - 0.012, U1 + 0.012), (V1 - RIM, V1 + 0.012), (a0, a1))
    bottom = box((U0 - 0.012, U1 + 0.012), (V0 - 0.012, V0 + RIM), (a0, a1))
    side_v = (V0 + RIM - RIM_AXIS_OVERLAP, V1 - RIM + RIM_AXIS_OVERLAP)
    side_a = (min(a0, a1) + RIM_BAR_DELTA, max(a0, a1) - RIM_BAR_DELTA)
    left = box((U0 - 0.01, U0 + RIM), side_v, side_a)
    right = box((U1 - RIM, U1 + 0.01), side_v, side_a)
    return [top, bottom, left, right]


def arm_frame_start():
    return MOUTH_DEPTH + ARM_BACKING + ARM_POST_START_EXTRA


def arm_frame_axis_range(sign, ce):
    return _axis_range(sign, arm_frame_start(), ce)


def arm_lateral_frames(face, cols, rows, arrow):
    """4 caras laterales del brazo: un vidrio grande con marco y una flecha.

    Devuelve una lista de dicts por cara lateral:
      {"normal": cara, "specs": [{"kind": "vrib|hrib|glass", "box": (...)}],
       "pane": caja del vidrio o None, "arrow": {"box", "rotation"} o None}
    El marco omite el borde del lado del nucleo: el vidrio del brazo llega
    hasta el plano del nucleo y el marco perimetral del nucleo lo cierra alli.
    """
    axis, sign, (ua, va) = arm_axis(face)
    U0, U1, V0, V1 = arm_cross(face, cols, rows)
    ce = arm_depth(face, cols, rows)
    a0, a1 = arm_frame_axis_range(sign, ce)
    a_low, a_high = min(a0, a1), max(a0, a1)
    direction = NORMALS[face]
    if arrow == "in":
        direction = tuple(-v for v in direction)
    result = []
    for normal in SIDES:
        if normal == face or normal == OPPOSITE[face]:
            continue
        n_axis = {"north": 2, "south": 2, "east": 0, "west": 0, "up": 1, "down": 1}[normal]
        # plano exterior de la cara lateral: borde positive o negative de la seccion
        if n_axis == ua:
            plane = U1 if normal in ("east", "up", "south") else U0
        else:
            plane = V1 if normal in ("east", "up", "south") else V0
        # rangos locales u/v de la cara segun sus ejes
        if normal in ("north", "south"):
            lu_axis, lv_axis = 0, 1
        elif normal in ("east", "west"):
            lu_axis, lv_axis = 2, 1
        else:
            lu_axis, lv_axis = 0, 2

        def world_range(axis_idx):
            if axis_idx == axis:
                return a_low, a_high
            if axis_idx == ua:
                return U0, U1
            return V0, V1

        ur = world_range(lu_axis)
        vr = world_range(lv_axis)
        axis_on_u = (lu_axis == axis)
        core_side_high = sign < 0
        skip = ()
        if axis_on_u:
            skip = ("u_hi",) if core_side_high else ("u_lo",)
        else:
            skip = ("v_hi",) if core_side_high else ("v_lo",)
        cfg = CORE_FACE[normal]
        specs = framed_face_specs(normal, ur[0], ur[1], vr[0], vr[1],
                                  cfg["d0"], cfg["mu"], cfg["mv"], skip=skip)
        out_specs = []
        pane_box = None
        pane_uvd = None
        for spec in specs:
            box = place_plane(normal, plane, spec["u"], spec["v"], spec["d"])
            out_specs.append({"kind": spec["kind"], "box": box})
            if spec["kind"] == "glass":
                uu0, uu1 = min(spec["u"]), max(spec["u"])
                vv0, vv1 = min(spec["v"]), max(spec["v"])
                u_map, v_map = ((lambda q: q), (lambda q: q))
                # los limites ya vienen mapeados desde framed_face_specs
                pane_box = box
                pane_uvd = (uu0, uu1, vv0, vv1)
        arrow_el = None
        if pane_uvd is not None:
            uu0, uu1, vv0, vv1 = pane_uvd
            uc, vc = (uu0 + uu1) / 2.0, (vv0 + vv1) / 2.0
            size = arrow_size(uu1 - uu0, vv1 - vv0)
            d_arrow = cfg["d0"] + ARROW_PLANE
            abox = place_plane(normal, plane,
                               (uc - size / 2.0, uc + size / 2.0),
                               (vc - size / 2.0, vc + size / 2.0),
                               (d_arrow, d_arrow + 0.02))
            lo = tuple(min(abox[k], abox[k + 3]) for k in range(3))
            hi = tuple(max(abox[k], abox[k + 3]) for k in range(3))
            rot = rotation_for_direction(normal, lo, hi, direction)
            arrow_el = {"box": abox, "rotation": rot}
        result.append({"normal": normal, "specs": out_specs,
                       "pane": pane_box, "arrow": arrow_el})
    return result


def arm_inner_tubes(face, cols, rows):
    """Tubos de canal interno visibles a traves del vidrio lateral del brazo."""
    axis, sign, (ua, va) = arm_axis(face)
    ce = arm_depth(face, cols, rows)
    a0, a1 = _axis_range(sign, MOUTH_DEPTH + ARM_INNER_START_EXTRA,
                         ce - ARM_INNER_END_EXTRA)
    boxes = []
    for cu0, cu1, cv0, cv1 in arm_cells(face, cols, rows):
        boxes.append(_box(ua, va, axis,
                          (cu0 + INNER_SEAT, cu1 - INNER_SEAT),
                          (cv0 + INNER_SEAT, cv1 - INNER_SEAT),
                          (a0, a1)))
    return boxes


def arm_element_counts(face, cols, rows):
    """Cuenta esperada de elementos de un brazo (corto o con vidrio)."""
    n = cols * rows
    if not arm_is_glazed(face, cols, rows):
        return {"short": True, "body": 1, "rim": 4, "sockets": n,
                "posts": 0, "crossties": 0, "panes": 0, "tubes": 0, "total": 5 + n}
    # 4 caras laterales: 3 barras de marco (sin borde del lado del nucleo)
    # + 1 vidrio grande + 1 flecha por cara = 20 elementos.
    return {"short": False, "backing": 1, "rim": 4, "sockets": n, "frame_bars": 12,
            "panes": 4, "arrows": 4, "tubes": n,
            "total": 1 + 4 + n + 12 + 4 + 4 + n}


# --- Iconos -------------------------------------------------------------------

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
