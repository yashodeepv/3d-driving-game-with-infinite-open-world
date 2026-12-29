"""Models the city buildings in Blender and embeds them in index.html.

    blender -b --factory-startup -P tools/build_city.py            # build + embed
    blender -b --factory-startup -P tools/build_city.py -- out.png # preview render only

Walls carry façade coordinates instead of a texture: u counts window bays (3.6 m) plus
100 × the façade style, v counts floors. The game's façade shader draws the brickwork,
the recessed windows and the rooms behind them from that. `_lo` is the distant version.
"""
import math, os, random, sys
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack

bpy.ops.wm.read_factory_settings(use_empty=True)
COL = bpy.context.scene.collection
mat = bpy.data.materials.new('facade'); mat.use_nodes = True
BAY = FLOOR = 3.6; GROUND = 4.5                                # storefront level is taller
PLAIN, SASH, GLASS, RIBBON, LOFT, SHOP, BALCONY, STONE, LAMP = range(9)
BRICK, TAN, LIME, CONC, WHITE, DARK, STEEL = (.40, .17, .12), (.52, .38, .26), (.58, .54, .47), (.42, .42, .41), (.66, .66, .64), (.07, .07, .08), (.30, .31, .33)

class Building:
    def __init__(self, name): self.name, self.v, self.f, self.uv, self.c = name, [], [], [], []
    def quad(self, pts, col, uv=None):
        n = len(self.v); self.v += pts; self.f.append(tuple(range(n, n + len(pts)))); self.uv += uv or [(0, 0)] * len(pts); self.c += [col] * len(pts)
    def walls(self, x0, x1, y0, y1, z0, z1, style, col, sides='fblr'):
        """four façades; u runs left to right as seen from outside"""
        fl = GROUND if style == SHOP else FLOOR
        for i, (key, a, b) in enumerate((('f', (x0, y0), (x1, y0)), ('r', (x1, y0), (x1, y1)), ('b', (x1, y1), (x0, y1)), ('l', (x0, y1), (x0, y0)))):
            if key not in sides: continue
            n = round(math.dist(a, b) / BAY); u = style * 100 + 20 * i; v0 = 0 if style == SHOP else round((z0 - GROUND) / FLOOR) + 1; v1 = v0 + (z1 - z0) / fl
            self.quad([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], col, [(u, v0), (u + n, v0), (u + n, v1), (u, v1)])
    def box(self, x0, x1, y0, y1, z0, z1, col, bottom=True):
        a, b, c, d = (x0, y0), (x1, y0), (x1, y1), (x0, y1)
        for p, q in ((a, b), (b, c), (c, d), (d, a)): self.quad([(*p, z0), (*q, z0), (*q, z1), (*p, z1)], col)
        self.quad([(*p, z1) for p in (a, b, c, d)], col)
        if bottom: self.quad([(*p, z0) for p in (d, c, b, a)], col)
    def ring(self, x0, x1, y0, y1, prof, col):
        """a moulding swept round the building: profile points are (overhang, height)"""
        for (o0, z0), (o1, z1) in zip(prof, prof[1:]):
            P = lambda o: [(x0 - o, y0 - o), (x1 + o, y0 - o), (x1 + o, y1 + o), (x0 - o, y1 + o)]
            A, B = P(o0), P(o1)
            for i in range(4): j = (i + 1) % 4; self.quad([(*A[i], z0), (*A[j], z0), (*B[j], z1), (*B[i], z1)], col)
    def roof(self, x0, x1, y0, y1, z, col=(.16, .16, .165), h=.9, wall=CONC):
        self.ring(x0, x1, y0, y1, [(0, z), (0, z + h), (-.3, z + h), (-.3, z)], wall)
        self.quad([(x0, y0, z + .02), (x1, y0, z + .02), (x1, y1, z + .02), (x0, y1, z + .02)], col)
    def tube(self, x, y, z0, z1, r0, r1, col, n=12, cap=True):
        c = [(math.cos(i / n * math.tau), math.sin(i / n * math.tau)) for i in range(n)]
        for (a, b), (p, q) in zip(c, c[1:] + c[:1]): self.quad([(x + a * r0, y + b * r0, z0), (x + p * r0, y + q * r0, z0), (x + p * r1, y + q * r1, z1), (x + a * r1, y + b * r1, z1)][:4 if r1 > .01 else 3], col)
        if cap and r1 > .01: self.quad([(x + a * r1, y + b * r1, z1) for a, b in c], col)
    # --- rooftop and street furniture
    def tank(self, x, y, z):
        wood = (.26, .17, .11)
        for sx in (-1, 1):
            for sy in (-1, 1): self.box(x + sx * .85 - .07, x + sx * .85 + .07, y + sy * .85 - .07, y + sy * .85 + .07, z, z + 2.0, DARK, False)
        self.box(x - 1.15, x + 1.15, y - 1.15, y + 1.15, z + 1.95, z + 2.1, DARK); self.tube(x, y, z + 2.1, z + 4.5, 1.25, 1.18, wood, 14, False)
        for h in (2.5, 3.1, 3.7, 4.2): self.tube(x, y, z + h, z + h + .06, 1.28, 1.28, DARK, 14, False)
        self.tube(x, y, z + 4.5, z + 5.5, 1.38, 0, (.16, .15, .15), 14)
    def hvac(self, x, y, z, w=1.7, d=1.2, h=1.15):
        self.box(x - w, x + w, y - d, y + d, z + .2, z + h, STEEL, False)
        for i in (-1, 1): self.tube(x + i * w * .5, y, z + h, z + h + .22, d * .62, d * .62, (.12, .12, .13), 10)
        self.box(x + w, x + w + 1.6, y - .3, y + .3, z + .35, z + .85, (.40, .41, .42), False)
    def hut(self, x, y, z, col): self.box(x - 1.4, x + 1.4, y - 1.6, y + 1.6, z, z + 2.7, col, False); self.box(x - 1.55, x + 1.55, y - 1.75, y + 1.75, z + 2.7, z + 2.85, DARK); self.box(x - .5, x + .5, y - 1.65, y - 1.58, z, z + 2.1, (.20, .10, .08))
    def mast(self, x, y, z, h):
        self.tube(x, y, z, z + h, .16, .05, STEEL, 6)
        self.quad_lamp(x, y, z + h)
    def quad_lamp(self, x, y, z):
        n = len(self.uv); self.box(x - .14, x + .14, y - .14, y + .14, z, z + .28, (1, .08, .05)); self.uv[n:] = [(LAMP * 100, 0)] * (len(self.uv) - n)
    def awning(self, x0, x1, y, z, col): # over a shop window on the front
        self.quad([(x0, y - 1.15, z - .75), (x1, y - 1.15, z - .75), (x1, y, z), (x0, y, z)], col); self.quad([(x0, y - 1.15, z - .98), (x1, y - 1.15, z - .98), (x1, y - 1.15, z - .75), (x0, y - 1.15, z - .75)], col)
        self.quad([(x1, y - 1.15, z - .75), (x0, y - 1.15, z - .75), (x0, y - .02, z - .03), (x1, y - .02, z - .03)], tuple(c * .5 for c in col))
        for x, s in ((x0, 1), (x1, -1)): self.quad([(x, y, z), (x, y - 1.15, z - .75), (x, y, z - .75)][::s], col)
    def escape(self, x0, x1, y, floors):
        """fire escape: landings, rails and flights"""
        d = 1.05
        for i in range(floors):
            z = GROUND + i * FLOOR + .55; self.box(x0, x1, y - d, y, z - .06, z, DARK)
            for h in (.5, .95): self.box(x0, x1, y - d - .02, y - d + .02, z + h - .02, z + h + .02, DARK)
            for x in (x0, x1): self.box(x - .02, x + .02, y - d, y, z + .93, z + .97, DARK); self.box(x - .025, x + .025, y - d - .025, y - d + .025, z, z + .97, DARK)
            if i:
                a, b = (x0 + .4, x1 - .5) if i % 2 else (x1 - .4, x0 + .5)
                for yy in (y - .95, y - .45):
                    self.quad([(a, yy, z - FLOOR), (b, yy, z - .1), (b, yy, z + .1), (a, yy, z - FLOOR + .2)], DARK); self.quad([(a, yy, z - FLOOR + .2), (b, yy, z + .1), (b, yy, z - .1), (a, yy, z - FLOOR)], DARK)
                for k in range(1, 9): t = k / 9; xx = a + (b - a) * t; zz = z - FLOOR + FLOOR * t; self.quad([(xx - .13, y - .95, zz), (xx + .13, y - .95, zz), (xx + .13, y - .45, zz), (xx - .13, y - .45, zz)], DARK)
    def make(self):
        me = bpy.data.meshes.new(self.name); me.from_pydata(self.v, [], self.f); me.materials.append(mat)
        uv = me.uv_layers.new(name='UVMap'); col = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        for l in me.loops: uv.data[l.index].uv = (self.uv[l.vertex_index][0], 1 - self.uv[l.vertex_index][1]) # the exporter flips v
        for i, c in enumerate(self.c): col.data[i].color = (*c, 1)
        me.color_attributes.active_color = col
        o = bpy.data.objects.new(self.name, me); COL.objects.link(o); return o

def cornice(z, out=.42, drop=.75): return [(0, z - drop), (.08, z - drop), (.10, z - drop + .22), (out * .55, z - drop + .34), (out * .6, z - .28), (out, z - .20), (out, z), (0, z)]
def belt(z, o=.12, h=.28): return [(0, z), (o, z + .05), (o, z + h - .05), (0, z + h)]
def rect(w, d): return -w * BAY / 2, w * BAY / 2, -d * BAY / 2, d * BAY / 2
def body(B, w, d, floors, style, col, trim, shop=True):
    """ground floor plus an upper block; returns its rectangle and roof height"""
    x0, x1, y0, y1 = R = rect(w, d); top = GROUND + floors * FLOOR
    B.walls(*R, 0, GROUND, SHOP if shop else style, trim if shop else col); B.walls(*R, GROUND, top, style, col)
    B.ring(*R, belt(GROUND - .2, .16, .36), trim); B.ring(*R, [(0, -.6), (.10, -.6), (.10, .38), (0, .42)], tuple(c * .6 for c in trim))
    return R, top
def dentils(B, R, z, col):
    x0, x1, y0, y1 = R; n = int((x1 - x0) / .9)
    for i in range(n):
        x = x0 + (i + .5) * (x1 - x0) / n; B.box(x - .12, x + .12, y0 - .24, y0, z - .52, z - .30, col)
        B.box(x - .12, x + .12, y1, y1 + .24, z - .52, z - .30, col)

def walkup(B, lo):
    R, z = body(B, 3, 3, 4, SASH, BRICK, LIME); B.ring(*R, cornice(z + .5, .45, .9), LIME); B.roof(*R, z, h=.5, wall=LIME)
    if lo: return
    dentils(B, R, z + .5, LIME); B.escape(-1.8, 1.8, R[2], 4); B.tank(2.6, 2.6, z); B.hut(-2.6, 1.8, z, BRICK); B.hvac(-1.5, -2.9, z, 1.1, .8, .9)
    for x, c in ((-3.6, (.45, .05, .06)), (3.6, (.05, .22, .20))): B.awning(x - 1.6, x + 1.6, R[2], 3.45, c)
def rowhouse(B, lo):
    R, z = body(B, 3, 3, 3, STONE, TAN, WHITE); x0, x1, y0, y1 = R
    B.ring(*R, cornice(z + .6, .45, 1.0), WHITE); B.roof(*R, z, h=.6, wall=WHITE)
    for z1 in (GROUND + FLOOR, GROUND + 2 * FLOOR): B.ring(*R, belt(z1 - .14, .08, .24), WHITE)
    if lo: return
    dentils(B, R, z + .6, WHITE); B.hut(2.4, 2.2, z, TAN); B.hvac(-2.4, .5, z, 1.2, .9, 1)
    for x in (-4.2, 4.2): B.tube(x, 3.8, z, z + 2.2, .35, .3, BRICK, 8)
    B.awning(-1.7, 1.7, y0, 3.45, (.06, .10, .26))
def corner(B, lo):
    R, z = body(B, 4, 3, 6, STONE, LIME, (.50, .46, .40)); x0, x1, y0, y1 = R
    for i in range(5):
        x = x0 + i * BAY
        for y, s in ((y0, -1), (y1, 1)): B.box(x - .22, x + .22, min(y, y + s * .16), max(y, y + s * .16), GROUND, z - .6, LIME, False)
    for i in range(4):
        y = y0 + i * BAY
        for x, s in ((x0, -1), (x1, 1)): B.box(min(x, x + s * .16), max(x, x + s * .16), y - .22, y + .22, GROUND, z - .6, LIME, False)
    B.ring(*R, belt(GROUND + 5 * FLOOR - .18, .22, .36), WHITE); B.ring(*R, cornice(z + .8, .45, 1.2), WHITE); B.roof(*R, z, h=.8, wall=LIME)
    if lo: return
    dentils(B, R, z + .8, WHITE); B.hvac(-3, 1, z); B.hvac(2, -2, z, 1.4, 1); B.hut(4, 2.6, z, LIME)
    for x in (-5.4, -1.8, 1.8, 5.4): B.awning(x - 1.5, x + 1.5, y0, 3.45, (.10, .20, .12))
def loft(B, lo):
    R, z = body(B, 3, 4, 5, LOFT, (.34, .15, .10), (.30, .29, .28)); x0, x1, y0, y1 = R
    for i in range(4):
        x = x0 + i * BAY
        for y, s in ((y0, -1), (y1, 1)): B.box(x - .28, x + .28, min(y, y + s * .14), max(y, y + s * .14), GROUND, z + .5, (.36, .16, .11), False)
    B.ring(*R, belt(z - .1, .20, .5), LIME); B.roof(*R, z, h=1.1, wall=(.34, .15, .10))
    if lo: return
    B.tank(-2.4, 3.4, z); B.hvac(2.6, -3, z, 1.5, 1.1); B.hut(2.6, 3.6, z, (.34, .15, .10)); B.escape(-1.8, 1.8, y0 - .14, 5)
def setback(B, parts, style, col, trim, lo, piers=True):
    """stepped tower; parts are (bays wide, bays deep, floors)"""
    z = GROUND; R = rect(*parts[0][:2])
    B.walls(*R, 0, GROUND, SHOP, trim); B.ring(*R, [(0, -.6), (.12, -.6), (.12, .5), (0, .55)], DARK); B.ring(*R, belt(GROUND - .2, .2, .45), trim)
    for w, d, n in parts:
        R = x0, x1, y0, y1 = rect(w, d); t = z + n * FLOOR
        B.walls(*R, z, t, style, col)
        if piers:
            for i in range(w + 1):
                x = x0 + i * BAY
                for y, s in ((y0, -1), (y1, 1)): B.box(x - .25, x + .25, min(y, y + s * .24), max(y, y + s * .24), z, t + .9, trim, False)
            for i in range(d + 1):
                y = y0 + i * BAY
                for x, s in ((x0, -1), (x1, 1)): B.box(min(x, x + s * .24), max(x, x + s * .24), y - .25, y + .25, z, t + .9, trim, False)
        B.ring(*R, belt(t - .15, .14, .4), trim); B.roof(*R, t, h=.9, wall=trim); z = t
    return R, z
def deco(B, lo):
    R, z = setback(B, [(4, 4, 9), (3, 3, 6), (2, 2, 4)], STONE, (.50, .45, .38), LIME, lo)
    B.box(-1.9, 1.9, -1.9, 1.9, z, z + 2.6, LIME, False); B.ring(-1.9, 1.9, -1.9, 1.9, belt(z + 2.3, .2, .5), (.45, .33, .14)); B.tube(0, 0, z + 2.6, z + 6.2, 1.5, .35, (.20, .30, .28), 8); B.mast(0, 0, z + 6.2, 7)
def brickt(B, lo):
    R, z = setback(B, [(4, 3, 8), (3, 2, 5)], SASH, (.36, .20, .15), (.46, .36, .28), lo)
    B.box(-2.4, 2.4, -1.6, 1.6, z, z + 3, (.36, .20, .15), False)
    if not lo: B.hvac(0, 0, z + 3, 1.3, .9, 1); B.tank(-3.4, 0, z)
def glass(B, lo):
    R = x0, x1, y0, y1 = rect(4, 4); z = GROUND + 21 * FLOOR
    B.walls(*R, 0, GROUND, SHOP, STEEL); B.walls(*R, GROUND, z, GLASS, (.30, .36, .42)); B.ring(*R, belt(GROUND - .15, .35, .4), STEEL)
    for i in range(5):
        x = x0 + i * BAY
        for y, s in ((y0, -1), (y1, 1)): B.box(x - .06, x + .06, min(y, y + s * .30), max(y, y + s * .30), GROUND, z + 1.6, WHITE, False)
        for xx, s in ((x0, -1), (x1, 1)): B.box(min(xx, xx + s * .30), max(xx, xx + s * .30), x - .06, x + .06, GROUND, z + 1.6, WHITE, False)
    B.roof(*R, z, h=1.6, wall=STEEL); B.box(-3.6, 3.6, -3, 3, z, z + 3.6, (.22, .23, .25), False); B.mast(2, 1, z + 3.6, 6)
    if not lo: B.hvac(-1, 0, z + 3.6); B.hvac(-5.4, 0, z, .9, 1.6)
def twin(B, lo):
    R, z0 = body(B, 4, 4, 2, RIBBON, WHITE, STEEL); B.roof(*R, z0, (.12, .20, .09), 1.0, WHITE)
    x0, x1, y0, y1 = r = (-1.5 * BAY, 1.5 * BAY, -1 * BAY, 1 * BAY); z = z0 + 8 * FLOOR
    B.walls(*r, z0, z, GLASS, (.24, .34, .36)); B.roof(*r, z, h=1.3, wall=STEEL); B.box(-2, 2, -1.8, 1.8, z, z + 2.8, STEEL, False)
    for x in (x0, x1): B.box(x - .35, x + .35, y0 - .1, y1 + .1, z0, z + 1.5, WHITE, False)
    if not lo: B.hvac(-5, 5.4, z0, 1.2, .8, 1); B.hvac(3, 5.4, z0, 1.5, .8, 1)
def slab(B, lo):
    R, z = body(B, 4, 3, 11, RIBBON, CONC, DARK); x0, x1, y0, y1 = R
    for i in range(12): B.ring(*R, [(0, GROUND + i * FLOOR - .55), (.22, GROUND + i * FLOOR - .55), (.22, GROUND + i * FLOOR + .55), (0, GROUND + i * FLOOR + .55)], (.50, .50, .48))
    B.roof(*R, z, h=1.0); B.box(-3.4, 1.4, -2.2, 2.2, z, z + 3.2, (.30, .30, .31), False)
    if not lo: B.hvac(4.4, 0, z, 1.3, 1.6); B.hvac(-1, 0, z + 3.2, 1.6, 1.2); B.mast(1, 1.6, z + 3.2, 4)
def flats(B, lo):
    R, z = body(B, 4, 3, 9, BALCONY, WHITE, (.30, .30, .31)); x0, x1, y0, y1 = R
    for i in range(9):
        zz = GROUND + i * FLOOR
        for a, b in ((x0 + .3, -.35), (.35, x1 - .3)):
            for y, s in ((y0, -1), (y1, 1)):
                p, q = sorted((y, y + s * 1.25)); B.box(a, b, p, q, zz - .02, zz + .14, (.58, .58, .56))
                if not lo: p, q = sorted((y + s * 1.19, y + s * 1.25)); B.box(a, b, p, q, zz + .14, zz + 1.05, (.20, .27, .30)); B.box(a, b, p - .02, q + .02, zz + 1.05, zz + 1.10, STEEL)
    B.box(-.35, .35, y0 - .3, y1 + .3, GROUND, z + 1, (.62, .36, .20), False); B.roof(*R, z, h=1.0, wall=WHITE)
    if not lo: B.hut(-3.4, 1.6, z, WHITE); B.hvac(3, 0, z); B.hvac(3, 3.4, z, 1.2, .8)
for fn in (walkup, rowhouse, corner, loft, deco, brickt, glass, twin, slab, flats):
    for lo, tag in ((False, ''), (True, '_lo')): B = Building(fn.__name__ + tag); fn(B, lo); B.make()
objs = list(COL.objects); print('CITY tris', {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs})

if '--' in sys.argv:
    m = mat.node_tree; b = next(n for n in m.nodes if n.type == 'BSDF_PRINCIPLED'); a = m.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'Col'; m.links.new(a.outputs[0], b.inputs['Base Color'])
    hi = [o for o in objs if not o.name.endswith('_lo')]
    for o in objs: o.hide_render = o.name.endswith('_lo')
    for i, o in enumerate(hi): o.location = ((i % 5) * 20 - 40, (i // 5) * 34, 0); o.rotation_euler = (0, 0, .35)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1500, 900
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs[0].default_value = (.5, .6, .75, 1)
    bpy.ops.mesh.primitive_plane_add(size=600)
    ld = bpy.data.lights.new('s', 'SUN'); ld.energy = 3; l = bpy.data.objects.new('s', ld); l.rotation_euler = (.8, .4, 0); COL.objects.link(l)
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); COL.objects.link(c); sc.camera = c; c.location = (0, -95, 48); c.data.lens = 34; c.data.clip_end = 900
    c.rotation_euler = (Vector((0, 10, 18)) - c.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = sys.argv[-1]; bpy.ops.render.render(write_still=True); sys.exit()
bpy.ops.export_scene.gltf(filepath=os.path.join(pack.ROOT, 'assets', 'city.glb'), export_format='GLB', export_yup=True, export_animations=False, export_vertex_color='ACTIVE')
pack.embed('city')
