"""Builds a tram ramp portal (FLUP style) in Blender and renders it as a BAT
with BAT4Blender.

In the running Blender (scene only, for a look):

    exec(compile(open(path).read(), path, 'exec'), {'__file__': path, '__name__': 'build_ramp'})
    build('tia')        # or 'tir', 'wtir'

Full render by day, by Maxis night and by Dark Nite, zoom 5 in HD, in the
background. Name the modes after the style to render only those:

    blender -b --python build_ramp.py -- tia [DAY MAXIS_NIGHT DARK_NIGHT]

A one-tile style (tir) is a 1 x 3 tile ramp, a two-tile style a 2 x 3 one.

The render writes the BAT4Blender output (one OBJ per view, 256 px PNG
slices, night slices with the night bit in the name) to bat/<style>/.
generate_ramp.py packs it into the DAT.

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
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


model = _load('tram_portal_model', 'build_model.py')
profile = _load('tram_ramp_profile', 'ramp_profile.py')
PROFILE, END, depth = profile.PROFILE, profile.END, profile.depth

MAGICK = r'D:\Applications\ImageMagick-7.1.2-Q16-HDRI\magick.exe'
# Simlish Deja Vu Sans by gazifu (modthesims.info, t=525099): Latin letters in,
# Simlish glyphs out. The DIN-like Windows font is the fallback.
SIGN_FONTS = [os.path.join(HERE, 'SimlishDejaVuSans-Bold.otf'), r'C:\Windows\Fonts\bahnschrift.ttf']
COPING = 0.15            # wall top above the ground
WALL = 0.3               # wall thickness, and width of the cap on top
BORE_HEIGHT = 5.6
RAIL_HEIGHT = 1.4
TUNNEL_DEPTH = 14.0      # bore interior behind the head wall
COLLAR = 0.35            # frame around the bores, as on the hillside portal
COLLAR_RIM = 0.6
CHAMFER = 0.7
RIB_PITCH = 0.75         # vertical form-liner ribs on the retaining walls
# Wall lamps every 8 m, at the quarter points of the 16 m tiles, so the
# rhythm continues on the next tile. All stay below ground, under the flat LOD.
WALL_LAMP_YS = (-4.0, 4.0, 12.0, 20.0)
# The LOD is one flat plane at this height, as the NAM ramp props. Lower, the
# terrain of the approach tiles drew over it in game.
LOD_HEIGHT = 0.3
# Under the BAT4Blender sky, a neutral grey floor in the sun renders as this
# linear colour: the light is magenta, and AgX showed the road pink next to
# the network tiles. The day pass maps this colour to white, and uses the
# Standard view so the floor keeps the contrast of the NAM texture. Measured
# on the wtir floor: hue within 4 %, brightness within 6 % of the texture.
DAY_WHITE_POINT = (1.166, 1.0, 1.117)
PLATE_TEXT_SIZE = 0.5    # 0.7 filled the plate
GUARDRAIL_FROM = 0.0    # the guardrails between road and tram start here
POST_SPACING = 1.905
# W-beam cross-section: (distance in front of the blockouts, height above the ground).
W_BEAM = [(0.03, 0.44), (0.083, 0.49), (0.083, 0.54), (0.02, 0.595), (0.083, 0.65), (0.083, 0.7),
          (0.03, 0.75)]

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
        plate_text='TUNNEL',    # the font writes it in Simlish glyphs. Each style has its own word.
    ),
    # NAM Tram in Road, one tile. Its texture spans the whole tile: u = 0 is
    # the west sidewalk, u = 1 the east one. The kerbs are at 7.0 m.
    'tir': dict(
        gid=0x4A7E4A00,
        surface='surface_58480F04.png',
        half_width=8.0,
        wall_x=7.0,
        floor=[(-7.0, 7.0, 0.0625, 0.9375)],
        sidewalk=(0.044, 0.0),
        # Between the car lane (3.75 m out) and the tram (2.0 m, 1.35 m wide).
        piers=[(-4.15, -3.45), (3.45, 4.15)],
        signals=[-5.5, 5.5],
        plate_text='TRAMWAY',
    ),
    # Wide Tram in Road of nam-mbcw-extension, two tiles. The texture is the
    # west tile 0x5C570000: u = 0 is the outer edge, u = 1 the centre line.
    # The road has TiR's cross-section inside the kerbs at 7.0 m.
    'wtir': dict(
        gid=0x4A7E8A00,
        surface='surface_5C570004.png',
        half_width=16.0,
        wall_x=7.0,
        floor=[(-7.0, 0.0, 0.5625, 1.0), (0.0, 7.0, 1.0, 0.5625)],
        sidewalk=(0.544, 0.0),
        piers=[(-4.15, -3.45), (3.45, 4.15)],
        signals=[-5.5, 5.5],
        plate_text='CENTRUM',
    ),
}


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
        return v

    def prism(self, outline, y0, y1, mat):
        """Closed solid: the (x, z) outline pushed from y0 to y1."""
        bm = self.bm
        back = [bm.verts.new((x, y0, z)) for x, z in outline]
        front = [bm.verts.new((x, y1, z)) for x, z in outline]
        index = self.slot(mat)
        faces = [bm.faces.new(back), bm.faces.new(front)]
        for i in range(len(outline)):
            j = (i + 1) % len(outline)
            faces.append(bm.faces.new([back[i], back[j], front[j], front[i]]))
        for f in faces:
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


def relief(mat, bevel=0.04, ribs=0.0, pits=0.0):
    """Rounded edges that catch the sun (Bevel shader), and as bump: vertical
    form-liner ribs, or a rough, pitted surface."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    node = nodes.new('ShaderNodeBevel')
    node.samples = 8
    node.inputs['Radius'].default_value = bevel
    normal = node.outputs['Normal']

    def bump(height, strength, distance):
        node = nodes.new('ShaderNodeBump')
        node.inputs['Strength'].default_value = strength
        node.inputs['Distance'].default_value = distance
        links.new(height, node.inputs['Height'])
        links.new(normal, node.inputs['Normal'])
        return node.outputs['Normal']

    if ribs:
        # Waves along X + Y: vertical ribs on the walls in both directions.
        sep = nodes.new('ShaderNodeSeparateXYZ')
        links.new(nodes.new('ShaderNodeTexCoord').outputs['Object'], sep.inputs['Vector'])
        add = nodes.new('ShaderNodeMath')
        add.operation = 'ADD'
        links.new(sep.outputs['X'], add.inputs[0])
        links.new(sep.outputs['Y'], add.inputs[1])
        comb = nodes.new('ShaderNodeCombineXYZ')
        links.new(add.outputs['Value'], comb.inputs['X'])
        wave = nodes.new('ShaderNodeTexWave')
        wave.wave_type = 'BANDS'
        wave.bands_direction = 'X'
        wave.inputs['Scale'].default_value = 2 * math.pi / (20 * RIB_PITCH)
        links.new(comb.outputs['Vector'], wave.inputs['Vector'])
        normal = bump(wave.outputs['Fac'], ribs, 0.08)
    if pits:
        noise = nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 18.0
        noise.inputs['Detail'].default_value = 10.0
        normal = bump(noise.outputs['Fac'], pits, 0.1)
    links.new(normal, bsdf.inputs['Normal'])
    return mat


def grime(mat, amount=0.45, distance=1.5):
    """Darkens the road in the corners: at the wall feet and under the guardrails."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    tex = next(n for n in nodes if n.type == 'TEX_IMAGE')
    occlusion = nodes.new('ShaderNodeAmbientOcclusion')
    occlusion.inputs['Distance'].default_value = distance
    occlusion.inputs['Color'].default_value = (1, 1, 1, 1)
    mix = nodes.new('ShaderNodeMixRGB')
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Fac'].default_value = amount
    links.new(tex.outputs['Color'], mix.inputs['Color1'])
    links.new(occlusion.outputs['Color'], mix.inputs['Color2'])
    links.new(mix.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


def galvanised(name):
    """Galvanised steel of the guardrails: light grey, a little shiny."""
    mat, tree, bsdf = model.new_material(name)
    bsdf.inputs['Base Color'].default_value = (0.72, 0.74, 0.75, 1)
    # More metal reflects the blue BAT4Blender sky, and the rail turns blue.
    bsdf.inputs['Metallic'].default_value = 0.3
    bsdf.inputs['Roughness'].default_value = 0.5
    return mat


def materials(style):
    surface = model.surface('TRP_Surface')
    tex = next(n for n in surface.node_tree.nodes if n.type == 'TEX_IMAGE')
    tex.image = bpy.data.images.load(os.path.join(HERE, style['surface']), check_existing=True)
    tex.extension = 'REPEAT'
    return dict(
        surface=grime(surface),
        wall=relief(model.concrete('TRP_Wall', (0.55, 0.54, 0.51), (0.66, 0.65, 0.61), joints=True,
                                   weathering=0.35), ribs=0.5),
        trim=relief(model.concrete('TRP_Trim', (0.62, 0.61, 0.58), (0.72, 0.71, 0.67), joints=False,
                                   weathering=0.3)),
        galvanised=galvanised('TRP_Galvanised'),
        steel=model.plain('TRP_Steel', (0.05, 0.055, 0.06)),
        dark=model.plain('TRP_Dark', (0.01, 0.01, 0.012)),
        tunnel=model.concrete('TRP_Tunnel', (0.2, 0.2, 0.19), (0.28, 0.27, 0.26), joints=False, weathering=0.3),
        gutter=model.plain('TRP_Gutter', (0.07, 0.07, 0.07)),
        pillar=relief(model.concrete('TRP_Pillar', (0.42, 0.41, 0.38), (0.6, 0.59, 0.55), joints=False,
                                     weathering=0.8), pits=0.6),
        lamp=model.plain('TRP_Lamp', (1.0, 0.86, 0.6), emission=10.0),
        board=model.plain('TRP_Board', (0.015, 0.015, 0.017)),
        led_off=model.plain('TRP_LedOff', (0.06, 0.06, 0.06)),
        # AgX turns bright emission white: low emission keeps the colours saturated.
        go=model.plain('TRP_Go', (0.0, 1.0, 0.05), emission=1.0),
        stop=model.plain('TRP_Stop', (1.0, 0.0, 0.0), emission=1.0),
        hazard=model.hazard('TRP_Hazard'),
        plate=model.plain('TRP_Plate', (0.06, 0.22, 0.36)),
        white=model.plain('TRP_White', (0.85, 0.86, 0.86)),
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
    front = y0 - COLLAR
    yb = END + TUNNEL_DEPTH
    # Wall above the bores, the coping, and a trim frame over the bores and
    # on the pier noses, as on the hillside portal.
    r.box(-wx - WALL, wx + WALL, y0, y1, top, COPING, mats['wall'])
    r.box(-wx - WALL, wx + WALL, y0 - 0.35, y1, COPING - 0.45, COPING, mats['trim'])
    r.box(-wx, wx, front, y0, top, top + COLLAR_RIM, mats['trim'])
    for x0, x1 in style['piers']:
        r.box(x0, x1, front, y0, floor, top, mats['trim'])
        r.box(x0, x1, y0, yb, floor, top, mats['wall'])
    # Chamfered top corners of each bore.
    edges = [-wx] + [x for pier in style['piers'] for x in pier] + [wx]
    k = CHAMFER
    for a, b in zip(edges[::2], edges[1::2]):
        for outline in ([(a, top), (a, top - k), (a + k, top)], [(b, top), (b - k, top), (b, top - k)]):
            r.prism(outline, front, y0, mats['trim'])
            r.prism(outline, y0, yb, mats['tunnel'])
    # Bore interior: side walls, ceiling and a black back plate.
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
    face = END - WALL - COLLAR
    for x in style['signals']:
        lane_signal(r, mats, x, face, floor + BORE_HEIGHT + 0.15, going_in=x > 0)
    y = face - 0.03
    for x0, x1 in style['piers']:
        # Above the guardrail.
        r.box(x0, x1, y - 0.04, y + 0.01, floor + 1.0, floor + 2.4, mats['hazard'])
    return build_name_plate(r, mats, face, floor + BORE_HEIGHT + 0.15)


def build_name_plate(r, mats, face, z, w=2.2, h=1.1):
    """Blue name plate, level with the lane signals: a steel frame, a white
    border, and two gooseneck floodlights on the wall above it. Returns the
    floodlight positions and the plate centre."""
    r.box(-w - 0.06, w + 0.06, face - 0.16, face, z - 0.06, z + h + 0.06, mats['steel'])
    r.box(-w, w, face - 0.22, face - 0.16, z, z + h, mats['plate'])
    y, a, b = face - 0.222, 0.08, 0.05
    for x0, x1, z0, z1 in ((-w + a, w - a, z + a, z + a + b), (-w + a, w - a, z + h - a - b, z + h - a),
                           (-w + a, -w + a + b, z + a, z + h - a), (w - a - b, w - a, z + a, z + h - a)):
        r.face([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], mats['white'])
    wall, zm = face + COLLAR, z + h + 1.0
    lights = []
    for x in (-1.4, 1.4):
        r.box(x - 0.08, x + 0.08, wall - 0.05, wall, zm - 0.15, zm + 0.15, mats['steel'])
        r.box(x - 0.03, x + 0.03, face - 0.75, wall - 0.05, zm - 0.03, zm + 0.03, mats['steel'])
        r.box(x - 0.16, x + 0.16, face - 0.9, face - 0.62, zm - 0.12, zm + 0.02, mats['steel'])
        r.face([(x - 0.13, face - 0.87, zm - 0.121), (x + 0.13, face - 0.87, zm - 0.121),
                (x + 0.13, face - 0.65, zm - 0.121), (x - 0.13, face - 0.65, zm - 0.121)], mats['lamp'])
        lights.append(((x, face - 0.76, zm - 0.15), (x * 0.4, face - 0.22, z + h / 2)))
    return dict(lights=lights, text=(face - 0.226, z + h / 2))


def build_plate_text(style, scene, mats, y, z):
    """The Simlish name on the plate, as a text object."""
    old = bpy.data.curves.get('TRP_PlateText')
    if old:
        bpy.data.curves.remove(old)
    curve = bpy.data.curves.new('TRP_PlateText', 'FONT')
    curve.body = style['plate_text']
    font = next((f for f in SIGN_FONTS if os.path.exists(f)), None)
    if font:
        curve.font = bpy.data.fonts.load(font, check_existing=True)
    curve.align_x, curve.align_y = 'CENTER', 'CENTER'
    curve.size = PLATE_TEXT_SIZE
    curve.extrude = 0.004
    curve.materials.append(mats['white'])
    ob = bpy.data.objects.new('TRP_PlateText', curve)
    ob.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.collection.objects.link(ob)
    # align_y centres on the line height of the font, not on the glyphs.
    # Centre on the glyph bounds. Local x is east and local y is up.
    box = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).bound_box
    xs, ys = [v[0] for v in box], [v[1] for v in box]
    ob.location = (-(min(xs) + max(xs)) / 2, y, z - (min(ys) + max(ys)) / 2)


def build_night_lights(scene, lights):
    """Light sources that only shine at night. BAT4Blender shows the
    collection named Night only in its night modes."""
    coll = bpy.data.collections.get('Night') or bpy.data.collections.new('Night')
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    coll.hide_render = coll.hide_viewport = scene.b4b.night == 'DAY'
    for k, (kind, power, size, position, target) in enumerate(lights):
        name = 'TRP_NightLight%02d' % k
        old = bpy.data.lights.get(name)
        if old:
            bpy.data.lights.remove(old)
        data = bpy.data.lights.new(name, kind)
        data.energy = power
        data.color = (1.0, 0.86, 0.65)
        if kind == 'SPOT':
            data.spot_size = math.radians(size)
            data.spot_blend = 0.6
        else:
            data.size = size
        ob = bpy.data.objects.new(name, data)
        ob.location = position
        ob.rotation_euler = (Vector(target) - Vector(position)).to_track_quat('-Z', 'Y').to_euler()
        coll.objects.link(ob)


def build_guardrails(r, style, mats, step=0.5):
    """W-beam guardrails between the car lanes and the tram track, from
    GUARDRAIL_FROM to the pier noses, so a car cannot drive into the tram bore.
    The rail is on the car side, on blockouts and steel posts. An energy
    absorbing end terminal with a striped impact head protects its start."""
    y0, end = GUARDRAIL_FROM, END - WALL - COLLAR
    for x0, x1 in style['piers']:
        xc = (x0 + x1) / 2
        s = 1 if xc > 0 else -1        # towards the car lanes

        def box(a, b, ya, yb, za, zb, mat):
            xa, xb = sorted((xc + s * a, xc + s * b))
            for v in r.box(xa, xb, ya, yb, za, zb, mat):
                v.co.z += depth(v.co.y)

        def at(p, y):
            return (xc + s * (0.11 + p[0]), y, depth(y) + p[1])

        n = round((end - y0) / step)
        ys = [y0 - 0.3 + (end - y0 + 0.3) * k / n for k in range(n + 1)]
        for pa, pb in zip(W_BEAM, W_BEAM[1:]):
            for ya, yb in zip(ys, ys[1:]):
                r.face([at(pa, ya), at(pb, ya), at(pb, yb), at(pa, yb)], mats['galvanised'])
        y = y0 + 0.4
        while y < end - 0.3:
            box(-0.19, -0.04, y - 0.075, y + 0.075, -0.05, 0.72, mats['galvanised'])  # post
            box(-0.04, 0.11, y - 0.07, y + 0.07, 0.43, 0.76, mats['galvanised'])      # blockout
            y += POST_SPACING
        # The first post breaks away from a ground tube.
        box(-0.23, 0.0, y0 + 0.29, y0 + 0.51, -0.05, 0.15, mats['steel'])
        # Impact head with the striped object marker towards the traffic.
        box(-0.05, 0.45, y0 - 0.55, y0, 0.3, 0.95, mats['galvanised'])
        box(-0.01, 0.41, y0 - 0.58, y0 - 0.55, 0.36, 0.89, mats['hazard'])


def build_lamps(r, style, mats):
    """Wall lamps along both retaining walls, and a row of ceiling lights in
    each bore. Returns, for each lamp, its light power, its position and the
    point on the road it lights."""
    wx = style['wall_x']
    floor = PROFILE[-1][1]
    lamps = []
    for side in (-1, 1):
        for y in WALL_LAMP_YS:
            z = depth(y) + 3.2
            x0, x1 = sorted((side * wx, side * (wx - 0.22)))
            r.box(x0, x1, y - 0.35, y + 0.35, z, z + 0.16, mats['steel'])
            x0, x1 = sorted((side * (wx - 0.03), side * (wx - 0.19)))
            r.box(x0, x1, y - 0.3, y + 0.3, z - 0.03, z, mats['lamp'])
            lamps.append((600.0, (side * (wx - 0.11), y, z - 0.05), (side * (wx - 4.0), y, depth(y))))
    z = floor + BORE_HEIGHT
    for (x0, x1), (x2, x3) in zip([(-wx, None)] + style['piers'], style['piers'] + [(None, wx)]):
        x = ((x1 if x1 is not None else x0) + (x2 if x2 is not None else x3)) / 2
        y = END + 1.5
        while y < END + TUNNEL_DEPTH - 1.0:
            r.box(x - 0.15, x + 0.15, y - 0.6, y + 0.6, z - 0.06, z - 0.01, mats['lamp'])
            y += 3.0
    return lamps


def lane_signal(r, mats, x, face, z, going_in, size=1.1, leds=11, pitch=0.08, led=0.06):
    """LED lane control board on the head wall: a matrix of LEDs that shows a
    green arrow down over the lanes into the tunnel (drive on right: the east
    side), and a red X over the lanes that come out. The other LEDs are off."""
    h = size / 2
    zc = z + h
    y = face - 0.22
    r.box(x - h, x + h, y, face, z, z + size, mats['board'])
    y -= 0.01

    def lit(u, v):
        if going_in:
            return (abs(u) <= 0.09 and v >= -0.1) or (v < -0.1 and abs(u) <= (v + 0.42) * 1.1)
        return abs(u - v) <= 0.09 or abs(u + v) <= 0.09

    d = led / 2
    for i in range(leds):
        for j in range(leds):
            u, v = (i - (leds - 1) / 2) * pitch, (j - (leds - 1) / 2) * pitch
            mat = (mats['go'] if going_in else mats['stop']) if lit(u, v) else mats['led_off']
            r.face([(x + u - d, y, zc + v - d), (x + u + d, y, zc + v - d),
                    (x + u + d, y, zc + v + d), (x + u - d, y, zc + v + d)], mat)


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
    """One flat plane over the footprint, as the NAM ramp props: in game the
    vertical faces of LOD boxes were shaded darker than the top. The renders
    are projected on it. The railing on the head wall sticks up past the
    footprint on screen, so the plane reaches past the head wall."""
    import BAT4Blender.Utils as b4b_utils
    from BAT4Blender.Config import LODZ_NAME
    coll = b4b_utils.b4b_collection()
    for ob in list(coll.objects):
        if ob.name.startswith('LOD'):
            bpy.data.objects.remove(ob, do_unlink=True)
    hw, z = style['half_width'], LOD_HEIGHT
    far = END + COPING + RAIL_HEIGHT + 0.3
    r = Ramp()
    r.face([(-hw, -END, z), (hw, -END, z), (hw, far, z), (-hw, far, z)], None)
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
    day_colours(scene, True)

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
    plate = build_details(r, style, mats)
    build_guardrails(r, style, mats)
    lamps = build_lamps(r, style, mats)
    r.to_object('TRP_' + name, scene)
    build_ground(style, scene)
    build_plate_text(style, scene, mats, *plate['text'])
    build_night_lights(scene, [('SPOT', 100.0, 70.0, p, t) for p, t in plate['lights']]
                       + [('SPOT', power, 140.0, p, t) for power, p, t in lamps])

    import BAT4Blender.World as b4b_world
    b4b_world.setup_world(bpy.context)
    build_lod(style, scene)
    scene.b4b.group_id = '%08x' % style['gid']
    scene.b4b.hd = 'HD'     # zoom 5 at double resolution
    return scene


def day_colours(scene, day):
    """The day pass: Standard view and white balance (DAY_WHITE_POINT). The
    night passes keep AgX, which their lights were tuned for."""
    settings = scene.view_settings
    settings.view_transform = 'Standard' if day else 'AgX'
    settings.use_white_balance = day
    if day:
        settings.white_balance_whitepoint = DAY_WHITE_POINT


def night_world(dark=False):
    """Dark blue sky for the Maxis night render, and an almost black one for
    Dark Nite. BAT4Blender only switches the Day and Night collections, not
    the sky."""
    name = 'TRP_DarkNight' if dark else 'TRP_Night'
    world = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    world.use_nodes = True
    background = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    background.inputs['Color'].default_value = (0.004, 0.006, 0.014, 1) if dark else (0.02, 0.03, 0.07, 1)
    background.inputs['Strength'].default_value = 1.0
    return world


def render(name, out_dir, modes=('DAY', 'MAXIS_NIGHT', 'DARK_NIGHT')):
    """Renders all zooms and rotations in each BAT4Blender night mode of
    modes, as its Render button does, into out_dir. Day writes the LODs."""
    import BAT4Blender.Renderer as renderer
    from BAT4Blender.Enums import Rotation, Zoom
    from BAT4Blender.Rig import Rig
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    renderer.get_relative_path_for = lambda fn: os.path.join(out_dir, fn)
    supersampling = renderer.SuperSampling(enabled=True, magick_exe=MAGICK,
                                           downsampling_filter=scene.b4b.downsampling_filter)
    gid = scene.b4b.group_id
    hd = scene.b4b.hd == 'HD'
    day = scene.world
    files = []
    try:
        passes = {'DAY': (day, 96), 'MAXIS_NIGHT': (night_world(), 128),
                  'DARK_NIGHT': (night_world(dark=True), 128)}
        for mode in modes:
            world, samples = passes[mode]
            scene.b4b.night = mode
            scene.world = world
            scene.cycles.samples = samples
            day_colours(scene, mode == 'DAY')
            for z in Zoom:
                for v in Rotation:
                    Rig.setup(v, z, hd=hd)
                    args = renderer.Renderer.render_pre(z, v, gid, 'TramRamp_' + name, hd=hd,
                                                        supersampling=supersampling)
                    bpy.ops.render.render(write_still=True)
                    files += list(renderer.Renderer.render_post(z, v, gid, *args))
    finally:
        scene.b4b.night = 'DAY'
        scene.world = day
        scene.cycles.samples = 96
        day_colours(scene, True)
    return files


if __name__ == '__main__':
    # -- <style> [DAY MAXIS_NIGHT DARK_NIGHT]
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['tia']
    build(argv[0])
    modes = argv[1:] or ('DAY', 'MAXIS_NIGHT', 'DARK_NIGHT')
    print('\n'.join(render(argv[0], os.path.join(HERE, 'bat', argv[0]), modes)))
