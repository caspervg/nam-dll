"""Generates NAM_TunnelPortalStyleTramAvenue.dat: a two-tile Avenue portal
style with a tram track in the median (docs/tunnel-portal-styles.md).

    python -I tools/tram-avenue-portal-gen/generate.py [output.dat]

Inputs, written by build_model.py in Blender: model.json (the left half) and
atlas.png (its baked texture). The right half is the left half mirrored in z.
The DBPF, S3D, FSH and exemplar writers come from
tools/diagonal-portal-gen/generate.py.

Frame at rotation 0, as the Avenue portals in NAM_TunnelPortalStyleExamples.dat:
the mouth faces east and the tunnel runs west. Left is the north tile, Right
is the south tile. Cars and trams drive on the right.
"""

import importlib.util
import json
import os
import struct
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    'diagonal_portal_gen', os.path.join(HERE, '..', 'diagonal-portal-gen', 'generate.py'))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

# --- IDs -------------------------------------------------------------------

STYLE = 0x4A7E1000
LEFT = 0x4A7E1100
RIGHT = 0x4A7E1200
TEXTURE = 0x4A7E1A00

G_STYLES = 0x4A7B6E40
G_AVENUE_PIECES = 0xCB730FAC
NETWORK_AVENUE = 6
T_PNG = 0x856DDBAC
# Selector icons, made by tools/tunnel-style-icons/make_icons.py.
ICONS = os.path.join(HERE, '..', '..', 'resources', 'tunnel-portal-styles', 'icons')

# Top of the model at the hill side. build_model.py has the same value.
MOUTH_HEIGHT = 8.4

# Left half, in SC4PATHS coordinates (x east, y north): comment, type, class,
# entry side, exit side, points. Sides: 0 west, 2 east. The tram track is 2 m
# from the median edge, as in NAM piece 0x58400000.
LEFT_PATHS = [
    ('Car_b', 1, 2, 2, 0, [(8.0, 3.2), (0.0, 3.2), (-8.0, 3.2)]),
    ('Car_a', 1, 1, 2, 0, [(8.0, -1.2), (0.0, -1.2), (-8.0, -1.2)]),
    ('Eltrain', 6, 0, 2, 0, [(8.0, -6.0), (-8.0, -6.0)]),
    ('RailUDI', 3, 0, 2, 0, [(8.0, -6.0), (-8.0, -6.0)]),
]


def mirrored_paths(paths):
    """The right half carries the traffic that comes out of the tunnel."""
    return [(name, kind, cls, exit_, entry, [(0.0 - x, 0.0 - y) for x, y in points])
            for name, kind, cls, entry, exit_, points in paths]


def sc4paths(paths):
    lines = ['SC4PATHS', '1.2', str(len(paths)), '0', '1']
    for name, kind, cls, entry, exit_, points in paths:
        lines += ['-- %s_%d_%d' % (name, entry, exit_), str(kind), str(cls), str(entry), str(exit_), '0',
                  str(len(points))]
        # A point is (x, y) on the ground, or (x, y, height).
        lines += ['%s,%s,%s' % (float(p[0]), float(p[1]), float(p[2] if len(p) > 2 else 0.0)) for p in points]
    return ('\r\n'.join(lines) + '\r\n').encode('ascii')


def load_mesh(mirror, rotation):
    """One model of the RKT1 family. The game does not turn these models, so
    each view rotation has its own, turned a quarter turn per step."""
    with open(os.path.join(HERE, 'model.json')) as f:
        model = json.load(f)
    mesh = base.Mesh(TEXTURE)
    for x, y, z, u, v in model['vertices']:
        if mirror:
            z = -z
        for _ in range(rotation):
            x, z = -z, x
        # model.json is (x, up, south, u, v). Mesh wants (east, north, up, u, v).
        mesh.vertices.append((x, 0.0 - z, y, u, v))
    mesh.indices = model['indices']
    return mesh


def portal_exemplar(name, instance, model=None, heights=(0.0, MOUTH_HEIGHT), exemplar_type=0x0B):
    """As the native Avenue portal exemplar. A single RKT0 model did not draw in game.
    A Road portal needs Exemplar Type 6 (docs/tunnel-portal-styles.md, FLUP styles)."""
    props = [
        base.prop_uint32(0x00000010, [exemplar_type]),
        base.prop_string(0x00000020, name),
        base.prop_uint32(0x27812821, [base.T_S3D, base.G_MODELS, model or instance]),   # ResourceKeyType1
        base.prop_float_multi(0x4835C6A5, [-8.0, 8.0, -8.0, 8.0, *heights]),  # BoundingBox
        base.prop_uint32(0x6A845768, [1]),                                    # ModelIsPrelit
    ]
    return b'EQZB1###' + struct.pack('<IIII', 0, 0, 0, len(props)) + b''.join(props)


def style_exemplar(name='Tram in Avenue', halves=(LEFT, RIGHT), mouth_height=MOUTH_HEIGHT, approaches=None,
                   network=NETWORK_AVENUE, icon=None):
    """halves: one portal exemplar per portal tile. approaches: the approach
    pieces of each portal tile, nearest to the portal first."""
    props = [
        base.prop_string(0x00000020, name),
        base.prop_uint32(0x4A7B6E41, [2]),                # Schema Version
        base.prop_uint32(0x4A7B6E42, [network]),
        base.prop_uint32(0x4A7B6E43, [len(halves)]),      # Portal Tile Count
        base.prop_uint32(0x4A7B6E44, [halves[0]]),
    ]
    if len(halves) == 2:
        props.append(base.prop_uint32(0x4A7B6E45, [halves[1]]))
    props.append(struct.pack('<IHHBf', 0x4A7B6E48, 0x0900, 0x0000, 0, mouth_height))
    if approaches:
        props.append(base.prop_uint32(0x4A7B6E4A, list(approaches[0])))   # Approach Exemplars
        if len(halves) == 2:
            props.append(base.prop_uint32(0x4A7B6E4B, list(approaches[1])))   # Approach Exemplars 1
    if icon:
        props.append(base.prop_uint32(0x4A7B6E46, [G_STYLES]))     # Icon Group
        props.append(base.prop_uint32(0x4A7B6E47, [icon]))         # Icon Instance
    return b'EQZB1###' + struct.pack('<IIII', 0, 0, 0, len(props)) + b''.join(props)


def icon_entry(style, key):
    """The selector icon icons/<key>.png at T_PNG-G_STYLES-<style>."""
    with open(os.path.join(ICONS, key + '.png'), 'rb') as f:
        return (T_PNG, G_STYLES, style), f.read()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        HERE, '..', '..', 'resources', 'tunnel-portal-styles', 'NAM_TunnelPortalStyleTramAvenue.dat')

    entries = [((base.T_EXEMPLAR, G_STYLES, STYLE), style_exemplar(icon=STYLE)), icon_entry(STYLE, 'tram-avenue')]
    halves = [
        (LEFT, 'Tram in Avenue Tunnel Portal Left', False, LEFT_PATHS),
        (RIGHT, 'Tram in Avenue Tunnel Portal Right', True, mirrored_paths(LEFT_PATHS)),
    ]
    for instance, name, mirror, paths in halves:
        entries.append(((base.T_EXEMPLAR, G_AVENUE_PIECES, instance), portal_exemplar(name, instance)))
        for rotation in range(4):
            model = base.s3d([load_mesh(mirror, rotation)], 'tramaveportal%X' % (instance >> 8 & 0xF))
            for zoom in range(5):
                entries.append(((base.T_S3D, base.G_MODELS, instance + zoom * 0x100 + rotation * 0x10), model))
        entries.append(((base.T_PATH, base.G_PATHS_3D, instance), sc4paths(paths)))
    atlas = Image.open(os.path.join(HERE, 'atlas.png'))
    entries.append(((base.T_FSH, base.G_TEXTURES, TEXTURE), base.fsh(atlas)))

    with open(out, 'wb') as f:
        f.write(base.dbpf(entries))
    print('wrote %s (%d entries)' % (os.path.normpath(out), len(entries)))


if __name__ == '__main__':
    main()
