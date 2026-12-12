"""Builds a tram ramp portal (FLUP style) in Blender and renders it as a BAT
with BAT4Blender.

In the running Blender (scene only, for a look):

    exec(compile(open(path).read(), path, 'exec'), {'__file__': path, '__name__': 'build_ramp'})
    build('tia')

Full render, in the background (about 10 minutes per style on the CPU):

    blender -b --python build_ramp.py -- tia

The render writes the BAT4Blender output (one OBJ per view, 256 px PNG
slices) to bat/<style>/. generate_ramp.py packs it into the DAT.

Frame: Blender X east, Y north, Z up, centre of the 3-tile ramp at the
origin. The road goes down to the north: the portal tile is y = 8..24, the
tunnel starts at y = 24. The depths follow the NAM Road FLUP ramp: 0 m at
y = -24, -3, -7 and -10 m at the tile edges.
"""
import importlib.util
import math
import os
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('tram_portal_model', os.path.join(HERE, 'build_model.py'))
model = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(model)

MAGICK = r'D:\Applications\ImageMagick-7.1.2-Q16-HDRI\magick.exe'
PROFILE = [(-24.0, 0.0), (-8.0, -3.0), (8.0, -7.0), (24.0, -10.0)]
END = 24.0
COPING = 0.15            # wall top above the ground
WALL = 0.3               # wall thickness, and width of the cap on top
BORE_HEIGHT = 5.6
RAIL_HEIGHT = 1.4
TUNNEL_DEPTH = 14.0      # bore interior behind the head wall

# Cross-sections, x from the west wall to the east wall. Each band of the
# floor takes the surface texture from u0 to u1 across its width. A NAM
# surface tile runs from the outer sidewalk (u = 0) to the median (u = 1).
STYLES = {
    'tia': dict(
        gid=0x4A7E2A00,
        surface='surface_58400F04.png',
        half_width=16.0,
        wall_x=13.25,
        # The left half is the texture, the right half the texture mirrored.
        floor=[(-13.25, 0.0, 0.172, 1.0), (0.0, 13.25, 1.0, 0.172)],
        sidewalk=(0.0, 0.14),
        piers=[(-4.5, -3.7), (3.7, 4.5)],
        # Above each car lane, west to east. The tram bore has the name plate.
        signals=[-11.2, -6.8, 6.8, 11.2],
    ),
}


def depth(y):
    """Floor height: a smooth curve through PROFILE, level at both ends."""
    ys = [p[0] for p in PROFILE]
    zs = [p[1] for p in PROFILE]
    y = max(ys[0], min(ys[-1], y))
    i = max(k for k in range(len(ys) - 1) if ys[k] <= y)
    i = min(i, len(ys) - 2)

    def slope(k):
        if k == 0 or k == len(ys) - 1:
            return 0.0
        return (zs[k + 1] - zs[k - 1]) / (ys[k + 1] - ys[k - 1])

    h = ys[i + 1] - ys[i]
    t = (y - ys[i]) / h
    h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
    h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
    return h00 * zs[i] + h10 * h * slope(i) + h01 * zs[i + 1] + h11 * h * slope(i + 1)


class Ramp:
    """bmesh with one material slot per material and one UV map."""

    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new('UVMap')
        self.materials = []

    def slot(self, mat):
        if mat not in self.materials:
            self.materials.append(mat)
        return self.materials.index(mat)

    def face(self, points, mat, uvs=None):
        verts = [self.bm.verts.new(p) for p in points]
        f = self.bm.faces.new(verts)
        f.material_index = self.slot(mat)
        if uvs:
            for loop, uv in zip(f.loops, uvs):
                loop[self.uv].uv = uv
        return f

    def box(self, x0, x1, y0, y1, z0, z1, mat):
        bm = self.bm
        v = [bm.verts.new((x, y, z)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        index = self.slot(mat)
        for quad in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            f = bm.faces.new([v[k] for k in quad])
            f.material_index = index

    def to_object(self, name, scene):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for mat in self.materials:
            mesh.materials.append(mat)
        ob = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(ob)
        return ob


def bumpy(mat, strength=0.6):
    """Adds a rough, pitted surface to a material."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 18.0
    noise.inputs['Detail'].default_value = 10.0
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    links.new(noise.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def materials(style):
    surface = model.surface('TRP_Surface')
    tex = next(n for n in surface.node_tree.nodes if n.type == 'TEX_IMAGE')
    tex.image = bpy.data.images.load(os.path.join(HERE, style['surface']), check_existing=True)
    tex.extension = 'REPEAT'
    return dict(
        surface=surface,
        wall=model.concrete('TRP_Wall', (0.55, 0.54, 0.51), (0.66, 0.65, 0.61), joints=True, weathering=0.35),
        trim=model.concrete('TRP_Trim', (0.62, 0.61, 0.58), (0.72, 0.71, 0.67), joints=False, weathering=0.3),
        steel=model.plain('TRP_Steel', (0.05, 0.055, 0.06)),
        dark=model.plain('TRP_Dark', (0.01, 0.01, 0.012)),
        tunnel=model.concrete('TRP_Tunnel', (0.2, 0.2, 0.19), (0.28, 0.27, 0.26), joints=False, weathering=0.3),
        gutter=model.plain('TRP_Gutter', (0.07, 0.07, 0.07)),
        pillar=bumpy(model.concrete('TRP_Pillar', (0.42, 0.41, 0.38), (0.6, 0.59, 0.55), joints=False,
                                    weathering=0.8)),
        lamp=model.plain('TRP_Lamp', (1.0, 0.86, 0.6), emission=10.0),
        board=model.plain('TRP_Board', (0.015, 0.015, 0.017)),
        go=model.plain('TRP_Go', (0.1, 1.0, 0.25), emission=6.0),
        stop=model.plain('TRP_Stop', (1.0, 0.08, 0.05), emission=6.0),
        hazard=model.hazard('TRP_Hazard'),
        plate=model.plain('TRP_Plate', (0.06, 0.22, 0.36)),
    )


def build_floor(r, style, mats, steps=48):
    ys = [-END + 2 * END * k / steps for k in range(steps + 1)]
    for x0, x1, u0, u1 in style['floor']:
        for y0, y1 in zip(ys, ys[1:]):
            r.face([(x0, y0, depth(y0)), (x1, y0, depth(y0)), (x1, y1, depth(y1)), (x0, y1, depth(y1))],
                   mats['surface'], [(u0, y0 / 16), (u1, y0 / 16), (u1, y1 / 16), (u0, y1 / 16)])
    # The road continues level into the tunnel.
    for x0, x1, u0, u1 in style['floor']:
        z = PROFILE[-1][1]
        r.face([(x0, END, z), (x1, END, z), (x1, END + TUNNEL_DEPTH, z), (x0, END + TUNNEL_DEPTH, z)],
               mats['surface'], [(u0, END / 16), (u1, END / 16), (u1, (END + TUNNEL_DEPTH) / 16),
                                 (u0, (END + TUNNEL_DEPTH) / 16)])


def build_walls(r, style, mats, steps=48):
    wx, hw = style['wall_x'], style['half_width']
    ys = [-END + 2 * END * k / steps for k in range(steps + 1)]
    su0, su1 = style['sidewalk']
    for side in (-1, 1):
        inner, outer = side * wx, side * (wx + WALL)
        for y0, y1 in zip(ys, ys[1:]):
            # Inner face, from the floor to the coping.
            r.face([(inner, y0, depth(y0) - 0.05), (inner, y1, depth(y1) - 0.05),
                    (inner, y1, COPING), (inner, y0, COPING)], mats['wall'])
        r.box(min(inner, outer), max(inner, outer), -END, END, -0.5, COPING, mats['trim'])
        # Sidewalk at grade, outside the wall.
        x0, x1 = sorted((outer, side * hw))
        u = [su0 + (su1 - su0) * (abs(x) - (wx + WALL)) / (hw - wx - WALL) for x in (x0, x1)]
        r.face([(x0, -END, 0.0), (x1, -END, 0.0), (x1, END, 0.0), (x0, END, 0.0)], mats['surface'],
               [(u[0], -END / 16), (u[1], -END / 16), (u[1], END / 16), (u[0], END / 16)])


def build_head_wall(r, style, mats):
    wx = style['wall_x']
    floor = PROFILE[-1][1]
    top = floor + BORE_HEIGHT
    y0, y1 = END - WALL, END
    # Above the bores, then the piers between them.
    r.box(-wx - WALL, wx + WALL, y0, y1, top, COPING, mats['trim'])
    r.box(-wx - WALL, wx + WALL, y0 - 0.25, y1, top - 0.5, top, mats['trim'])
    r.box(-wx - WALL, wx + WALL, y0 - 0.35, y1, COPING - 0.45, COPING, mats['trim'])
    for x0, x1 in style['piers']:
        r.box(x0, x1, y0, y1 + TUNNEL_DEPTH, floor, top, mats['wall'])
    # Bore interior: side walls, ceiling and a black back plate.
    yb = END + TUNNEL_DEPTH
    for side in (-1, 1):
        x = side * wx
        r.face([(x, END, floor), (x, yb, floor), (x, yb, top), (x, END, top)], mats['tunnel'])
    r.face([(-wx, END, top), (wx, END, top), (wx, yb, top), (-wx, yb, top)], mats['tunnel'])
    r.face([(-wx, yb - 0.01, floor), (wx, yb - 0.01, floor), (wx, yb - 0.01, top), (-wx, yb - 0.01, top)],
           mats['dark'])


def build_railing(r, mats, start, end, fixed, along_x):
    """Steel railing on a wall top: posts, a handrail, a kick rail and dense
    bars, like the NAM FLUP fences, but sturdier so it reads at zoom 5."""
    def place(a, b, c0, c1, z0, z1):
        if along_x:
            r.box(a, b, c0, c1, z0, z1, mats['steel'])
        else:
            r.box(c0, c1, a, b, z0, z1, mats['steel'])

    top = COPING + RAIL_HEIGHT
    length = end - start
    posts = max(1, round(length / 2.0))
    for k in range(posts + 1):
        s = start + k * length / posts
        place(s - 0.05, s + 0.05, fixed - 0.05, fixed + 0.05, COPING, top)
    place(start, end, fixed - 0.06, fixed + 0.06, top - 0.08, top)            # handrail
    place(start, end, fixed - 0.04, fixed + 0.04, COPING + 0.12, COPING + 0.2)  # kick rail
    bars = round(length / 0.16)
    for k in range(bars + 1):
        s = start + k * length / bars
        place(s - 0.018, s + 0.018, fixed - 0.018, fixed + 0.018, COPING + 0.2, top - 0.08)


def build_pillars(r, mats, xs, ys):
    """Slim concrete posts between the railing sections: base, shaft and cap."""
    top = COPING + RAIL_HEIGHT + 0.15
    for x in xs:
        for y in ys:
            for half, z0, z1 in ((0.15, COPING, COPING + 0.12), (0.1, COPING + 0.12, top),
                                 (0.14, top, top + 0.08)):
                r.box(x - half, x + half, y - half, y + half, z0, z1, mats['pillar'])


def build_details(r, style, mats):
    """Drain gutters at the wall feet, LED lane signals above the lanes,
    hazard chevrons on the pier noses and a name plate."""
    wx = style['wall_x']
    floor = PROFILE[-1][1]
    for side in (-1, 1):
        x0, x1 = sorted((side * wx, side * (wx - 0.35)))
        for k in range(48):
            y0, y1 = -END + k, -END + k + 1
            r.face([(x0, y0, depth(y0) + 0.01), (x1, y0, depth(y0) + 0.01),
                    (x1, y1, depth(y1) + 0.01), (x0, y1, depth(y1) + 0.01)], mats['gutter'])
    face = END - WALL
    for x in style['signals']:
        lane_signal(r, mats, x, face, floor + BORE_HEIGHT + 0.15, going_in=x > 0)
    y = face - 0.03
    for x0, x1 in style['piers']:
        r.box(x0, x1, y - 0.04, y + 0.01, floor + 0.2, floor + 1.8, mats['hazard'])
    # Name plate, level with the lane signals.
    r.box(-2.2, 2.2, face - 0.22, face, floor + BORE_HEIGHT + 0.15, floor + BORE_HEIGHT + 1.25, mats['plate'])


def build_lamps(r, style, mats):
    """Wall lamps at a fixed height above the road, only where the wall is
    high enough, and a row of ceiling lights in each bore."""
    wx = style['wall_x']
    floor = PROFILE[-1][1]
    y = -END + 2.0
    while y < END - WALL - 1.0:
        if -depth(y) >= 4.5:
            z = depth(y) + 3.2
            for side in (-1, 1):
                x0, x1 = sorted((side * wx, side * (wx - 0.22)))
                r.box(x0, x1, y - 0.35, y + 0.35, z, z + 0.16, mats['steel'])
                x0, x1 = sorted((side * (wx - 0.03), side * (wx - 0.19)))
                r.box(x0, x1, y - 0.3, y + 0.3, z - 0.03, z, mats['lamp'])
        y += 4.0
    z = floor + BORE_HEIGHT
    for (x0, x1), (x2, x3) in zip([(-wx, None)] + style['piers'], style['piers'] + [(None, wx)]):
        x = ((x1 if x1 is not None else x0) + (x2 if x2 is not None else x3)) / 2
        y = END + 1.5
        while y < END + TUNNEL_DEPTH - 1.0:
            r.box(x - 0.15, x + 0.15, y - 0.6, y + 0.6, z - 0.06, z - 0.01, mats['lamp'])
            y += 3.0


def lane_signal(r, mats, x, face, z, going_in, size=1.1):
    """LED lane control board on the head wall: a green arrow down over the
    lanes into the tunnel (drive on right: the east side), a red X over the
    lanes that come out."""
    h = size / 2
    zc = z + h
    y = face - 0.22
    r.box(x - h, x + h, y, face, z, z + size, mats['board'])
    y -= 0.01
    if going_in:
        w, head = 0.09, 0.3
        r.face([(x - w, y, zc + 0.38), (x + w, y, zc + 0.38), (x + w, y, zc - 0.05), (x - w, y, zc - 0.05)],
               mats['go'])
        r.face([(x - head, y, zc - 0.05), (x + head, y, zc - 0.05), (x, y, zc - 0.4)], mats['go'])
    else:
        a, w = 0.36, 0.07
        for sign in (1, -1):
            r.face([(x - a - w * sign, y, zc - a * sign), (x - a + w * sign, y, zc - a * sign),
                    (x + a + w * sign, y, zc + a * sign), (x + a - w * sign, y, zc + a * sign)], mats['stop'])


def first_deep(y_min_depth=0.6):
    """First y where the trench is deep enough for a railing."""
    y = -END
    while depth(y) > -y_min_depth:
        y += 0.25
    return y


def build_ground(style, scene):
    """Ground with a hole for the trench. Its holdout shader makes it
    transparent, but it still hides the parts below ground, as earth does."""
    mat, tree, bsdf = model.new_material('TRP_Holdout')
    out = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL')
    tree.links.new(tree.nodes.new('ShaderNodeHoldout').outputs[0], out.inputs['Surface'])
    wx, far, z = style['wall_x'], 200.0, -0.01
    r = Ramp()
    for x0, x1, y0, y1 in ((-far, far, -far, -END), (-far, far, END - WALL, far),
                           (-far, -wx, -END, END - WALL), (wx, far, -END, END - WALL)):
        r.face([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], mat)
    r.to_object('TRP_Ground', scene)


def build_lod(style, scene):
    """The flat top of the footprint, and thin boxes for the railings. The
    renders are projected on it, so it must cover all that sticks up."""
    import BAT4Blender.Utils as b4b_utils
    from BAT4Blender.Config import LODZ_NAME
    coll = b4b_utils.b4b_collection()
    for ob in list(coll.objects):
        if ob.name.startswith('LOD'):
            bpy.data.objects.remove(ob, do_unlink=True)
    hw, wx = style['half_width'], style['wall_x']
    rail = wx + WALL / 2
    height = COPING + RAIL_HEIGHT + 0.3
    r = Ramp()
    r.face([(-hw, -END, 0.02), (hw, -END, 0.02), (hw, END, 0.02), (-hw, END, 0.02)], None)
    y = first_deep()
    for side in (-1, 1):
        r.box(side * rail - 0.3, side * rail + 0.3, y - 0.3, END, 0.02, height, None)
    r.box(-rail - 0.3, rail + 0.3, END - WALL - 0.3, END, 0.02, height, None)
    bmesh.ops.remove_doubles(r.bm, verts=r.bm.verts, dist=0.001)
    mesh = bpy.data.meshes.new('TRP_LOD')
    r.bm.to_mesh(mesh)
    r.bm.free()
    for name in LODZ_NAME:
        ob = bpy.data.objects.new(name, mesh)
        ob.hide_render = True
        ob.display_type = 'WIRE'
        coll.objects.link(ob)


def build(name):
    style = STYLES[name]
    scene_name = 'TramRamp_' + name
    old = bpy.data.scenes.get(scene_name)
    if old:
        for ob in list(old.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(old)
    if bpy.context.window:
        scene = bpy.data.scenes.new(scene_name)
        bpy.context.window.scene = scene
    else:
        # Background mode has no window to switch scenes: use the empty start scene.
        scene = bpy.context.scene
        for ob in list(scene.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        scene.name = scene_name
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True

    mats = materials(style)
    r = Ramp()
    build_floor(r, style, mats)
    build_walls(r, style, mats)
    build_head_wall(r, style, mats)
    rail = style['wall_x'] + WALL / 2
    y = first_deep()
    for side in (-1, 1):
        build_railing(r, mats, y, END - WALL, side * rail, along_x=False)
    build_railing(r, mats, -rail, rail, END - WALL / 2, along_x=True)
    build_pillars(r, mats, (-rail, rail), [v for v in (-16.0, -8.0, 0.0, 8.0, 16.0) if v > y] + [END - WALL / 2])
    build_details(r, style, mats)
    build_lamps(r, style, mats)
    r.to_object('TRP_' + name, scene)
    build_ground(style, scene)

    import BAT4Blender.World as b4b_world
    b4b_world.setup_world(bpy.context)
    build_lod(style, scene)
    scene.b4b.group_id = '%08x' % style['gid']
    return scene


def render(name, out_dir):
    """Renders all zooms and rotations, as BAT4Blender's Render button, into out_dir."""
    import BAT4Blender.Renderer as renderer
    from BAT4Blender.Enums import Rotation, Zoom
    from BAT4Blender.Rig import Rig
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    renderer.get_relative_path_for = lambda fn: os.path.join(out_dir, fn)
    supersampling = renderer.SuperSampling(enabled=True, magick_exe=MAGICK,
                                           downsampling_filter=scene.b4b.downsampling_filter)
    gid = scene.b4b.group_id
    files = []
    for z in Zoom:
        for v in Rotation:
            Rig.setup(v, z, hd=False)
            args = renderer.Renderer.render_pre(z, v, gid, 'TramRamp_' + name, hd=False, supersampling=supersampling)
            bpy.ops.render.render(write_still=True)
            files += list(renderer.Renderer.render_post(z, v, gid, *args))
    return files


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['tia']
    build(argv[0])
    print('\n'.join(render(argv[0], os.path.join(HERE, 'bat', argv[0]))))
