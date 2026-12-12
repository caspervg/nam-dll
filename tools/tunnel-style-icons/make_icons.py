"""Makes the selector icons of the tunnel portal styles
(resources/tunnel-portal-styles/icons/<key>.png).

    python -I tools/tunnel-style-icons/make_icons.py [key ...]

An icon has four 89 x 58 frames, as the native bridge buttons
(856DDBAC-6A386D26-*, SimCity_1.dat): disabled (grey), normal, pressed (the
picture 1 px lower and to the right) and highlighted. The button chrome (the
border, the rounded corners and the shadow) comes from those bridge buttons,
so the game install must be present: SC4_INSTALL, or the default path below.

The picture is a render of the style's models with the game camera, in
renders/<key>.png (git ignores the folder). STYLES gives the render for each
key: make it with the dbpf MCP render_s3d_png (zoom 5, transparent
background), then run this script. A style shows no caption when it has an
icon, so the icon carries the name.
"""

import io
import os
import struct
import sys

import importlib.util

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    'diagonal_portal_gen', os.path.join(HERE, '..', 'diagonal-portal-gen', 'generate.py'))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
OUT = os.path.join(HERE, '..', '..', 'resources', 'tunnel-portal-styles', 'icons')
SC4_INSTALL = os.environ.get('SC4_INSTALL', r'C:/Program Files (x86)/SimCity 4 Deluxe Edition')
FONTS = [r'C:/Windows/Fonts/tahomabd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
FRAME_W, FRAME_H = 89, 58
PICTURE_W, PICTURE_H = 84, 52
GROUND = (104, 110, 76)     # behind the model: a grass tone
GAMMA = 0.8                 # lifts the dark trench of a ramp, which reads as black at this size

# key: label, render (package, TGI, variants, view rotation), crop. The crop is
# the part of the model's bounding box that the picture shows, as fractions
# (left, top, right). The height follows from the aspect of the picture. A
# negative top shows ground above the model.
NAM_FLUP = r'C:/Users/caspe/Documents/SimCity 4/Plugins/800-nam/2 Network Features/Subway and FLUPs/' \
           r'NetworkAddonMod_FlexibleUnderpasses_SubwayDraggable.dat'
NAM_FLUP_PROPS = r'C:/Users/caspe/Documents/SimCity 4/Plugins/800-nam/2 Network Features/Subway and FLUPs/' \
                 r'NetworkAddonMod_FLUPs_Props.dat'
RES = os.path.join(HERE, '..', '..', 'resources', 'tunnel-portal-styles')
EXAMPLES = os.path.join(RES, 'NAM_TunnelPortalStyleExamples.dat')
RIVIT_EXTRA = os.path.join(RES, 'NAM_TunnelPortalStyleRivitExtra.dat')
BAND_H = 12                 # the dark band with the name
MOUTH = (0.3, -0.06, 1.0)   # a ramp prop: the far end, where the mouth is
FIT = 'fit'                 # a hillside portal: the whole model
# A one-tile portal shows its mouth at view rotation 0. A two-tile portal
# (Avenue, Highway, Ground Highway frame) shows it at rotation 1, with the
# second tile 16 m south (offset [0, 0, 16]).
STYLES = {
    'maxis-road': ('MAXIS ROAD', (EXAMPLES, '5AD0E817-BADB57F1-4A790000', 'rkt1', 0), FIT),
    'rivit-road': ('RIVIT ROAD', (EXAMPLES, '5AD0E817-BADB57F1-4A7A0000', 'rkt1', 0), FIT),
    'maxis-rail': ('MAXIS RAIL', (EXAMPLES, '5AD0E817-BADB57F1-4A7B0000', 'rkt1', 0), FIT),
    'rivit-rail': ('RIVIT RAIL', (EXAMPLES, '5AD0E817-BADB57F1-4A7C0000', 'rkt1', 0), FIT),
    'maxis-avenue': ('MAXIS AVENUE', (EXAMPLES, '5AD0E817-BADB57F1-4A710000 + 4A720000', 'rkt1', 1), FIT),
    'rivit-concrete': ('RIVIT AVENUE', (EXAMPLES, '5AD0E817-BADB57F1-4A730000 + 4A740000', 'rkt1', 1), FIT),
    'maxis-ground-highway': ('MAXIS GND HWY', (EXAMPLES, '5AD0E817-BADB57F1-4A750000 + 4A760000', 'rkt1', 1), FIT),
    'maxis-raised-highway': ('MAXIS HWY', (EXAMPLES, '5AD0E817-BADB57F1-4A770000 + 4A780000', 'rkt1', 1), FIT),
    'rivit-road-45': ('RIVIT ROAD 45', (os.path.join(RES, 'NAM_TunnelPortalStyleRivit45.dat'),
                                        '5AD0E817-BADB57F1-4A7D0000', 'rkt1', 0), FIT),
    'rivit-oneway': ('RIVIT OWR', (RIVIT_EXTRA, '5AD0E817-BADB57F1-4A800000', 'rkt1', 0), FIT),
    'rivit-ground-highway': ('RIVIT GND HWY', (RIVIT_EXTRA, '5AD0E817-BADB57F1-4A810000 + 4A820000', 'rkt1', 1),
                             FIT),
    'rivit-raised-highway': ('RIVIT HWY', (RIVIT_EXTRA, '5AD0E817-BADB57F1-4A830000 + 4A840000', 'rkt1', 1), FIT),
    'rivit-rail-str': ('RIVIT STR', (RIVIT_EXTRA, '5AD0E817-BADB57F1-4A850000', 'rkt1', 0), FIT),
    'tram-avenue': ('TRAM AVENUE', (os.path.join(RES, 'NAM_TunnelPortalStyleTramAvenue.dat'),
                                    '5AD0E817-BADB57F1-4A7E1100 + 4A7E1200', 'rkt1', 1), FIT),
    'tram-avenue-ramp': ('TRAM AVE RAMP', (os.path.join(RES, 'NAM_TunnelPortalStyleTramAvenueRamp.dat'),
                                           '5AD0E817-4A7E2A00-00030000', 'rkt1', 0), MOUTH),
    'tram-road-ramp': ('TRAM ROAD RAMP', (os.path.join(RES, 'NAM_TunnelPortalStyleTramRoadRamp.dat'),
                                          '5AD0E817-4A7E4A00-00030000', 'rkt1', 0), MOUTH),
    'wide-tram-road-ramp': ('WIDE TRAM RAMP', (os.path.join(RES, 'NAM_TunnelPortalStyleWideTramRoadRamp.dat'),
                                               '5AD0E817-4A7E8A00-00030000', 'rkt1', 0), MOUTH),
    'flup-road-ramp': ('FLUP ROAD', (NAM_FLUP, '5AD0E817-0FE8128F-00030000', 'rkt1', 0), MOUTH),
    'flup-owr-ramp': ('FLUP OWR', (NAM_FLUP, '5AD0E817-10066891-00030000', 'rkt1', 0), MOUTH),
    # The NAM T21 turns this prop by 180 degrees.
    'flup-rhw-ramp': ('FLUP RHW', (NAM_FLUP, '5AD0E817-AC5308F0-00030000', 'rkt1', 2), MOUTH),
    'flup-street-portal': ('FLUP STREET', (NAM_FLUP_PROPS, '5AD0E817-3847E559-00030000', 'rkt1', 0), FIT),
}


def dbpf_entry(path, t, g, i):
    """One entry of a DBPF 1.x package, QFS decompressed."""
    with open(path, 'rb') as f:
        data = f.read()
    count, offset, size = struct.unpack_from('<III', data, 36)
    minor = struct.unpack_from('<I', data, 60)[0]
    step = 24 if minor == 2 else 20
    for k in range(count):
        o = offset + k * step
        et, eg, ei = struct.unpack_from('<III', data, o)
        if (et, eg, ei) == (t, g, i):
            eo, es = struct.unpack_from('<II', data, o + step - 8)
            raw = data[eo:eo + es]
            return qfs(raw) if raw[4:6] == b'\x10\xfb' else raw
    raise KeyError('%08X-%08X-%08X not in %s' % (t, g, i, path))


def qfs(raw):
    src = raw[4:]
    size = (src[2] << 16) | (src[3] << 8) | src[4]
    out = bytearray()
    p = 5
    while p < len(src):
        c = src[p]
        if c < 0x80:
            plain, n, dist = c & 3, ((c & 0x1C) >> 2) + 3, ((c & 0x60) << 3) + src[p + 1] + 1
            p += 2
        elif c < 0xC0:
            plain, n, dist = src[p + 1] >> 6, (c & 0x3F) + 4, ((src[p + 1] & 0x3F) << 8) + src[p + 2] + 1
            p += 3
        elif c < 0xE0:
            plain = c & 3
            n = ((c & 0x0C) << 6) + src[p + 3] + 5
            dist = ((c & 0x10) << 12) + (src[p + 1] << 8) + src[p + 2] + 1
            p += 4
        elif c < 0xFC:
            plain, n, dist = ((c & 0x1F) << 2) + 4, 0, 0
            p += 1
        else:
            plain, n, dist = c & 3, 0, 0
            p += 1
        out += src[p:p + plain]
        p += plain
        for _ in range(n):
            out.append(out[-dist])
        if c >= 0xFC:
            break
    assert len(out) == size, (len(out), size)
    return bytes(out)


def chrome():
    """The pixels that six native bridge buttons share: per frame, an RGB
    image and a mask of the shared pixels."""
    path = os.path.join(SC4_INSTALL, 'SimCity_1.dat')
    icons = [np.asarray(Image.open(io.BytesIO(dbpf_entry(path, 0x856DDBAC, 0x6A386D26, i))).convert('RGB'),
                        dtype=np.int16) for i in range(1, 7)]
    stack = np.stack(icons)
    mask = (stack.max(0) - stack.min(0)).max(2) < 6
    return icons[0].astype(np.uint8), mask


def crop_box(bbox, crop):
    x0, y0, x1, y1 = bbox
    w, h = x1 - x0, y1 - y0
    if crop == FIT:
        # The whole model above the name band, with a margin.
        scale = min(PICTURE_W / (w * 1.04), (PICTURE_H - BAND_H) / (h * 1.04))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        left, top = cx - PICTURE_W / scale / 2, cy - (PICTURE_H - BAND_H) / scale / 2
        return left, top, left + PICTURE_W / scale, top + PICTURE_H / scale
    left, top, right = crop
    box = (x0 + left * w, y0 + top * h, x0 + right * w)
    return box + (box[1] + (box[2] - box[0]) * PICTURE_H / PICTURE_W,)


def label_font(label):
    path = next(f for f in FONTS if os.path.exists(f))
    for size in (9, 8, 7):
        font = ImageFont.truetype(path, size)
        if font.getlength(label) <= PICTURE_W - 4:
            return font
    return font


def picture(key):
    label, _, crop = STYLES[key]
    render = Image.open(os.path.join(HERE, 'renders', key + '.png')).convert('RGBA')
    crop = render.crop(tuple(int(round(v)) for v in crop_box(render.getbbox(), crop)))
    lift = np.asarray(crop, dtype=float)
    lift[..., :3] = 255.0 * (lift[..., :3] / 255.0) ** GAMMA
    crop = Image.fromarray(lift.round().astype(np.uint8), 'RGBA')
    ground = Image.new('RGBA', crop.size, GROUND + (255,))
    ground.alpha_composite(crop)
    pic = ground.resize((PICTURE_W, PICTURE_H), Image.LANCZOS)
    # The name, in a dark band at the bottom of the picture.
    band = Image.new('RGBA', pic.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(band)
    draw.rectangle((0, PICTURE_H - BAND_H, PICTURE_W, PICTURE_H), fill=(0, 0, 0, 150))
    draw.text((PICTURE_W / 2, PICTURE_H - BAND_H / 2), label, font=label_font(label), fill=(255, 255, 255, 255),
              anchor='mm')
    pic.alpha_composite(band)
    return np.asarray(pic.convert('RGB'))


def icon(key, template, mask):
    pic = picture(key)
    out = template.copy()
    grey = pic.mean(2, keepdims=True).round().astype(np.uint8).repeat(3, 2)
    for frame, (image, shift) in enumerate(((grey, 0), (pic, 0), (pic, 1), (pic, 0))):
        x = frame * FRAME_W + 1 + shift
        y = 1 + shift
        region = out[y:y + PICTURE_H, x:x + PICTURE_W]
        keep = mask[y:y + PICTURE_H, x:x + PICTURE_W]
        region[~keep] = image[~keep]
    return Image.fromarray(out)


# --- Packing ---------------------------------------------------------------
# The generators of the other style DATs pack their icons themselves. No
# generator in this repo writes these three, so --pack replaces their icon
# entries in place. Style ID: icon key.
HAND_MADE = {
    'NAM_TunnelPortalStyleExamples.dat': {
        0x4A7B7001: 'maxis-avenue', 0x4A7B7002: 'rivit-concrete', 0x4A7B7003: 'maxis-ground-highway',
        0x4A7B7004: 'maxis-raised-highway', 0x4A7B7005: 'maxis-road', 0x4A7B7006: 'rivit-road',
        0x4A7B7007: 'maxis-rail', 0x4A7B7008: 'rivit-rail'},
    'NAM_TunnelPortalStyleRivitExtra.dat': {
        0x4A7B7010: 'rivit-oneway', 0x4A7B7011: 'rivit-ground-highway', 0x4A7B7012: 'rivit-raised-highway',
        0x4A7B7013: 'rivit-rail-str'},
    'NAM_TunnelPortalStyleRivit45.dat': {0x4A7B7009: 'rivit-road-45'},
}
T_PNG, T_EXEMPLAR, G_STYLES = 0x856DDBAC, 0x6534284A, 0x4A7B6E40
DIRECTORY = (0xE86B1EEF, 0xE86B1EEF, 0x286B1F03)
ICON_INSTANCE = 0x4A7B6E47


def read_entries(path):
    """[(tgi, raw payload, uncompressed size or None)] in index order."""
    with open(path, 'rb') as f:
        data = f.read()
    count, offset = struct.unpack_from('<II', data, 36)
    index = [struct.unpack_from('<IIIII', data, offset + k * 20) for k in range(count)]
    raw = {(t, g, i): data[o:o + s] for t, g, i, o, s in index}
    sizes = {}
    directory = raw.get(DIRECTORY, b'')
    for k in range(0, len(directory), 16):
        t, g, i, size = struct.unpack_from('<IIII', directory, k)
        sizes[(t, g, i)] = size
    return [(key[:3], raw[key[:3]], sizes.get(key[:3])) for key in index if key[:3] != DIRECTORY]


def payload(raw, size):
    return qfs(raw) if size is not None else raw


def set_icon_instance(exemplar, style):
    """The Icon Instance of a binary style exemplar, set to the style ID."""
    head = struct.pack('<IHHB', ICON_INSTANCE, 0x0300, 0x0000, 0)
    at = exemplar.index(head) + len(head)
    return exemplar[:at] + struct.pack('<I', style) + exemplar[at + 4:]


def pack(filename, icons):
    """Puts each style's icon at T_PNG-G_STYLES-<style ID> and points the style
    at it. Other entries keep their bytes and their compression."""
    path = os.path.join(RES, filename)
    entries = read_entries(path)
    referenced = set()
    out = []
    for tgi, raw, size in entries:
        t, g, i = tgi
        if (t, g) == (T_EXEMPLAR, G_STYLES) and i in icons:
            exemplar = set_icon_instance(payload(raw, size), i)
            out.append((tgi, exemplar, None))
            referenced.add(i)
        elif (t, g) == (T_PNG, G_STYLES):
            continue        # written again below
        else:
            out.append((tgi, raw, size))
    assert referenced == set(icons), (filename, sorted(set(icons) - referenced))
    for style, key in sorted(icons.items()):
        with open(os.path.join(OUT, key + '.png'), 'rb') as f:
            out.append(((T_PNG, G_STYLES, style), f.read(), None))
    directory = b''.join(struct.pack('<IIII', *tgi, size) for tgi, _, size in out if size is not None)
    content = [(tgi, raw) for tgi, raw, _ in out] + ([(DIRECTORY, directory)] if directory else [])
    with open(path, 'wb') as f:
        f.write(base.dbpf(content))
    print('packed %d icons into %s' % (len(icons), filename))


def main():
    args = sys.argv[1:]
    if args == ['--pack']:
        for filename, icons in HAND_MADE.items():
            pack(filename, icons)
        return
    template, mask = chrome()
    for key in args or list(STYLES):
        path = os.path.join(OUT, key + '.png')
        icon(key, template, mask).save(path, optimize=True)
        print('wrote', os.path.normpath(path))


if __name__ == '__main__':
    main()
