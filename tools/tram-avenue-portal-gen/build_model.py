"""Builds the Tram-in-Avenue tunnel portal half in Blender and bakes its texture.

Run it inside Blender (Scripting tab, or exec() through the Blender MCP):

    exec(compile(open(path).read(), path, 'exec'), {'__file__': path, '__name__': '__main__'})

Writes model.json (triangles of the left half) and atlas.png next to this file.
generate.py packs them into the DAT and mirrors the left half for the right half.

Model frame, as the Avenue portal copy 0x4A710400 in NAM_TunnelPortalStyleExamples.dat: x east, y up,
z south, tile centre at the origin. The mouth faces east. The hill is to the
west. The median, with the tram track, is on the south edge (z = 8).
Blender frame: (X, Y, Z) = (x, -z, y).
"""
import json
import os

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SCENE = 'TramAvenuePortal'
BAKE_SIZE = 1024
ATLAS_SIZE = 512

# Metres. The lane positions come from NAM piece 0x58400000 (tram in avenue):
# sidewalk to z = -5.25, asphalt to z = 3.9, tram bed to z = 8.
FACADE_X = 5.0          # front face of the body
BORE_BACK_X = -2.0      # dark back plate of the bores
BODY_TOP = 7.6
HILL_TOP = 8.4          # same as the native Avenue portal. Mouth Height uses it too.
BORE_TOP = 5.2
CHAMFER = 0.7
CAR_BORE = (-5.5, 3.2)
TRAM_BORE_FROM = 4.2    # open to z = 8, where the right half continues it
COLLAR = 0.35           # depth of the frame around the bores
COLLAR_RIM = 0.6


def to_blender(x, y, z):
    return Vector((x, -z, y))


def bore_outline(top, rim):
    """Cross-section (z, y) of the body: a rectangle with both bores cut out."""
    c0, c1 = CAR_BORE
    t0 = TRAM_BORE_FROM
    k = CHAMFER
    return [(-8.0 if rim is None else c0 - rim, 0.0),
            (-8.0 if rim is None else c0 - rim, top),
            (8.0, top), (8.0, BORE_TOP),
            (t0 + k, BORE_TOP), (t0, BORE_TOP - k), (t0, 0.0),
            (c1, 0.0), (c1, BORE_TOP - k), (c1 - k, BORE_TOP),
            (c0 + k, BORE_TOP), (c0, BORE_TOP - k), (c0, 0.0)]


class Builder:
    def __init__(self):
        self.bm = bmesh.new()
        self.floor_uv = self.bm.loops.layers.uv.new('UVMap')
        self.materials = []

    def material(self, mat):
        if mat not in self.materials:
            self.materials.append(mat)
        return self.materials.index(mat)

    def prism(self, outline, x0, x1, mat):
        """Closed solid: the (z, y) outline pushed from x0 to x1."""
        bm = self.bm
        back = [bm.verts.new(to_blender(x0, y, z)) for z, y in outline]
        front = [bm.verts.new(to_blender(x1, y, z)) for z, y in outline]
        faces = [bm.faces.new(back), bm.faces.new(front)]
        n = len(outline)
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new([back[i], back[j], front[j], front[i]]))
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        index = self.material(mat)
        for f in faces:
            f.material_index = index
        return faces

    def box(self, x, y, z, mat):
        outline = [(z[0], y[0]), (z[0], y[1]), (z[1], y[1]), (z[1], y[0])]
        return self.prism(outline, x[0], x[1], mat)

    def quad(self, corners, normal, mat, uvs=None):
        verts = [self.bm.verts.new(to_blender(*c)) for c in corners]
        face = self.bm.faces.new(verts)
        face.normal_update()
        if face.normal.dot(to_blender(*normal)) < 0:
            face.normal_flip()
        face.material_index = self.material(mat)
        if uvs:
            lookup = {v: uv for v, uv in zip(verts, uvs)}
            for loop in face.loops:
                loop[self.floor_uv].uv = lookup[loop.vert]
        return face

    def drop_hidden_faces(self):
        """Drop faces that the game camera never shows: faces that look straight
        down, the seam with the right half, and the joint between body and hill."""
        self.bm.normal_update()
        hidden = []
        for f in self.bm.faces:
            if (f.normal.z < -0.99 or all(v.co.y < -7.999 for v in f.verts)
                    or all(abs(v.co.x - BORE_BACK_X) < 0.001 for v in f.verts)):
                hidden.append(f)
        bmesh.ops.delete(self.bm, geom=hidden, context='FACES')


# --- Materials -------------------------------------------------------------

def new_material(name):
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Roughness'].default_value = 1.0
    for key in ('Specular IOR Level', 'Specular'):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = 0.0
    return mat, mat.node_tree, bsdf


def concrete(name, dark, light, joints, weathering=1.0):
    """Weathered concrete. With joints, formwork panel lines on the vertical faces.
    weathering scales all stains: 1 is the strong look of the hillside portal."""
    mat, tree, bsdf = new_material(name)
    nodes, links = tree.nodes, tree.links
    coord = nodes.new('ShaderNodeTexCoord')
    position = coord.outputs['Object']
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(position, sep.inputs['Vector'])

    def noise(scale, detail, stretch=(1, 1, 1)):
        mapping = nodes.new('ShaderNodeMapping')
        mapping.inputs['Scale'].default_value = stretch
        links.new(position, mapping.inputs['Vector'])
        node = nodes.new('ShaderNodeTexNoise')
        node.inputs['Scale'].default_value = scale
        node.inputs['Detail'].default_value = detail
        node.inputs['Roughness'].default_value = 0.65
        links.new(mapping.outputs['Vector'], node.inputs['Vector'])
        return node.outputs['Fac']

    def ramp(value, low, high, colours=((0, 0, 0), (1, 1, 1))):
        node = nodes.new('ShaderNodeValToRGB')
        node.color_ramp.elements[0].position = low
        node.color_ramp.elements[0].color = colours[0] + (1,)
        node.color_ramp.elements[1].position = high
        node.color_ramp.elements[1].color = colours[1] + (1,)
        links.new(value, node.inputs['Fac'])
        return node.outputs['Color']

    def math(operation, a, b, clamp=True):
        node = nodes.new('ShaderNodeMath')
        node.operation = operation
        node.use_clamp = clamp
        for socket, value in zip(node.inputs, (a, b)):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                links.new(value, socket)
        return node.outputs['Value']

    def stain(colour, amount, tint, blend='MIX'):
        node = nodes.new('ShaderNodeMixRGB')
        node.blend_type = blend
        if weathering != 1.0:
            amount = math('MULTIPLY', amount, weathering)
        links.new(amount, node.inputs['Fac'])
        links.new(colour, node.inputs['Color1'])
        node.inputs['Color2'].default_value = tint + (1,)
        return node.outputs['Color']

    colour = ramp(noise(0.9, 8.0), 0.3, 0.7, (dark, light))
    if joints:
        # Brick texture reads only X and Y. (X + Y, Z) follows both wall directions.
        comb = nodes.new('ShaderNodeCombineXYZ')
        links.new(math('ADD', sep.outputs['X'], sep.outputs['Y'], clamp=False), comb.inputs['X'])
        links.new(sep.outputs['Z'], comb.inputs['Y'])
        brick = nodes.new('ShaderNodeTexBrick')
        brick.offset = 0.5
        brick.inputs['Scale'].default_value = 1.0
        brick.inputs['Mortar Size'].default_value = 0.035
        brick.inputs['Mortar Smooth'].default_value = 0.0
        brick.inputs['Brick Width'].default_value = 3.2
        brick.inputs['Row Height'].default_value = 1.9
        brick.inputs['Color1'].default_value = (1, 1, 1, 1)
        brick.inputs['Color2'].default_value = (0.86, 0.86, 0.86, 1)
        brick.inputs['Mortar'].default_value = (0.4, 0.4, 0.4, 1)
        links.new(comb.outputs['Vector'], brick.inputs['Vector'])
        mix = nodes.new('ShaderNodeMixRGB')
        mix.blend_type = 'MULTIPLY'
        mix.inputs['Fac'].default_value = 1.0
        links.new(colour, mix.inputs['Color1'])
        links.new(brick.outputs['Color'], mix.inputs['Color2'])
        colour = mix.outputs['Color']

    # Large dirty patches.
    colour = stain(colour, ramp(noise(0.22, 5.0), 0.42, 0.72), (0.45, 0.43, 0.38), 'MULTIPLY')
    # Rain streaks: noise that is long in the up direction, stronger near the top.
    streaks = ramp(noise(2.2, 6.0, (1, 1, 0.06)), 0.47, 0.68)
    high = math('MULTIPLY', sep.outputs['Z'], 1 / HILL_TOP)
    colour = stain(colour, math('MULTIPLY', streaks, math('ADD', high, 0.35)), (0.11, 0.10, 0.09))
    # Rust-brown runs below the coping and the frame.
    runs = ramp(noise(3.5, 3.0, (1, 1, 0.04)), 0.58, 0.72)
    colour = stain(colour, math('MULTIPLY', runs, 0.55), (0.22, 0.13, 0.07))
    # Damp, mossy band at the foot of the walls.
    foot = math('SUBTRACT', 1.0, math('MULTIPLY', sep.outputs['Z'], 1 / 1.8))
    damp = math('MULTIPLY', math('POWER', foot, 1.5), ramp(noise(1.3, 6.0), 0.3, 0.65))
    colour = stain(colour, damp, (0.09, 0.11, 0.06))
    # Dirt in the corners and under the overhangs.
    occlusion = nodes.new('ShaderNodeAmbientOcclusion')
    occlusion.inputs['Distance'].default_value = 1.2
    corner = math('MULTIPLY', math('SUBTRACT', 1.0, occlusion.outputs['AO']), 1.6)
    colour = stain(colour, corner, (0.05, 0.05, 0.045))
    # Fine cracks.
    voronoi = nodes.new('ShaderNodeTexVoronoi')
    voronoi.feature = 'DISTANCE_TO_EDGE'
    voronoi.inputs['Scale'].default_value = 0.45
    links.new(position, voronoi.inputs['Vector'])
    crack = math('MULTIPLY', ramp(voronoi.outputs['Distance'], 0.006, 0.014, ((1, 1, 1), (0, 0, 0))),
                 ramp(noise(0.5, 2.0), 0.5, 0.6))
    colour = stain(colour, math('MULTIPLY', crack, 0.7), (0.06, 0.06, 0.06))

    links.new(colour, bsdf.inputs['Base Color'])
    return mat


def plain(name, colour, emission=0.0):
    mat, tree, bsdf = new_material(name)
    bsdf.inputs['Base Color'].default_value = colour + (1,)
    if emission:
        bsdf.inputs['Emission Color'].default_value = colour + (1,)
        bsdf.inputs['Emission Strength'].default_value = emission
    return mat


def hazard(name):
    """Yellow and black diagonal stripes."""
    mat, tree, bsdf = new_material(name)
    nodes, links = tree.nodes, tree.links
    coord = nodes.new('ShaderNodeTexCoord')
    wave = nodes.new('ShaderNodeTexWave')
    wave.bands_direction = 'DIAGONAL'
    wave.inputs['Scale'].default_value = 1.6
    links.new(coord.outputs['Object'], wave.inputs['Vector'])
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'CONSTANT'
    ramp.color_ramp.elements[0].color = (0.03, 0.03, 0.03, 1)
    ramp.color_ramp.elements[1].position = 0.5
    ramp.color_ramp.elements[1].color = (0.85, 0.62, 0.05, 1)
    links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


def surface(name):
    """The NAM tram-in-avenue texture, so the floor matches the tile in front."""
    mat, tree, bsdf = new_material(name)
    nodes, links = tree.nodes, tree.links
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'UVMap'
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(os.path.join(HERE, 'surface_58400F04.png'), check_existing=True)
    tex.interpolation = 'Cubic'
    tex.extension = 'EXTEND'
    links.new(uv.outputs['UV'], tex.inputs['Vector'])
    links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


# --- Geometry --------------------------------------------------------------

def build_mesh():
    wall = concrete('TAP_Concrete', (0.36, 0.35, 0.33), (0.50, 0.49, 0.46), joints=True)
    trim = concrete('TAP_Trim', (0.48, 0.47, 0.44), (0.62, 0.61, 0.57), joints=False)
    dark = plain('TAP_Dark', (0.004, 0.004, 0.005))
    stripes = hazard('TAP_Hazard')
    road = surface('TAP_Surface')

    b = Builder()
    # Floor. Image up is the piece's north, which is east here. Image right is south here.
    b.quad([(BORE_BACK_X, 0.03, -8), (8, 0.03, -8), (8, 0.03, 8), (BORE_BACK_X, 0.03, 8)],
           (0, 1, 0), road,
           uvs=[(0, (BORE_BACK_X + 8) / 16), (0, 1), (1, 1), (1, (BORE_BACK_X + 8) / 16)])

    # Body with the two bores, then the solid part in the hill.
    b.prism(bore_outline(BODY_TOP, None), BORE_BACK_X, FACADE_X, wall)
    b.box((-8, BORE_BACK_X), (0, BODY_TOP), (-8, 8), wall)
    b.box((-8, 0), (BODY_TOP, HILL_TOP), (-8, 8), wall)
    for z0, z1 in (CAR_BORE, (TRAM_BORE_FROM, 8.0)):
        x = BORE_BACK_X + 0.01
        b.quad([(x, 0, z0), (x, 0, z1), (x, BORE_TOP, z1), (x, BORE_TOP, z0)], (1, 0, 0), dark)

    # Frame around the bores, parapet with coping, and a plinth along the outer wall.
    b.prism(bore_outline(BORE_TOP + COLLAR_RIM, COLLAR_RIM), FACADE_X - 0.05, FACADE_X + COLLAR, trim)
    b.box((FACADE_X - 0.6, FACADE_X + 0.15), (BODY_TOP, 8.1), (-8, 8), wall)
    b.box((FACADE_X - 0.75, FACADE_X + 0.3), (8.1, 8.3), (-8, 8), trim)
    b.box((FACADE_X - 0.05, FACADE_X + 0.2), (0, 0.9), (-8, CAR_BORE[0] - COLLAR_RIM), trim)

    # Hazard marker on the nose of the pier between the car bore and the tram bore.
    b.box((FACADE_X + COLLAR - 0.02, FACADE_X + COLLAR + 0.12), (0.15, 1.75),
          (CAR_BORE[1] + 0.1, TRAM_BORE_FROM - 0.1), stripes)

    b.drop_hidden_faces()
    # The panel joints are for walls. On a flat top they run diagonally.
    top = b.material(concrete('TAP_Top', (0.30, 0.30, 0.29), (0.40, 0.39, 0.37), joints=False))
    for f in b.bm.faces:
        if f.normal.z > 0.99 and f.material_index == b.material(wall):
            f.material_index = top
    bmesh.ops.triangulate(b.bm, faces=b.bm.faces)
    mesh = bpy.data.meshes.new('TAP_Left')
    b.bm.to_mesh(mesh)
    b.bm.free()
    for mat in b.materials:
        mesh.materials.append(mat)
    return mesh


# --- Scene, bake and export ------------------------------------------------

def new_scene():
    old = bpy.data.scenes.get(SCENE)
    if old:
        for ob in list(old.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(old)
    scene = bpy.data.scenes.new(SCENE)
    bpy.context.window.scene = scene
    world = bpy.data.worlds.get(SCENE) or bpy.data.worlds.new(SCENE)
    world.use_nodes = True
    background = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    background.inputs['Color'].default_value = (0.85, 0.92, 1.0, 1)
    background.inputs['Strength'].default_value = 0.7
    scene.world = world
    return scene


def add_occluders(scene, mesh):
    """Things that shade or light the left half: the right half, the ground, lamps and sun."""
    right = bpy.data.objects.new('TAP_RightOccluder', mesh)
    right.scale.y = -1
    right.location.y = -16
    scene.collection.objects.link(right)

    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=120)
    ground = bpy.data.meshes.new('TAP_Ground')
    bm.to_mesh(ground)
    bm.free()
    ground.materials.append(plain('TAP_GroundMat', (0.25, 0.3, 0.18)))
    ob = bpy.data.objects.new('TAP_Ground', ground)
    ob.location.z = -0.02
    scene.collection.objects.link(ob)

    # Lamp strips under the bore roofs. The camera never sees them, only their light.
    bm = bmesh.new()
    for x in (3.4, 1.2, -0.8):
        for z in (-3.2, 1.2, 6.0):
            verts = [bm.verts.new(to_blender(x + dx, BORE_TOP - 0.05, z + dz))
                     for dx, dz in ((-0.5, -0.12), (0.5, -0.12), (0.5, 0.12), (-0.5, 0.12))]
            bm.faces.new(verts)
    lamps = bpy.data.meshes.new('TAP_Lamps')
    bm.to_mesh(lamps)
    bm.free()
    lamps.materials.append(plain('TAP_Lamp', (1.0, 0.72, 0.38), emission=14.0))
    scene.collection.objects.link(bpy.data.objects.new('TAP_Lamps', lamps))

    # No z part in the sun direction: the right half is a mirror in z.
    sun = bpy.data.lights.new('TAP_Sun', 'SUN')
    sun.energy = 1.5
    sun.angle = 0.2
    ob = bpy.data.objects.new('TAP_Sun', sun)
    ob.rotation_euler = (0, 0.75, 0)     # from the east, 47 degrees above the horizon
    scene.collection.objects.link(ob)


def unwrap(ob):
    mesh = ob.data
    mesh.uv_layers.new(name='atlas')
    mesh.uv_layers['UVMap'].active_render = True
    mesh.uv_layers.active = mesh.uv_layers['atlas']
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.012, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(rotate=True, margin=0.012)
    bpy.ops.object.mode_set(mode='OBJECT')


def bake(scene, ob):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 256
    scene.cycles.use_denoising = True
    image = bpy.data.images.new('TAP_Atlas', BAKE_SIZE, BAKE_SIZE, alpha=False)
    for mat in ob.data.materials:
        node = mat.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = image
        for other in mat.node_tree.nodes:
            other.select = False
        node.select = True
        mat.node_tree.nodes.active = node
    bpy.ops.object.bake(type='COMBINED', margin=8, use_clear=True)
    image.scale(ATLAS_SIZE, ATLAS_SIZE)
    image.filepath_raw = os.path.join(HERE, 'atlas.png')
    image.file_format = 'PNG'
    image.save()


def export(ob):
    mesh = ob.data
    mesh.calc_loop_triangles()
    uv = mesh.uv_layers['atlas'].data
    vertices, lookup, indices = [], {}, []
    for tri in mesh.loop_triangles:
        for loop_index in tri.loops:
            co = mesh.vertices[mesh.loops[loop_index].vertex_index].co
            u, v = uv[loop_index].uv
            # S3D: y up, z south. Texture v runs down from the top of the image.
            key = (round(co.x, 4), round(co.z, 4), round(-co.y, 4), round(u, 5), round(1 - v, 5))
            if key not in lookup:
                lookup[key] = len(vertices)
                vertices.append(key)
            indices.append(lookup[key])
    with open(os.path.join(HERE, 'model.json'), 'w') as f:
        json.dump({'vertices': vertices, 'indices': indices}, f, separators=(',', ':'))
    return {'vertices': len(vertices), 'triangles': len(indices) // 3}


def main():
    scene = new_scene()
    mesh = build_mesh()
    ob = bpy.data.objects.new('TAP_Left', mesh)
    scene.collection.objects.link(ob)
    add_occluders(scene, mesh)
    unwrap(ob)
    bake(scene, ob)
    return export(ob)


if __name__ == '__main__':
    result = main()
    print(result)
