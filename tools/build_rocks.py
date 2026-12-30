"""Sculpts the rocks in Blender and embeds them in index.html.

    blender -b --factory-startup -P tools/build_rocks.py            # build + embed
    blender -b --factory-startup -P tools/build_rocks.py -- out.png # preview render only

Each rock is about 1 m in radius with its base sunk below z = 0. `_lo` is the distant version.
"""
import math, os, random, sys
import bpy
from mathutils import Vector, noise
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack

bpy.ops.wm.read_factory_settings(use_empty=True)
COL = bpy.context.scene.collection
mat = bpy.data.materials.new('rock'); mat.use_nodes = True

def sculpt(kind, seed, squash, at=(0, 0, 0), size=1, sub=5):
    r = random.Random(seed); off = Vector((seed * 7.1, seed * 3.3, seed * 1.7))
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=1)
    o = bpy.context.object; me = o.data
    cuts = []                                                  # flat fracture faces
    for _ in range({'boulder': 13, 'slab': 9, 'crag': 20}[kind]):
        n = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, .45 if kind == 'slab' else .8))).normalized()
        cuts.append((n, r.uniform(.66, .90) if kind != 'crag' else r.uniform(.50, .80)))
    layers = [r.uniform(.84, 1.06) for _ in range(40)]
    for v in me.vertices:
        p = v.co.copy()
        p *= 1 + .22 * noise.noise(p * 1.1 + off)
        for n, d in cuts:
            e = p.dot(n) - d
            if e > 0: p -= n * e * (.80 if kind == 'boulder' else .97)
        if kind == 'slab':                                     # sandstone: hard and soft beds weather differently
            h = (p.z + 1.2 + .10 * noise.noise(p * .8 + off)) * 10; i = int(h); f = h - i
            k = layers[i] + (layers[i + 1] - layers[i]) * max(0, min(1, (f - .72) / .28))
            p.x *= k; p.y *= k
        if kind == 'crag': p.x += .22 * p.z; p.z *= 1 + .5 * max(0, noise.noise(p * .9 - off))
        d = p.normalized(); a = .030 if kind == 'crag' else .038
        p += d * (a * noise.fractal(p * 3.5 + off, 1, 2, 4) + .010 * noise.noise(p * 17))
        v.co = Vector((p.x, p.y, p.z * squash)) * size + Vector(at)
    return o
def rock(name, kind, seed, squash, sink, hi=620, lo=90):
    r = random.Random(seed + 99)
    objs = [sculpt(kind, seed, squash)]
    for i in range(3):                                         # broken pieces around the foot
        a = r.uniform(0, math.tau); d = r.uniform(.95, 1.2); s = r.uniform(.10, .24)
        objs.append(sculpt(kind, seed + 10 + i, .8, (math.cos(a) * d, math.sin(a) * d, sink + s * .2), s, 3))
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); src = bpy.context.object
    for v in src.data.vertices: v.co.z -= sink
    for tag, tris in (('', hi), ('_lo', lo)):
        o = bpy.data.objects.new(name + tag, src.data.copy()); COL.objects.link(o)
        m = o.modifiers.new('d', 'DECIMATE'); m.ratio = tris / len(o.data.polygons)
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = me; me.name = name + tag
        me.materials.clear(); me.materials.append(mat)
        near = [[] for _ in me.vertices]
        for e in me.edges: a, b = e.vertices; near[a].append(b); near[b].append(a)
        col = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        for v in me.vertices:                                  # edges catch light and wear pale, hollows and the foot stay dark
            c = sum(((me.vertices[k].co - v.co).normalized().dot(v.normal) for k in near[v.index]), 0) / max(1, len(near[v.index]))
            s = max(.45, min(1, .82 - c * .9)) * (.62 + .38 * max(0, min(1, (v.co.z + .05) / .35)))
            col.data[v.index].color = (s, s, s, 1)
        me.color_attributes.active_color = col
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(34))
    bpy.data.objects.remove(src)
rock('boulder1', 'boulder', 4, .80, -.10); rock('boulder2', 'boulder', 17, .66, -.12)
rock('slab1', 'slab', 6, .72, -.14); rock('slab2', 'slab', 23, .98, -.18)
rock('crag1', 'crag', 9, 1.10, -.16); rock('crag2', 'crag', 31, .82, -.12)
rock('boulder3', 'boulder', 52, 1.0, -.16); rock('slab3', 'slab', 41, .50, -.10); rock('crag3', 'crag', 58, 1.45, -.2)
rocks = [o for o in COL.objects]
print('ROCK tris', {o.name: len(o.data.polygons) for o in rocks})

if '--' in sys.argv:
    for i, o in enumerate(sorted(rocks, key=lambda o: o.name.endswith('_lo'))): o.location = ((i % 6) * 2.9 - 7.2, (i // 6) * -3.4, 0)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1280, 560
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs[0].default_value = (.4, .5, .65, 1)
    bpy.ops.mesh.primitive_plane_add(size=80)
    ld = bpy.data.lights.new('s', 'SUN'); ld.energy = 4; lo = bpy.data.objects.new('s', ld); lo.rotation_euler = (.8, .5, 0); COL.objects.link(lo)
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); COL.objects.link(c); sc.camera = c; c.location = (0, -15, 6.5); c.data.lens = 32
    c.rotation_euler = (Vector((0, -1.6, .3)) - c.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = sys.argv[-1]; bpy.ops.render.render(write_still=True); sys.exit()
bpy.ops.export_scene.gltf(filepath=os.path.join(pack.ROOT, 'assets', 'rocks.glb'), export_format='GLB', export_yup=True, export_animations=False, export_vertex_color='ACTIVE', export_texcoords=False)
pack.embed('rocks')
