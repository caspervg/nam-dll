"""Generates NAM_DiagonalTunnelPortals.dat: the Road portal pieces used by
draggable diagonal tunnels (src/tunnelportal/DiagonalTunnels.cpp).

    python -I tools/diagonal-portal-gen/generate.py [output.dat] [--preview DIR]

Self-contained: writes the DBPF, S3D, FSH, SC4PATHS and exemplar formats
directly, uncompressed. Only Pillow is required, for the procedural textures.

Two pieces, both authored at rotation 0 with the tunnel mouth to the north:

    Left  0x4A7D1000  surface road enters from the west   (mouth N, road W)
    Right 0x4A7D2000  surface road enters from the east   (mouth N, road E)

DiagonalTunnels inserts them with rotation == mouth direction, so e.g. a Left
piece at rotation 2 has its mouth south and its road entering from the east.

Each piece is one RKT0 model (rotated by the renderer, like NAM's RKT0 network
pieces) made of:
  - a full-tile deck textured with the Maxis diagonal Road texture 0x00000A04,
    rotated so its road band cuts the corner between the surface and mouth
    edges. The texture's alpha leaves the rest of the tile to the terrain.
  - a concrete facade with an opening across that road band, standing on the
    tile diagonal that separates the approach half from the tunnel half.
  - a box behind the facade, earth-topped, and a dark tunnel interior.

Paths are the Maxis diagonal Road car lanes (from SC4Path 0x00000A00), rotated
into the piece frame, in the 3D tunnel path group like the native portal.

Coordinates below are "plan" coordinates: x east, y north, h up, tile centred
on the origin, 16 m tiles. S3D uses (X, Y, Z) = (x, h, -y); SC4PATHS uses
(x, y, h). Both match the native Road tunnel portal 0x0AD00000.
"""

import io
import math
import os
import struct
import subprocess
import sys

from PIL import Image, ImageDraw

# DXT3 encoder, the same ImageMagick as BAT4Blender in build_ramp.py.
MAGICK = r'D:\Applications\ImageMagick-7.1.2-Q16-HDRI\magick.exe'

# --- IDs -------------------------------------------------------------------

LEFT = 0x4A7D1000
RIGHT = 0x4A7D2000
TEX_CONCRETE = 0x4A7D1A00
TEX_INTERIOR = 0x4A7D1A01
TEX_EARTH = 0x4A7D1A02
TEX_ROAD_DIAGONAL = 0x00000A04   # Maxis Road diagonal, zoom 5, SimCity_5.dat

T_EXEMPLAR = 0x6534284A
T_S3D = 0x5AD0E817
T_FSH = 0x7AB50E44
T_PATH = 0x296678F7
G_ROAD_PIECES = 0x2821ED93
G_MODELS = 0xBADB57F1
G_TEXTURES = 0x1ABE787D
G_PATHS_3D = 0xA966883F

# --- Geometry parameters (metres) ------------------------------------------

MOUTH_CENTER = (-4.0, 4.0)      # road centreline meets the NW-SE tile diagonal
INTO_TUNNEL = (1 / math.sqrt(2), 1 / math.sqrt(2))     # d, toward NE
ALONG_FACADE = (1 / math.sqrt(2), -1 / math.sqrt(2))   # n, toward SE
OPENING_HALF_WIDTH = 5.4        # road band is about +/-5 m (texture alpha)
FACADE_HALF_WIDTH = 7.4
OPENING_HEIGHT = 5.6
FACADE_HEIGHT = 9.5
BOX_DEPTH = 7.0
INTERIOR_DEPTH = 6.4
DARK_FLOOR_FROM = 2.5
DECK_HEIGHT = 0.05

# Maxis diagonal Road car lanes for the W/N corner (SC4Path 0x00000A00, which
# is the E/S corner, rotated 180 degrees): (entry, exit, points).
LEFT_CAR_PATHS = [
    (0, 1, [(-8.0, -3.2), (3.2, 8.0)]),   # west -> north, into the tunnel
    (1, 0, [(-3.2, 8.0), (-8.0, 3.2)]),   # north -> west, out of the tunnel
]


def plan_point(s, t, h):
    """Point at s along the facade, t into the tunnel, height h."""
    mx, my = MOUTH_CENTER
    return (mx + s * ALONG_FACADE[0] + t * INTO_TUNNEL[0],
            my + s * ALONG_FACADE[1] + t * INTO_TUNNEL[1],
            h)


# --- Mesh building -----------------------------------------------------------

class Mesh:
    def __init__(self, texture, alpha_test=False):
        self.texture = texture
        self.alpha_test = alpha_test
        self.vertices = []   # (x, y, h, u, v) in plan coordinates
        self.indices = []

    def quad(self, corners, uvs):
        base = len(self.vertices)
        for (x, y, h), (u, v) in zip(corners, uvs):
            self.vertices.append((x, y, h, u, v))
        self.indices += [base, base + 1, base + 2, base, base + 2, base + 3]

    def wall(self, s0, t0, s1, t1, h0, h1, tile=4.0):
        """Vertical quad from (s0,t0) to (s1,t1), h0..h1, world-scaled UVs."""
        length = math.hypot(s1 - s0, t1 - t0)
        corners = [plan_point(s0, t0, h0), plan_point(s1, t1, h0),
                   plan_point(s1, t1, h1), plan_point(s0, t0, h1)]
        uvs = [(0, h0 / tile), (length / tile, h0 / tile),
               (length / tile, h1 / tile), (0, h1 / tile)]
        self.quad(corners, uvs)

    def flat(self, s0, s1, t0, t1, h, tile=4.0):
        corners = [plan_point(s0, t0, h), plan_point(s1, t0, h),
                   plan_point(s1, t1, h), plan_point(s0, t1, h)]
        uvs = [(s0 / tile, t0 / tile), (s1 / tile, t0 / tile),
               (s1 / tile, t1 / tile), (s0 / tile, t1 / tile)]
        self.quad(corners, uvs)


def build_left_meshes():
    deck = Mesh(TEX_ROAD_DIAGONAL, alpha_test=True)
    # The Maxis texture has its band in the SE corner (image right = east,
    # image top = north). Rotate it 180 degrees onto the NW corner.
    tile = [(-8, -8), (8, -8), (8, 8), (-8, 8)]
    deck.quad([(x, y, DECK_HEIGHT) for x, y in tile],
              [((8 - x) / 16, (y + 8) / 16) for x, y in tile])

    concrete = Mesh(TEX_CONCRETE)
    W, O = FACADE_HALF_WIDTH, OPENING_HALF_WIDTH
    H, HO = FACADE_HEIGHT, OPENING_HEIGHT
    concrete.wall(-W, 0, -O, 0, 0, H)          # left pillar
    concrete.wall(O, 0, W, 0, 0, H)            # right pillar
    concrete.wall(-O, 0, O, 0, HO, H)          # lintel
    concrete.wall(-W, 0, -W, BOX_DEPTH, 0, H)  # box sides
    concrete.wall(W, 0, W, BOX_DEPTH, 0, H)
    concrete.wall(-W, BOX_DEPTH, W, BOX_DEPTH, 0, H)  # box back

    earth = Mesh(TEX_EARTH)
    earth.flat(-W, W, 0, BOX_DEPTH, H)

    interior = Mesh(TEX_INTERIOR)
    T = INTERIOR_DEPTH
    interior.wall(-O, 0, -O, T, 0, HO)         # reveals
    interior.wall(O, 0, O, T, 0, HO)
    interior.flat(-O, O, 0, T, HO)             # ceiling
    interior.wall(-O, T, O, T, 0, HO)          # back plate
    interior.flat(-O, O, DARK_FLOOR_FROM, T, DECK_HEIGHT + 0.02)

    return [deck, concrete, earth, interior]


def mirrored(meshes):
    """Mirror x for the Right piece. Culling is off, so winding is moot."""
    out = []
    for mesh in meshes:
        m = Mesh(mesh.texture, mesh.alpha_test)
        m.vertices = [(-x, y, h, u if mesh.texture != TEX_ROAD_DIAGONAL else 1 - u, v)
                      for x, y, h, u, v in mesh.vertices]
        m.indices = list(mesh.indices)
        out.append(m)
    return out


def mirrored_paths(paths):
    """Mirror the Left lanes for the Right piece (road from the east).

    Mirroring x alone would put traffic on the left. Swapping which mirrored
    lane carries which direction keeps right-hand traffic: the mirrored
    out-of-tunnel lane, reversed, becomes the into-tunnel lane.
    """
    side = {0: 2, 2: 0, 1: 1, 3: 3}
    out = []
    for entry, exit_, points in paths:
        mirrored_points = [(-x, y) for x, y in points]
        out.append((side[exit_], side[entry], list(reversed(mirrored_points))))
    return out


# --- S3D -------------------------------------------------------------------

def chunk(tag, body):
    return tag + struct.pack('<I', len(body) + 8) + body


def s3d(meshes, name, flags=0xA3, blend=(1, 0), filters=(1, 1)):
    """blend is (source, destination). A BAT night model uses (8, 1),
    DestColor and One, with flags 0x23 (no depth writes). filters (0, 0) is
    Nearest, as BAT models use."""
    vert = struct.pack('<I', len(meshes))
    indx = struct.pack('<I', len(meshes))
    prim = struct.pack('<I', len(meshes))
    mats = struct.pack('<I', len(meshes))
    anim_groups = b''
    for i, mesh in enumerate(meshes):
        vert += struct.pack('<HHI', 0, len(mesh.vertices), 0x80004001)
        for x, y, h, u, v in mesh.vertices:
            vert += struct.pack('<5f', x, h, -y, u, v)
        indx += struct.pack('<HHH', 0, 2, len(mesh.indices))
        indx += struct.pack('<%dH' % len(mesh.indices), *mesh.indices)
        prim += struct.pack('<HIII', 1, 0, 0, len(mesh.indices))
        # Flags 0xA3: alpha test 0x01, depth test 0x02, texturing 0x20, depth
        # writes 0x80. No backface culling (0x08), so the closed shapes need no
        # winding discipline. Native portal uses 0xAB (with culling).
        mat_name = ('%08X_%s_%d' % (mesh.texture, name, i)).encode() + b'\0'
        mats += struct.pack('<IBBBBHIBB', flags, 4, 3, blend[0], blend[1], 0x7FFF, 0, 0, 1)
        # Wrap 3/3 (repeat) as the native portal; the walls tile their UVs.
        mats += struct.pack('<IBBBBHHB', mesh.texture, 3, 3, filters[0], filters[1], 0, 0, len(mat_name)) + mat_name
        group_name = ('%s_%d' % (name, i)).encode() + b'\0'
        anim_groups += struct.pack('<BB', len(group_name), 0) + group_name
        anim_groups += struct.pack('<HHHH', i, i, i, i)
    anim = struct.pack('<HHHIfH', 1, 30, 3, 0, 0.0, len(meshes)) + anim_groups
    body = (chunk(b'HEAD', struct.pack('<HH', 1, 5)) + chunk(b'VERT', vert) + chunk(b'INDX', indx)
            + chunk(b'PRIM', prim) + chunk(b'MATS', mats) + chunk(b'ANIM', anim)
            + chunk(b'PROP', struct.pack('<I', 0)) + chunk(b'REGP', struct.pack('<I', 0)))
    return b'3DMD' + struct.pack('<I', len(body) + 8) + body


# --- SC4PATHS --------------------------------------------------------------

def sc4paths(paths):
    lines = ['SC4PATHS', '1.1', str(len(paths)), '0', '1']
    for entry, exit_, points in paths:
        lines += ['-- car_%d_%d' % (entry, exit_), '1', '0', str(entry), str(exit_)]
        # Densify straight lanes a little; MakeTunnelPaths appends the peer's
        # mouth point to the last one.
        (x0, y0), (x1, y1) = points[0], points[-1]
        steps = 4
        lines.append(str(steps + 1))
        for k in range(steps + 1):
            f = k / steps
            lines.append('%g,%g,0.0' % (round(x0 + (x1 - x0) * f, 4), round(y0 + (y1 - y0) * f, 4)))
    return ('\r\n'.join(lines) + '\r\n').encode('ascii')


# --- Exemplar --------------------------------------------------------------

def prop_uint32(pid, values):
    if len(values) == 1:
        return struct.pack('<IHHBI', pid, 0x0300, 0x0000, 0, values[0])
    return struct.pack('<IHHBI', pid, 0x0300, 0x0080, 0, len(values)) + struct.pack('<%dI' % len(values), *values)


def prop_float_multi(pid, values):
    return struct.pack('<IHHBI', pid, 0x0900, 0x0080, 0, len(values)) + struct.pack('<%df' % len(values), *values)


def prop_string(pid, text):
    data = text.encode('ascii')
    return struct.pack('<IHHBI', pid, 0x0C00, 0x0080, 0, len(data)) + data


def exemplar(name, instance):
    props = [
        prop_uint32(0x00000010, [0x00000006]),                  # Exemplar Type, as native 0x0AD00000
        prop_string(0x00000020, name),
        prop_uint32(0x27812820, [T_S3D, G_MODELS, instance]),   # ResourceKeyType0
        prop_float_multi(0x4835C6A5, [-12.0, 12.0, -12.0, 12.0, -12.0, 12.0]),  # BoundingBox
        prop_uint32(0xAA1DD397, [0x4A890EE1]),                   # SFX:Query Sound, as native
    ]
    return b'EQZB1###' + struct.pack('<IIII', 0, 0, 0, len(props)) + b''.join(props)


# --- FSH -------------------------------------------------------------------

def dxt3_blocks(image):
    """DXT3 blocks of an RGBA image: explicit 4-bit alpha, and the colour
    blocks of ImageMagick's DXT5 writer with cluster fit. ImageMagick writes no
    DXT3. Pillow's encoder broke thin railing bars and LED dots into blotches."""
    w, h = image.size
    assert w % 4 == 0 and h % 4 == 0, image.size
    png = io.BytesIO()
    image.save(png, 'PNG')
    dds = subprocess.run([MAGICK, 'png:-', '-define', 'dds:compression=dxt5', '-define', 'dds:cluster-fit=true',
                          '-define', 'dds:weight-by-alpha=true', '-define', 'dds:mipmaps=0', 'dds:-'],
                         input=png.getvalue(), capture_output=True, check=True).stdout
    assert dds[:4] == b'DDS ' and dds[84:88] == b'DXT5' and len(dds) == 128 + w * h, (len(dds), w, h)
    alpha = image.getchannel('A').tobytes()
    out = bytearray()
    block = 128   # the blocks after the DDS header, in row order
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            a = [(alpha[(y + j) * w + x + i] + 8) // 17 for j in range(4) for i in range(4)]
            out += bytes(a[n] | a[n + 1] << 4 for n in range(0, 16, 2))
            out += dds[block + 8:block + 16]
            block += 16
    return bytes(out)


def fsh(image, dxt3=False):
    """One bitmap, no mipmaps, directory G264: 32-bit A8R8G8B8 (record 0x7D),
    or DXT3 (record 0x61) as the NAM's BAT textures."""
    image = image.convert('RGBA')
    w, h = image.size
    if dxt3:
        pixels = dxt3_blocks(image)
    else:
        pixels = image.tobytes('raw', 'BGRA')
    # Block size 0 (no attachments), as nam-mbcw-extension's proven writer.
    record = struct.pack('<I', 0x61 if dxt3 else 0x7D)
    record += struct.pack('<HHHHHH', w, h, 0, 0, 0, 0) + pixels
    header_size = 16 + 8
    body = struct.pack('<4sI', b'0000', header_size) + record
    return b'SHPI' + struct.pack('<II4s', 16 + len(body), 1, b'G264') + body


def noise_texture(size, base, spread, seed, lines=None):
    import random
    rng = random.Random(seed)
    image = Image.new('RGBA', (size, size))
    px = image.load()
    for y in range(size):
        for x in range(size):
            n = rng.randint(-spread, spread)
            px[x, y] = tuple(max(0, min(255, c + n)) for c in base) + (255,)
    if lines:
        draw = ImageDraw.Draw(image)
        for y in lines:
            draw.line([(0, y), (size, y)], fill=tuple(c - 30 for c in base) + (255,))
    return image


def textures():
    concrete = noise_texture(64, (168, 164, 156), 10, 1, lines=[0, 21, 42, 63])
    draw = ImageDraw.Draw(concrete)
    for x in (0, 32):
        draw.line([(x, 0), (x, 21)], fill=(140, 136, 128, 255))
        draw.line([(x + 16, 21), (x + 16, 42)], fill=(140, 136, 128, 255))
        draw.line([(x, 42), (x, 63)], fill=(140, 136, 128, 255))
    interior = noise_texture(16, (22, 22, 24), 4, 2)
    earth = noise_texture(64, (92, 104, 60), 14, 3)
    return {TEX_CONCRETE: concrete, TEX_INTERIOR: interior, TEX_EARTH: earth}


# --- DBPF ------------------------------------------------------------------

def dbpf(entries):
    """DBPF 1.0, index 7.0, uncompressed (no compression directory)."""
    data = b''
    index = b''
    offset = 96
    for (t, g, i), payload in entries:
        index += struct.pack('<IIIII', t, g, i, offset + len(data), len(payload))
        data += payload
    index_offset = 96 + len(data)
    header = b'DBPF' + struct.pack('<II', 1, 0) + b'\0' * 12
    header += struct.pack('<IIIIIIIIII', 0, 0, 7, len(entries), index_offset, len(index), 0, 0, 0, 0)
    header += b'\0' * (96 - len(header))
    return header + data + index


def main():
    args = sys.argv[1:]
    preview_dir = None
    if '--preview' in args:
        i = args.index('--preview')
        preview_dir = args[i + 1]
        del args[i:i + 2]
    here = os.path.dirname(os.path.abspath(__file__))
    out = args[0] if args else os.path.join(
        here, '..', '..', 'resources', 'tunnel-portal-styles', 'NAM_DiagonalTunnelPortals.dat')

    left = build_left_meshes()
    pieces = [
        (LEFT, 'NAM Diagonal Road Tunnel Portal L', left, LEFT_CAR_PATHS),
        (RIGHT, 'NAM Diagonal Road Tunnel Portal R', mirrored(left), mirrored_paths(LEFT_CAR_PATHS)),
    ]

    entries = []
    for instance, name, meshes, paths in pieces:
        entries.append(((T_EXEMPLAR, G_ROAD_PIECES, instance), exemplar(name, instance)))
        entries.append(((T_S3D, G_MODELS, instance), s3d(meshes, 'diagportal%X' % (instance >> 12 & 0xF))))
        entries.append(((T_PATH, G_PATHS_3D, instance), sc4paths(paths)))
    for instance, image in textures().items():
        entries.append(((T_FSH, G_TEXTURES, instance), fsh(image)))
        if preview_dir:
            image.save(os.path.join(preview_dir, 'tex_%08X.png' % instance))

    with open(out, 'wb') as f:
        f.write(dbpf(entries))
    print('wrote %s (%d entries)' % (os.path.normpath(out), len(entries)))

    if preview_dir:
        for instance, name, meshes, paths in pieces:
            render_plan(meshes, paths, os.path.join(preview_dir, 'plan_%08X.png' % instance))


def render_plan(meshes, paths, filename, scale=24):
    """Top-down sanity render: tile, mesh outlines by material, car lanes."""
    size = 32 * scale
    image = Image.new('RGB', (size, size), (235, 235, 230))
    draw = ImageDraw.Draw(image)

    def to_px(x, y):
        return (size / 2 + x * scale, size / 2 - y * scale)

    draw.rectangle([to_px(-8, 8), to_px(8, -8)], outline=(0, 0, 0), width=2)
    colors = {TEX_ROAD_DIAGONAL: (150, 150, 150), TEX_CONCRETE: (200, 80, 60),
              TEX_EARTH: (60, 140, 60), TEX_INTERIOR: (40, 40, 160)}
    for mesh in meshes:
        for k in range(0, len(mesh.indices), 3):
            tri = [to_px(*mesh.vertices[mesh.indices[k + j]][:2]) for j in range(3)]
            draw.polygon(tri, outline=colors[mesh.texture])
    for entry, exit_, points in paths:
        draw.line([to_px(*p) for p in points], fill=(230, 160, 0), width=3)
        draw.ellipse([to_px(*points[-1])[0] - 5, to_px(*points[-1])[1] - 5,
                      to_px(*points[-1])[0] + 5, to_px(*points[-1])[1] + 5], fill=(230, 160, 0))
        draw.text(to_px(*points[0]), '%d->%d' % (entry, exit_), fill=(0, 0, 0))
    draw.text((8, 8), 'N up, E right; dot = lane end', fill=(0, 0, 0))
    image.save(filename)


if __name__ == '__main__':
    main()
