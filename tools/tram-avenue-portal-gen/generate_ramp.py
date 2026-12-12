"""Generates NAM_TunnelPortalStyleTramAvenueRamp.dat: a two-tile Avenue
portal style that ramps down from level ground, as the NAM FLUP ramps, with
a tram track in the median. Also writes NAM_TunnelPortalStyleTramAvenueRamp_DarkNite.dat,
which replaces the night textures for players of the Dark Nite mod.

    python -I tools/tram-avenue-portal-gen/generate_ramp.py [output folder]

Inputs: the BAT4Blender output of build_ramp.py in bat/tia/ (one LOD OBJ per
view, 256 px PNG slices for Day, MN and DN). Requires Pillow 11.2 or later,
for the DXT3 encoder.

Built after the NAM Road FLUP ramp (prop A7AE8B03, T21 89AC5643-53E70010):
- A 2 x 3 tile prop holds the whole ramp. A T21 on the left tile of
  approach row 1 places it. Its day model draws the ramp, and its night
  model (+0x8000) adds the lights.
- The portal halves and the approach pieces draw a transparent quad. Their
  paths follow the ramp floor of ramp_profile.py.

Frame at rotation 0, as the hillside style of generate.py: the tunnel runs
west, Left is the north tile. The approach rows lie east of the portal:
row 1 next to it, then row 2.
"""

import importlib.util
import os
import re
import struct
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tram = _load('tram_avenue_portal_gen', 'generate.py')
profile = _load('tram_ramp_profile', 'ramp_profile.py')
base = tram.base

# --- IDs -------------------------------------------------------------------

STYLE = 0x4A7E2000
PROP = 0x4A7E2001
LEFT = 0x4A7E2100
RIGHT = 0x4A7E2200
# Per half, nearest to the portal first.
APPROACHES = {LEFT: (0x4A7E2110, 0x4A7E2120), RIGHT: (0x4A7E2210, 0x4A7E2220)}
BAT = 0x4A7E2A00            # group of the BAT models and slices, build_ramp.py STYLES['tia']['gid']
BLANK = 0x4A7E2F00          # transparent quad (+0x100 per zoom, +0x10 per rotation) and its texture

G_T21 = 0x89AC5643
# Tiles with two networks, such as TiA (Avenue and Light Rail), take their
# exemplar from this group, as NAM tile 0x58400000.
G_INTERSECTIONS = 0xA8434037
OBJECT_ID = 0x4A7E2E01      # lot object ID of the prop in the T21

# Centre of each tile along the ramp, in the frame of ramp_profile.py.
TILE_CENTRES = {0: 16.0, 1: 0.0, 2: -16.0}      # 0 is the portal, then the approach rows

# The prop model runs into the tunnel to the north. The tiles run into it to
# the west. In game, rotation 3 put the head wall at the portal, and z = 16
# put the prop one tile outward, so the median edge of the Left tile is z = 0.
PROP_ROTATION = 3
PROP_OFFSET = (8.0, 0.0)

BAT_DIR = os.path.join(HERE, 'bat', 'tia')

# --- Exemplar properties that the shared writers lack ----------------------


def prop_uint8(pid, values):
    if len(values) == 1:
        return struct.pack('<IHHBB', pid, 0x0100, 0x0000, 0, values[0])
    return struct.pack('<IHHBI', pid, 0x0100, 0x0080, 0, len(values)) + bytes(values)


def prop_float(pid, value):
    return struct.pack('<IHHBf', pid, 0x0900, 0x0000, 0, value)


def prop_bool(pid, value):
    return struct.pack('<IHHBB', pid, 0x0B00, 0x0000, 0, 1 if value else 0)


def exemplar(props):
    return b'EQZB1###' + struct.pack('<IIII', 0, 0, 0, len(props)) + b''.join(props)


def fixed(metres):
    return int(round(metres * 0x10000))

# --- Paths -----------------------------------------------------------------


def ramp_paths(paths, tile, step=2.0):
    """paths with a height on every point, every step metres. A tile's local
    x = +8 is the side away from the tunnel."""
    centre = TILE_CENTRES[tile]
    out = []
    for name, kind, cls, entry, exit_, points in paths:
        (x0, y), (x1, _) = points[0], points[-1]
        n = max(1, round(abs(x1 - x0) / step))
        xs = [x0 + (x1 - x0) * k / n for k in range(n + 1)]
        out.append((name, kind, cls, entry, exit_,
                    [(x, y, round(profile.depth(centre - x), 3)) for x in xs]))
    return out

# --- BAT models ------------------------------------------------------------


def read_obj(path):
    """BAT4Blender LOD slices: one mesh per object, with the slice number
    from its material name. Vertices are (x, up, -north) as S3D wants them."""
    positions, uvs, meshes = [], [], []
    with open(path) as f:
        for line in f:
            parts = line.split()
            if not parts:
                continue
            if parts[0] == 'v':
                positions.append(tuple(float(p) for p in parts[1:4]))
            elif parts[0] == 'vt':
                uvs.append(tuple(float(p) for p in parts[1:3]))
            elif parts[0] == 'usemtl':
                meshes.append((int(parts[1][:8], 16), {}, []))
            elif parts[0] == 'f':
                texture, lookup, indices = meshes[-1]
                for corner in parts[1:]:
                    vi, ti = (int(i) - 1 for i in corner.split('/')[:2])
                    if (vi, ti) not in lookup:
                        lookup[(vi, ti)] = len(lookup)
                    indices.append(lookup[(vi, ti)])
    out = []
    for texture, lookup, indices in meshes:
        mesh = base.Mesh(texture)
        for vi, ti in sorted(lookup, key=lookup.get):
            x, up, back = positions[vi]
            u, v = uvs[ti]
            # base.s3d writes (x, h, -y). S3D v counts from the top of the image.
            mesh.vertices.append((x, -back, up, u, 1.0 - v))
        mesh.indices = indices
        out.append(mesh)
    return out


def night_mesh(mesh):
    night = base.Mesh(mesh.texture | 0x8000)
    night.vertices, night.indices = mesh.vertices, mesh.indices
    return night


def bat_entries():
    entries = []
    for name in sorted(os.listdir(BAT_DIR)):
        if not name.endswith('.obj'):
            continue
        instance = int(name.split('_')[2][:8], 16)
        meshes = read_obj(os.path.join(BAT_DIR, name))
        label = 'tramaveramp%05X' % instance
        entries.append(((base.T_S3D, BAT, instance), base.s3d(meshes, label, filters=(0, 0))))
        # Lights over the day image: DestColor and One, without depth writes.
        entries.append(((base.T_S3D, BAT, instance | 0x8000),
                        base.s3d([night_mesh(m) for m in meshes], label + 'n', flags=0x23, blend=(8, 1),
                                 filters=(0, 0))))
    return entries


def slice_entries(mode):
    """The FSH slices of one BAT4Blender mode: Day, MN or DN."""
    entries = []
    for name in sorted(os.listdir(BAT_DIR)):
        m = re.fullmatch(r'7ab50e44_4a7e2a00_([0-9a-f]{8})_%s\.png' % mode, name)
        if m:
            image = Image.open(os.path.join(BAT_DIR, name))
            entries.append(((base.T_FSH, BAT, int(m.group(1), 16)), base.fsh(image, dxt3=True)))
    return entries

# --- Network pieces --------------------------------------------------------


def blank_entries():
    """A transparent quad for the portal and approach tiles: the prop draws them."""
    mesh = base.Mesh(BLANK)
    mesh.vertices = [(-8.0, -8.0, 0.0, 0.0, 1.0), (8.0, -8.0, 0.0, 1.0, 1.0),
                     (8.0, 8.0, 0.0, 1.0, 0.0), (-8.0, 8.0, 0.0, 0.0, 0.0)]
    mesh.indices = [0, 1, 2, 0, 2, 3]
    model = base.s3d([mesh], 'tramaverampblank')
    entries = [((base.T_FSH, base.G_TEXTURES, BLANK), base.fsh(Image.new('RGBA', (8, 8)), dxt3=True))]
    for zoom in range(5):
        for rotation in range(4):
            entries.append(((base.T_S3D, base.G_MODELS, BLANK + zoom * 0x100 + rotation * 0x10), model))
    return entries


def approach_exemplar(name):
    """As the NAM ramp pieces 0x53E70010 and 0x53E70020."""
    return exemplar([
        base.prop_uint32(0x00000010, [0x0000000B]),
        base.prop_string(0x00000020, name),
        base.prop_uint32(0x27812823, [base.T_S3D, base.G_MODELS] + [BLANK + z * 0x100 for z in range(5)]),  # RKT3
    ])


def t21_exemplar():
    """As NAM T21 89AC5643-53E70010, with the prop centred on the median."""
    x, z = PROP_OFFSET
    return exemplar([
        base.prop_uint32(0x00000010, [0x00000021]),
        base.prop_string(0x00000020, 'Tram in Avenue ramp'),
        base.prop_uint32(0x00000021, [APPROACHES[LEFT][0]]),
        prop_uint8(0x49D55951, [15, 15, 15, 15]),            # NetworkPlacementPattern
        prop_uint8(0x88EDC789, [2]),                          # LotConfigPropertyVersion
        prop_uint8(0x88EDC793, list(range(16))),              # LotConfigPropertyZoneTypes
        prop_uint8(0x88EDC795, [0, 1, 2, 3]),                 # LotConfigPropertyWealthTypes
        base.prop_uint32(0x88EDC900, [0x1, 0x0, PROP_ROTATION, fixed(x), 0x0, fixed(z),
                                      0x0, 0x0, fixed(16.0), fixed(64.0), 0x0, OBJECT_ID, PROP]),
        prop_float(0xAA120972, 0.0),                          # NetworkLotConfigPropertyMaxSlopeAllowed
        prop_float(0xAA120973, 15.0),                         # NetworkLotConfigPropertyMinSlopeAllowed
        base.prop_uint32(0xC9A5A1BE, [APPROACHES[LEFT][0]]),  # NetworkPieceID
        prop_uint8(0xCA81B8D4, [4]),                          # Pattern Size
        prop_uint8(0xCC3E4755, [0]),                          # FlipsAllowed
        prop_uint8(0xEC3BD470, [15]),                         # RotationsAllowed
    ])


def prop_exemplar():
    """As the NAM ramp prop A7AE8B03: the day model, and the night model at night."""
    return exemplar([
        base.prop_uint32(0x00000010, [0x0000001E]),
        base.prop_string(0x00000020, 'NAM Tram in Avenue ramp portal'),
        base.prop_uint32(0x0ABFC024, [0x1F]),                 # AppearanceZoomsFlag
        base.prop_float_multi(0x27812810, [31.5, 8.5, 47.5]),  # Occupant Size
        base.prop_uint32(0x27812824, [0, 0, 0, 0, 0x27812821, base.T_S3D, BAT, 0x00030000,
                                      1, 0, 0, 0, 0x27812821, base.T_S3D, BAT, 0x00038000]),  # RKT4
        prop_uint8(0x29244DB5, [0]),                          # Flammability
        base.prop_uint32(0x2C8F8746, [0x0C8FBD24]),           # Exemplar Category
        base.prop_uint32(0x49A1E05A, [0x49A1E995]),           # Requester Satisfaction
        prop_uint8(0x49BEDA31, [1]),                          # MaxFireStage
        prop_uint8(0x49C9C93C, [1]),                          # Nighttime State Change
        prop_bool(0x4A89FCF3, True),                          # Previewable
        prop_bool(0x4A9F188B, True),                          # Light
        prop_bool(0x69F14D33, False),                         # Orient To Slope
        prop_bool(0x6A95E503, False),                         # Query as main building
        prop_bool(0x8A5E5DB8, True),                          # Is Ground Model
        prop_uint8(0xE9A316EB, [0]),                          # Prop Wealth
    ])


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', '..', 'resources', 'tunnel-portal-styles')
    approaches = (APPROACHES[LEFT], APPROACHES[RIGHT])
    entries = [((base.T_EXEMPLAR, tram.G_STYLES, STYLE),
                tram.style_exemplar('Tram in Avenue Ramp', (LEFT, RIGHT), 0.0, approaches))]
    halves = [(LEFT, 'Left', tram.LEFT_PATHS), (RIGHT, 'Right', tram.mirrored_paths(tram.LEFT_PATHS))]
    for instance, side, paths in halves:
        name = 'Tram in Avenue Ramp Portal %s' % side
        entries.append(((base.T_EXEMPLAR, tram.G_AVENUE_PIECES, instance),
                        tram.portal_exemplar(name, instance, model=BLANK, heights=(0.0, 1.0))))
        entries.append(((base.T_PATH, base.G_PATHS_3D, instance), tram.sc4paths(ramp_paths(paths, 0))))
        for row, piece in enumerate(APPROACHES[instance], start=1):
            for group in (tram.G_AVENUE_PIECES, G_INTERSECTIONS):
                entries.append(((base.T_EXEMPLAR, group, piece),
                                approach_exemplar('Tram in Avenue Ramp %d %s' % (row, side))))
            entries.append(((base.T_PATH, base.G_PATHS_3D, piece), tram.sc4paths(ramp_paths(paths, row))))
    entries.append(((base.T_EXEMPLAR, G_T21, APPROACHES[LEFT][0]), t21_exemplar()))
    entries.append(((base.T_EXEMPLAR, BAT, PROP), prop_exemplar()))
    entries += blank_entries() + bat_entries() + slice_entries('Day') + slice_entries('MN')

    for filename, package in (('NAM_TunnelPortalStyleTramAvenueRamp.dat', entries),
                              ('NAM_TunnelPortalStyleTramAvenueRamp_DarkNite.dat', slice_entries('DN'))):
        path = os.path.join(out_dir, filename)
        with open(path, 'wb') as f:
            f.write(base.dbpf(package))
        print('wrote %s (%d entries)' % (os.path.normpath(path), len(package)))


if __name__ == '__main__':
    main()
