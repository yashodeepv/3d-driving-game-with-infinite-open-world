"""Models the car in Blender and embeds it in index.html.

    blender -b --factory-startup -P tools/build_car.py            # build + embed
    blender -b --factory-startup -P tools/build_car.py -- out.png # also render a preview

Blender axes: X = right, Z = up, front of the car = -Y (glTF export turns that into +Z).
"""
import base64, math, os, re, sys
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bpy.ops.wm.read_factory_settings(use_empty=True)
COL = bpy.context.scene.collection

def material(name, rgb, rough, metal, emit=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if name == 'paint':
        b.inputs['Coat Weight'].default_value = 1
    if emit:
        b.inputs['Emission Color'].default_value = (*rgb, 1)
        b.inputs['Emission Strength'].default_value = emit
    return m
M = {n: material(n, *a) for n, a in {
    'paint': ((0.75, 0.02, 0.10), 0.3, 0.5), 'glass': ((0.01, 0.013, 0.018), 0.05, 0.3),
    'trim': ((0.012, 0.012, 0.014), 0.5, 0.1), 'chrome': ((0.6, 0.6, 0.62), 0.15, 1),
    'rubber': ((0.02, 0.02, 0.022), 0.85, 0), 'alloy': ((0.78, 0.79, 0.82), 0.38, .85),
    'disc': ((0.3, 0.3, 0.31), 0.35, 1), 'caliper': ((0.8, 0.5, 0.02), 0.4, 0.1),
    'head': ((1, 0.95, 0.8), 0.2, 0, 3), 'tail': ((0.8, 0.01, 0.03), 0.2, 0, 2),
    'plate': ((0.7, 0.7, 0.66), 0.5, 0)}.items()}

def obj(name, verts, faces, mats, idx=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats: me.materials.append(M[m])
    for i, p in enumerate(me.polygons):
        p.use_smooth = smooth
        if idx: p.material_index = idx[i]
    o = bpy.data.objects.new(name, me); COL.objects.link(o)
    return o
def apply_mods(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me
def fix_normals(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()

# ---------------------------------------------------------------- body
# One lofted cage. Per station: s (+ = front), half width, bottom z, waist z,
# shoulder z, then the upper surface: (x, z) at belt, roof edge, roof mid, centre line.
S = [
 ( 2.30, .66, .30, .42, .52, (.56, .545), (.44, .555), (.22, .565), .568),
 ( 2.20, .80, .20, .42, .585, (.70, .605), (.54, .612), (.28, .625), .630),
 ( 1.90, .915, .17, .46, .745, (.80, .765), (.60, .735), (.30, .742), .748),
 ( 1.35, .965, .17, .50, .875, (.84, .885), (.64, .815), (.32, .822), .830),
 ( 0.98, .945, .17, .50, .850, (.82, .862), (.64, .838), (.33, .858), .866),
 ( 0.80, .935, .17, .50, .815, (.80, .830), (.66, .862), (.34, .890), .898),
 ( 0.05, .930, .17, .50, .850, (.79, .872), (.585, 1.165), (.31, 1.215), 1.225),
 (-0.10, .930, .17, .50, .855, (.79, .878), (.575, 1.195), (.31, 1.238), 1.248),
 (-0.62, .940, .17, .50, .875, (.79, .898), (.565, 1.195), (.30, 1.242), 1.252),
 (-1.00, .960, .17, .51, .900, (.80, .920), (.545, 1.140), (.29, 1.190), 1.200),
 (-1.35, .975, .17, .52, .925, (.82, .940), (.530, 1.050), (.28, 1.095), 1.105),
 (-1.80, .965, .18, .53, .920, (.82, .938), (.560, .950), (.30, .965), .970),
 (-2.12, .925, .24, .54, .905, (.80, .945), (.560, .965), (.30, .975), .980),
 (-2.26, .850, .33, .55, .850, (.74, .900), (.540, .915), (.28, .925), .930),
]
def ring(st):
    s, w, zb, zm, zs, belt, edge, mid, zc = st
    half = [(w * .80, zb), (w * .955, zb + .07), (w, zm), (w * .985, zs - .12), (w * .945, zs - .015), belt, edge, mid]
    pts = [(0, zb)] + half + [(0, zc)] + [(-x, z) for x, z in reversed(half)]
    return [(x, -s, z) for x, z in pts]
rings = [ring(s) for s in S]
K, n = len(rings[0]), len(rings)
verts = [v for r in rings for v in r]
faces, idx = [], []
for i in range(n - 1):
    for k in range(K):
        q = k if k < 9 else K - 1 - k                     # mirrored strip number
        faces.append((i * K + k, i * K + (k + 1) % K, (i + 1) * K + (k + 1) % K, (i + 1) * K + k))
        side = q == 6 and 5 <= i <= 9                     # belt → roof edge
        screen = q in (7, 8) and (i == 5 or 9 <= i <= 10) # windscreen, rear window
        idx.append(1 if side or screen else 2 if q == 0 else 0)
faces += [tuple(range(K)), tuple((n - 1) * K + k for k in reversed(range(K)))]; idx += [0, 0]
body = obj('body', verts, faces, ['paint', 'glass', 'trim'], idx)
fix_normals(body)
bm = bmesh.new(); bm.from_mesh(body.data)
cr = bm.edges.layers.float.new('crease_edge')
for e in bm.edges:
    a, b = sorted(v.index for v in e.verts)
    if b - a == K:                                        # lengthwise edges
        k = a % K; k = min(k, K - k)
        e[cr] = {1: .7, 2: .35, 5: .55, 6: .45, 7: .35}.get(k, 0)
    elif a // K == n - 1: e[cr] = .45
    elif a // K in (5, 6) and 6 < a % K < 12: e[cr] = .35
bm.to_mesh(body.data); bm.free()
sub = body.modifiers.new('s', 'SUBSURF'); sub.levels = sub.render_levels = 2
apply_mods(body)

# wheel arches: cut with cylinders; the cutter's trim material lines the wells
R, FRONT, REAR, TRACK = .36, 1.40, -1.36, .80
def cylinder(name, r, depth, loc, mat, seg=40):
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=depth, location=loc, rotation=(0, math.pi / 2, 0))
    o = bpy.context.object; o.name = name; o.data.materials.append(M[mat]); return o
for s in (FRONT, REAR):
    for sx in (-1, 1):
        c = cylinder('cut', R + .04, .56, (sx * .86, -s, R + .015), 'trim')
        b = body.modifiers.new('b', 'BOOLEAN'); b.operation = 'DIFFERENCE'; b.object = c; b.solver = 'EXACT'
        b.material_mode = 'TRANSFER'
        apply_mods(body)
        bpy.data.objects.remove(c)

# ---------------------------------------------------------------- details projected on the body
dg = bpy.context.evaluated_depsgraph_get()
tree = BVHTree.FromObject(body, dg)
def hit(view, a, b, lift):
    o, d = {'front': ((a, -6, b), (0, 1, 0)), 'rear': ((a, 6, b), (0, -1, 0)),
            'left': ((-6, -a, b), (1, 0, 0)), 'right': ((6, -a, b), (-1, 0, 0)), 'top': ((a, -b, 6), (0, 0, -1))}[view]
    p, nrm, *_ = tree.ray_cast(Vector(o), Vector(d))
    if p is None: return None
    if nrm.dot(Vector(d)) > 0: nrm = -nrm
    return p + nrm * lift
def patch(view, fn, nu, nv, mat, lift):
    """fn(u, v) → 2D point in the given view; the grid is draped over the bodywork."""
    pts = [hit(view, *fn(i / nu, j / nv), lift) for j in range(nv + 1) for i in range(nu + 1)]
    fs = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)]
    fs = [f for f in fs if all(pts[k] is not None for k in f)]
    o = obj('patch', [p or (0, 0, 0) for p in pts], fs, [mat])
    want = {'front': (0, -1, 0), 'rear': (0, 1, 0), 'left': (-1, 0, 0), 'right': (1, 0, 0), 'top': (0, 0, 1)}[view]
    if sum((p.normal.dot(Vector(want)) for p in o.data.polygons)) < 0: o.data.flip_normals()
    return o
def seam(view, line, w=.007, mat='trim', lift=.005):
    """panel gap: a thin dark strip following a polyline"""
    pts = []
    for (a, b), (c, d) in zip(line, line[1:]):
        k = max(2, int(math.hypot(c - a, d - b) / .05))
        pts += [(a + (c - a) * t / k, b + (d - b) * t / k) for t in range(k)]
    pts.append(line[-1])
    def fn(u, v):
        i = round(u * (len(pts) - 1)); p, q = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        l = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
        o = (v - .5) * w
        return pts[i][0] - (q[1] - p[1]) / l * o, pts[i][1] + (q[0] - p[0]) / l * o
    return patch(view, fn, len(pts) - 1, 1, mat, lift)
L = lambda a, b, t: a + (b - a) * t
for sx in (-1, 1):
    # swept headlamps: dark housing, then two LED blades
    lamp = lambda lo, hi, x0=.40, x1=.80: (lambda u, v: (sx * L(x0, x1, u), L(.505, .60, u) + L(lo, hi, v) * L(.75, 1.15, u)))
    patch('front', lamp(-.055, .035), 12, 4, 'trim', .004)
    patch('front', lamp(.004, .026, .42, .79), 12, 1, 'head', .010)
    patch('front', lamp(-.040, -.024, .46, .74), 10, 1, 'head', .010)
    patch('front', lambda u, v: (sx * L(.55, .77, u), L(.26, .41 - .04 * u, v)), 5, 4, 'trim', .004) # brake duct
    side = 'right' if sx > 0 else 'left'
    seam(side, [(.74, .815), (.80, .62), (.74, .30), (.60, .245), (-.42, .245), (-.55, .40), (-.62, .62), (-.60, .87)])
    patch(side, lambda u, v: (L(-.30, -.47, u), L(.735, .757, v)), 4, 1, 'chrome', .008)              # door handle
    patch(side, lambda u, v: (L(-.64, -.82, u) - .05 * v, L(.40, .66, v)), 4, 4, 'trim', .004)       # side intake
    patch(side, lambda u, v: (L(-.555, -.625, u) , L(.89, 1.17, v)), 1, 5, 'trim', .005)              # B-pillar
    seam('top', [(sx * .60, .86), (sx * .66, 1.35), (sx * .56, 1.93)])                                # bonnet shut line
    seam('top', [(sx * .20, 1.05), (sx * .30, 1.95)], .012, 'paint', .006)                            # bonnet crease
    patch('top', lambda u, v: (sx * L(.24, .44, u), L(1.22, 1.36, v) - .05 * u), 4, 3, 'trim', .004)  # bonnet vent
seam('top', [(-.56, 1.93), (0, 1.93), (.56, 1.93)])
patch('front', lambda u, v: (L(-.48, .48, u) * L(1, .88, v), L(.235, .415, v)), 14, 4, 'trim', .004)  # grille
for z in (.275, .32, .365): patch('front', lambda u, v: (L(-.45, .45, u), z + .008 * v), 14, 1, 'chrome', .012)
patch('rear', lambda u, v: (L(-.80, .80, u), L(.655, .795, v)), 24, 4, 'trim', .004)                  # rear fascia
patch('rear', lambda u, v: (L(-.78, .78, u), L(.728, .752, v)), 24, 1, 'tail', .011)                  # light bar
for sx in (-1, 1): patch('rear', lambda u, v: (sx * L(.48, .78, u), L(.678, .708, v)), 8, 1, 'tail', .011)
patch('rear', lambda u, v: (L(-.72, .72, u), L(.335, .47, v)), 20, 3, 'trim', .004)                   # diffuser panel
patch('rear', lambda u, v: (L(-.24, .24, u), L(.515, .625, v)), 6, 2, 'plate', .012)

def box(size, loc, mat, bevel=.012, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.scale = size; bpy.ops.object.transform_apply(location=False, rotation=False)
    o.data.materials.append(M[mat])
    if bevel:
        b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = 2; apply_mods(o)
    for p in o.data.polygons: p.use_smooth = True
    return o
box((1.46, .30, .028), (0, -2.06, .185), 'trim')                                    # splitter
for sx in (-1, 1):
    box((.07, 1.85, .07), (sx * .90, -.02, .185), 'trim')                           # side skirt
    box((.05, .10, .028), (sx * .86, -.50, .905), 'trim', .008)                    # mirror stalk
    m = box((.20, .12, .115), (sx * .955, -.50, .945), 'paint', .04)               # mirror shell
    box((.15, .01, .075), (sx * .955, -.436, .945), 'glass', 0)
    box((.03, .26, .15), (sx * .60, 1.93, .990), 'trim', .008)                      # wing posts
    for x in (.40, .52):
        for r, d, mt in ((.043, .16, 'chrome'), (.034, .163, 'trim')):              # twin exhausts
            bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=r, depth=d, location=(sx * x, 2.22, .37), rotation=(math.pi / 2, 0, 0))
            bpy.context.object.data.materials.append(M[mt])
for x in (-.24, -.08, .08, .24): box((.014, .30, .12), (x, 2.10, .27), 'trim', .003) # diffuser fins
# wing: a real aerofoil section swept across the car
prof = [(-.15, .0), (-.10, .022), (0, .028), (.12, .018), (.17, .030), (.12, .004), (0, -.004), (-.10, -.008)]
xs = [-.84, -.80, -.4, 0, .4, .80, .84]; wv = []
for x in xs:
    k = .6 if abs(x) > .82 else 1
    wv += [(x, 1.99 + y * k, 1.075 - .02 * (x / .84) ** 2 + z * k) for y, z in prof]
P = len(prof)
wf = [(i * P + k, i * P + (k + 1) % P, (i + 1) * P + (k + 1) % P, (i + 1) * P + k) for i in range(len(xs) - 1) for k in range(P)]
wf += [tuple(range(P)), tuple((len(xs) - 1) * P + k for k in range(P))]
fix_normals(obj('wing', wv, wf, ['trim']))

parts = [o for o in COL.objects if o.type == 'MESH']
def join(objs, name, angle=58):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    o = bpy.context.object; o.name = o.data.name = name
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
    return o
body = join(parts, 'body')
# box-projected UVs in metres, for the metallic flake map
uv = body.data.uv_layers.active or body.data.uv_layers.new()
for p in body.data.polygons:
    a = max(range(3), key=lambda i: abs(p.normal[i])); i, j = [(1, 2), (0, 2), (0, 1)][a]
    for l in p.loop_indices:
        c = body.data.vertices[body.data.loops[l].vertex_index].co; uv.data[l].uv = (c[i], c[j])

# ---------------------------------------------------------------- wheel (outer face = +X)
def lathe(name, prof, mat, seg=48):
    vs = [(x, r * math.cos(t), r * math.sin(t)) for i in range(seg) for t in [i / seg * math.tau] for x, r in prof]
    k = len(prof)
    o = obj(name, vs, [(i * k + j, i * k + j + 1, (i + 1) % seg * k + j + 1, (i + 1) % seg * k + j) for i in range(seg) for j in range(k - 1)], [mat])
    fix_normals(o); return o
W = [lathe('tyre', [(-.12, .262), (-.135, .285), (-.138, .325), (-.122, .350), (-.10, .358),
                    (-.062, .360), (-.058, .352), (-.046, .352), (-.042, .360), (.0, .361), (.042, .360), (.046, .352), (.058, .352), (.062, .360),
                    (.10, .358), (.122, .350), (.138, .325), (.135, .285), (.12, .262)], 'rubber'),
     lathe('rim', [(-.12, .262), (-.11, .245), (.085, .240), (.105, .246), (.118, .258), (.124, .268), (.120, .272)], 'alloy'),
     lathe('disc', [(.0, .03), (.0, .185), (.022, .185), (.022, .03)], 'disc', 40),
     lathe('hub', [(.03, .062), (.088, .058), (.10, .040), (.102, .002)], 'alloy', 24)]
for i in range(5):                                         # five split spokes
    for off in (-.17, .17):
        a = i / 5 * math.tau
        sec = []
        for r, w, x0, x1, t in ((.045, .024, .045, .092, 0), (.14, .017, .058, .102, .55), (.247, .015, .075, .116, 1)):
            ang = a + off * t; c, s = math.cos(ang), math.sin(ang)
            for x, q in ((x0, -w), (x1, -w * .6), (x1, w * .6), (x0, w)): sec.append((x, r * c - q * s, r * s + q * c))
        f = [(j * 4 + k, j * 4 + (k + 1) % 4, (j + 1) * 4 + (k + 1) % 4, (j + 1) * 4 + k) for j in range(2) for k in range(4)]
        o = obj('spoke', sec, f + [(0, 1, 2, 3), (8, 9, 10, 11)], ['alloy']); fix_normals(o); W.append(o)
for i in range(5):
    a = (i + .5) / 5 * math.tau
    W.append(cylinder('nut', .008, .02, (.095, .042 * math.cos(a), .042 * math.sin(a)), 'chrome', 8))
wheel = join(W, 'wheel', 32)
cal = join([box((.06, .10, .17), (.012, .150, .02), 'caliper', .015)], 'caliper')

if '--' in sys.argv:                                       # preview render of the assembled car
    png = sys.argv[sys.argv.index('--') + 1]; tmp = []
    for s in (FRONT, REAR):
        for sx in (-1, 1):
            for src in (wheel, cal):
                o = bpy.data.objects.new('p', src.data); COL.objects.link(o); tmp.append(o)
                o.location = (sx * TRACK, -s, R); o.rotation_euler = (0, 0, 0 if sx > 0 else math.pi)
    wheel.hide_render = cal.hide_render = True
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 800, 450
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs[0].default_value = (.55, .65, .8, 1)
    bpy.ops.mesh.primitive_plane_add(size=60); tmp.append(bpy.context.object); bpy.context.object.data.materials.append(material('floor', (.15, .15, .16), .6, 0))
    ld = bpy.data.lights.new('sun', 'SUN'); ld.energy = 4; ld.angle = .05
    lo = bpy.data.objects.new('sun', ld); lo.rotation_euler = (.7, .3, .4); COL.objects.link(lo); tmp.append(lo)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); COL.objects.link(cam); sc.camera = cam; tmp.append(cam); cam.data.lens = 50
    for tag, loc in (('front', (3.9, -5.3, 1.7)), ('rear', (-3.6, 5.6, 2.1)), ('side', (7, 0, 1.0))):
        cam.location = loc; cam.rotation_euler = (Vector((0, 0, .55)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = png.replace('.png', f'_{tag}.png'); bpy.ops.render.render(write_still=True)
    for o in tmp: bpy.data.objects.remove(o)

glb = os.path.join(ROOT, 'assets', 'car.glb')
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', export_yup=True, export_apply=True, export_animations=False)
data = open(glb, 'rb').read()
print('CAR', len(data) // 1024, 'KB', {o.name: len(o.data.loop_triangles) or sum(len(p.vertices) - 2 for p in o.data.polygons) for o in (body, wheel, cal)})
page = os.path.join(ROOT, 'index.html'); html = open(page, encoding='utf8').read()
tag = '<script type="text/plain" id="car-glb">'                # embedded, so double-clicking index.html still works
new = re.sub(re.escape(tag) + r'.*?</script>', lambda m: tag + base64.b64encode(data).decode() + '</script>', html, flags=re.S)
if new != html: open(page, 'w', encoding='utf8').write(new); print('embedded in index.html')
