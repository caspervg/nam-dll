"""Generates NAM_TunnelPortalStyleFlup.dat: tunnel portal styles made from the
NAM FLUP pieces (docs/tunnel-portal-styles.md, "FLUP styles").

    python -I tools/flup-style-gen/generate.py [output.dat]

The styles use the NAM models, T21 props and most paths. The DAT holds the
style exemplars and the copies that the styles need:

- a portal copy per style with Exemplar Type 6, as the native portals,
- for One-Way Road, copies of the portal and its approach pieces with paths in
  both directions, and a copy of the T21 that places the ramp prop.

The exemplar and DBPF writers come from the tram generators
(tools/tram-avenue-portal-gen).
"""

import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    'tram_ramp_gen', os.path.join(HERE, '..', 'tram-avenue-portal-gen', 'generate_ramp.py'))
ramp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ramp)
base = ramp.base

G_STYLES = 0x4A7B6E40
G_T21 = 0x89AC5643
G_PIECES = {0: 0x2821ED93, 3: 0xA92A02EA, 10: 0xCBE084CB, 11: 0x6BE08658}   # Road, Street, One-Way Road, Dirt Road
NETWORK_ROAD, NETWORK_STREET, NETWORK_ONE_WAY_ROAD, NETWORK_DIRT_ROAD = 0, 3, 10, 11


def portal_exemplar(name, models):
    """A NAM FLUP piece as a tunnel portal: Exemplar Type 6 and a BoundingBox,
    as the native Road portal 0x0AD00000. models: the RKT3 instances."""
    return ramp.exemplar([
        base.prop_uint32(0x00000010, [0x00000006]),
        base.prop_string(0x00000020, name),
        base.prop_uint32(0x27812823, [base.T_S3D, base.G_MODELS] + [models + z for z in range(5)]),  # RKT3
        base.prop_float_multi(0x4835C6A5, [-8.0, 8.0, -8.0, 8.0, -8.0, 8.0]),
    ])


def piece_exemplar(name, models):
    """As the NAM FLUP approach pieces: Exemplar Type 0x0B."""
    return ramp.exemplar([
        base.prop_uint32(0x00000010, [0x0000000B]),
        base.prop_string(0x00000020, name),
        base.prop_uint32(0x27812823, [base.T_S3D, base.G_MODELS] + [models + z for z in range(5)]),  # RKT3
    ])


def t21_exemplar(name, piece, lot_object):
    """As NAM T21 89AC5643-53E71010, keyed on another piece."""
    return ramp.exemplar([
        base.prop_uint32(0x00000010, [0x00000021]),
        base.prop_string(0x00000020, name),
        base.prop_uint32(0x00000021, [piece]),
        ramp.prop_uint8(0x49D55951, [15, 15, 15, 15]),           # NetworkPlacementPattern
        ramp.prop_uint8(0x88EDC789, [2]),                         # LotConfigPropertyVersion
        ramp.prop_uint8(0x88EDC793, list(range(16))),             # LotConfigPropertyZoneTypes
        ramp.prop_uint8(0x88EDC795, [0, 1, 2, 3]),                # LotConfigPropertyWealthTypes
        base.prop_uint32(0x88EDC900, lot_object),
        ramp.prop_float(0xAA120972, 0.0),                         # NetworkLotConfigPropertyMaxSlopeAllowed
        ramp.prop_float(0xAA120973, 15.0),                        # NetworkLotConfigPropertyMinSlopeAllowed
        base.prop_uint32(0xC9A5A1BE, [piece]),                    # NetworkPieceID
        ramp.prop_uint8(0xCA81B8D4, [4]),                         # Pattern Size
        ramp.prop_uint8(0xCC3E4755, [0]),                         # FlipsAllowed
        ramp.prop_uint8(0xEC3BD470, [15]),                        # RotationsAllowed
    ])


def style_exemplar(name, network, portal, mouth_height, rotation_offset=None, approaches=None, icon=None):
    props = [
        base.prop_string(0x00000020, name),
        base.prop_uint32(0x4A7B6E41, [2]),                # Schema Version
        base.prop_uint32(0x4A7B6E42, [network]),
        base.prop_uint32(0x4A7B6E43, [1]),                # Portal Tile Count
        base.prop_uint32(0x4A7B6E44, [portal]),
        ramp.prop_float(0x4A7B6E48, mouth_height),
    ]
    if rotation_offset is not None:
        props.append(base.prop_uint32(0x4A7B6E49, [rotation_offset]))
    if approaches:
        props.append(base.prop_uint32(0x4A7B6E4A, list(approaches)))
    if icon:
        props.append(base.prop_uint32(0x4A7B6E46, [G_STYLES]))     # Icon Group
        props.append(base.prop_uint32(0x4A7B6E47, [icon]))         # Icon Instance
    return ramp.exemplar(props)


def sc4paths(paths):
    """SC4PATHS 1.1, as the NAM FLUP paths. A path: comment, class, entry
    side, exit side, points (x, y, z). Sides: 1 north, 3 south."""
    lines = ['SC4PATHS', '1.1', str(len(paths)), '0', '1']
    for name, cls, entry, exit_, points in paths:
        lines += ['-- %s_%d_%d' % (name, entry, exit_), '1', str(cls), str(entry), str(exit_), str(len(points))]
        lines += ['%s,%s,%s' % (float(x), float(y), float(z)) for x, y, z in points]
    return ('\r\n'.join(lines) + '\r\n').encode('ascii')


def both_ways(x, points):
    """One-Way Road lanes at x and -x, points (y, z), for both ends of a
    tunnel. The NAM pieces carry
    traffic into the tunnel only (3 to 1). The way back mirrors the lanes, so
    class 1 stays the right-hand lane. The OWR tiles next to the portal decide
    which way is used, as for the native portal 0x0C950000."""
    back = list(reversed(points))
    return [
        ('Car_a', 1, 3, 1, [(x, py, pz) for py, pz in points]),
        ('Car_b', 2, 3, 1, [(-x, py, pz) for py, pz in points]),
        ('Car_a', 1, 1, 3, [(-x, py, pz) for py, pz in back]),
        ('Car_b', 2, 1, 3, [(x, py, pz) for py, pz in back]),
    ]


def two_way(points):
    """Road lanes, as the NAM FLUP Road and URHW paths: 3 to 1 at x 2.5."""
    back = [(-px, py, pz) for px, py, pz in reversed(points)]
    return [('Car', 0, 3, 1, points), ('Car', 0, 1, 3, back)]


# --- Styles ----------------------------------------------------------------

ROAD_STYLE, STREET_STYLE, OWR_STYLE, RHW_STYLE = 0x4A7B7021, 0x4A7B7020, 0x4A7B7022, 0x4A7B7023
ROAD_PORTAL = 0x4A7B7030
OWR_PORTAL, OWR_APPROACH_1, OWR_APPROACH_2 = 0x4A7B7031, 0x4A7B7032, 0x4A7B7033
RHW_PORTAL = 0x4A7B7034
STREET_PORTAL = 0x53E63900     # the NAM instance, in the Street group

# The lot object of NAM T21 89AC5643-53E71010: the OWR ramp prop 0x69E3B59C,
# 8 m east and 8 m south of the tile corner.
OWR_RAMP_PROP = [0x1, 0x0, 0x0, 0x00080000, 0x0, 0x00080000, 0x0, 0x0, 0x00100000, 0x00400000, 0x0,
                 0x00CFC6B2, 0x69E3B59C]


def entries():
    out = []

    def add(t, g, i, payload):
        out.append(((t, g, i), payload))

    # FLUP Road Ramp: NAM RUL0 0x5620, tiles 0x53E70000 (portal), 0x53E70010, 0x53E70020.
    add(base.T_EXEMPLAR, G_PIECES[NETWORK_ROAD], ROAD_PORTAL,
        portal_exemplar('NAM FLUP Road Ramp Portal', 0x53E70000))
    add(base.T_PATH, base.G_PATHS_3D, ROAD_PORTAL,
        sc4paths(two_way([(2.5, -8.0, -7.0), (2.5, 6.0, -10.0), (2.5, 8.0, -10.0)])))
    add(base.T_EXEMPLAR, G_STYLES, ROAD_STYLE,
        style_exemplar('FLUP Road Ramp', NETWORK_ROAD, ROAD_PORTAL, 0.0, approaches=(0x53E70010, 0x53E70020),
                       icon=ROAD_STYLE))
    out.append(ramp.tram.icon_entry(ROAD_STYLE, 'flup-road-ramp'))

    # FLUP Street Hillside Portal: NAM RUL0 0x7A07, tile 0x53E63900. The copy in
    # the Street group keeps the instance, so the NAM path and T21 apply.
    add(base.T_EXEMPLAR, G_PIECES[NETWORK_STREET], STREET_PORTAL, ramp.exemplar([
        base.prop_uint32(0x00000010, [0x00000006]),
        base.prop_string(0x00000020, 'RoadUroad_DualNetworking Tunnel Ramp'),
        base.prop_uint32(0x27812823, [base.T_S3D, base.G_MODELS] + [0x53E63900 + z for z in range(5)]),
        base.prop_float_multi(0x4835C6A5, [-8.0, 8.0, -8.0, 8.0, -8.0, 8.0]),
    ]))
    add(base.T_EXEMPLAR, G_STYLES, STREET_STYLE,
        style_exemplar('FLUP Street Hillside Portal', NETWORK_STREET, STREET_PORTAL, 7.5, rotation_offset=2,
                       icon=STREET_STYLE))
    out.append(ramp.tram.icon_entry(STREET_STYLE, 'flup-street-portal'))

    # FLUP One-Way Road Ramp: NAM RUL0 0x5621, tiles 0x53E71000, 0x53E71010, 0x53E71020.
    owr = G_PIECES[NETWORK_ONE_WAY_ROAD]
    add(base.T_EXEMPLAR, owr, OWR_PORTAL, portal_exemplar('NAM FLUP One-Way Road Ramp Portal', 0x53E71000))
    add(base.T_PATH, base.G_PATHS_3D, OWR_PORTAL,
        sc4paths(both_ways(2.5, [(-8.0, -7.0), (6.0, -10.0), (8.0, -10.0)])))
    add(base.T_EXEMPLAR, owr, OWR_APPROACH_1, piece_exemplar('NAM FLUP One-Way Road Ramp 1', 0x53E71000))
    add(base.T_PATH, base.G_PATHS_3D, OWR_APPROACH_1,
        sc4paths(both_ways(2.5, [(-8.0, -3.0), (8.0, -7.0)])))
    add(base.T_EXEMPLAR, owr, OWR_APPROACH_2, piece_exemplar('NAM FLUP One-Way Road Ramp 2', 0x53E71000))
    add(base.T_PATH, base.G_PATHS_3D, OWR_APPROACH_2,
        sc4paths(both_ways(2.5, [(-8.0, 0.0), (-6.0, 0.0), (8.0, -3.0)])))
    add(base.T_EXEMPLAR, G_T21, OWR_APPROACH_1,
        t21_exemplar('NAM FLUP One-Way Road Ramp', OWR_APPROACH_1, OWR_RAMP_PROP))
    add(base.T_EXEMPLAR, G_STYLES, OWR_STYLE,
        style_exemplar('FLUP One-Way Road Ramp', NETWORK_ONE_WAY_ROAD, OWR_PORTAL, 0.0,
                       approaches=(OWR_APPROACH_1, OWR_APPROACH_2), icon=OWR_STYLE))
    out.append(ramp.tram.icon_entry(OWR_STYLE, 'flup-owr-ramp'))

    # FLUP RHW Ramp: NAM RUL0 0x5600 (URHW), tiles 0x53E63700 (portal),
    # 0x53E63710, 0x53E63720, 0x53E63730. RHW-2 is a two-way Dirt Road, so the
    # NAM approach pieces and their T21 apply as they are.
    add(base.T_EXEMPLAR, G_PIECES[NETWORK_DIRT_ROAD], RHW_PORTAL,
        portal_exemplar('NAM FLUP RHW Ramp Portal', 0x53E63700))
    add(base.T_PATH, base.G_PATHS_3D, RHW_PORTAL, sc4paths(two_way([(2.5, -8.0, -8.125), (2.5, 8.0, -10.0)])))
    add(base.T_EXEMPLAR, G_STYLES, RHW_STYLE,
        style_exemplar('FLUP RHW Ramp', NETWORK_DIRT_ROAD, RHW_PORTAL, 0.0,
                       approaches=(0x53E63710, 0x53E63720, 0x53E63730), icon=RHW_STYLE))
    out.append(ramp.tram.icon_entry(RHW_STYLE, 'flup-rhw-ramp'))
    return out


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        HERE, '..', '..', 'resources', 'tunnel-portal-styles', 'NAM_TunnelPortalStyleFlup.dat')
    content = entries()
    with open(path, 'wb') as f:
        f.write(base.dbpf(content))
    print('wrote %s (%d entries)' % (os.path.normpath(path), len(content)))


if __name__ == '__main__':
    main()
