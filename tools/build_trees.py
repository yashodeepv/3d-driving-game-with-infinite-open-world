"""Models the vegetation in Blender and embeds it in index.html.

    blender -b --factory-startup -P tools/build_trees.py

Each plant is one mesh: tapered bark tubes plus leaf cards textured by the game's
leaf atlas (left half = broadleaf spray, right half = needles). Bark uses the UV
point (0.5, 0.01), (v = 0.99 after glTF export), which is opaque in the atlas. `lo` is the level of
detail: 0 close up, 1 mid distance (*_lo), 2 far away (*_far, trees only).
"""
import math, os, random, sys
import bpy
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack
bpy.ops.wm.read_factory_settings(use_empty=True)
MAT = bpy.data.materials.new('tree')
BARK_UV = (0.5, 0.01)
UP = Vector((0, 0, 1))

class Plant:
    def __init__(self): self.v, self.n, self.c, self.uv, self.f = [], [], [], [], []
    def tube(self, pts, radii, sides, color, ribs=0):
        """tapered tube along a polyline; ribs > 0 pleats it like a saguaro"""
        base = len(self.v); ref = None
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            a = (ref - t * ref.dot(t)) if ref else t.orthogonal()
            a.normalize(); ref = a; b = t.cross(a)
            for k in range(sides):
                w = k / sides * math.tau; d = a * math.cos(w) + b * math.sin(w)
                groove = (k % 2) if ribs else 0
                self.v.append(p + d * radii[i] * (1 - .20 * groove)); self.n.append(d)
                s = (.55 if groove else 1.15) if ribs else 1
                self.c.append(tuple(x * s for x in color)); self.uv.append(BARK_UV)
        for i in range(len(pts) - 1):
            for k in range(sides):
                q = (k + 1) % sides
                self.f.append((base + i * sides + k, base + i * sides + q, base + (i + 1) * sides + q, base + (i + 1) * sides + k))
    def card(self, o, along, across, length, width, half, normal, color, bend=0.0, seg=1):
        """leaf card growing from o; half = atlas half (0 broadleaf, 1 needles)"""
        base = len(self.v)
        for i in range(seg + 1):
            t = i / seg; p = o + along * length * t - UP * bend * length * t * t
            for s in (-.5, .5):
                self.v.append(p + across * width * s); self.n.append(normal(p + across * width * s))
                self.c.append(color(p)); self.uv.append((half * .5 + .02 + .46 * t, .06 + .92 * (s + .5)))
        for i in range(seg): b = base + i * 2; self.f.append((b, b + 1, b + 3, b + 2))
    def build(self, name):
        me = bpy.data.meshes.new(name); me.from_pydata(self.v, [], self.f); me.materials.append(MAT)
        ly = me.uv_layers.new(name='UVMap')
        for l in me.loops: ly.data[l.index].uv = self.uv[l.vertex_index]
        ca = me.color_attributes.new('Color', 'FLOAT_COLOR', 'POINT')
        for i, c in enumerate(self.c): ca.data[i].color = (*c, 1)
        me.color_attributes.active_color = ca
        for p in me.polygons: p.use_smooth = True
        me.normals_split_custom_set_from_vertices([tuple(n.normalized()) for n in self.n])
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
        print('PLANT', name, len(self.v), 'verts', sum(len(f) - 2 for f in self.f), 'tris')

def rand_dir(r):
    z = r.uniform(-1, 1); a = r.uniform(0, math.tau); s = math.sqrt(1 - z * z)
    return Vector((s * math.cos(a), s * math.sin(a), z))
BARK = (.105, .075, .052)

def broadleaf(name, seed, lo, height, spread, leaf=(.19, .34, .065), bark=BARK, kids0=5, leaves=330):
    r = random.Random(seed); P = Plant(); tips = []
    def grow(p, d, length, rad, depth):
        n = 4 if depth < 2 else 3; pts, rr, q = [p], [rad], p
        for i in range(n):
            d = (d + rand_dir(r) * (.10 if depth == 0 else .22) + UP * .10).normalized()
            q = q + d * length / n; pts.append(q); rr.append(rad * (1 - .42 * (i + 1) / n))
            if depth >= 1: tips.append(q)
        if depth == 0: rr[0] *= 1.55                                   # root flare
        if depth < (9, 2, 1)[lo]: P.tube(pts, rr, (9, 5, 3)[lo] if depth == 0 else (3 if lo else 5), bark)
        if depth == 3 or rad < .02: tips.append(q); return
        kids = kids0 if depth == 0 else 3; turn = r.uniform(0, math.tau)
        for k in range(kids):
            a = turn + k / kids * math.tau + r.uniform(-.4, .4); tilt = r.uniform(.55, .95) * spread
            side = d.orthogonal().normalized(); side.rotate(Matrix.Rotation(a, 3, d))
            grow(pts[-1 - (k % 2 if depth == 0 else 0)], (d * math.cos(tilt) + side * math.sin(tilt)).normalized(), length * r.uniform(.60, .78), rr[-1] * .72, depth + 1)
    grow(Vector((0, 0, -.25)), UP.copy(), height * .36, .20, 0)
    lowz, topz = min(t.z for t in tips), max(t.z for t in tips)
    mid = sum(tips, Vector()) / len(tips); mid.z = lowz + (topz - lowz) * .42
    R = max((t - mid).length for t in tips) + .5
    def nrm(p): return (p - mid).normalized() + UP * .25
    def col(p):                                                        # baked occlusion: dark core and underside
        k = min(1, (p - mid).length / R); h = (p.z - lowz) / (topz - lowz + .01)
        s = (.30 + .70 * k * k) * (.65 + .35 * max(0, min(1, h)))
        return tuple(x * s for x in leaf)
    count = (leaves, leaves * 70 // 330, 22 if leaves else 0)[lo]
    for i in range(count):
        t = r.choice(tips); out = (t - mid).normalized()
        d = (out + rand_dir(r) * .9 - UP * .15).normalized(); ac = d.cross(rand_dir(r)).normalized()
        L = r.uniform(.85, 1.25) * (1, 1.75, 2.7)[lo]
        P.card(t + rand_dir(r) * .25 - d * L * .4, d, ac, L, L * .95, 0, nrm, col)
    P.build(name)

def conifer(name, seed, lo, height, wide=1.0):
    r = random.Random(seed); P = Plant()
    P.tube([Vector((0, 0, -.25)), Vector((0, 0, .5)), Vector((0, 0, height * .6)), Vector((0, 0, height))], [.24, .17, .09, .01], (8, 5, 3)[lo], BARK)
    z, k = .9, 0; whorls = (25, 11, 6)[lo]
    for i in range(whorls):
        t = i / (whorls - 1); z = .85 + (height - 1.05) * t ** .92
        L = (2.15 * (1 - t) ** .85 + .22) * r.uniform(.88, 1.08) * wide; n = ((7, 5, 4)[lo]) if t < .75 else (4, 4, 3)[lo]
        for b in range(n):
            a = k * 2.399 + b / n * math.tau + r.uniform(-.2, .2); lift = -.10 + .55 * t + r.uniform(-.08, .08)
            d = Vector((math.cos(a), math.sin(a), lift)).normalized(); ac = d.cross(UP).normalized()
            o = Vector((0, 0, z + r.uniform(-.1, .1)))
            nrm = lambda p, d=d: Vector((p.x, p.y, 0)).normalized() * .8 + UP * .65
            def col(p, L=L, t=t):
                s = (.28 + .72 * min(1, math.hypot(p.x, p.y) / L) ** 1.2) * (.75 + .25 * t)
                return (.075 * s, .185 * s, .070 * s)
            w = L * (.62, .95, 1.3)[lo] + .12
            P.card(o, d, ac, L, w, 1, nrm, col, .22, 1 if lo else 2)
            if not lo or b % 2 == 0: P.card(o, d, d.cross(ac).normalized(), L * .95, w * .55, 1, nrm, col, .22, 1 if lo else 2) # upright card
        k += 1
    P.build(name)

def saguaro(name, seed, lo, arms=((.3, 1.5, .75, 1.35), (3.5, 1.95, .62, 1.0), (1.9, 2.3, .5, .55))):
    r = random.Random(seed); P = Plant(); G = (.085, .165, .060); sides = 8 if lo else 24
    def column(path, rad):
        k = 3 if lo else 6; tip, d = path[-1], (path[-1] - path[-2]).normalized()
        pts = path[:-1] + [tip + d * rad * math.sin(j / k * math.pi / 2) for j in range(k + 1)]
        rr = [rad * (.86 if i == 0 else 1) for i in range(len(path) - 1)] + [max(.012, rad * math.cos(j / k * math.pi / 2)) for j in range(k + 1)]
        P.tube(pts, rr, sides, G, ribs=0 if lo else 1)
    column([Vector((0, 0, -.3)), Vector((0, 0, .6)), Vector((.02, 0, 2)), Vector((.03, .02, 3.6))], .27)
    for a, z, out, up in arms:
        d = Vector((math.cos(a), math.sin(a), 0)); o = Vector((0, 0, z)); n = 3 if lo else 6
        bend = [o + d * (.12 + out * math.sin(j / n * math.pi / 2)) + UP * out * .62 * (1 - math.cos(j / n * math.pi / 2)) for j in range(n + 1)]
        column(bend + [bend[-1] + UP * up * .5, bend[-1] + UP * up], .165)
    P.build(name)

def shrub(name, seed, lo, leaf=(.20, .19, .085), count=34, size=1.0, tall=1.0):
    r = random.Random(seed); P = Plant(); mid = Vector((0, 0, .15))
    nrm = lambda p: (p - mid) + UP * .4
    def col(p): s = .35 + .65 * min(1, p.length / (.8 * size)); return tuple(x * s for x in leaf)
    for i in range(count // 4 if lo else count):
        a = r.uniform(0, math.tau); e = r.uniform(.25, 1.3); d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e) * tall))
        L = r.uniform(.55, .9) * (1.4 if lo else 1); o = d * r.uniform(0, 1.0) * (size - .6) if size > 1 else Vector((0, 0, -.05))
        P.card(o, d, d.cross(rand_dir(r)).normalized(), L, L * .8, 0, nrm, col)
    P.build(name)

def fern(name, seed, lo):
    r = random.Random(seed); P = Plant(); n = 6 if lo else 11
    for i in range(n):
        a = i / n * math.tau + r.uniform(-.25, .25); L = r.uniform(.6, .95); d = Vector((math.cos(a), math.sin(a), r.uniform(.7, 1.3))).normalized()
        def col(p): s = .30 + .70 * min(1, p.length / .7); return (.13 * s, .30 * s, .06 * s)
        P.card(Vector((0, 0, -.04)), d, d.cross(UP).normalized(), L, L * .42, 1, lambda p: UP + p * .5, col, .55, 1 if lo else 3)
    P.build(name)

BIRCH, GREY = (.50, .47, .43), (.20, .17, .145)
for lo, tag in ((0, ''), (1, '_lo'), (2, '_far')):
    broadleaf('oak1' + tag, 11, lo, 6.6, 1.0); broadleaf('oak2' + tag, 42, lo, 5.8, 1.18, (.17, .31, .06))
    broadleaf('ash1' + tag, 27, lo, 8.0, .72); broadleaf('ash2' + tag, 63, lo, 7.4, .82, (.20, .35, .07), kids0=4)
    broadleaf('birch1' + tag, 35, lo, 8.4, .52, (.25, .37, .075), BIRCH, 4, 230)
    broadleaf('snag1' + tag, 71, lo, 5.6, .95, bark=GREY, kids0=3, leaves=0)
    conifer('pine1' + tag, 5, lo, 8.6); conifer('pine2' + tag, 19, lo, 10.4, .78)
    if lo == 2: continue
    saguaro('saguaro1' + tag, 3, lo); saguaro('saguaro2' + tag, 8, lo, ((.9, 1.2, .55, .7), (4.1, 1.8, .7, 1.5)))
    shrub('shrub1' + tag, 8, lo); shrub('bush1' + tag, 14, lo, (.14, .27, .055), 64, 1.25, .8); shrub('bush2' + tag, 29, lo, (.17, .27, .06), 48, 1.1, 1.15)
    fern('fern1' + tag, 4, lo)

bpy.ops.export_scene.gltf(filepath=os.path.join(pack.ROOT, 'assets', 'trees.glb'), export_format='GLB', export_yup=True, export_animations=False, export_vertex_color='ACTIVE')
pack.embed('trees')
