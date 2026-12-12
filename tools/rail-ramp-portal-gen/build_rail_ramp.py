"""Builds a rail ramp portal (FLUP style) in Blender, for preview renders.

In the running Blender:

    exec(compile(open(path).read(), path, 'exec'), {'__file__': path, '__name__': 'build_rail_ramp'})
    build('brick')        # or 'stone', 'old_concrete', 'modern'
    preview('brick', out_dir)

Frame: Blender X east, Y north, Z up, centre of the 5-tile ramp at the
origin. The track goes down to the north: the portal tile is y = 24..40, the
tunnel starts at y = 40. The floor goes from 0 m to -7.5 m, the
TunnelModelHeights of Rail, at 9.4 % on average.

The textures in textures/ are CC0 from Poly Haven (polyhaven.com).
"""
import importlib.util
import math
import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
TRAM = os.path.join(HERE, '..', 'tram-avenue-portal-gen')
TEXTURES = os.path.join(HERE, 'textures')


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tram = _load('tram_ramp', os.path.join(TRAM, 'build_ramp.py'))
model, ramp_profile, Ramp = tram.model, tram.profile, tram.Ramp

TILES = 5
END = 8.0 * TILES
FLOOR = -7.5
PROFILE = [(-END + 16.0 * k, FLOOR * k / TILES) for k in range(TILES + 1)]
COPING = 0.15
WALL = 0.5
TUNNEL_DEPTH = 16.0
HEAD_WALL = 0.9          # thickness of the head wall
PARAPET = 1.1            # head wall top above the ground
WALL_X = 5.6             # inner face of the retaining walls
SURFACE = 'surface_5D540004.png'   # RRW double track, zoom 5

# Bore: half width, height of the springing (or of the top corners of a box
# opening), and the rise of the arch above it.
BORE = dict(half_width=4.6, spring=4.3, rise=1.9)

# A texture is (Poly Haven name, real width in metres, colour multiplier).
LOOKS = {
    # Victorian cutting: brick, sandstone dressings, green-painted palisade.
    'brick': dict(
        wall=('brick_4', 1.0, (0.7, 0.58, 0.52)),
        head=('brick_4', 1.0, (0.7, 0.58, 0.52)),
        dress=('sandstone_blocks_05', 3.0, (0.6, 0.56, 0.48)),
        lining=('brick_4', 1.0, (0.16, 0.13, 0.12)),
        opening='voussoirs', moss=0.7, streaks=0.8, soot=1.0, fence='green', lamp='lantern'),
    # Dark granite-like blocks with lighter dressed blocks.
    'stone': dict(
        wall=('stone_brick_wall_001', 2.5, (0.9, 0.9, 0.88)),
        head=('stone_brick_wall_001', 2.5, (0.9, 0.9, 0.88)),
        dress=('medieval_blocks_03', 2.0, (0.75, 0.73, 0.7)),
        lining=('stone_brick_wall_001', 2.5, (0.2, 0.19, 0.18)),
        opening='voussoirs', moss=0.6, streaks=0.7, soot=1.0, fence='green', lamp='lantern'),
    # Early concrete cutting, damp and overgrown.
    'old_concrete': dict(
        wall=('concrete_floor_02', 2.0, (0.72, 0.72, 0.68)),
        head=('concrete_floor_02', 2.0, (0.72, 0.72, 0.68)),
        dress=('concrete_wall_003', 3.0, (0.58, 0.58, 0.56)),
        lining=('concrete_floor_02', 2.0, (0.18, 0.18, 0.17)),
        opening='ring', moss=1.0, streaks=1.0, soot=0.8, fence='rust', lamp='bulkhead'),
    # Recent cut and cover: fair-faced concrete, box opening, galvanised rail.
    'modern': dict(
        wall=('concrete_wall_008', 2.7, (0.92, 0.92, 0.9)),
        head=('concrete_brick_wall_001', 3.0, (0.9, 0.9, 0.88)),
        dress=('concrete_wall_008', 2.7, (1.0, 1.0, 0.98)),
        lining=('concrete_wall_008', 2.7, (0.3, 0.3, 0.3)),
        opening='box', moss=0.0, streaks=0.25, soot=0.25, fence='galvanised', lamp='tl'),
    # Just opened: clean concrete, new galvanised rail, and concrete struts
    # across the deep end that hold the walls apart.
    'new': dict(
        wall=('concrete_wall_008', 2.7, (1.0, 1.0, 0.98)),
        head=('concrete_brick_wall_001', 3.0, (1.0, 1.0, 0.98)),
        dress=('concrete_wall_008', 2.7, (1.08, 1.08, 1.06)),
        lining=('concrete_wall_008', 2.7, (0.35, 0.35, 0.35)),
        opening='box', moss=0.0, streaks=0.05, soot=0.0, fence='new_galvanised', struts=True, lamp='led'),
}
STRUT_CLEARANCE = 6.0    # free height under a strut: train and overhead line
PILASTER_SPACING = 6.0
LAMP_SPACING = 8.0       # between TL fittings along the track
# Game scale at zoom 5 HD: a 16 m tile is 256 px wide on screen.
Z5_HD_PX_PER_M = 256 / (16 * 2 ** 0.5)
LAMP_POWER = 20.0        # W of the night light of one fitting


def depth(y):
    return ramp_profile.depth(y, PROFILE)


class Nodes:
    """Small helpers to wire shader nodes."""

    def __init__(self, tree):
        self.nodes, self.links = tree.nodes, tree.links
        self.coord = self.nodes.new('ShaderNodeTexCoord').outputs['Object']
        sep = self.nodes.new('ShaderNodeSeparateXYZ')
        self.links.new(self.coord, sep.inputs['Vector'])
        self.x, self.y, self.z = sep.outputs['X'], sep.outputs['Y'], sep.outputs['Z']

    def set(self, socket, value):
        if isinstance(value, tuple):
            socket.default_value = value + (1,) if len(value) == 3 else value
        elif isinstance(value, (int, float)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def mix(self, a, b, fac, blend='MIX'):
        node = self.nodes.new('ShaderNodeMixRGB')
        node.blend_type = blend
        self.set(node.inputs['Fac'], fac)
        self.set(node.inputs['Color1'], a)
        self.set(node.inputs['Color2'], b)
        return node.outputs['Color']

    def math(self, operation, a, b=None, clamp=False):
        node = self.nodes.new('ShaderNodeMath')
        node.operation = operation
        node.use_clamp = clamp
        self.set(node.inputs[0], a)
        if b is not None:
            self.set(node.inputs[1], b)
        return node.outputs['Value']

    def noise(self, scale, detail=6.0, stretch=(1, 1, 1)):
        mapping = self.nodes.new('ShaderNodeMapping')
        mapping.inputs['Scale'].default_value = stretch
        self.links.new(self.coord, mapping.inputs['Vector'])
        node = self.nodes.new('ShaderNodeTexNoise')
        node.inputs['Scale'].default_value = scale
        node.inputs['Detail'].default_value = detail
        self.links.new(mapping.outputs['Vector'], node.inputs['Vector'])
        return node.outputs['Fac']

    def band(self, value, low, high, to_low=0.0, to_high=1.0):
        node = self.nodes.new('ShaderNodeMapRange')
        node.inputs['From Min'].default_value = low
        node.inputs['From Max'].default_value = high
        node.inputs['To Min'].default_value = to_low
        node.inputs['To Max'].default_value = to_high
        # Map Range clamps badly when a range runs backwards. Clamp here.
        node.clamp = False
        self.set(node.inputs['Value'], value)
        result = self.math('MAXIMUM', node.outputs['Result'], min(to_low, to_high))
        return self.math('MINIMUM', result, max(to_low, to_high))

    def crevice(self, distance=1.0):
        occlusion = self.nodes.new('ShaderNodeAmbientOcclusion')
        occlusion.inputs['Distance'].default_value = distance
        return self.math('SUBTRACT', 1.0, occlusion.outputs['AO'], clamp=True)

    def image(self, base, kind, size, colour=True):
        """Box-projected texture, sampled twice against visible tiling: the
        second sample is shifted along the wall but not up, so courses stay
        level. A large soft noise picks one of the two."""
        mapping = self.nodes.new('ShaderNodeMapping')
        mapping.inputs['Scale'].default_value = (1 / size,) * 3
        self.links.new(self.coord, mapping.inputs['Vector'])
        shifted = self.nodes.new('ShaderNodeMapping')
        shifted.inputs['Location'].default_value = (0.43, 0.29, 0.0)
        self.links.new(mapping.outputs['Vector'], shifted.inputs['Vector'])
        samples = []
        for vector in (mapping.outputs['Vector'], shifted.outputs['Vector']):
            tex = self.nodes.new('ShaderNodeTexImage')
            tex.image = bpy.data.images.load(os.path.join(TEXTURES, '%s_%s_1k.jpg' % (base, kind)),
                                             check_existing=True)
            if not colour:
                tex.image.colorspace_settings.name = 'Non-Color'
            tex.projection = 'BOX'
            tex.projection_blend = 0.25
            self.links.new(vector, tex.inputs['Vector'])
            samples.append(tex.outputs['Color'])
        pick = self.band(self.noise(0.35 / size, 2.0), 0.45, 0.55)
        return self.mix(samples[0], samples[1], pick)


def masonry(name, texture, bump=0.5, moss=0.0, streaks=0.0, soot=0.0):
    """A wall material from a Poly Haven set, with grime on top: large light
    and dark patches, dirt in the corners, water runs, moss in the damp
    places, and soot above the bore."""
    base, size, tint = texture
    mat, tree, bsdf = model.new_material(name)
    n = Nodes(tree)
    colour = n.mix(n.image(base, 'diff', size), tint, 1.0, 'MULTIPLY')
    colour = n.mix(colour, n.band(n.noise(0.12, 4.0), 0.3, 0.7, 0.7, 1.12), 1.0, 'MULTIPLY')
    n.links.new(n.image(base, 'rough', size, colour=False), bsdf.inputs['Roughness'])
    height = n.nodes.new('ShaderNodeRGBToBW')
    n.links.new(colour, height.inputs['Color'])
    bump_node = n.nodes.new('ShaderNodeBump')
    bump_node.inputs['Strength'].default_value = bump
    bump_node.inputs['Distance'].default_value = 0.05
    n.links.new(height.outputs['Val'], bump_node.inputs['Height'])
    n.links.new(bump_node.outputs['Normal'], bsdf.inputs['Normal'])

    crevice = n.crevice()
    colour = n.mix(colour, (0.035, 0.03, 0.025), n.math('MULTIPLY', crevice, 1.5, clamp=True))
    if streaks:
        runs = n.band(n.noise(2.5, 6.0, (1, 1, 0.07)), 0.5, 0.68)
        # Stronger near the top of the walls, where the water comes over the coping.
        high = n.band(n.z, FLOOR, PARAPET, 0.5, 1.0)
        colour = n.mix(colour, (0.05, 0.045, 0.04), n.math('MULTIPLY', n.math('MULTIPLY', runs, high), streaks))
        rust = n.band(n.noise(3.5, 3.0, (1, 1, 0.05)), 0.62, 0.72)
        colour = n.mix(colour, (0.2, 0.11, 0.05), n.math('MULTIPLY', rust, 0.5 * streaks))
    if moss:
        # Damp: low in the cutting, in the corners, and in patches.
        low = n.band(n.z, FLOOR + 3.0, FLOOR, 0.0, 1.0)
        patches = n.band(n.noise(0.9, 8.0), 0.45, 0.62)
        damp = n.math('ADD', n.math('MULTIPLY', low, 0.7), n.math('MULTIPLY', crevice, 2.0))
        amount = n.math('MULTIPLY', n.math('MULTIPLY', damp, patches), moss, clamp=True)
        green = n.mix((0.07, 0.1, 0.03), (0.14, 0.17, 0.05), n.noise(6.0, 4.0))
        colour = n.mix(colour, green, amount)
        # Algae film: a faint green tint over the lower wall.
        colour = n.mix(colour, (0.16, 0.2, 0.1), n.math('MULTIPLY', low, 0.25 * moss))
    if soot:
        # Smoke from the trains: above the bore, fading up and to the sides.
        crown = FLOOR + BORE['spring'] + BORE['rise']
        across = n.band(n.math('ABSOLUTE', n.x), BORE['half_width'] + 2.0, 0.0)
        up = n.band(n.z, crown - 1.5, PARAPET + 0.3, 1.0, 0.0)
        near = n.band(n.y, END - 3.0, END - HEAD_WALL)
        amount = n.math('MULTIPLY', n.math('MULTIPLY', across, up), near)
        amount = n.math('MULTIPLY', n.math('POWER', amount, 0.6), n.band(n.noise(1.5, 8.0), 0.3, 0.7, 0.6, 1.2))
        colour = n.mix(colour, (0.015, 0.014, 0.013), n.math('MULTIPLY', amount, soot, clamp=True))
    n.links.new(colour, bsdf.inputs['Base Color'])
    return mat


def painted_steel(name, paint):
    """Painted steel that peels: rust shows through in patches and at the edges."""
    mat, tree, bsdf = model.new_material(name)
    n = Nodes(tree)
    rust = n.image('rusty_metal_02', 'diff', 1.0)
    peel = n.math('ADD', n.band(n.noise(4.0, 8.0), 0.58, 0.66), n.math('MULTIPLY', n.crevice(0.3), 1.5),
                  clamp=True)
    worn = n.mix(paint, n.mix(paint, (0.5, 0.5, 0.45), 1.0, 'MULTIPLY'), n.band(n.noise(1.0, 4.0), 0.3, 0.7))
    n.links.new(n.mix(worn, rust, peel), bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.55
    return mat


def galvanised(name, new):
    """Zinc-coated steel: mid grey with a faint spangle. tram.galvanised() is
    light enough for a guardrail in shade, but on a fence against the sky it
    turned white. Weathered zinc is darker and duller."""
    mat, tree, bsdf = model.new_material(name)
    n = Nodes(tree)
    base = (0.5, 0.52, 0.53) if new else (0.36, 0.37, 0.37)
    spangle = n.band(n.noise(40.0, 2.0), 0.3, 0.7, 0.85, 1.1)
    colour = n.mix(base, spangle, 1.0, 'MULTIPLY')
    if not new:
        colour = n.mix(colour, (0.28, 0.28, 0.26), n.band(n.noise(2.0, 6.0), 0.4, 0.7))
    n.links.new(colour, bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.5 if new else 0.35
    bsdf.inputs['Roughness'].default_value = 0.4 if new else 0.6
    return mat


def track_surface():
    """The RRW track texture. Its edges are transparent: the game draws the
    terrain under them. In the trench the cess gravel shows through instead."""
    surface = model.surface('RRP_Surface')
    nodes, links = surface.node_tree.nodes, surface.node_tree.links
    tex = next(node for node in nodes if node.type == 'TEX_IMAGE')
    tex.image = bpy.data.images.load(os.path.join(HERE, SURFACE), check_existing=True)
    tex.extension = 'REPEAT'
    bsdf = next(node for node in nodes if node.type == 'BSDF_PRINCIPLED')
    n = Nodes(surface.node_tree)
    gravel = n.mix((0.11, 0.1, 0.085), (0.07, 0.065, 0.055), n.noise(8.0, 8.0))
    colour = n.mix(gravel, tex.outputs['Color'], tex.outputs['Alpha'])
    # Darker and damp at the wall feet, as tram.grime() does for the tram floor.
    colour = n.mix(colour, (0.03, 0.03, 0.025), n.math('MULTIPLY', n.crevice(1.5), 0.8, clamp=True))
    links.new(colour, bsdf.inputs['Base Color'])
    return surface


def materials(look):
    fence = dict(
        green=lambda: painted_steel('RRP_Fence', (0.06, 0.16, 0.09)),
        rust=lambda: painted_steel('RRP_Fence', (0.12, 0.1, 0.08)),
        galvanised=lambda: galvanised('RRP_Fence', new=False),
        new_galvanised=lambda: galvanised('RRP_Fence', new=True),
    )[look['fence']]()
    grime = dict(moss=look['moss'], streaks=look['streaks'])
    return dict(
        surface=track_surface(),
        wall=masonry('RRP_Wall', look['wall'], **grime),
        head=masonry('RRP_Head', look['head'], soot=look['soot'], **grime),
        dress=masonry('RRP_Dress', look['dress'], bump=0.3, soot=look['soot'], **grime),
        lining=masonry('RRP_Lining', look['lining'], streaks=look['streaks']),
        trough=masonry('RRP_Trough', ('concrete_wall_003', 3.0, (0.5, 0.5, 0.48)), moss=look['moss']),
        steel=fence,
        cabinet=painted_steel('RRP_Cabinet', (0.1, 0.2, 0.12)),
        signal_grey=painted_steel('RRP_SignalGrey', (0.32, 0.33, 0.33)),
        concrete=model.plain('RRP_Concrete', (0.42, 0.41, 0.38)),
        dark=model.plain('RRP_Dark', (0.008, 0.008, 0.009)),
        black=model.plain('RRP_Black', (0.015, 0.015, 0.015)),
        white=model.plain('RRP_White', (0.8, 0.8, 0.78)),
        yellow=model.plain('RRP_Yellow', (0.75, 0.55, 0.05)),
        red=model.plain('RRP_Red', (0.9, 0.0, 0.0), emission=1.5),
        tube=model.plain('RRP_Tube', (0.86, 0.93, 1.0), emission=1.2),
        # AgX bleaches bright emission to white. A saturated colour at a low
        # glow keeps the lantern amber and the sodium lamp orange at night.
        glass_warm=model.plain('RRP_GlassWarm', (1.0, 0.5, 0.12), emission=0.45),
        glass_sodium=model.plain('RRP_GlassSodium', (1.0, 0.38, 0.04), emission=0.45),
        # Opal grey diffuser by day. preview() switches the glow on at night.
        glass_led=model.plain('RRP_GlassLed', (0.5, 0.51, 0.52)),
        lens_red=model.plain('RRP_LensRed', (0.12, 0.01, 0.0)),
        lens_yellow=model.plain('RRP_LensYellow', (0.14, 0.09, 0.0)),
        lens_green=model.plain('RRP_LensGreen', (0.0, 0.07, 0.04)),
        lens_white=model.plain('RRP_LensWhite', (0.12, 0.12, 0.11)),
    )


# --- Geometry --------------------------------------------------------------

def floor_box(r, x0, x1, y0, y1, mat, height=None, top=None):
    """Box on the sloped floor. Its top is height above the floor, or level at top."""
    v = r.box(x0, x1, y0, y1, 0.0, 1.0, mat)
    for vert in v[:4]:
        vert.co.z = depth(vert.co.y) - 0.05
    for vert in v[4:]:
        vert.co.z = top if top is not None else depth(vert.co.y) + height
    return v


def build_floor(r, mats, steps=80):
    """The RRW texture spans the tile: u = 0 is the west edge, u = 1 the east one."""
    ys = [-END + 2 * END * k / steps for k in range(steps + 1)] + [END + TUNNEL_DEPTH]
    u0, u1 = 0.5 - WALL_X / 16, 0.5 + WALL_X / 16
    for y0, y1 in zip(ys, ys[1:]):
        r.face([(-WALL_X, y0, depth(y0)), (WALL_X, y0, depth(y0)), (WALL_X, y1, depth(y1)),
                (-WALL_X, y1, depth(y1))], mats['surface'],
               [(u0, y0 / 16), (u1, y0 / 16), (u1, y1 / 16), (u0, y1 / 16)])


def build_walls(r, mats, steps=80):
    """Retaining walls with pilasters every 8 m and a coping."""
    ys = [-END + 2 * END * k / steps for k in range(steps + 1)]
    y_end = END - HEAD_WALL
    for side in (-1, 1):
        inner, outer = side * WALL_X, side * (WALL_X + WALL)
        for y0, y1 in zip(ys, ys[1:]):
            if y0 >= y_end:
                break
            y1 = min(y1, y_end)
            r.face([(inner, y0, depth(y0) - 0.05), (inner, y1, depth(y1) - 0.05),
                    (inner, y1, COPING), (inner, y0, COPING)], mats['wall'])
        x0, x1 = sorted((side * (WALL_X - 0.08), outer))
        r.box(x0, x1, -END, y_end, COPING, COPING + 0.18, mats['dress'])
        for y in pilasters():
            x0, x1 = sorted((side * WALL_X, side * (WALL_X - 0.25)))
            floor_box(r, x0, x1, y - 0.35, y + 0.35, mats['wall'], top=COPING)


def pilasters():
    """Pilaster positions, counted from the head wall, so the struts of the
    new look stand on the two pilasters nearest the mouth."""
    ys = []
    y = END - HEAD_WALL - 3.0
    while depth(y) < -1.5:
        ys.append(y)
        y -= PILASTER_SPACING
    return ys


def opening_top(look, x):
    """Height of the bore roof at x, for |x| <= the half width."""
    half, spring, rise = BORE['half_width'], FLOOR + BORE['spring'], BORE['rise']
    if look['opening'] == 'box':
        chamfer = 0.8
        return spring + rise - max(0.0, chamfer - (half - abs(x)))
    radius = (half ** 2 + rise ** 2) / (2 * rise)
    centre = spring + rise - radius
    return centre + math.sqrt(max(0.0, radius ** 2 - x ** 2))


def build_head_wall(r, look, mats, steps=32):
    half = BORE['half_width']
    wx = WALL_X + WALL
    front, back = END - HEAD_WALL, END
    top = PARAPET
    jamb = opening_top(look, half)
    # Front face: full panels beside the bore, strips above the opening.
    for x0, x1 in ((-wx, -half), (half, wx)):
        r.face([(x0, front, FLOOR), (x1, front, FLOOR), (x1, front, top), (x0, front, top)], mats['head'])
    arc = [-half + 2 * half * k / steps for k in range(steps + 1)]
    for x0, x1 in zip(arc, arc[1:]):
        z0, z1 = opening_top(look, x0), opening_top(look, x1)
        r.face([(x0, front, z0), (x1, front, z1), (x1, front, top), (x0, front, top)], mats['head'])
    r.face([(-wx, front, top), (wx, front, top), (wx, back, top), (-wx, back, top)], mats['head'])
    # Bore lining into the tunnel, and a black back plate.
    yb = END + TUNNEL_DEPTH
    for side in (-1, 1):
        x = side * half
        r.face([(x, front, FLOOR), (x, yb, FLOOR), (x, yb, jamb), (x, front, jamb)], mats['lining'])
    for x0, x1 in zip(arc, arc[1:]):
        z0, z1 = opening_top(look, x0), opening_top(look, x1)
        r.face([(x0, front, z0), (x1, front, z1), (x1, yb, z1), (x0, yb, z0)], mats['lining'])
    r.face([(-half, yb - 0.01, FLOOR), (half, yb - 0.01, FLOOR), (half, yb - 0.01, top),
            (-half, yb - 0.01, top)], mats['dark'])

    if look['opening'] == 'box':
        build_box_frame(r, mats, front, half, jamb)
    else:
        build_arch_ring(r, look, mats, front, voussoirs=look['opening'] == 'voussoirs')
    if look['opening'] == 'voussoirs':
        build_quoins(r, mats, front, half, jamb)
    # String course at ground level, and the coping on the parapet.
    r.box(-wx - 0.1, wx + 0.1, front - 0.18, front + 0.02, -0.25, 0.05, mats['dress'])
    r.box(-wx - 0.15, wx + 0.15, front - 0.2, back + 0.05, top, top + 0.22, mats['dress'])
    # Buttresses at both ends, with a cap that slopes down to the front.
    for side in (-1, 1):
        x0, x1 = sorted((side * (wx - 0.7), side * wx))
        r.box(x0, x1, front - 0.6, front, FLOOR, top - 0.6, mats['head'])
        cap = r.box(x0 - 0.05, x1 + 0.05, front - 0.68, front, top - 0.75, top - 0.6, mats['dress'])
        for v in cap[4:]:
            if v.co.y > front - 0.3:
                v.co.z += 0.3


def build_arch_ring(r, look, mats, front, voussoirs):
    """Stones on rays from the arch centre with a keystone, or one smooth ring."""
    half, spring, rise = BORE['half_width'], FLOOR + BORE['spring'], BORE['rise']
    radius = (half ** 2 + rise ** 2) / (2 * rise)
    centre = spring + rise - radius
    span = math.asin(half / radius)
    count = 15 if voussoirs else 24
    joint = 0.004 if voussoirs else 0.0
    for k in range(count):
        t0 = -span + 2 * span * k / count + joint
        t1 = -span + 2 * span * (k + 1) / count - joint
        key = voussoirs and k == count // 2
        width = 0.95 if key else (0.7 if voussoirs else 0.55)
        proud = 0.16 if key else 0.08
        outline = [(rr * math.sin(t), centre + rr * math.cos(t))
                   for t, rr in ((t0, radius), (t1, radius), (t1, radius + width), (t0, radius + width))]
        r.prism(outline, front - proud, front + 0.02, mats['dress'])


def build_box_frame(r, mats, front, half, jamb):
    """A plain concrete frame around a box opening, with chamfered corners."""
    band, proud = 0.6, 0.12
    roof = jamb + 0.8
    for side in (-1, 1):
        x0, x1 = sorted((side * half, side * (half + band)))
        r.box(x0, x1, front - proud, front + 0.02, FLOOR, roof + band, mats['dress'])
    r.box(-half, half, front - proud, front + 0.02, roof, roof + band, mats['dress'])
    for side in (-1, 1):
        outline = [(side * half, jamb), (side * half, roof), (side * (half - 0.8), roof)]
        if side < 0:
            outline.reverse()
        r.prism(outline, front - proud, front + 0.02, mats['dress'])


def build_quoins(r, mats, front, half, jamb):
    """Long and short blocks in turn at the jambs, and impost blocks."""
    z, k = FLOOR, 0
    while z < jamb - 0.05:
        h = min(0.6, jamb - z)
        w = 0.9 if k % 2 == 0 else 0.55
        for side in (-1, 1):
            x0, x1 = sorted((side * half, side * (half + w)))
            r.box(x0, x1, front - 0.08, front + 0.02, z + 0.02, z + h - 0.02, mats['dress'])
        z += h
        k += 1
    for side in (-1, 1):
        x0, x1 = sorted((side * (half - 0.1), side * (half + 1.0)))
        r.box(x0, x1, front - 0.14, front + 0.02, jamb - 0.05, jamb + 0.3, mats['dress'])


def build_struts(r, mats, width=0.7, height=0.9):
    """Concrete struts across the cutting on the pilasters at the deep end,
    with haunches where they meet the walls. Only where trains have
    STRUT_CLEARANCE under them."""
    bottom = COPING + 0.05 - height
    for y in pilasters():
        if depth(y) > bottom - STRUT_CLEARANCE:
            break
        y0, y1 = y - width / 2, y + width / 2
        r.box(-WALL_X - 0.1, WALL_X + 0.1, y0, y1, bottom, COPING + 0.05, mats['dress'])
        for side in (-1, 1):
            outline = [(side * WALL_X, bottom), (side * (WALL_X - 0.6), bottom), (side * WALL_X, bottom - 0.6)]
            r.prism(outline, y0, y1, mats['dress'])


def build_fence(r, mats):
    rail = WALL_X + WALL / 2
    y = -END
    while depth(y) > -0.8:
        y += 0.25
    for side in (-1, 1):
        tram.build_railing(r, mats, y, END - HEAD_WALL, side * rail, along_x=False)


def disc(cx, cz, radius, sides=12):
    return [(cx + radius * math.cos(2 * math.pi * k / sides), cz + radius * math.sin(2 * math.pi * k / sides))
            for k in range(sides)]


def tube(r, x, y, z0, z1, radius, mat, sides=10):
    """Vertical round tube."""
    bm = r.bm
    index = r.slot(mat)
    rings = [[bm.verts.new((x + radius * math.cos(2 * math.pi * k / sides),
                            y + radius * math.sin(2 * math.pi * k / sides), z)) for k in range(sides)]
             for z in (z0, z1)]
    for k in range(sides):
        j = (k + 1) % sides
        bm.faces.new([rings[0][k], rings[0][j], rings[1][j], rings[1][k]]).material_index = index
    bm.faces.new(rings[1]).material_index = index


def build_signal(r, mats, x, y):
    """Three-aspect colour light signal at red, for the track into the tunnel.
    It faces the trains, which come from the south (toward -y)."""
    z0 = depth(y)
    mast_top = z0 + 4.4
    # Concrete foundation, mast, and the cable from the trough.
    r.box(x - 0.45, x + 0.45, y - 0.45, y + 0.45, z0 - 0.1, z0 + 0.25, mats['concrete'])
    r.box(x - 0.2, x + 0.2, y - 0.2, y + 0.2, z0 + 0.25, z0 + 0.35, mats['signal_grey'])
    tube(r, x, y, z0 + 0.35, mast_top, 0.085, mats['signal_grey'])
    tube(r, x + 0.25, y + 0.15, z0 + 0.1, z0 + 1.4, 0.03, mats['black'])
    # Ladder on the back of the mast.
    for side in (-0.2, 0.2):
        r.box(x + side - 0.02, x + side + 0.02, y + 0.22, y + 0.26, z0 + 0.35, mast_top - 1.2, mats['signal_grey'])
    z = z0 + 0.6
    while z < mast_top - 1.3:
        r.box(x - 0.2, x + 0.2, y + 0.225, y + 0.255, z, z + 0.03, mats['signal_grey'])
        z += 0.3
    # Platform with a handrail behind and beside the head.
    zp = mast_top - 1.25
    r.box(x - 0.5, x + 0.5, y - 0.1, y + 0.55, zp, zp + 0.05, mats['signal_grey'])
    for px in (-0.48, 0.48):
        r.box(x + px - 0.02, x + px + 0.02, y + 0.51, y + 0.55, zp, zp + 1.05, mats['signal_grey'])
    r.box(x - 0.5, x + 0.5, y + 0.51, y + 0.55, zp + 1.0, zp + 1.05, mats['signal_grey'])
    r.box(x - 0.5, x + 0.5, y + 0.51, y + 0.55, zp + 0.5, zp + 0.53, mats['signal_grey'])
    # Telephone box on the mast, with a white diamond: a train held here may call.
    r.box(x - 0.14, x + 0.14, y - 0.26, y - 0.08, z0 + 1.2, z0 + 1.55, mats['yellow'])
    r.prism(disc(x, z0 + 1.375, 0.08, 4), y - 0.275, y - 0.26, mats['white'])
    # Head: housing on a black backboard with a white border.
    zh = mast_top - 0.05
    yf = y - 0.12
    r.box(x - 0.42, x + 0.42, yf - 0.03, yf, zh - 1.55, zh + 0.15, mats['white'])
    r.box(x - 0.38, x + 0.38, yf - 0.035, yf - 0.03, zh - 1.51, zh + 0.11, mats['black'])
    r.box(x - 0.2, x + 0.2, yf, yf + 0.28, zh - 1.4, zh, mats['black'])
    for k, (lit, off) in enumerate(((None, mats['lens_green']), (None, mats['lens_yellow']),
                                    (mats['red'], mats['lens_red']))):
        zc = zh - 0.25 - 0.45 * k
        r.prism(disc(x, zc, 0.12, 16), yf - 0.05, yf - 0.035, lit or off)
        # Hood over each lens.
        hood = [(x + 0.16 * math.cos(math.pi * t / 8), zc + 0.16 * math.sin(math.pi * t / 8)) for t in range(9)]
        hood += [(x + 0.135 * math.cos(math.pi * t / 8), zc + 0.135 * math.sin(math.pi * t / 8))
                 for t in range(8, -1, -1)]
        r.prism(hood, yf - 0.32, yf - 0.035, mats['black'])
    # Position light below the head, off, and the signal number plate.
    r.prism(disc(x, zh - 1.47, 0.04, 10), yf - 0.05, yf - 0.035, mats['lens_white'])
    r.box(x - 0.16, x + 0.16, y - 0.1, y - 0.086, zp - 0.35, zp - 0.12, mats['white'])
    r.box(x - 0.12, x + 0.12, y - 0.101, y - 0.1, zp - 0.3, zp - 0.17, mats['black'])


def tl_fitting(r, mats, x, y, z, side):
    """Wall-mounted fluorescent tube fitting, 1.5 m long along the track, with
    the diffuser toward the track."""
    x0, x1 = sorted((x, x - side * 0.16))
    r.box(x0, x1, y - 0.75, y + 0.75, z, z + 0.14, mats['signal_grey'])
    for bracket in (y - 0.6, y + 0.6):
        x2, x3 = sorted((x, x + side * 0.02))
        r.box(x2, x3, bracket - 0.04, bracket + 0.04, z - 0.04, z + 0.18, mats['signal_grey'])
    xd = x - side * 0.161
    r.face([(xd, y - 0.7, z + 0.02), (xd, y + 0.7, z + 0.02), (xd, y + 0.7, z + 0.12), (xd, y - 0.7, z + 0.12)],
           mats['tube'])
    return [Light((xd - side * 0.05, y, z + 0.07), (x - side * 3.0, y, z - 3.0), 1.4, 0.1)]


def lantern(r, mats, x, y, z, side):
    """Heritage lantern on a wall bracket, for the masonry looks."""
    reach = 0.55
    xl = x - side * reach
    x0, x1 = sorted((x, xl))
    r.box(x0, x1, y - 0.025, y + 0.025, z + 0.42, z + 0.47, mats['black'])             # arm
    r.box(*sorted((x, x - side * 0.03)), y - 0.06, y + 0.06, z + 0.2, z + 0.55, mats['black'])  # wall plate
    x2, x3 = sorted((x, x - side * 0.35))
    r.box(x2, x3, y - 0.015, y + 0.015, z + 0.2, z + 0.44, mats['black'])              # stay
    r.box(xl - 0.02, xl + 0.02, y - 0.02, y + 0.02, z + 0.32, z + 0.42, mats['black'])  # hanger
    r.box(xl - 0.13, xl + 0.13, y - 0.13, y + 0.13, z + 0.28, z + 0.33, mats['black'])  # roof
    r.box(xl - 0.09, xl + 0.09, y - 0.09, y + 0.09, z + 0.33, z + 0.36, mats['black'])
    r.box(xl - 0.1, xl + 0.1, y - 0.1, y + 0.1, z, z + 0.28, mats['glass_warm'])       # glass
    for cx in (-0.1, 0.1):
        for cy in (-0.1, 0.1):
            r.box(xl + cx - 0.012, xl + cx + 0.012, y + cy - 0.012, y + cy + 0.012, z, z + 0.28, mats['black'])
    r.box(xl - 0.11, xl + 0.11, y - 0.11, y + 0.11, z - 0.04, z, mats['black'])        # base
    # The light hangs just below the base: inside the lantern the glass would block it.
    return [Light((xl, y, z - 0.08), (xl - side * 2.0, y, z - 3.0), 0.2, 0.2)]


def bulkhead(r, mats, x, y, z, side):
    """Caged bulkhead lamp, for the old concrete look."""
    x0, x1 = sorted((x, x - side * 0.1))
    r.box(x0, x1, y - 0.2, y + 0.2, z - 0.14, z + 0.14, mats['signal_grey'])
    xf = x - side * 0.101
    r.face([(xf, y - 0.16, z - 0.1), (xf, y + 0.16, z - 0.1), (xf, y + 0.16, z + 0.1), (xf, y - 0.16, z + 0.1)],
           mats['glass_sodium'])
    for dz in (-0.05, 0.0, 0.05):
        x2, x3 = sorted((x - side * 0.1, x - side * 0.13))
        r.box(x2, x3, y - 0.18, y + 0.18, z + dz - 0.008, z + dz + 0.008, mats['signal_grey'])
    return [Light((xf - side * 0.05, y, z), (x - side * 3.0, y, z - 3.0), 0.32, 0.2)]


def led_line(r, mats, x, y0, y1, side, height, floor_at, step=1.0, light_length=4.0, piers=()):
    """Unbroken LED line in an aluminium profile on the wall, height above the
    floor, so it follows the slope. Over each pier (y centre, half length,
    depth out from the wall) the profile steps out onto the pier face and
    back. The night light is a chain of rectangles."""
    cuts = {y0, y1}
    for centre, half, _ in piers:
        cuts |= {c for c in (centre - half, centre + half) if y0 < c < y1}
    count = max(1, round((y1 - y0) / step))
    cuts |= {y0 + (y1 - y0) * k / count for k in range(count + 1)}
    ys = sorted(cuts)

    def wall_at(y):
        for centre, half, out in piers:
            if abs(y - centre) < half - 1e-6:
                return x - side * out
        return x

    def strip(xw, ya, yb):
        za, zb = floor_at(ya) + height, floor_at(yb) + height
        xp, xf = xw - side * 0.06, xw - side * 0.061
        for xa in (xw, xp):
            r.face([(xa, ya, za), (xa, yb, zb), (xa, yb, zb + 0.1), (xa, ya, za + 0.1)], mats['signal_grey'])
        r.face([(xw, ya, za + 0.1), (xw, yb, zb + 0.1), (xp, yb, zb + 0.1), (xp, ya, za + 0.1)], mats['signal_grey'])
        r.face([(xf, ya, za + 0.025), (xf, yb, zb + 0.025), (xf, yb, zb + 0.075), (xf, ya, za + 0.075)],
               mats['glass_led'])

    for ya, yb in zip(ys, ys[1:]):
        strip(wall_at((ya + yb) / 2), ya, yb)
    # Where the profile steps onto a pier and back: a short piece across.
    for centre, half, out in piers:
        for edge in (centre - half, centre + half):
            if not y0 < edge < y1:
                continue
            z = floor_at(edge) + height
            xa, xb = x - side * 0.06, x - side * (out + 0.06)
            ye = edge - 0.03 if edge < centre else edge + 0.03
            r.face([(xa, ye, z), (xb, ye, z), (xb, ye, z + 0.1), (xa, ye, z + 0.1)], mats['signal_grey'])
            r.face([(xa, ye, z + 0.1), (xb, ye, z + 0.1), (xb, edge, z + 0.1), (xa, edge, z + 0.1)],
                   mats['signal_grey'])
    xf = x - side * 0.061
    count = max(1, round((y1 - y0) / light_length))
    lights = []
    for k in range(count):
        y = y0 + (k + 0.5) * (y1 - y0) / count
        z = floor_at(y) + height + 0.05
        lights.append(Light((xf - side * 0.05, y, z), (x - side * 3.0, y, z + 0.5), (y1 - y0) / count, 0.05))
    return lights


class Light:
    """A night light: a rectangle at position that shines toward target, length
    along the track and width across it."""

    def __init__(self, position, target, length, width):
        self.position, self.target, self.length, self.width = position, target, length, width


# Lamp per look: fitting, height above the floor on the ramp, colour of the light.
LAMPS = {
    'lantern': (lantern, 3.4, (1.0, 0.72, 0.4)),
    'bulkhead': (bulkhead, 3.6, (1.0, 0.55, 0.2)),
    'tl': (tl_fitting, 3.6, (0.88, 0.95, 1.0)),
    'led': (None, 0.45, (0.95, 0.97, 1.0)),
}


def build_lamps(r, look, mats):
    """Lamps on both walls near the mouth, and in rows along the bore walls,
    so the mouth is lit at night. The LED look has one line at the foot of
    the walls instead, from the top of the ramp through the bore. Returns the
    night lights and their colour."""
    fitting, height, colour = LAMPS[look['lamp']]
    half = BORE['half_width']
    lights = []
    for side in (-1, 1):
        if fitting is None:
            y0 = -END
            while depth(y0) > -1.2:
                y0 += 0.5
            piers = [(p, 0.35, 0.25) for p in pilasters()]
            lights += led_line(r, mats, side * WALL_X, y0, END - HEAD_WALL, side, height, depth, piers=piers)
            lights += led_line(r, mats, side * half, END, END + TUNNEL_DEPTH - 0.3, side, height, lambda y: FLOOR)
            continue
        # In the middle of the first two wall bays, clear of the pilasters.
        for y in [p - PILASTER_SPACING / 2 for p in pilasters()[:2]]:
            lights += fitting(r, mats, side * WALL_X, y, depth(y) + height, side)
        y = END + 2.5
        while y < END + TUNNEL_DEPTH - 1.0:
            lights += fitting(r, mats, side * half, y, FLOOR + BORE['spring'] - 0.6, side)
            y += LAMP_SPACING
    return lights, colour


def build_night_lights(scene, lights, colour):
    """Rectangular area lights in the size of their fitting, long side along
    the track. BAT4Blender shows the collection named Night only at night."""
    from mathutils import Matrix, Vector
    coll = bpy.data.collections.get('Night') or bpy.data.collections.new('Night')
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    for ob in list(coll.objects):
        if ob.name.startswith('RRP_Light'):
            data = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.lights.remove(data)
    coll.hide_render = True
    for k, light in enumerate(lights):
        data = bpy.data.lights.new('RRP_Light%03d' % k, 'AREA')
        data.shape = 'RECTANGLE'
        data.size, data.size_y = light.length, light.width
        # A long LED piece gets more power than one fitting. A small lamp keeps LAMP_POWER.
        data.energy = LAMP_POWER * max(1.0, light.length / 1.5)
        data.color = colour
        ob = bpy.data.objects.new(data.name, data)
        # An area light shines along its -Z. Local X runs along the track.
        down = (Vector(light.target) - Vector(light.position)).normalized()
        z = -down
        x = Vector((0.0, 1.0, 0.0))
        x = (x - z * x.dot(z)).normalized()
        y = z.cross(x)
        ob.matrix_world = Matrix.Translation(light.position) @ Matrix((x, y, z)).transposed().to_4x4()
        coll.objects.link(ob)


def build_lineside(r, mats):
    """Concrete cable troughs at the wall feet, a relay cabinet, the signal."""
    for side in (-1, 1):
        for k in range(int(2 * END)):
            y0, y1 = -END + k, -END + k + 0.96
            if y1 > END - HEAD_WALL:
                break
            x0, x1 = sorted((side * (WALL_X - 0.05), side * (WALL_X - 0.6)))
            floor_box(r, x0, x1, y0, y1, mats['trough'], height=0.3)
    y = 18.0
    floor_box(r, WALL_X - 1.3, WALL_X - 0.6, y - 0.6, y + 0.6, mats['cabinet'], height=1.6)
    build_signal(r, mats, 3.9, END - 6.0)


def build_ground(scene):
    """Grass around the trench, for the preview only."""
    mat = model.plain('RRP_Grass', (0.13, 0.17, 0.08))
    far, z = 150.0, -0.02
    r = Ramp()
    for x0, x1, y0, y1 in ((-far, far, -far, -END), (-far, far, END - HEAD_WALL, far),
                           (-far, -WALL_X, -END, END - HEAD_WALL), (WALL_X, far, -END, END - HEAD_WALL)):
        r.face([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], mat)
    r.to_object('RRP_Ground', scene)


def build(name):
    look = LOOKS[name]
    scene_name = 'RailRamp_' + name
    old = bpy.data.scenes.get(scene_name)
    if old:
        for ob in list(old.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(old)
    scene = bpy.data.scenes.new(scene_name)
    if bpy.context.window:
        bpy.context.window.scene = scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    tram.day_colours(scene, True)

    mats = materials(look)
    r = Ramp()
    build_floor(r, mats)
    build_walls(r, mats)
    build_head_wall(r, look, mats)
    if look.get('struts'):
        build_struts(r, mats)
    build_fence(r, mats)
    build_lineside(r, mats)
    lights, colour = build_lamps(r, look, mats)
    r.to_object('RRP_' + name, scene)
    build_ground(scene)

    import BAT4Blender.World as b4b_world
    b4b_world.setup_world(bpy.context)
    build_night_lights(scene, lights, colour)
    return scene


def preview(name, out_dir, size=900, views=('rot0', 'rot1', 'rot2', 'rot3', 'view', 'portal', 'signal'),
            night=False):
    """Game camera at zoom 5 (rot0 to rot3), a view down the ramp, a close
    view of the portal and of the signal. Each picture is one PNG in out_dir.
    night renders as the Maxis night of BAT4Blender, with the lamps on."""
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    day_world = scene.world
    coll = bpy.data.collections.get('Night')
    if coll:
        coll.hide_render = not night
    led = bpy.data.materials.get('RRP_GlassLed')
    if night:
        scene.world = tram.night_world()
        tram.day_colours(scene, False)
        name += '_night'
        led_glow(led, True)
    try:
        return _render_views(scene, name, out_dir, size, views)
    finally:
        scene.world = day_world
        tram.day_colours(scene, True)
        led_glow(led, False)
        if coll:
            coll.hide_render = True


def led_glow(mat, on):
    """The LED line is off by day: a grey diffuser that does not catch the eye."""
    if not mat:
        return
    bsdf = next(node for node in mat.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Emission Color'].default_value = (0.95, 0.97, 1.0, 1)
    bsdf.inputs['Emission Strength'].default_value = 1.5 if on else 0.0


def _render_views(scene, name, out_dir, size, views):
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    cam_data = bpy.data.cameras.get('RRP_Cam') or bpy.data.cameras.new('RRP_Cam')
    cam = bpy.data.objects.get('RRP_Cam') or bpy.data.objects.new('RRP_Cam', cam_data)
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam
    sy = END - 6.0
    close = {
        'view': ((-3.5, -END - 6.0, 4.0), (80, 0, -4), 28),
        'portal': ((-1.5, END - 22.0, FLOOR + 3.5), (88, 0, -3), 30),
        'signal': ((1.2, sy - 5.0, depth(sy) + 3.6), (90, 0, -25), 50),
    }
    files = []
    pitch, dist = math.radians(45), 200.0
    for view in views:
        if view.startswith('rot'):
            # SC4 zoom 5: pitch 45 degrees, rotation 0 looks from the south-east.
            azimuth = math.radians(45 + 90 * int(view[3]))
            cam_data.type = 'ORTHO'
            cam_data.ortho_scale = size / Z5_HD_PX_PER_M
            cam.location = (dist * math.cos(pitch) * math.sin(azimuth), -dist * math.cos(pitch) * math.cos(azimuth),
                            dist * math.sin(pitch) + FLOOR / 2)
            cam.rotation_euler = (math.pi / 2 - pitch, 0.0, azimuth)
        else:
            location, rotation, lens = close[view]
            cam_data.type = 'PERSP'
            cam_data.lens = lens
            cam.location = location
            cam.rotation_euler = [math.radians(a) for a in rotation]
        path = os.path.join(out_dir, '%s_%s.png' % (name, view))
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        files.append(path)
    return files
