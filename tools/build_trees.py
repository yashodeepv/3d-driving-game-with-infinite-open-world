"""Models the vegetation in Blender and embeds it in index.html.

    blender -b --factory-startup -P tools/build_trees.py

Each plant is one mesh: tapered bark tubes plus leaf cards textured by the game's
leaf atlas (left half = broadleaf spray, right half = needles). Bark uses the UV
point (0.5, 0.01), (v = 0.99 after glTF export), which is opaque in the atlas. Every plant has a *_lo version.
"""
import base64, math, os, random, re
import bpy
from mathutils import Vector, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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

def broadleaf(name, seed, lo, height, spread):
    r = random.Random(seed); P = Plant(); tips = []
    def grow(p, d, length, rad, depth):
        n = 4 if depth < 2 else 3; pts, rr, q = [p], [rad], p
        for i in range(n):
            d = (d + rand_dir(r) * (.10 if depth == 0 else .22) + UP * .10).normalized()
            q = q + d * length / n; pts.append(q); rr.append(rad * (1 - .42 * (i + 1) / n))
            if depth >= 1: tips.append(q)
        if depth == 0: rr[0] *= 1.55                                   # root flare
        if not lo or depth < 2: P.tube(pts, rr, (5 if lo else 9) if depth == 0 else (3 if lo else 5), BARK)
        if depth == 3 or rad < .02: tips.append(q); return
        kids = 5 if depth == 0 else 3; turn = r.uniform(0, math.tau)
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
        return (.19 * s, .34 * s, .065 * s)
    count = 70 if lo else 330
    for i in range(count):
        t = r.choice(tips); out = (t - mid).normalized()
        d = (out + rand_dir(r) * .9 - UP * .15).normalized(); ac = d.cross(rand_dir(r)).normalized()
        L = r.uniform(.85, 1.25) * (1.75 if lo else 1)
        P.card(t + rand_dir(r) * .25 - d * L * .4, d, ac, L, L * .95, 0, nrm, col)
    P.build(name)

def conifer(name, seed, lo, height):
    r = random.Random(seed); P = Plant()
    P.tube([Vector((0, 0, -.25)), Vector((0, 0, .5)), Vector((0, 0, height * .6)), Vector((0, 0, height))], [.24, .17, .09, .01], 5 if lo else 8, BARK)
    z, k = .9, 0; whorls = 11 if lo else 25
    for i in range(whorls):
        t = i / (whorls - 1); z = .85 + (height - 1.05) * t ** .92
        L = (2.15 * (1 - t) ** .85 + .22) * r.uniform(.88, 1.08); n = (5 if lo else 7) if t < .75 else 4
        for b in range(n):
            a = k * 2.399 + b / n * math.tau + r.uniform(-.2, .2); lift = -.10 + .55 * t + r.uniform(-.08, .08)
            d = Vector((math.cos(a), math.sin(a), lift)).normalized(); ac = d.cross(UP).normalized()
            o = Vector((0, 0, z + r.uniform(-.1, .1)))
            nrm = lambda p, d=d: Vector((p.x, p.y, 0)).normalized() * .8 + UP * .65
            def col(p, L=L, t=t):
                s = (.28 + .72 * min(1, math.hypot(p.x, p.y) / L) ** 1.2) * (.75 + .25 * t)
                return (.075 * s, .185 * s, .070 * s)
            w = L * (.95 if lo else .62) + .12
            P.card(o, d, ac, L, w, 1, nrm, col, .22, 1 if lo else 2)
            if not lo or b % 2 == 0: P.card(o, d, d.cross(ac).normalized(), L * .95, w * .55, 1, nrm, col, .22, 1 if lo else 2) # upright card
        k += 1
    P.build(name)

def saguaro(name, seed, lo):
    r = random.Random(seed); P = Plant(); G = (.085, .165, .060); sides = 8 if lo else 24
    def column(path, rad):
        k = 3 if lo else 6; tip, d = path[-1], (path[-1] - path[-2]).normalized()
        pts = path[:-1] + [tip + d * rad * math.sin(j / k * math.pi / 2) for j in range(k + 1)]
        rr = [rad * (.86 if i == 0 else 1) for i in range(len(path) - 1)] + [max(.012, rad * math.cos(j / k * math.pi / 2)) for j in range(k + 1)]
        P.tube(pts, rr, sides, G, ribs=0 if lo else 1)
    column([Vector((0, 0, -.3)), Vector((0, 0, .6)), Vector((.02, 0, 2)), Vector((.03, .02, 3.6))], .27)
    for a, z, out, up in ((.3, 1.5, .75, 1.35), (3.5, 1.95, .62, 1.0), (1.9, 2.3, .5, .55)):
        d = Vector((math.cos(a), math.sin(a), 0)); o = Vector((0, 0, z)); n = 3 if lo else 6
        bend = [o + d * (.12 + out * math.sin(j / n * math.pi / 2)) + UP * out * .62 * (1 - math.cos(j / n * math.pi / 2)) for j in range(n + 1)]
        column(bend + [bend[-1] + UP * up * .5, bend[-1] + UP * up], .165)
    P.build(name)

def shrub(name, seed, lo):
    r = random.Random(seed); P = Plant(); mid = Vector((0, 0, .15))
    nrm = lambda p: (p - mid) + UP * .4
    def col(p): s = .35 + .65 * min(1, p.length / .8); return (.20 * s, .19 * s, .085 * s)
    for i in range(8 if lo else 34):
        a = r.uniform(0, math.tau); e = r.uniform(.25, 1.3); d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        L = r.uniform(.55, .9) * (1.4 if lo else 1); P.card(Vector((0, 0, -.05)), d, d.cross(rand_dir(r)).normalized(), L, L * .8, 0, nrm, col)
    P.build(name)

for lo, tag in ((False, ''), (True, '_lo')):
    broadleaf('oak' + tag, 11, lo, 6.6, 1.0); broadleaf('ash' + tag, 27, lo, 8.0, .72)
    conifer('pine' + tag, 5, lo, 8.6); saguaro('saguaro' + tag, 3, lo); shrub('shrub' + tag, 8, lo)

glb = os.path.join(ROOT, 'assets', 'trees.glb')
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', export_yup=True, export_animations=False, export_vertex_color='ACTIVE')
data = open(glb, 'rb').read(); print('TREES', len(data) // 1024, 'KB')
page = os.path.join(ROOT, 'index.html'); html = open(page, encoding='utf8').read()
tag = '<script type="text/plain" id="trees-glb">'
new = re.sub(re.escape(tag) + r'.*?</script>', lambda m: tag + base64.b64encode(data).decode() + '</script>', html, flags=re.S)
if new != html: open(page, 'w', encoding='utf8').write(new); print('embedded in index.html')
