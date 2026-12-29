"""Models the sport bike and its rider in Blender and embeds them in index.html.

    blender -b --factory-startup -P tools/build_bike.py            # build + embed
    blender -b --factory-startup -P tools/build_bike.py -- out.png # preview renders only

Points are written (x, s, z): x = side, s = forward, z = up, in metres.
Blender's front is -Y, so P() flips s; glTF export then turns it into the game's +Z.
"""
import math, os, sys
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack
bpy.ops.wm.read_factory_settings(use_empty=True)
COL = bpy.context.scene.collection
R, AXLE = .34, .75                      # wheel radius, axle distance from the middle
RAKE = math.radians(24)                 # steering axis leans back; it passes through the front axle

def material(name, rgb, rough, metal, emit=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if name == 'paint': b.inputs['Coat Weight'].default_value = 1
    if emit:
        b.inputs['Emission Color'].default_value = (*rgb, 1); b.inputs['Emission Strength'].default_value = emit
    return m
M = {n: material(n, *a) for n, a in {
    'paint': ((0, .30, .48), .3, .5), 'glass': ((.01, .013, .018), .05, .3), 'trim': ((.014, .014, .017), .5, .1),
    'rubber': ((.02, .02, .022), .85, 0), 'rim': ((.03, .03, .035), .35, .7), 'accent': ((.80, .03, .16), .4, .1),
    'alloy': ((.62, .63, .66), .36, .9), 'engine': ((.09, .09, .10), .45, .8), 'steel': ((.42, .40, .38), .28, 1),
    'disc': ((.3, .3, .31), .35, 1), 'gold': ((.75, .50, .16), .3, .9), 'suit': ((.028, .030, .036), .55, 0),
    'suit2': ((.62, .65, .68), .5, 0), 'glove': ((.012, .012, .014), .7, 0), 'seat': ((.016, .016, .018), .8, 0),
    'head': ((1, .95, .8), .2, 0, 3), 'tail': ((.8, .01, .03), .2, 0, 2), 'plate': ((.7, .7, .66), .5, 0)}.items()}
P = lambda p: (p[0], -p[1], p[2])
L = lambda a, b, t: a + (b - a) * t

def obj(name, verts, faces, mat):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.materials.append(M[mat])
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); COL.objects.link(o); return o
def apply_mods(o):
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = me
def spline(st, k):
    """Catmull-Rom through tuples of numbers, k steps per span"""
    out = []
    for i in range(len(st) - 1):
        a, b, c, d = st[max(i - 1, 0)], st[i], st[i + 1], st[min(i + 2, len(st) - 1)]
        for j in range(k):
            t = j / k
            out.append(tuple(.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - w) * t * t + (3 * q - p - 3 * r + w) * t ** 3) for p, q, r, w in zip(a, b, c, d)))
    return out + [tuple(st[-1])]
def skin(rings, name, mat):
    K = len(rings[0]); v = [p for r in rings for p in r]; n = len(rings)
    f = [(i * K + k, i * K + (k + 1) % K, (i + 1) * K + (k + 1) % K, (i + 1) * K + k) for i in range(n - 1) for k in range(K)]
    return obj(name, v, f + [tuple(range(K)), tuple((n - 1) * K + k for k in range(K))], mat)
def hull(st, mat, seg=24, k=3, x0=0, name='hull'):
    """bodywork: stations (s, half width, bottom z, widest z, top z, squareness)"""
    rings = []
    for s, w, zb, zm, zt, n in spline(st, k):
        r = []
        for i in range(seg):
            t = i / seg * math.tau; c, q = math.cos(t), math.sin(t)
            r.append(P((x0 + max(w, .002) * math.copysign(abs(c) ** (2 / n), c), s, zm + (zt - zm if q > 0 else zm - zb) * math.copysign(abs(q) ** (2 / n), q))))
        rings.append(r)
    return skin(rings, name, mat)
def tube(pts, mat, seg=10, k=3, square=2, name='tube'):
    """limb, pipe or beam: points (x, s, z, radius across, radius in plane)"""
    pts = [p if len(p) == 5 else (*p, p[3]) for p in pts]
    c = spline(pts, k) if k > 1 else pts
    rings, side = [], None
    for i, p in enumerate(c):
        d = (Vector(P(c[min(i + 1, len(c) - 1)])) - Vector(P(c[max(i - 1, 0)]))).normalized()
        side = ((side or Vector((1, 0, 0)) if abs(d.x) < .9 or side else Vector((0, 1, 0))))
        side = (side - d * side.dot(d)).normalized(); up = d.cross(side)
        rings.append([tuple(Vector(P(p)) + side * p[3] * math.copysign(abs(math.cos(t)) ** (2 / square), math.cos(t)) + up * p[4] * math.copysign(abs(math.sin(t)) ** (2 / square), math.sin(t)))
                      for t in (j / seg * math.tau for j in range(seg))])
    return skin(rings, name, mat)
def ball(c, r, mat, rot=(0, 0, 0), seg=14):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2 + 2, location=P(c), rotation=rot)
    o = bpy.context.object; o.scale = r; o.data.materials.append(M[mat])
    for p in o.data.polygons: p.use_smooth = True
    return o
def cyl(c, r, d, mat, axis='x', seg=24, bevel=.004):
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=d, location=P(c), rotation={'x': (0, math.pi / 2, 0), 's': (math.pi / 2, 0, 0), 'z': (0, 0, 0)}[axis])
    o = bpy.context.object; o.data.materials.append(M[mat])
    if bevel: b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = 2; b.limit_method = 'ANGLE'; apply_mods(o)
    return o
def box(size, c, mat, bevel=.01, tilt=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=P(c), rotation=(tilt, 0, 0))
    o = bpy.context.object; o.scale = size; bpy.ops.object.transform_apply(location=False, rotation=False)
    o.data.materials.append(M[mat])
    if bevel: b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = 2; apply_mods(o)
    return o
def drape(o, view, fn, nu, nv, mat, lift):
    """lay a strip over bodywork; fn(u, v) gives (x, z) from the front or rear, (s, z) from a side"""
    tree = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get()); pts = []
    for j in range(nv + 1):
        for i in range(nu + 1):
            a, b = fn(i / nu, j / nv)
            q, d = {'front': ((a, -6, b), (0, 1, 0)), 'rear': ((a, 6, b), (0, -1, 0)), 'left': ((-6, -a, b), (1, 0, 0)), 'right': ((6, -a, b), (-1, 0, 0))}[view]
            h, n, *_ = tree.ray_cast(Vector(q), Vector(d))
            pts.append(None if h is None else h + (n if n.dot(Vector(d)) < 0 else -n) * lift)
    W = nu + 1
    f = [(j * W + i, j * W + i + 1, (j + 1) * W + i + 1, (j + 1) * W + i) for j in range(nv) for i in range(nu)]
    p = obj('drape', [q or (0, 0, 0) for q in pts], [q for q in f if all(pts[k] is not None for k in q)], mat)
    want = Vector({'front': (0, -1, 0), 'rear': (0, 1, 0), 'left': (-1, 0, 0), 'right': (1, 0, 0)}[view])
    if sum(q.normal.dot(want) for q in p.data.polygons) < 0: p.data.flip_normals()
    return p
def join(objs, name, angle=45):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.object; o.name = o.data.name = name
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle)); return o
def fuse(objs, name, tris, voxel=.011):
    """melt overlapping volumes into one smooth skin"""
    o = join(objs, name)
    r = o.modifiers.new('r', 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = voxel
    s = o.modifiers.new('s', 'SMOOTH'); s.factor = .5; s.iterations = 7
    apply_mods(o)
    d = o.modifiers.new('d', 'DECIMATE'); d.ratio = min(1, tris / (2 * len(o.data.polygons))); apply_mods(o)
    for p in o.data.polygons: p.use_smooth = True
    return o
SIDES = (-1, 1)

# ---------------------------------------------------------------- bodywork
cowl = hull([(.86, .012, .855, .872, .888, 2), (.83, .070, .815, .868, .912, 2.1), (.74, .130, .775, .872, .960, 2.2), (.60, .185, .755, .875, 1.005, 2.3),
             (.45, .212, .735, .870, 1.020, 2.4), (.33, .205, .715, .850, .985, 2.4), (.24, .180, .720, .835, .940, 2.4)], 'paint')
belly = hull([(.375, .100, .52, .62, .74, 2.6), (.345, .165, .40, .60, .79, 2.8), (.25, .198, .315, .58, .83, 3), (.10, .205, .275, .53, .80, 3),
              (-.04, .190, .265, .46, .66, 3), (-.17, .160, .265, .39, .52, 2.8), (-.30, .110, .275, .34, .41, 2.4), (-.34, .040, .30, .34, .37, 2)], 'paint')
screen = hull([(.77, .030, .92, .94, .952, 2), (.68, .105, .93, .97, 1.028, 2.1), (.56, .142, .95, .99, 1.102, 2.1), (.45, .145, .96, 1.00, 1.150, 2.1), (.40, .138, .96, 1.00, 1.158, 2.1)], 'glass')
tank = hull([(.36, .075, .80, .86, .915, 2.3), (.30, .130, .78, .87, .985, 2.4), (.17, .168, .76, .88, 1.035, 2.5), (.04, .165, .76, .87, 1.020, 2.5),
             (-.07, .120, .76, .84, .955, 2.4), (-.14, .085, .76, .82, .880, 2.3)], 'paint')
seat = hull([(-.08, .070, .76, .80, .865, 2.6), (-.18, .120, .75, .80, .848, 2.8), (-.32, .140, .76, .81, .852, 2.8), (-.42, .125, .79, .84, .895, 2.6), (-.45, .10, .82, .86, .90, 2.4)], 'seat')
tail = hull([(-.05, .080, .70, .74, .79, 2.4), (-.20, .128, .70, .76, .822, 2.5), (-.38, .135, .745, .82, .895, 2.5), (-.52, .118, .80, .88, .965, 2.4),
             (-.68, .088, .865, .925, .985, 2.3), (-.80, .055, .920, .955, .990, 2.2), (-.83, .030, .940, .960, .982, 2)], 'paint')
cyl((0, .175, 1.037), .040, .014, 'alloy', 'z'); cyl((0, .175, 1.044), .026, .014, 'trim', 'z')     # fuel cap
for sx in SIDES:
    side = 'right' if sx > 0 else 'left'
    drape(cowl, 'front', lambda u, v: (sx * L(.030, .135, u), L(.838, .872, v) + .040 * u - .016 * v * u), 10, 4, 'trim', .003)   # headlamp housing
    drape(cowl, 'front', lambda u, v: (sx * L(.040, .128, u), L(.852, .864, v) + .036 * u), 10, 1, 'head', .007)
    drape(cowl, 'front', lambda u, v: (sx * L(.045, .150, u), L(.800, .822, v) + .012 * u), 8, 2, 'trim', .003)                  # ram-air intake
    drape(belly, side, lambda u, v: (L(.17, -.03, u) - .10 * v, L(.40, .66, v) - .05 * u), 8, 8, 'trim', .003)                   # side vent
    for q in (0, 1, 2): drape(belly, side, lambda u, v: (L(.155, -.045, u) - .025 - .032 * q, L(.45, .462, v) + .07 * q - .05 * u), 8, 1, 'paint', .009)
    drape(belly, side, lambda u, v: (L(.28, -.27, u), L(.318, .338, v) + .035 * u * u), 16, 1, 'accent', .003)                   # pinstripes
    drape(cowl, side, lambda u, v: (L(.76, .30, u), L(.80, .816, v) + .012 * u), 16, 1, 'accent', .003)
    drape(tail, side, lambda u, v: (L(-.36, -.78, u), L(.842, .858, v) + .108 * u), 14, 1, 'accent', .003)
    drape(tank, side, lambda u, v: (L(.06, -.09, u), L(.83, .93, v) - .03 * u), 6, 5, 'trim', .003)                              # knee grip
    # mirrors, bars, levers
    tube([(sx * .165, .55, .985, .008), (sx * .23, .53, 1.035, .007), (sx * .275, .515, 1.05, .007)], 'trim', 8)
    ball((sx * .305, .50, 1.055), (.058, .030, .033), 'paint'); ball((sx * .305, .485, 1.055), (.049, .020, .026), 'glass')
    tube([(sx * .12, .43, .935, .012), (sx * .24, .400, .925, .012), (sx * .34, .372, .915, .012)], 'steel', 10, 2)
    tube([(sx * .235, .400, .925, .018), (sx * .345, .370, .915, .018)], 'rubber', 12, 1)
    tube([(sx * .20, .445, .925, .006), (sx * .27, .455, .918, .006), (sx * .335, .435, .910, .006)], 'alloy', 8, 3)
    # twin-spar frame, swingarm, pegs
    tube([(sx * .095, .40, .86, .020, .050), (sx * .165, .18, .76, .020, .058), (sx * .170, -.05, .63, .020, .055), (sx * .135, -.20, .47, .022, .060)], 'alloy', 14, 5, 4)
    tube([(sx * .115, -.17, .43, .020, .042), (sx * .125, -.42, .40, .020, .046), (sx * .125, -.66, .355, .018, .034), (sx * .125, -.80, .340, .015, .026)], 'alloy', 14, 4, 4)
    cyl((sx * .150, -.75, R), .026, .020, 'steel'); cyl((sx * .185, -.235, .405), .011, .100, 'trim')
    tube([(sx * .135, -.20, .52, .008, .020), (sx * .145, -.26, .44, .008, .022), (sx * .145, -.235, .395, .008, .016)], 'alloy', 10, 3, 3)
# engine, radiator, exhaust
box((.30, .30, .26), (0, -.03, .46), 'engine', .03); box((.27, .20, .22), (0, .10, .60), 'engine', .02, .35)
for z in range(5): box((.285, .21, .008), (0, .10 + z * .012, .53 + z * .034), 'steel', .002, .35)
for sx, r in ((1, .088), (-1, .076)):
    cyl((sx * .165, -.11, .44), r, .055, 'engine', bevel=.014); cyl((sx * .195, -.11, .44), r * .62, .014, 'steel')
drape(belly, 'front', lambda u, v: (L(-.125, .125, u) * L(.75, 1, v), L(.44, .73, v)), 10, 8, 'trim', .004)
for q in range(6): drape(belly, 'front', lambda u, v: (L(-.105, .105, u), .475 + q * .040 + .006 * v), 8, 1, 'engine', .008)
for x in (-.075, -.025, .025, .075): tube([(x, .22, .56, .017), (x, .27, .44, .017), (x * .8, .20, .30, .017), (x * .4, .0, .262, .018)], 'steel', 10, 4)
tube([(0, .02, .258, .030), (.04, -.18, .258, .030), (.13, -.32, .30, .028), (.185, -.42, .40, .027)], 'steel', 14, 5)
tube([(.183, -.40, .39, .030), (.193, -.45, .43, .050, .058), (.200, -.62, .525, .052, .062), (.203, -.72, .58, .046, .054)], 'engine', 20, 4)
tube([(.2028, -.712, .576, .049, .057), (.2036, -.738, .590, .046, .053)], 'steel', 20, 1)
tube([(.2036, -.7385, .5903, .030, .036), (.2040, -.742, .592, .029, .035)], 'trim', 20, 1)
tube([(.150, -.46, .47, .006, .014), (.140, -.44, .62, .006, .014), (.110, -.42, .78, .006, .014)], 'alloy', 8, 3)   # hanger
tube([(0, -.24, .50, .024), (0, -.31, .72, .024)], 'accent', 14, 1)                                                    # rear spring
for q in range(7): cyl((0, -.247 - .009 * q, .525 + q * .028), .036, .010, 'accent', 'z', 12, 0)
# chain run
for z0, z1 in ((.475, .405), (.375, .272)): tube([(-.098, -.17, z0, .006, .010), (-.098, -.75, z1, .006, .010)], 'steel', 8, 1, 4)
# rear mudguard, plate, lights
hug = [(0, -.75 + (R + .035) * math.sin(a), R + (R + .035) * math.cos(a), .098, .005) for a in (math.radians(d) for d in (62, 40, 18, -4, -22))]
tube(hug, 'trim', 12, 3, 5)
tube([(0, -.70, .90, .034, .010), (0, -.84, .80, .030, .008), (0, -.90, .70, .028, .008)], 'trim', 10, 3, 4)
box((.17, .008, .115), (0, -.915, .67), 'plate', .003, -.25)
drape(tail, 'rear', lambda u, v: (L(-.050, .050, u), L(.935, .975, v)), 10, 3, 'tail', .005)
for sx in SIDES: tube([(sx * .03, -.83, .80, .006), (sx * .11, -.85, .80, .006)], 'trim', 8, 1); ball((sx * .125, -.855, .80), (.022, .015, .012), 'gold')
bike = [o for o in COL.objects]

# ---------------------------------------------------------------- rider, tucked behind the screen
suit = [hull([(-.44, .060, .84, .91, .98, 2.2), (-.38, .125, .82, .92, 1.045, 2.3), (-.27, .165, .82, .94, 1.115, 2.3), (-.14, .150, .90, 1.03, 1.215, 2.3),
              (0, .175, 1.01, 1.15, 1.325, 2.3), (.11, .185, 1.10, 1.24, 1.395, 2.3), (.19, .130, 1.18, 1.29, 1.405, 2.2), (.25, .065, 1.26, 1.33, 1.41, 2)], 'suit'),
        tube([(0, .17, 1.32, .062), (0, .23, 1.375, .056), (0, .27, 1.42, .055)], 'suit'),
        tube([(0, .14, 1.375, .070, .030), (0, .06, 1.375, .075, .045), (0, -.05, 1.30, .060, .030)], 'suit')]        # aero hump
for sx in SIDES:
    suit += [tube([(sx * .10, .07, 1.30, .070), (sx * .185, .095, 1.305, .076), (sx * .235, .155, 1.225, .060), (sx * .285, .235, 1.090, .049), (sx * .305, .262, 1.045, .046)], 'suit', 14),
             tube([(sx * .295, .235, 1.075, .046), (sx * .310, .285, 1.025, .047), (sx * .302, .335, .975, .038), (sx * .294, .365, .950, .031)], 'suit', 14),
             tube([(sx * .085, -.33, .93, .090), (sx * .135, -.24, .905, .092), (sx * .205, -.04, .850, .078), (sx * .235, .10, .800, .063), (sx * .238, .135, .775, .057)], 'suit', 16),
             tube([(sx * .238, .125, .790, .058), (sx * .236, .100, .725, .058), (sx * .222, -.02, .620, .058), (sx * .205, -.14, .520, .044), (sx * .196, -.19, .470, .040)], 'suit', 16)]
leather = fuse(suit, 'suit', 4200); rider = [leather]
rider.append(drape(leather, 'rear', lambda u, v: (L(-.105, .105, u) * L(.55, 1.15, v), L(1.10, 1.30, v)), 8, 8, 'suit2', .005))   # back panel
rider.append(drape(leather, 'rear', lambda u, v: (L(-.075, .075, u) * L(.55, 1.15, v), L(1.13, 1.27, v)), 8, 8, 'paint', .009))
for sx in SIDES:
    side = 'right' if sx > 0 else 'left'
    rider.append(drape(leather, side, lambda u, v: (L(.115, .235, u) + L(-.026, .026, v), L(1.235, 1.075, u) + L(-.014, .014, v)), 10, 5, 'paint', .004))    # sleeve
    rider.append(drape(leather, side, lambda u, v: (L(-.25, .06, u), L(.930, .845, u) + L(-.022, .022, v)), 14, 4, 'suit2', .004))                          # thigh
    rider.append(drape(leather, side, lambda u, v: (L(-.24, .05, u), L(.926, .846, u) + L(-.009, .009, v)), 14, 2, 'accent', .007))
for sx in SIDES:
    rider.append(fuse([tube([(sx * .200, -.165, .505, .052), (sx * .194, -.215, .435, .047), (sx * .192, -.245, .385, .043)], 'glove', 14),
                       tube([(sx * .192, -.285, .395, .034), (sx * .192, -.20, .395, .041, .038), (sx * .195, -.10, .380, .042, .028), (sx * .196, -.045, .368, .032, .020)], 'glove', 14)], 'boot', 500, .009))
    rider.append(fuse([tube([(sx * .300, .325, .985, .042), (sx * .294, .365, .950, .038)], 'glove', 12), ball((sx * .290, .383, .936), (.047, .043, .034), 'glove'),
                       tube([(sx * .250, .415, .930, .013), (sx * .250, .425, .905, .013), (sx * .250, .395, .892, .012)], 'glove', 8), tube([(sx * .275, .412, .928, .013), (sx * .275, .420, .902, .013), (sx * .275, .388, .890, .012)], 'glove', 8),
                       tube([(sx * .300, .405, .925, .013), (sx * .300, .412, .900, .013), (sx * .300, .380, .888, .012)], 'glove', 8), tube([(sx * .245, .375, .930, .013), (sx * .228, .385, .905, .012)], 'glove', 8)], 'glove', 450, .006))
    # armour and colour panels
    rider += [ball((sx * .232, .115, 1.312), (.040, .058, .040), 'suit2', (.5, sx * .5, 0), 16), ball((sx * .345, .272, 1.045), (.016, .034, .036), 'suit2', (0, 0, 0), 14),
              ball((sx * .262, .140, .790), (.036, .044, .052), 'suit2', (.4, 0, 0), 14), ball((sx * .285, .095, .735), (.016, .040, .036), 'accent', (0, 0, 0), 14),
              tube([(sx * .268, .070, .720, .014, .030), (sx * .262, -.02, .635, .014, .030), (sx * .240, -.12, .545, .012, .024)], 'suit2', 10, 4, 3)]
# helmet: shell, chin bar, visor band, vents
hc, tilt = Vector((0, .300, 1.462)), math.radians(6)
def dome(a, b, k):
    """point on the shell: a = yaw, b = pitch"""
    x, s, z = math.sin(a) * math.cos(b) * .126, math.cos(a) * math.cos(b) * .150, math.sin(b) * .138
    if s > 0 and z < 0: s *= 1 + .16 * min(1, -z / .09); z *= .92     # chin juts forward
    if s < 0: s *= 1.06
    s, z = s * math.cos(tilt) - z * math.sin(tilt), z * math.cos(tilt) + s * math.sin(tilt)
    return P((hc.x + x * k, hc.y + s * k, hc.z + z * k))
def cap(a0, a1, b0, b1, nu, nv, k, mat, shape=lambda u, v: 0):
    v = [dome(math.radians(L(a0, a1, i / nu)), math.radians(L(b0, b1, j / nv) + shape(i / nu, j / nv)), k) for j in range(nv + 1) for i in range(nu + 1)]
    o = obj('cap', v, [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)], mat)
    if sum(p.normal.dot(p.center - Vector(P(hc))) for p in o.data.polygons) < 0: o.data.flip_normals()
    return o
droop = lambda u, v: -7 * abs(2 * u - 1) ** 2 * (1 if v > .5 else -.6)
rider += [cap(-180, 180, -58, 90, 30, 16, 1, 'paint'), cap(-78, 78, -15, 31, 18, 5, 1.014, 'trim', droop), cap(-73, 73, -11, 27, 18, 5, 1.030, 'glass', droop),
          cap(-26, 26, -40, -30, 8, 2, 1.014, 'trim'), cap(-13, 13, 40, 170, 6, 16, 1.008, 'suit2'), cap(-4, 4, 40, 170, 3, 16, 1.014, 'accent')]
for a in (-115, 115): rider.append(cap(a - 15, a + 15, -10, 12, 6, 5, 1.014, 'accent'))

body = join(bike, 'body'); rider = join(rider, 'rider', 60)

# ---------------------------------------------------------------- fork and front mudguard: turn with the wheel (origin = front axle)
ax = lambda t: (AXLE - math.sin(RAKE) * t, R + math.cos(RAKE) * t)      # point t metres up the steering axis
F = []
for sx in SIDES:
    x = sx * .098
    F += [tube([(x, *ax(.02), .029), (x, *ax(.30), .027)], 'engine', 16, 1), tube([(x, *ax(.26), .021), (x, *ax(.40), .021)], 'gold', 16, 1), tube([(x, *ax(.38), .028), (x, *ax(.64), .028)], 'gold', 16, 1),
          cyl((x, AXLE, R), .030, .050, 'engine'), box((.034, .058, .115), (sx * .079, AXLE - .150, R + .075), 'gold', .010, -.45)]
F += [box((.25, .075, .034), (0, *ax(.45)), 'trim', .01, RAKE)]
g = [(0, AXLE + (R + .020) * math.sin(a), R + (R + .020) * math.cos(a), .068, .006) for a in (math.radians(d) for d in (44, 26, 6, -16, -40, -58))]
g[0] = (*g[0][:3], .038, .005); F.append(tube(g, 'paint', 14, 4, 4))
for sx in SIDES: F.append(tube([(sx * .066, AXLE - .02, R + .352, .005, .040), (sx * .078, *ax(.25), .006, .034)], 'paint', 10, 2, 3))
fork = join(F, 'fork')
for v in fork.data.vertices: v.co -= Vector(P((0, AXLE, R)))

# ---------------------------------------------------------------- wheels (origin = axle)
def lathe(prof, mat, seg=44):
    k = len(prof); vs = [(x, r * math.cos(t), r * math.sin(t)) for t in (i / seg * math.tau for i in range(seg)) for x, r in prof]
    return obj('lathe', vs, [(i * k + j, i * k + j + 1, (i + 1) % seg * k + j + 1, (i + 1) % seg * k + j) for i in range(seg) for j in range(k - 1)], mat)
def wheel(name, w, discs):
    """w = half width of the tyre; round in section because a bike leans"""
    rr, h = .218, w * .74
    tread = [(w * math.sin(a), R - (w * 1.02) * (1 - math.cos(a)) * (.62 if w > .08 else .72)) for a in (math.radians(d) for d in range(-96, 97, 16))]
    W = [lathe([(-h, rr + .012)] + tread + [(h, rr + .012)], 'rubber'),
         lathe([(-h, rr + .016), (-h - .004, rr + .006), (-h + .010, rr - .010), (-h * .45, rr - .022), (h * .45, rr - .022), (h - .010, rr - .010), (h + .004, rr + .006), (h, rr + .016)], 'rim'),
         lathe([(-.062, .012), (-.062, .036), (-.03, .042), (.03, .042), (.062, .036), (.062, .012)], 'rim', 28)]
    for sx in SIDES: W.append(lathe([(sx * (h + .0055), rr + .005), (sx * (h - .0075), rr - .009)], 'accent'))        # rim tape
    for i in range(5):
        for off in (-.20, .20):
            a = i / 5 * math.tau; sec = []
            for r, q, x, t in ((.036, .016, .030, .1), (.115, .0105, .022, .6), (rr - .018, .012, .020, 1)):
                b = a + off * t; c, s = math.cos(b), math.sin(b)
                sec.append([(X, r * c - Y * s, r * s + Y * c) for X, Y in ((x, -q), (x + .004, 0), (x, q), (-x, q), (-x - .004, 0), (-x, -q))])
            W.append(skin(sec, 'spoke', 'rim'))
    for x, r in discs:
        W += [lathe([(x - .003, r * .72), (x - .003, r), (x + .003, r), (x + .003, r * .72), (x - .003, r * .72)], 'disc', 44), lathe([(x, .045), (x + .002, r * .5), (x, r * .74)], 'gold', 10)]
    if name == 'rear_wheel':
        n = 42; W.append(obj('sprocket', [(x, (.094 if i % 2 else .100) * math.cos(i / n * math.tau), (.094 if i % 2 else .100) * math.sin(i / n * math.tau)) for x in (-.101, -.095) for i in range(n)],
                             [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], 'gold'))
    return join(W, name, 40)
wf, wr = wheel('front_wheel', .060, [(-.070, .155), (.070, .155)]), wheel('rear_wheel', .092, [(.086, .110)])

parts = [body, rider, fork, wf, wr]
print('BIKE tris', {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in parts})

if '--' in sys.argv:                                            # preview renders, nothing is written to the game
    png = sys.argv[sys.argv.index('--') + 1]
    fork.location = wf.location = P((0, AXLE, R)); wr.location = P((0, -AXLE, R))
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 20; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 800, 600
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs[0].default_value = (.55, .65, .8, 1)
    bpy.ops.mesh.primitive_plane_add(size=60); bpy.context.object.data.materials.append(material('floor', (.15, .15, .16), .6, 0))
    ld = bpy.data.lights.new('sun', 'SUN'); ld.energy = 4; ld.angle = .05
    lo = bpy.data.objects.new('sun', ld); lo.rotation_euler = (.7, .3, .4); COL.objects.link(lo)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); COL.objects.link(cam); sc.camera = cam; cam.data.lens = 60
    for tag, loc in (('front', (2.6, -3.4, 1.25)), ('side', (4.6, 0, .95)), ('left', (-4.6, 0, .95)), ('rear', (2.0, 3.8, 1.7))):
        cam.location = loc; cam.rotation_euler = (Vector((0, 0, .78)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = png.replace('.png', f'_{tag}.png'); bpy.ops.render.render(write_still=True)
    sys.exit()

bpy.ops.export_scene.gltf(filepath=os.path.join(pack.ROOT, 'assets', 'bike.glb'), export_format='GLB', export_yup=True, export_animations=False, export_apply=True, export_texcoords=False)
pack.embed('bike')
