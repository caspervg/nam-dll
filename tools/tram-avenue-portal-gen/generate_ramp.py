"""Generates the tram ramp portal styles: portals that ramp down from level
ground, as the NAM FLUP ramps, with a tram track. Each style also gets a
_DarkNite.dat, which replaces the night textures for players of the Dark Nite
mod.

    python -I tools/tram-avenue-portal-gen/generate_ramp.py <style> [output folder]

Styles (STYLES below):
- tia: Tram in Avenue Ramp, two tiles, on NAM Tram in Avenue.
- tir: Tram in Road Ramp, one tile, on NAM Tram in Road.
- wtir: Wide Tram in Road Ramp, two tiles, for the Wide Tram in Road of
  nam-mbcw-extension. The tool sees it as Avenue: the portal and approach
  cells must be Avenue x Light Rail, such as NAM Tram in Avenue straights.
  Its paths have the Wide Tram in Road offsets, so they meet its straights.

Inputs: the BAT4Blender output of build_ramp.py in bat/<style>/ (one LOD OBJ
per view, 256 px PNG slices for Day, MN and DN). Requires Pillow 11.2 or
later, for the DXT3 encoder.

Built after the NAM Road FLUP ramp (prop A7AE8B03, T21 89AC5643-53E70010):
- A prop holds the whole ramp: 2 x 3 tiles, or 1 x 3 for a one-tile style.
  A T21 on the left tile of approach row 1 places it. Its day model draws
  the ramp, and its night model (+0x8000) adds the lights.
- The portal tiles and the approach pieces draw a transparent quad. Their
  paths follow the ramp floor of ramp_profile.py.

Frames at rotation 0. The approach rows lie in front of the portal: row 1
next to it, then row 2.
- Avenue, as the hillside style of generate.py: the tunnel runs west, Left is
  the north tile.
- Road, as the native Road portal: the tunnel runs north.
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

# --- Styles ----------------------------------------------------------------

NETWORK_ROAD = 0

# Wide Tram in Road, Left half: the north tile, the centre line on its south
# edge. Tram 2.0 m and car 5.5 m from the centre line, as its straight
# 0x5C570000. One car lane, path class 0 as there.
WTIR_LEFT_PATHS = [
    ('Car', 1, 0, 2, 0, [(8.0, -2.5), (-8.0, -2.5)]),
    ('Eltrain', 6, 0, 2, 0, [(8.0, -6.0), (-8.0, -6.0)]),
    ('RailUDI', 3, 0, 2, 0, [(8.0, -6.0), (-8.0, -6.0)]),
]

# Tram in Road, as NAM 0x58480000: trams at 2.0 m and cars at 5.5 m from the
# centre line. Sides 1 (north, the tunnel) and 3 (south).
TIR_PATHS = [
    ('Car', 1, 0, 3, 1, [(5.5, -8.0), (5.5, 8.0)]),
    ('Car', 1, 0, 1, 3, [(-5.5, 8.0), (-5.5, -8.0)]),
    ('Eltrain', 6, 0, 3, 1, [(2.0, -8.0), (2.0, 8.0)]),
    ('RailUDI', 3, 0, 3, 1, [(2.0, -8.0), (2.0, 8.0)]),
    ('Eltrain', 6, 0, 1, 3, [(-2.0, 8.0), (-2.0, -8.0)]),
    ('RailUDI', 3, 0, 1, 3, [(-2.0, 8.0), (-2.0, -8.0)]),
]

# id: first ID of the style's block. The block holds id + 0x1FFF.
# label: name of its S3D models. icon: its file in resources/tunnel-portal-styles/icons.
STYLES = {
    'tia': dict(id=0x4A7E2000, name='Tram in Avenue', network=tram.NETWORK_AVENUE, paths=tram.LEFT_PATHS,
                label='tramaveramp', package='NAM_TunnelPortalStyleTramAvenueRamp', icon='tram-avenue-ramp'),
    'tir': dict(id=0x4A7E4000, name='Tram in Road', network=NETWORK_ROAD, paths=TIR_PATHS,
                label='tramroadramp', package='NAM_TunnelPortalStyleTramRoadRamp', icon='tram-road-ramp'),
    'wtir': dict(id=0x4A7E8000, name='Wide Tram in Road', network=tram.NETWORK_AVENUE, paths=WTIR_LEFT_PATHS,
                 label='widetramramp', package='NAM_TunnelPortalStyleWideTramRoadRamp',
                 icon='wide-tram-road-ramp'),
}

# Per network: the pieces' exemplar group, the portal's Exemplar Type, the
# local axis that points into the tunnel, the portal tile count, and the
# prop's size, rotation and position in the T21.
#
# The prop model runs into the tunnel to the north. In game, on Avenue tiles
# that run into it to the west, rotation 3 put the head wall at the portal,
# and z = 16 put the prop one tile outward, so the median edge of the Left
# tile is z = 0.
FRAMES = {
    tram.NETWORK_AVENUE: dict(group=tram.G_AVENUE_PIECES, exemplar_type=0x0B, inward=(-1.0, 0.0), tiles=2,
                              size=(31.5, 8.5, 47.5), rotation=3, offset=(8.0, 0.0)),
    NETWORK_ROAD: dict(group=base.G_ROAD_PIECES, exemplar_type=0x06, inward=(0.0, 1.0), tiles=1,
                       size=(15.5, 8.5, 47.5), rotation=0, offset=(8.0, 8.0)),
}

G_T21 = 0x89AC5643
# Tiles with two networks, such as TiA (Avenue and Light Rail), take their
# exemplar from this group, as NAM tile 0x58400000.
G_INTERSECTIONS = 0xA8434037

# Centre of each tile along the ramp, in the frame of ramp_profile.py.
TILE_CENTRES = {0: 16.0, 1: 0.0, 2: -16.0}      # 0 is the portal, then the approach rows


class Ids:
    def __init__(self, first):
        self.style = first
        self.prop = first + 0x001
        self.halves = (first + 0x100, first + 0x200)
        self.bat = first + 0xA00             # group of the BAT models and slices, build_ramp.py STYLES[...]['gid']
        self.object_id = first + 0xE01       # lot object ID of the prop in the T21
        self.blank = first + 0xF00           # transparent quad (+0x100 per zoom, +0x10 per rotation) and its texture

    @staticmethod
    def approaches(half):
        """Nearest to the portal first."""
        return half + 0x10, half + 0x20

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


def ramp_paths(paths, tile, inward, step=2.0):
    """paths with a height on every point, every step metres. inward is the
    local axis that points into the tunnel."""
    centre = TILE_CENTRES[tile]
    out = []
    for name, kind, cls, entry, exit_, points in paths:
        (x0, y0), (x1, y1) = points[0], points[-1]
        n = max(1, round(max(abs(x1 - x0), abs(y1 - y0)) / step))
        line = []
        for k in range(n + 1):
            x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
            line.append((x, y, round(profile.depth(centre + inward[0] * x + inward[1] * y), 3)))
        out.append((name, kind, cls, entry, exit_, line))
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


def bat_entries(bat_dir, bat, label):
    entries = []
    for name in sorted(os.listdir(bat_dir)):
        if not name.endswith('.obj'):
            continue
        instance = int(name.split('_')[2][:8], 16)
        meshes = read_obj(os.path.join(bat_dir, name))
        model = '%s%05X' % (label, instance)
        entries.append(((base.T_S3D, bat, instance), base.s3d(meshes, model, filters=(0, 0))))
        # Lights over the day image: DestColor and One, without depth writes.
        entries.append(((base.T_S3D, bat, instance | 0x8000),
                        base.s3d([night_mesh(m) for m in meshes], model + 'n', flags=0x23, blend=(8, 1),
                                 filters=(0, 0))))
    return entries


def slice_entries(bat_dir, bat, mode):
    """The FSH slices of one BAT4Blender mode: Day, MN or DN."""
    entries = []
    for name in sorted(os.listdir(bat_dir)):
        m = re.fullmatch(r'7ab50e44_%08x_([0-9a-f]{8})_%s\.png' % (bat, mode), name)
        if m:
            image = Image.open(os.path.join(bat_dir, name))
            entries.append(((base.T_FSH, bat, int(m.group(1), 16)), base.fsh(image, dxt3=True)))
    return entries

# --- Network pieces --------------------------------------------------------


def blank_entries(blank, label):
    """A transparent quad for the portal and approach tiles: the prop draws them."""
    mesh = base.Mesh(blank)
    mesh.vertices = [(-8.0, -8.0, 0.0, 0.0, 1.0), (8.0, -8.0, 0.0, 1.0, 1.0),
                     (8.0, 8.0, 0.0, 1.0, 0.0), (-8.0, 8.0, 0.0, 0.0, 0.0)]
    mesh.indices = [0, 1, 2, 0, 2, 3]
    model = base.s3d([mesh], label + 'blank')
    entries = [((base.T_FSH, base.G_TEXTURES, blank), base.fsh(Image.new('RGBA', (8, 8)), dxt3=True))]
    for zoom in range(5):
        for rotation in range(4):
            entries.append(((base.T_S3D, base.G_MODELS, blank + zoom * 0x100 + rotation * 0x10), model))
    return entries


def approach_exemplar(name, blank):
    """As the NAM ramp pieces 0x53E70010 and 0x53E70020."""
    return exemplar([
        base.prop_uint32(0x00000010, [0x0000000B]),
        base.prop_string(0x00000020, name),
        base.prop_uint32(0x27812823, [base.T_S3D, base.G_MODELS] + [blank + z * 0x100 for z in range(5)]),  # RKT3
    ])


def t21_exemplar(name, piece, ids, frame):
    """As NAM T21 89AC5643-53E70010, with the prop centred on the road."""
    x, z = frame['offset']
    return exemplar([
        base.prop_uint32(0x00000010, [0x00000021]),
        base.prop_string(0x00000020, name),
        base.prop_uint32(0x00000021, [piece]),
        prop_uint8(0x49D55951, [15, 15, 15, 15]),            # NetworkPlacementPattern
        prop_uint8(0x88EDC789, [2]),                          # LotConfigPropertyVersion
        prop_uint8(0x88EDC793, list(range(16))),              # LotConfigPropertyZoneTypes
        prop_uint8(0x88EDC795, [0, 1, 2, 3]),                 # LotConfigPropertyWealthTypes
        base.prop_uint32(0x88EDC900, [0x1, 0x0, frame['rotation'], fixed(x), 0x0, fixed(z),
                                      0x0, 0x0, fixed(16.0), fixed(64.0), 0x0, ids.object_id, ids.prop]),
        prop_float(0xAA120972, 0.0),                          # NetworkLotConfigPropertyMaxSlopeAllowed
        prop_float(0xAA120973, 15.0),                         # NetworkLotConfigPropertyMinSlopeAllowed
        base.prop_uint32(0xC9A5A1BE, [piece]),                # NetworkPieceID
        prop_uint8(0xCA81B8D4, [4]),                          # Pattern Size
        prop_uint8(0xCC3E4755, [0]),                          # FlipsAllowed
        prop_uint8(0xEC3BD470, [15]),                         # RotationsAllowed
    ])


def prop_exemplar(name, ids, frame):
    """As the NAM ramp prop A7AE8B03: the day model, and the night model at night."""
    return exemplar([
        base.prop_uint32(0x00000010, [0x0000001E]),
        base.prop_string(0x00000020, name),
        base.prop_uint32(0x0ABFC024, [0x1F]),                 # AppearanceZoomsFlag
        base.prop_float_multi(0x27812810, list(frame['size'])),  # Occupant Size
        base.prop_uint32(0x27812824, [0, 0, 0, 0, 0x27812821, base.T_S3D, ids.bat, 0x00030000,
                                      1, 0, 0, 0, 0x27812821, base.T_S3D, ids.bat, 0x00038000]),  # RKT4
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


def packages(key):
    """The style's DAT and its Dark Nite DAT, as lists of (TGI, data)."""
    style = STYLES[key]
    frame = FRAMES[style['network']]
    ids = Ids(style['id'])
    bat_dir = os.path.join(HERE, 'bat', key)
    name = style['name']
    if frame['tiles'] == 2:
        halves = [(ids.halves[0], 'Left', style['paths']), (ids.halves[1], 'Right', tram.mirrored_paths(style['paths']))]
    else:
        halves = [(ids.halves[0], '', style['paths'])]

    def title(*words):
        return ' '.join(w for w in words if w)

    entries = [((base.T_EXEMPLAR, tram.G_STYLES, ids.style),
                tram.style_exemplar(title(name, 'Ramp'), [h[0] for h in halves], 0.0,
                                    [ids.approaches(h[0]) for h in halves], style['network'], icon=ids.style)),
               tram.icon_entry(ids.style, style['icon'])]
    for instance, side, paths in halves:
        entries.append(((base.T_EXEMPLAR, frame['group'], instance),
                        tram.portal_exemplar(title(name, 'Ramp Portal', side), instance, model=ids.blank,
                                             heights=(0.0, 1.0), exemplar_type=frame['exemplar_type'])))
        entries.append(((base.T_PATH, base.G_PATHS_3D, instance),
                        tram.sc4paths(ramp_paths(paths, 0, frame['inward']))))
        for row, piece in enumerate(ids.approaches(instance), start=1):
            for group in (frame['group'], G_INTERSECTIONS):
                entries.append(((base.T_EXEMPLAR, group, piece),
                                approach_exemplar(title(name, 'Ramp', str(row), side), ids.blank)))
            entries.append(((base.T_PATH, base.G_PATHS_3D, piece),
                            tram.sc4paths(ramp_paths(paths, row, frame['inward']))))
    piece = ids.approaches(ids.halves[0])[0]
    entries.append(((base.T_EXEMPLAR, G_T21, piece), t21_exemplar(title(name, 'ramp'), piece, ids, frame)))
    entries.append(((base.T_EXEMPLAR, ids.bat, ids.prop), prop_exemplar(title('NAM', name, 'ramp portal'), ids, frame)))
    entries += (blank_entries(ids.blank, style['label']) + bat_entries(bat_dir, ids.bat, style['label'])
                + slice_entries(bat_dir, ids.bat, 'Day') + slice_entries(bat_dir, ids.bat, 'MN'))
    return entries, slice_entries(bat_dir, ids.bat, 'DN')


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in STYLES:
        sys.exit('usage: generate_ramp.py <%s> [output folder]' % '|'.join(STYLES))
    key = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '..', '..', 'resources', 'tunnel-portal-styles')
    entries, dark_nite = packages(key)
    package = STYLES[key]['package']
    for filename, content in ((package + '.dat', entries), (package + '_DarkNite.dat', dark_nite)):
        path = os.path.join(out_dir, filename)
        if not content:
            print('no slices for %s: not written' % filename)
            continue
        with open(path, 'wb') as f:
            f.write(base.dbpf(content))
        print('wrote %s (%d entries)' % (os.path.normpath(path), len(content)))


if __name__ == '__main__':
    main()
