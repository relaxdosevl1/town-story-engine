"""Story sets for everyday kid life (Blender side): school hallway, cafeteria, bedroom, park, school front.

Built by sets.build(name, ...) for names in sets.SCHOOL_SETS. Metadata (lanes, spots, surfaces, ambience) lives
in core/setinfo.py. Conventions as in sets.py: studs, actors around the origin, the default camera on +y.

Indoor rooms: every wall (with everything mounted on it) and the ceiling are separate cutaway groups
(sets.cutaway): a group is hidden on frames where the camera is behind it, so any shot angle sees into the room.
Colour plan (user refs 2026-11-18): saturated, harmonious, never empty. Cool big surfaces (blue/teal lockers,
mint walls), warm accents (wood doors, cork boards, orange/yellow posters), white trim, glossy floors.
"""
import math
import random

import bpy

import sets as S
from sets import Batch, mat, emit_mat, _noise_mat, _brick_mat, box, plane, point, lowpoly_pine, cutaway, hexcol
from sets import occluder, grass_mat, concrete_mat, asphalt_mat

M = {}   # model ids (assets/models, preview with bounce/tools/model_preview.py)
M.update(bus="9680600452", caf_table="14012601044", tray="14281230139", desk="13060448511",
         mailbox="16368315268", fence="115166383514065", hedge="14355085874", vending="10904552162",
         playground="118079122259276", park_bench="14874085291", picnic="393609716", bin="9523877223",
         lamp="15077974482", trophy="11518282299", trophy2="246291205", flowers="9053621191",
         bookshelf="15077805709", alarm="109259926195185", clock="116789605263815",
         houses=("8881398029", "9870718323", "8990504731"), bush="1353190583", bush2="5003870763")


# ------------------------------------------------------------------ helpers


def area_light(loc, size, energy, color="#fff6ea", shadow=True, rot=(0.0, 0.0, 0.0), square=False):
    L = bpy.data.lights.new("area", "AREA")
    L.energy = energy
    L.color = hexcol(color)[:3]
    if square:
        L.shape = "SQUARE"
        L.size = size[0]
    else:
        L.shape = "RECTANGLE"
        L.size, L.size_y = size
    L.use_shadow = shadow
    ob = bpy.data.objects.new("area", L)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def checker_mat(name, c1, c2, tile, rough=0.22):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    try:
        b.inputs["Specular IOR Level"].default_value = 0.5
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ck = nt.nodes.new("ShaderNodeTexChecker")
    ck.inputs["Color1"].default_value = hexcol(c1)
    ck.inputs["Color2"].default_value = hexcol(c2)
    ck.inputs["Scale"].default_value = 1.0 / tile / 2.0
    nt.links.new(tc.outputs["Object"], ck.inputs["Vector"])
    nt.links.new(ck.outputs["Color"], b.inputs["Base Color"])
    return m


def text(body, loc, size, color, rot=(math.radians(90), 0, math.radians(180)), extrude=0.06, emit=0.0, align="CENTER",
         font_bold=True):
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = "CENTER"
    for path in (r"C:\Windows\Fonts\ARLRDBD.TTF", r"C:\Windows\Fonts\arialbd.ttf",
                 S.os.path.join(S.ROOT, "assets", "fonts", "Montserrat-800.ttf")):
        try:
            cu.font = bpy.data.fonts.load(path, check_existing=True)
            break
        except Exception:
            continue
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    ob.data.materials.append(emit_mat("txt", color, emit) if emit else mat("txt", color, 0.5))
    return ob


def mirror(loc, w, h, yaw=0.0, dark=False):
    """Real mirror: metallic glass + a planar light probe (EEVEE renders true reflections on it).
    dark=True (night / horror bedroom, 2026-12-20): an EMPTY dark glass with a cold sheen and no planar probe.
    On headless GPU renders the metallic probe reads as a flat grey-purple sheet and fills the frame behind the
    actor; the horror story also needs the glass to look empty (\"Milo wasn't in it\")."""
    m = bpy.data.materials.new("mirror")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    if dark:
        b.inputs["Base Color"].default_value = hexcol("#0b1219")
        b.inputs["Metallic"].default_value = 0.0
        b.inputs["Roughness"].default_value = 0.2
        try:
            b.inputs["Specular IOR Level"].default_value = 0.85
        except KeyError:
            pass
        try:
            b.inputs["Emission Color"].default_value = hexcol("#1b3347")
            b.inputs["Emission Strength"].default_value = 0.35
        except KeyError:
            pass
        return box("mirror", loc, (w, 0.05, h), m, yaw=yaw, bevel=0)
    b.inputs["Base Color"].default_value = (0.92, 0.95, 0.98, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.0
    ob = box("mirror", loc, (w, 0.05, h), m, yaw=yaw, bevel=0)
    try:
        pr = bpy.data.lightprobes.new("mirror_probe", "PLANE")
        po = bpy.data.objects.new("mirror_probe", pr)
        bpy.context.scene.collection.objects.link(po)
        po.location = (loc[0], loc[1], loc[2])
        po.rotation_euler = (math.radians(-90), 0, math.radians(yaw))     # probe normal (+Z) -> into the room (+y)
        po.scale = (w / 2, h / 2, 1)
    except Exception as e:
        print("planar probe unavailable:", e)
    return ob


def P():
    return S._models()


def place(key, loc, yaw=0, scale=1.0, shadows=True, occ=False):
    """occ=True: free-standing prop, hidden whenever it would block the shot's subject (sets.occluder)."""
    mid = M[key] if key in M else key
    r = P().place(mid, loc, yaw=yaw, scale=scale, shadows=shadows)
    if occ:
        occluder([r])
    return r


def posters(B, rng, x0, x1, y, z0, z1, facing, cols, every=(6, 10)):
    """Bright posters / pennants between z0 and z1 along a wall at y (facing +1: front toward +y)."""
    x = x0 + rng.uniform(0, 3)
    while x < x1 - 2:
        w, h = rng.uniform(2.0, 3.2), rng.uniform(2.4, 3.4)
        z = rng.uniform(z0 + h / 2, max(z0 + h / 2, z1 - h / 2))
        c = rng.choice(cols)
        B.box((x, y + facing * 0.04, z), (w, 0.08, h), c)
        inner = rng.choice(cols)
        if inner is not c:
            B.box((x, y + facing * 0.09, z + rng.uniform(-0.3, 0.3)), (w * 0.55, 0.05, h * 0.4), inner)
        x += rng.uniform(*every)


# ------------------------------------------------------------------ school hallway

HX, WY, HH = 64.0, 9.0, 12.0


def _lockers(B, x0, x1, y, facing, body, door_c, dark, metal, w=1.5, h=7.2, d=1.3):
    """A bank of lockers from x0 to x1 standing against the wall at y; facing = +1 (front toward +y) or -1."""
    n = int((x1 - x0) // w)
    cy = y + facing * d / 2
    fy = y + facing * d
    B.box(((x0 + x1) / 2, cy, 0.25), (n * w, d, 0.5), dark)                       # kick base
    B.box(((x0 + x1) / 2, cy, h + 0.15), (n * w + 0.2, d + 0.15, 0.3), body)       # top cap
    for i in range(n):
        x = x0 + w * (i + 0.5)
        B.box((x, cy, 0.5 + (h - 0.5) / 2), (w - 0.06, d, h - 0.5), body)
        B.box((x, fy + facing * 0.04, 0.5 + (h - 0.5) / 2), (w - 0.22, 0.08, h - 0.8), door_c)
        for k in range(3):                                                         # vents
            B.box((x, fy + facing * 0.09, h - 0.9 - k * 0.32), (w * 0.55, 0.04, 0.1), dark)
        B.box((x + 0.42 * (1 if i % 2 else -1) * 0.8, fy + facing * 0.12, 3.6), (0.16, 0.12, 0.7), metal)
        B.box((x, fy + facing * 0.09, h - 2.1), (0.45, 0.04, 0.25), metal)       # number plate


def _door(B, x, y, facing, wood, trim, glass, plate):
    B.box((x, y + facing * 0.1, 4.5), (5.4, 0.2, 9.0), trim)
    B.box((x, y + facing * 0.22, 4.25), (4.2, 0.18, 8.5), wood)
    B.box((x - 0.6, y + facing * 0.33, 6.2), (1.4, 0.06, 2.4), glass)
    B.box((x + 1.45, y + facing * 0.4, 4.1), (0.5, 0.2, 0.18), plate)
    B.box((x, y + facing * 0.15, 9.6), (2.2, 0.12, 0.8), plate)                 # room sign


def school_hall(rng, lk):
    lights = lk.get("lights", 1.0)
    night = bool(lk.get("night"))
    floor = checker_mat("hall_floor", "#f3ead6", "#a9bfdc", 3.0, rough=0.16)
    plane("hall_floor", -HX - 30, -WY - 40, HX + 30, WY + 40, 0.0, floor)   # runs past the cut walls
    cream = mat("wall_upper", "#f6efe0", 0.75)
    paint_s = mat("wall_lower_s", "#4f9fdc", 0.6)
    paint_n = mat("wall_lower_n", "#3fc0a8", 0.6)
    trim = mat("trim", "#ffffff", 0.5)
    lock_s, door_s = mat("locker_s", "#2f6fe0", 0.38), mat("locker_s_door", "#3b7cf0", 0.32)
    lock_n, door_n = mat("locker_n", "#13a594", 0.38), mat("locker_n_door", "#19b8a5", 0.32)
    dark, metal = mat("locker_dark", "#1d2433", 0.6), mat("metal", "#c9ced8", 0.25)
    wood, plate = mat("door_wood", "#b9773f", 0.55), mat("plate", "#2c3442", 0.5)
    glass = emit_mat("door_glass", "#bfe2ff", 0.9 if not night else 0.15)
    cork, red = mat("cork", "#d29a5c", 0.85), mat("alarm_red", "#e23a32", 0.4)
    pcols = [mat("poster%d" % i, c, 0.6) for i, c in enumerate(
        ("#ff6f3c", "#ffc93c", "#ff4f8b", "#7b5cff", "#2ec4ff", "#5bd16a", "#ffffff"))]
    paper = [mat("paper%d" % i, c, 0.8) for i, c in enumerate(("#fff3b0", "#ffd1e8", "#c9f2ff", "#d8ffcf", "#ffffff"))]

    groups = {}
    for side, (y, f, paint, lb, ld) in {"s": (-WY, 1, paint_s, lock_s, door_s),
                                        "n": (WY, -1, paint_n, lock_n, door_n)}.items():
        B = Batch("wall_" + side)
        B.box((0, y - f * 0.25, 2.75), (2 * HX, 0.5, 5.5), paint)
        B.box((0, y - f * 0.25, 5.5 + (HH - 5.5) / 2), (2 * HX, 0.5, HH - 5.5), cream)
        B.box((0, y + f * 0.02, 5.5), (2 * HX, 0.25, 0.35), trim)
        B.box((0, y + f * 0.02, 0.2), (2 * HX, 0.12, 0.4), dark)
        doors = (-40.0, -12.0, 22.0, 48.0) if side == "s" else (-28.0, 6.0, 34.0)
        gaps = sorted([(d - 3.2, d + 3.2, "door") for d in doors] +
                      ([(9.0, 16.0, "board"), (-56.0, -51.0, "fountain")] if side == "s" else
                       [(-8.0, 0.0, "trophy"), (18.0, 24.0, "board"), (50.0, 55.0, "vending")]))
        x = -HX + 2.0
        for g0, g1, kind in gaps + [(HX - 2.0, HX, "end")]:
            if g0 - x > 2.0:
                _lockers(B, x, g0 - 0.3, y, f, lb, ld, dark, metal)
                posters(B, rng, x, g0, y, 7.9, 11.4, f, pcols)
            mid = (g0 + g1) / 2
            if kind == "door":
                _door(B, mid, y, f, wood, trim, glass, plate)
            elif kind == "board":
                B.box((mid, y + f * 0.1, 5.2), (g1 - g0 - 0.6, 0.2, 4.4), trim)
                B.box((mid, y + f * 0.2, 5.2), (g1 - g0 - 1.0, 0.12, 4.0), cork)
                for k in range(9):
                    B.box((mid + rng.uniform(-2.4, 2.4), y + f * 0.3, 5.2 + rng.uniform(-1.4, 1.4)),
                          (rng.uniform(0.7, 1.2), 0.04, rng.uniform(0.8, 1.3)), rng.choice(paper))
                posters(B, rng, g0, g1, y, 8.2, 11.4, f, pcols, every=(4, 5))
            elif kind == "fountain":
                B.box((mid, y + f * 0.7, 3.0), (2.6, 1.4, 0.8), metal)
                B.box((mid, y + f * 0.4, 1.4), (1.2, 0.8, 2.6), metal)
                posters(B, rng, g0, g1, y, 6.5, 11.0, f, pcols, every=(4, 5))
            elif kind == "trophy":
                B.box((mid, y + f * 0.9, 1.6), (g1 - g0, 1.8, 3.2), wood)
                B.box((mid, y + f * 0.9, 6.0), (g1 - g0, 1.8, 0.25), wood)
                B.box((mid, y + f * 0.9, 8.6), (g1 - g0, 1.8, 0.3), wood)
                B.box((mid, y + f * 0.9, 4.5), (g1 - g0 - 0.2, 1.6, 0.15), metal)
                posters(B, rng, g0, g1, y, 9.2, 11.6, f, pcols, every=(4, 5))
            x = g1 + 0.3
        objs = B.build()
        # mounted models / lights per wall
        if side == "s":
            objs.append(place("alarm", (-17.0, y + 0.3, 8.6), yaw=90, scale=1.2))
            for bx in (-46.0, 16.8, 54.0):
                bb = Batch("bin")
                bb.box((bx, y + 1.0, 1.4), (1.6, 1.6, 2.8), mat("bin", "#4a5568", 0.5))
                bb.box((bx, y + 1.0, 2.85), (1.7, 1.7, 0.15), mat("bin_lid", "#2b3240", 0.5))
                objs += bb.build()
            objs.append(box("alarm_box", (-17.0, y + 0.3, 4.6), (0.8, 0.4, 1.1), red, bevel=0.03))
            objs.append(box("clock_face", (-12.0, y + 0.12, 10.6), (1.6, 0.12, 1.6), mat("clock", "#ffffff", 0.4),
                            bevel=0.3))
        else:
            objs.append(place("vending", (52.5, y - 2.2, 0.0), yaw=180, scale=1.0))
            for k, tx in enumerate((-6.5, -4.0, -1.5)):
                objs.append(place("trophy" if k % 2 else "trophy2", (tx, y - 0.9, 6.15), yaw=180, scale=0.55))
            gl = mat("case_glass", "#dff3ff", 0.05)
            gl.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.15
            try:
                gl.surface_render_method = "BLENDED"
            except Exception:
                pass
            objs.append(box("case_glass", (-4.0, y - 1.82, 7.3), (8.0, 0.06, 2.6), gl, bevel=0))
        groups[side] = objs
    # cut at the locker fronts (a camera inside the locker depth would otherwise see a wall of locker)
    cutaway(groups["s"], (0, -WY + 1.6, 0), (0, 1, 0))
    cutaway(groups["n"], (0, WY - 1.6, 0), (0, -1, 0))
    # end walls: double doors with daylight windows + EXIT signs
    sky_c = "#cfeaff" if not night else "#24346e"
    win = emit_mat("end_window", sky_c, 1.6 if not night else 0.5)
    exitm = emit_mat("exit", "#ff3030", 3.0)
    blue_door = mat("end_door", "#3a6fd8", 0.45)
    for sgn in (-1, 1):
        B = Batch("end")
        xw = sgn * HX
        B.box((xw + sgn * 0.25, 0, HH / 2), (0.5, 2 * WY, HH), mat("end_wall", "#f6efe0", 0.75))
        for k in (-1, 1):
            B.box((xw - sgn * 0.15, k * 2.1, 4.3), (0.2, 4.0, 8.6), blue_door)
            B.box((xw - sgn * 0.3, k * 2.1, 5.8), (0.1, 2.6, 4.0), win)
        for k in (-1, 1):
            B.box((xw - sgn * 0.12, k * 6.3, 7.0), (0.15, 3.2, 5.0), win)
        B.box((xw - sgn * 0.3, 0, 9.8), (0.2, 2.6, 0.9), exitm)
        objs = B.build()
        cutaway(objs, (xw, 0, 0), (-sgn, 0, 0))
        if night:
            point((xw - sgn * 1.5, 0, 9.5), "#ff4040", 120.0, 0.5)
    # ceiling + light panels
    C = Batch("ceiling")
    C.box((0, 0, HH + 0.2), (2 * HX + 60, 2 * WY + 80, 0.4), mat("ceiling", "#f4f4f6", 0.8))
    for gx in range(-10, 11, 2):
        for gy in (-6.0, -3.0, 0.0, 3.0, 6.0):
            C.box((gx * 6.0 + 3.0, gy, HH - 0.02), (0.08, 18.0, 0.04), mat("grid", "#d9dbe2", 0.8))
    panel = emit_mat("panel", "#fffaf0", 3.5 * lights if lights > 0.2 else 0.25)
    for k in range(-5, 6):
        C.box((k * 11.5, 0.0, HH - 0.05), (7.0, 2.2, 0.1), panel)
    cobjs = C.build(shadows=False)
    cutaway(cobjs, (0, 0, HH), (0, 0, -1))
    for k in range(-5, 6):
        area_light((k * 11.5, 0.0, HH - 0.3), (7.0, 2.2), 900.0 * lights, "#fff4e6", shadow=(abs(k) <= 2))
    if night:
        for sgn in (-1, 1):
            area_light((sgn * (HX - 2.0), 0.0, 6.0), (2 * WY, HH), 600.0, "#7f97ff", shadow=False,
                       rot=(0, sgn * math.radians(90), 0))


# ------------------------------------------------------------------ cafeteria


def cafeteria(rng, lk):
    lights = lk.get("lights", 1.0)
    X0, X1, Y0, Y1, H = -32.0, 32.0, -16.0, 16.0, 13.0
    plane("caf_floor", X0 - 30, Y0 - 30, X1 + 30, Y1 + 30, 0.0,
          checker_mat("caf_floor", "#f6efe2", "#f2b880", 4.0, rough=0.2))
    cream = mat("caf_upper", "#fff4e2", 0.75)
    band = mat("caf_band", "#ff9a3c", 0.6)
    trim = mat("trim", "#ffffff", 0.5)
    steel = mat("steel", "#cdd3dc", 0.22)
    teal = mat("counter_front", "#22b3a4", 0.45)
    win = emit_mat("caf_window", "#cfeaff", 1.6)
    pcols = [mat("cposter%d" % i, c, 0.6) for i, c in enumerate(
        ("#ff5d5d", "#ffd23c", "#4fc3ff", "#7ee081", "#b48cff", "#ffffff"))]

    def wall(name, center, size, p, n, extra=None):
        B = Batch(name)
        cx, cy = center
        sx, sy = size
        B.box((cx, cy, 2.6), (sx, sy, 5.2), band)
        B.box((cx, cy, 5.2 + (H - 5.2) / 2), (sx, sy, H - 5.2), cream)
        if extra:
            extra(B)
        cutaway(B.build(), p, n)

    def back(B):                                       # serving line wall (y = Y0): kitchen pass, menu board
        B.box((4.0, Y0 + 0.3, 6.0), (24.0, 0.3, 4.0), mat("kitchen", "#e8ecf2", 0.3))
        for k in range(4):
            B.box((-6.0 + k * 6.5, Y0 + 0.6, 6.4), (5.6, 0.6, 0.15), steel)
        B.box((4.0, Y0 + 0.35, 10.2), (16.0, 0.3, 3.6), mat("menu", "#1f4d3a", 0.7))
        B.box((4.0, Y0 + 0.3, 10.2), (16.6, 0.25, 4.2), mat("menu_frame", "#8a5a33", 0.6))
        for k in range(4):
            B.box((-1.0 + k * 3.4, Y0 + 0.55, 9.4), (2.6, 0.05, 0.25), rng.choice(pcols))
        posters(B, rng, -30.0, -10.0, Y0 + 0.15, 6.5, 11.5, 1, pcols, every=(5, 7))
        posters(B, rng, 15.0, 30.0, Y0 + 0.15, 6.5, 11.5, 1, pcols, every=(5, 7))

    def side_windows(x, f):
        def fn(B):
            for k in range(4):
                yy = Y0 + 5.0 + k * 7.5
                B.box((x + f * 0.2, yy, 7.2), (0.1, 5.0, 5.0), win)
                B.box((x + f * 0.25, yy, 4.5), (0.6, 5.6, 0.3), trim)
        return fn

    wall("caf_back", (0, Y0 - 0.25), (X1 - X0, 0.5), (0, Y0, 0), (0, 1, 0), back)
    wall("caf_front", (0, Y1 + 0.25), (X1 - X0, 0.5), (0, Y1, 0), (0, -1, 0),
         lambda B: posters(B, rng, X0 + 2, X1 - 2, Y1 - 0.15, 6.5, 11.5, -1, pcols, every=(6, 9)))
    wall("caf_left", (X0 - 0.25, 0), (0.5, Y1 - Y0), (X0, 0, 0), (1, 0, 0), side_windows(X0, 1))
    wall("caf_right", (X1 + 0.25, 0), (0.5, Y1 - Y0), (X1, 0, 0), (-1, 0, 0), side_windows(X1, -1))
    # serving counter (front face at y = -5.0), sneeze guard, food pans
    B = Batch("counter")
    B.box((4.0, -5.8, 1.6), (20.0, 1.6, 3.2), teal)
    B.box((4.0, -5.8, 3.3), (20.6, 1.9, 0.2), steel)
    B.box((4.0, -6.1, 4.6), (19.0, 0.06, 0.08), steel)
    B.box((4.0, -5.0, 0.15), (20.0, 0.1, 0.3), mat("counter_kick", "#1b6f67", 0.5))
    foods = [mat("food%d" % i, c, 0.5) for i, c in enumerate(("#ffb43c", "#69c45a", "#c9774a", "#ffe066",
                                                               "#ff6b5d", "#f4f0e6"))]
    for k in range(8):
        B.box((-4.5 + k * 2.3, -5.9, 3.45), (2.0, 1.2, 0.12), steel)
        B.box((-4.5 + k * 2.3, -5.9, 3.55), (1.8, 1.0, 0.12), foods[k % len(foods)])
    for k in range(5):
        B.box((-5.0 + k * 0.4, -5.1, 3.5 + k * 0.05), (2.4, 1.6, 0.05), mat("tray_c", "#ff7a59", 0.5))
    cutaway(B.build(), (0, -6.7, 0), (0, 1, 0))
    gl = mat("guard", "#e8f6ff", 0.05)
    gl.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.18
    try:
        gl.surface_render_method = "BLENDED"
    except Exception:
        pass
    cutaway([box("guard", (4.0, -6.2, 5.0), (19.0, 0.05, 1.8), gl, bevel=0)], (0, -6.7, 0), (0, 1, 0))
    # tables with trays, bins, vending machines
    for ty in (5.0, 11.5):
        for tx in (-21.5, 21.5):
            grp = [place("caf_table", (tx, ty, 0.0), yaw=0)]
            for k in range(3):
                px = tx + rng.uniform(-5.5, 5.5)
                py = ty + rng.choice((-1.2, 1.2))
                grp.append(place("tray", (px, py, 3.15), yaw=rng.uniform(-10, 10), scale=1.1, shadows=False))
                bx = Batch("lunch")
                bx.box((px - 0.3, py, 3.35), (0.6, 0.6, 0.3), rng.choice(foods))
                bx.box((px + 0.45, py + 0.2, 3.45), (0.35, 0.35, 0.5), rng.choice(pcols))
                grp += bx.build(shadows=False)
            occluder(grp)
    for k, (bx, c) in enumerate(((-28.0, "#3b82f6"), (-25.5, "#22c55e"), (27.5, "#3b82f6"))):
        bb = Batch("bins")
        bb.box((bx, 14.3, 1.6), (2.0, 2.0, 3.2), mat("cbin%d" % k, c, 0.45))
        bb.build()
    place("vending", (22.0, 14.5, 0.0), yaw=180, occ=True)
    place("vending", (18.5, 14.5, 0.0), yaw=180, occ=True)
    C = Batch("caf_ceiling")
    C.box((0, 0, H + 0.2), (X1 - X0 + 60, Y1 - Y0 + 60, 0.4), mat("ceiling", "#f4f4f6", 0.8))
    panel = emit_mat("panel", "#fffaf0", 3.5 * lights)
    for gx in (-21.0, -7.0, 7.0, 21.0):
        for gy in (-8.0, 2.0, 11.0):
            C.box((gx, gy, H - 0.05), (6.0, 2.2, 0.1), panel)
    cutaway(C.build(shadows=False), (0, 0, H), (0, 0, -1))
    for gx in (-21.0, -7.0, 7.0, 21.0):
        for gy in (-8.0, 2.0, 11.0):
            area_light((gx, gy, H - 0.3), (6.0, 2.2), 700.0 * lights, "#fff4e6", shadow=(abs(gx) < 10 and gy < 5))


# ------------------------------------------------------------------ bedroom


def bedroom(rng, lk):
    X, Y, H = 12.0, 10.0, 10.0
    night = bool(lk.get("night")) or lk.get("name") in ("night", "horror")   # dark bedroom (2026-12-19)
    planks = (_noise_mat("planks", "#2a2320", "#211c19", scale=6.0, rough=0.6, bump=0.1, detail=2) if night
              else _noise_mat("planks", "#c98f58", "#b77c48", scale=6.0, rough=0.5, bump=0.1, detail=2))
    plane("room_floor", -X - 20, -Y - 20, X + 20, Y + 20, 0.0, planks)
    wallm = mat("room_wall", "#1c2330" if night else "#bfe6dc", 0.8)
    stripe = mat("room_stripe", "#2b3446" if night else "#ffd166", 0.6)
    trim = mat("trim", "#353c4b" if night else "#ffffff", 0.5)
    pcols = [mat("rposter%d" % i, c, 0.6) for i, c in enumerate(
        ("#3a2a2e", "#232b3a", "#33301f", "#2c2438", "#1f3330", "#3a3d45") if night else
        ("#ff6f59", "#4361ee", "#ffd23f", "#7b2cbf", "#06d6a0", "#ffffff"))]

    def wall(name, c, size, p, n, extra=None):
        B = Batch(name)
        B.box((c[0], c[1], H / 2), (size[0], size[1], H), wallm)
        B.box((c[0], c[1], 3.4), (size[0] + 0.02, size[1] + 0.02, 0.5), stripe)
        B.box((c[0], c[1], 0.25), (size[0] + 0.04, size[1] + 0.04, 0.5), trim)
        objs = B.build()
        if extra:
            objs += extra()
        cutaway(objs, p, n)

    def back():                                  # y = -Y: mirror (centre), window (right), posters
        out = []
        out.append(mirror((0.0, -Y + 0.46, 4.6), 3.6, 7.2, dark=night))
        fr = Batch("mirror_frame")
        wood = mat("frame_wood", "#2f2a26" if night else "#8a5a33", 0.5)
        fr.box((0.0, -Y + 0.25, 4.6), (4.2, 0.3, 7.8), wood)
        out += fr.build()
        wb = Batch("window")
        wb.box((7.0, -Y + 0.3, 5.6), (5.0, 0.1, 4.4), emit_mat("bedroom_sky", "#16233c" if night else "#bfe6ff",
                                                                  0.5 if night else 1.8))
        wb.box((7.0, -Y + 0.35, 5.6), (5.4, 0.2, 0.25), trim)
        wb.box((7.0, -Y + 0.35, 5.6), (0.25, 0.2, 4.8), trim)
        wb.box((4.1, -Y + 0.5, 5.4), (1.0, 0.4, 6.0), mat("curtain", "#4a222b" if night else "#ff5d73", 0.8))
        wb.box((9.9, -Y + 0.5, 5.4), (1.0, 0.4, 6.0), mat("curtain", "#4a222b" if night else "#ff5d73", 0.8))
        posters(wb, rng, -10.5, -3.0, -Y + 0.1, 4.2, 8.8, 1, pcols, every=(3.4, 4.0))
        out += wb.build()
        return out

    def left():                                  # x = -X: bed
        bb = Batch("bed")
        bb.box((-X + 3.4, -3.0, 0.9), (6.4, 10.5, 1.8), mat("bed_frame", "#2a2420" if night else "#8a5a33", 0.6))
        bb.box((-X + 3.4, -3.0, 2.1), (6.0, 10.0, 0.8), mat("mattress", "#aeb3bd" if night else "#ffffff", 0.7))
        bb.box((-X + 3.4, -1.6, 2.6), (6.2, 7.4, 0.3), mat("blanket", "#1f2838" if night else "#3f7be0", 0.75))
        bb.box((-X + 3.4, -7.0, 2.8), (4.0, 1.6, 0.8), mat("pillow", "#b9bcc6" if night else "#fff8e6", 0.8))
        bb.box((-X + 0.4, -3.0, 2.8), (0.5, 10.6, 5.6), mat("headboard", "#2a2420" if night else "#8a5a33", 0.6))
        for k in range(3):
            bb.box((-X + 0.1, 3.0 + k * 2.6, 7.0), (0.08, 2.0, 2.6), rng.choice(pcols))
        return bb.build()

    def right():                                 # x = +X: desk, shelf, lamp
        out = [place("bookshelf", (X - 1.4, -6.5, 0.0), yaw=-90, scale=0.9)]
        db = Batch("desk")
        wood = mat("desk_wood", "#3a2f26" if night else "#e0a868", 0.5)
        db.box((X - 1.8, 2.5, 3.0), (3.2, 6.0, 0.3), wood)
        for dy in (-0.3, 5.3):
            db.box((X - 1.8, dy, 1.45), (3.0, 0.3, 2.9), wood)
        db.box((X - 1.6, 1.0, 3.9), (1.2, 1.6, 1.4), mat("monitor", "#202631", 0.4))
        db.box((X - 2.0, 1.0, 3.9), (0.05, 1.4, 1.1), emit_mat("screen", "#5ec8ff", 1.2))
        db.box((X - 1.8, 4.3, 3.5), (0.6, 0.6, 0.7), mat("lamp", "#2a2a2a" if night else "#ffcf4d", 0.5))
        for k in range(3):
            db.box((X - 0.1, -1.0 + k * 3.0, 7.0), (0.08, 2.2, 2.8), rng.choice(pcols))
        out += db.build()
        point((X - 1.8, 4.3, 4.6), "#6b7a99" if night else "#ffcf8a", 25.0 if night else 120.0, 0.4)
        return out

    wall("room_back", (0, -Y - 0.25), (2 * X, 0.5), (0, -Y, 0), (0, 1, 0), back)
    def front():                                 # y = +Y: bedroom door, posters, hamper (seen in the mirror POV)
        fb = Batch("room_front_dressing")
        fb.box((-6.0, Y - 0.15, 4.0), (4.6, 0.3, 8.2), trim)
        fb.box((-6.0, Y - 0.3, 3.9), (3.8, 0.2, 7.8), mat("room_door", "#2f333c" if night else "#f2f2ee", 0.5))
        fb.box((-4.7, Y - 0.45, 3.8), (0.25, 0.2, 0.25), mat("knob", "#7a6a3a" if night else "#d4a017", 0.3))
        posters(fb, rng, -2.0, 10.5, Y - 0.1, 4.2, 8.8, -1, pcols, every=(3.2, 4.0))
        fb.box((8.0, Y - 1.5, 1.2), (2.2, 2.2, 2.4), mat("hamper", "#233039" if night else "#7bdff2", 0.7))
        return fb.build()

    wall("room_front", (0, Y + 0.25), (2 * X, 0.5), (0, Y, 0), (0, -1, 0), front)
    wall("room_left", (-X - 0.25, 0), (0.5, 2 * Y), (-X, 0, 0), (1, 0, 0), left)
    wall("room_right", (X + 0.25, 0), (0.5, 2 * Y), (X, 0, 0), (-1, 0, 0), right)
    rb = Batch("rug")
    rb.cone((0.0, -2.0, 0.0), 4.6, 4.6, 0.06, mat("rug", "#2a303c" if night else "#ff8fab", 0.95), sides=28)
    rb.cone((0.0, -2.0, 0.0), 3.0, 3.0, 0.08, mat("rug2", "#1c222c" if night else "#ffd6e0", 0.95), sides=28)
    rb.build(shadows=False)
    bb = Batch("beanbag")                        # the beanbag Leo saves for his best friend (cold_turkey)
    bb.cone((-5.2, 2.0, 0.0), 1.6, 1.3, 1.1, mat("beanbag", "#2f2e36" if night else "#f2c230", 0.85), sides=14)
    bb.cone((-5.2, 2.0, 1.1), 1.3, 0.5, 0.6, mat("beanbag", "#2f2e36" if night else "#f2c230", 0.85), sides=14)
    bb.build()
    tb = Batch("toys")
    tb.box((5.5, 6.5, 1.0), (3.0, 2.0, 2.0), mat("toybox", "#2a1f25" if night else "#ef476f", 0.6))
    tb.box((5.5, 6.5, 2.05), (3.1, 2.1, 0.15), mat("toybox_lid", "#3a3230" if night else "#ffd166", 0.6))
    tb.cone((3.2, 6.8, 0.0), 0.8, 0.8, 1.6, mat("ball", "#24332f" if night else "#06d6a0", 0.5), sides=12)
    tb.build()
    C = Batch("room_ceiling")
    C.box((0, 0, H + 0.2), (2 * X + 40, 2 * Y + 40, 0.4), mat("ceiling", "#2a2d35" if night else "#fbfbfb", 0.8))
    C.cone((0.0, 0.0, H - 0.25), 1.6, 1.4, 0.25, emit_mat("ceil_lamp", "#7f8aa3" if night else "#fff7e8",
                                                             0.15 if night else 2.5), sides=20)
    cutaway(C.build(shadows=False), (0, 0, H), (0, 0, -1))
    if night:                                    # dim cold key from the camera side: faces stay readable
        point((0.0, 3.0, 6.0), "#8fa8d8", 180.0, 0.9)
        area_light((7.0, -Y + 1.0, 5.6), (5.0, 4.4), 200.0, "#9fb8ff", shadow=False, rot=(math.radians(90), 0, 0))
    else:
        area_light((0.0, 0.0, H - 0.4), (5.0, 5.0), 900.0, "#fff1e0", shadow=True, square=True)
        area_light((7.0, -Y + 1.0, 5.6), (5.0, 4.4), 500.0, "#d9efff", shadow=False, rot=(math.radians(90), 0, 0))


# ------------------------------------------------------------------ park


def _round_tree(B, x, y, s, leaf, trunk, rng):
    B.cone((x, y, 0), 0.5 * s, 0.4 * s, 3.2 * s, trunk, 6)
    for k in range(3):
        ox, oy = rng.uniform(-1, 1) * s, rng.uniform(-1, 1) * s
        z = (3.0 + k * 1.3) * s
        r = (2.8 - k * 0.5) * s
        B.cone((x + ox, y + oy, z), r, r * 0.9, 1.4 * s, leaf, 9, rng.uniform(0, 1))
        B.cone((x + ox, y + oy, z + 1.4 * s), r * 0.9, r * 0.35, 1.2 * s, leaf, 9, rng.uniform(0, 1))


def park(rng, lk):
    lawn = grass_mat("park_lawn")
    plane("park_lawn", -900, -900, 900, 900, 0.0, lawn)
    path = _noise_mat("park_path", "#e6d6b8", "#efe2c6", scale=30.0, rough=0.9, speck="#b9a888", bump=0.1)
    G = Batch("paths")
    G.box((0, 0, 0.04), (400.0, 6.0, 0.08), path)
    G.box((-30.0, -40.0, 0.04), (6.0, 80.0, 0.08), path)
    G.box((26.0, 30.0, 0.04), (6.0, 60.0, 0.08), path)
    G.cone((28.0, -24.0, 0.0), 9.0, 9.0, 0.12, mat("pond_rim", "#c9c2b3", 0.8), sides=28)
    G.cone((28.0, -24.0, 0.0), 8.2, 8.2, 0.16, mat("pond", "#3aa7e8", 0.08), sides=28)
    beds = [mat("bed%d" % i, c, 0.8) for i, c in enumerate(("#ff5d8f", "#ffd23f", "#b388ff", "#ff8c42"))]
    for (x, y) in ((-12.0, 6.5), (14.0, 6.5), (-12.0, -6.5), (40.0, 6.5)):
        G.box((x, y, 0.2), (6.0, 2.2, 0.4), mat("soil", "#6a3e2a", 0.95))
        for k in range(10):
            G.cone((x + rng.uniform(-2.6, 2.6), y + rng.uniform(-0.8, 0.8), 0.35), 0.35, 0.0, 0.5,
                   rng.choice(beds), 6)
    G.build()
    place("playground", (2.0, -40.0, 0.0), yaw=0, scale=0.42)
    for x in (-22.0, -6.0, 10.0, 34.0):
        place("park_bench", (x, -4.6, 0.0), yaw=180, occ=True)
    for x in (-18.0, 18.0):
        place("bin", (x + 3.0, -4.5, 0.0), yaw=0, occ=True)
    for (x, y) in ((-16.0, 16.0), (14.0, 18.0), (40.0, 14.0)):
        place("picnic", (x, y, 0.0), yaw=rng.uniform(-20, 20), occ=True)
    for x in (-40.0, -8.0, 22.0, 52.0):
        place("lamp", (x, 4.2, 0.1), yaw=0, scale=0.9, occ=True)
        place("lamp", (x + 16, -4.2, 0.1), yaw=180, scale=0.9, occ=True)
    T = Batch("park_trees")
    leaf = mat("tree_leaf", "#3fa548", 0.8)
    leaf2 = mat("tree_leaf2", "#5cc24a", 0.8)
    pine = mat("pine", "#2f6b48", 0.85)
    trunk = mat("tree_trunk", "#7a4a2c", 0.9)
    for i in range(70):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(22, 90)
        x, y = math.cos(a) * r, math.sin(a) * r
        if abs(y) < 9 or (abs(x - 2) < 26 and -62 < y < -18) or math.hypot(x - 28, y + 24) < 12:
            continue
        if y > 0 and abs(x) < 10 + 0.3 * y:
            continue
        if rng.random() < 0.65:
            _round_tree(T, x, y, rng.uniform(1.0, 1.6), rng.choice((leaf, leaf2)), trunk, rng)
        else:
            lowpoly_pine(T, x, y, rng.uniform(1.3, 2.0), pine, trunk, rot=rng.uniform(0, 1))
    for i in range(110):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(100, 300)
        _round_tree(T, math.cos(a) * r, math.sin(a) * r, rng.uniform(1.8, 3.0), rng.choice((leaf, leaf2, pine)),
                    trunk, rng)
    T.build()
    for i, x in enumerate((-160.0, -80.0, 0.0, 80.0, 160.0)):
        place(M["houses"][i % 3], (x, -150.0, 0), yaw=0, scale=1.1, shadows=False)
        place(M["houses"][(i + 1) % 3], (x + 40, 160.0, 0), yaw=180, scale=1.1, shadows=False)


# ------------------------------------------------------------------ school front (sidewalk, road, school)


def school_front(rng, lk):
    lawn = grass_mat("sf_lawn")
    concrete = concrete_mat("sf_concrete")
    asphalt = asphalt_mat("sf_asphalt")
    plane("sf_lawn", -900, -900, 900, 900, 0.0, lawn)
    yellow, white = mat("yline", "#f2c230", 0.6), mat("white", "#f6f6f4", 0.55)
    G = Batch("sf_ground")
    G.box((0, 0.25, 0.08), (900.0, 9.5, 0.16), concrete)                      # main sidewalk y -4.5 .. 5
    for k in range(-60, 61):
        G.box((k * 6.0, 0.25, 0.165), (0.12, 9.5, 0.01), mat("joint", "#a9a5b0", 0.9))
    G.box((0, -4.7, 0.12), (900.0, 0.5, 0.24), mat("curb", "#e2dfe6", 0.8))
    G.box((0, -13.5, 0.03), (900.0, 17.0, 0.06), asphalt)                     # road y -22 .. -5
    G.box((0, -13.3, 0.07), (900.0, 0.25, 0.02), yellow)
    G.box((0, -13.75, 0.07), (900.0, 0.25, 0.02), yellow)
    for k in range(-40, 41):
        G.box((k * 9.0, -5.8, 0.07), (4.0, 0.25, 0.02), white)
    for k in range(10):                                                       # crosswalk at x = 34
        G.box((34.0, -6.5 - k * 1.6, 0.075), (6.0, 0.8, 0.02), white)
    G.box((0, -24.0, 0.08), (900.0, 4.0, 0.16), concrete)                     # far sidewalk
    G.box((0, -31.0, 0.08), (12.0, 10.0, 0.16), concrete)                     # walk to the doors
    G.build()
    # school building: two storeys of red brick, white trim, rows of windows, entrance with canopy
    brick = _brick_mat("school_brick", "#c4523f", "#b14634", "#efe2da", scale=1.4)
    trim = mat("trim", "#ffffff", 0.5)
    glass = emit_mat("school_glass", "#bfe3ff", 1.1)
    frame = mat("frame", "#f4f4f4", 0.5)
    Y0, W, H = -36.0, 150.0, 24.0
    B = Batch("school")
    B.box((0, Y0 - 12.0, H / 2), (W, 24.0, H), brick)
    B.box((0, Y0 + 0.1, H + 0.6), (W + 1.0, 1.2, 1.2), trim)
    B.box((0, Y0 + 0.1, 11.8), (W, 0.6, 0.5), trim)
    for row, z in enumerate((6.0, 17.6)):
        for k in range(-11, 12):
            x = k * 6.4
            if (row == 0 and abs(x) < 9) or (row == 1 and abs(x) < 18):
                continue
            B.box((x, Y0 + 0.08, z), (4.4, 0.25, 4.6), frame)
            B.box((x, Y0 + 0.2, z), (3.8, 0.1, 4.0), glass)
            B.box((x, Y0 + 0.24, z), (0.18, 0.1, 4.0), frame)
            B.box((x, Y0 + 0.5, z - 2.5), (4.8, 1.0, 0.3), trim)
    # entrance: pillars, canopy, glass doors, steps
    B.box((0, Y0 + 0.2, 4.8), (11.0, 0.4, 9.6), frame)
    for k in (-1, 1):
        B.box((k * 2.4, Y0 + 0.3, 4.3), (4.4, 0.2, 8.6), glass)
        B.box((k * 6.6, Y0 + 5.0, 5.5), (1.2, 1.2, 11.0), trim)
    B.box((0, Y0 + 3.0, 11.2), (16.0, 7.0, 0.8), trim)
    for k in range(3):
        B.box((0, Y0 + 1.0 + k * 1.0, 0.25 + k * 0.4), (14.0 - k * 0.0, 2.0, 0.5 + k * 0.8), concrete)
    B.box((0, Y0 + 0.3, 15.0), (30.0, 0.3, 4.0), mat("school_sign", "#1d4ed8", 0.5))
    B.build()
    text("MAPLE HILL SCHOOL", (0, Y0 + 0.5, 15.0), 2.2, "#ffffff", rot=(math.radians(90), 0, math.radians(180)))
    # grounds between the road and the school: hedges, flagpole, sign, trees, bike rack, bus
    flag = Batch("flag")
    flag.box((-22.0, -29.0, 9.0), (0.35, 0.35, 18.0), mat("pole", "#d9dde5", 0.3))
    flag.box((-20.2, -29.0, 16.4), (3.4, 0.08, 2.2), mat("flag", "#ef4444", 0.6))
    flag.box((-21.3, -29.0, 16.95), (1.2, 0.09, 1.1), mat("flag2", "#2563eb", 0.6))
    flag.box((24.0, -27.5, 2.6), (12.0, 0.6, 3.4), mat("signboard", "#14532d", 0.6))
    flag.box((19.0, -27.5, 0.8), (0.6, 0.6, 1.6), concrete)
    flag.box((29.0, -27.5, 0.8), (0.6, 0.6, 1.6), concrete)
    for k in range(6):
        flag.box((-40.0 + k * 1.4, -29.5, 1.0), (0.15, 2.4, 2.0), mat("rack", "#64748b", 0.4))
    flag.build()
    text("WELCOME BACK!", (24.0, -27.15, 3.0), 1.1, "#fde047", rot=(math.radians(90), 0, math.radians(180)))
    for x in (-62.0, -48.0, 46.0, 62.0):
        place("hedge", (x, -30.0, 0.1), yaw=0, scale=0.6)
    school_bus((58.0, -18.0, 0.06), yaw=180)            # parked bus at the curb, far right
    T = Batch("sf_trees")
    leaf, leaf2 = mat("tree_leaf", "#3fa548", 0.8), mat("tree_leaf2", "#5cc24a", 0.8)
    trunk = mat("tree_trunk", "#7a4a2c", 0.9)
    for x in (-74.0, -36.0, 38.0, 76.0):
        _round_tree(T, x, -29.0, 1.3, leaf, trunk, rng)
    # near side (+y): front lawns, trees, houses (reverse shots look this way)
    for x in (-100.0, -78.0, -56.0, -36.0, 38.0, 58.0, 80.0, 102.0):
        _round_tree(T, x + rng.uniform(-3, 3), 11.0 + rng.uniform(-1, 2), rng.uniform(1.1, 1.5),
                    rng.choice((leaf, leaf2)), trunk, rng)
    for i in range(120):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(130, 320)
        _round_tree(T, math.cos(a) * r, math.sin(a) * r, rng.uniform(1.8, 3.0), rng.choice((leaf, leaf2)), trunk, rng)
    T.build()
    for i, x in enumerate((-130.0, -75.0, -20.0, 35.0, 90.0, 145.0)):
        place(M["houses"][i % 3], (x, 82.0, 0), yaw=180, scale=1.0)
    for x in (-62.0, -36.0, 40.0, 66.0):
        place("lamp", (x, 4.4, 0.18), yaw=180, scale=0.9, occ=True)
    place("bin", (-30.0, 4.0, 0.16), occ=True)
    bs = Batch("busstop")                                 # bus stop: pole + sign + bench
    bs.box((12.0, -3.8, 4.0), (0.2, 0.2, 8.0), mat("pole2", "#94a3b8", 0.3))
    bs.box((12.0, -3.8, 7.4), (1.6, 0.1, 1.2), mat("busstop", "#facc15", 0.5))
    bs.build()
    place("park_bench", (30.0, 3.9, 0.16), yaw=180, occ=True)
    for x in (-40.0, 70.0):
        place("mailbox", (x, 4.2, 0.16), yaw=180, occ=True)


def school_bus(loc=(0, 0, 0), yaw=0.0):
    """Blocky Roblox-style school bus, front toward +x at yaw 0, 38 x 8.6 x 10.5 studs. Returns the root empty."""
    root = bpy.data.objects.new("bus", None)
    bpy.context.scene.collection.objects.link(root)
    yel, blk = mat("bus_yellow", "#ffb81c", 0.45), mat("bus_black", "#1b1b1f", 0.5)
    glass = mat("bus_glass", "#1f3550", 0.08, emit=0.05, spec=0.9)
    white, red = mat("bus_white", "#f4f4f2", 0.5), mat("bus_red", "#e02424", 0.4)
    chrome, light = mat("bus_chrome", "#d6dbe2", 0.2), emit_mat("bus_light", "#fff2c0", 3.0)
    B = Batch("bus_body")
    L, W, H, z0 = 30.0, 8.6, 8.4, 1.6
    B.box((-2.0, 0, z0 + H / 2), (L, W, H), yel)                         # cabin
    B.box((-2.0, 0, z0 + H + 0.25), (L - 0.4, W - 0.4, 0.5), white)       # roof
    B.box((15.5, 0, z0 + 2.4), (5.0, W - 0.6, 4.8), yel)                  # hood
    B.box((18.1, 0, z0 + 1.0), (0.6, W + 0.2, 1.2), blk)                  # bumper
    B.box((-17.3, 0, z0 + 1.0), (0.6, W + 0.2, 1.2), blk)
    B.box((13.05, 0, z0 + 6.6), (0.12, W - 1.4, 3.2), glass)              # windshield
    for side in (-1, 1):
        y = side * (W / 2 + 0.03)
        for k in range(8):                                              # passenger windows
            B.box((-14.5 + k * 3.35, y, z0 + 6.4), (2.7, 0.08, 2.6), glass)
        for zz in (z0 + 4.4, z0 + 2.6, z0 + 0.9):                        # black rub rails
            B.box((-2.0, y, zz), (L, 0.1, 0.32), blk)
        B.box((12.0, y, z0 + 4.2), (1.6, 0.1, 6.6), glass)               # door
    B.box((-17.25, 0, z0 + 6.4), (0.1, W - 2.0, 2.6), glass)             # back window
    for side in (-1, 1):
        B.box((18.0, side * 3.2, z0 + 2.6), (0.15, 1.0, 0.8), light)      # headlights
        B.box((13.0, side * 4.0, z0 + H + 0.15), (0.5, 0.8, 0.4), red)    # roof lamps
        B.box((-17.0, side * 4.0, z0 + H + 0.15), (0.5, 0.8, 0.4), red)
    B.box((-6.0, -(W / 2 + 0.6), z0 + 5.0), (0.15, 1.2, 1.2), red)        # stop arm
    B.box((-2.0, 0, z0 - 0.3), (L + 2.0, W - 1.0, 0.6), blk)              # chassis
    for o in B.build():
        o.parent = root
    for wx in (12.5, -11.0):                                              # wheels
        for side in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=1.7, depth=1.2,
                                                location=(wx, side * (W / 2 - 0.3), 1.7),
                                                rotation=(math.radians(90), 0, 0))
            w = bpy.context.active_object
            w.data.materials.append(blk)
            w.parent = root
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.8, depth=1.25,
                                                location=(wx, side * (W / 2 - 0.3), 1.7),
                                                rotation=(math.radians(90), 0, 0))
            h = bpy.context.active_object
            h.data.materials.append(chrome)
            h.parent = root
    t = text("SCHOOL BUS", (14.2, 0, z0 + H - 0.4), 1.0, "#111111", rot=(math.radians(90), 0, math.radians(90)))
    t.parent = root
    root.location = loc
    root.rotation_euler = (0, 0, math.radians(yaw))
    return root


def turkey(loc=(0, 0, 0), yaw=0.0, scale=1.0, style="turkey"):
    """Blocky Roblox-style turkey, faces +y at yaw 0, ~3.6 studs tall (a kid-sized character). Root empty."""
    root = bpy.data.objects.new("turkey", None)
    bpy.context.scene.collection.objects.link(root)
    if style == "pigeon":                                   # grey pigeon: same build, no fan, pink feet
        brown, dark = mat("pg_body", "#8c94a3", 0.7), mat("pg_dark", "#5d6573", 0.7)
    else:
        brown, dark = mat("tk_brown", "#7a4a26", 0.7), mat("tk_dark", "#4e2e16", 0.7)
    orange, red = mat("tk_orange", "#f39a1e", 0.5), mat("tk_red", "#d9262c", 0.5)
    yel, white, blk = mat("tk_yellow", "#f6c445", 0.5), mat("tk_white", "#ffffff", 0.4), mat("tk_black", "#111111", 0.4)
    B = Batch("turkey")
    B.box((0, 0, 1.75), (1.9, 2.1, 1.7), brown)                    # body
    B.box((0, 0.2, 2.5), (1.6, 1.6, 0.4), brown)
    B.box((0, 0.95, 2.75), (0.7, 0.7, 1.2), brown)                 # neck
    B.box((0, 1.1, 3.45), (0.85, 0.85, 0.8), dark)                 # head
    B.box((0, 1.65, 3.4), (0.3, 0.45, 0.25), orange)               # beak
    B.box((0, 1.6, 3.05), (0.22, 0.2, 0.55), red)                  # wattle
    for sx in (-1, 1):
        B.box((sx * 0.3, 1.5, 3.62), (0.2, 0.06, 0.2), white)      # eyes
        B.box((sx * 0.3, 1.53, 3.62), (0.1, 0.04, 0.12), blk)
        B.box((sx * 1.0, 0.0, 1.85), (0.3, 1.4, 1.1), dark)        # wings
        B.box((sx * 0.45, 0.1, 0.45), (0.22, 0.22, 0.9), orange)   # legs
        B.box((sx * 0.45, 0.35, 0.06), (0.5, 0.7, 0.12), orange)   # feet
    cols = [red, orange, yel, brown, yel, orange, red]
    for k in (range(7) if style != "pigeon" else ()):             # fan tail
        a = math.radians(-75 + k * 25)
        r_ = 1.9
        cx, cz = math.sin(a) * r_, 2.3 + math.cos(a) * r_
        for j, c in enumerate((cols[k], dark)):
            B.box((cx * (1 - 0.18 * j), -1.15 - 0.05 * j, cz - (cz - 2.3) * 0.18 * j),
                  (0.75, 0.15, 2.2 - 0.6 * j), c, yaw=0)
    for o in B.build():
        o.parent = root
    # tilt each fan feather outward
    root.location = loc
    root.rotation_euler = (0, 0, math.radians(yaw))
    root.scale = (scale, scale, scale)
    return root


def build(name, rng, lk):
    {"school_hall": school_hall, "cafeteria": cafeteria, "bedroom": bedroom, "park": park,
     "school_front": school_front}[name](rng, lk)
