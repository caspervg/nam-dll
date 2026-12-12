# Tunnel portal façade styles

The tunnel portal tool discovers façade styles as SC4 exemplars. A style
package can be submitted independently; it does not need to edit a shared
index resource.

## Style exemplar TGI

- Type: `0x6534284A` (Exemplar)
- Group: `0x4A7B6E40` (NAM tunnel portal façade style)
- Instance: any unique ID chosen by the style author

## Properties

| Property | ID | Type | Required | Meaning |
| --- | --- | --- | --- | --- |
| Exemplar Name | `0x00000020` | String | yes | Name shown in the selector |
| Schema Version | `0x4A7B6E41` | Uint32 | yes | `1` or `2` |
| Network Type | `0x4A7B6E42` | Uint32 | yes | SC4 network enum; Avenue is `6` |
| Portal Tile Count | `0x4A7B6E43` | Uint32 | yes | `1` or `2` |
| Portal Exemplar 0 | `0x4A7B6E44` | Uint32 | yes | Canonical first facade half |
| Portal Exemplar 1 | `0x4A7B6E45` | Uint32 | two-tile only | Canonical second facade half |
| Icon Group | `0x4A7B6E46` | Uint32 | no | Group of an optional four-frame PNG icon |
| Icon Instance | `0x4A7B6E47` | Uint32 | no | Instance of the optional four-frame PNG icon |
| Mouth Height | `0x4A7B6E48` | Float32 | no, schema 2 | `0`-`100` m that the mouth-side corners rise. Omitted: the network's native value |
| Rotation Offset | `0x4A7B6E49` | Uint32 | no, schema 2 | `0`-`3` quarter turns added to the native piece rotation |
| Approach Exemplars | `0x4A7B6E4A` | Uint32 list | no, schema 2 | `1`-`4` network pieces in front of the portal (tile 0), nearest first |
| Approach Exemplars 1 | `0x4A7B6E4B` | Uint32 list | with `0x4A7B6E4A` on two-tile styles | the same for portal tile 1. Both lists have the same length. |

Schema 2 adds Mouth Height, Rotation Offset and Approach Exemplars. A DLL that knows only
schema 1 rejects a schema 2 style. Use schema 1 when a style needs neither
property.

The native insertion raises the two mouth-side corners by the network's
`TunnelModelHeights`. Mouth Height replaces that value for the call. Use `0`
for portals that dig into level ground, such as the NAM FLUP ramps: the cell
then keeps its current corner heights.

Approach Exemplars are placed on the straight tiles in front of each portal,
away from the tunnel. They use the rotation of the portal piece. The DLL
checks all approach cells of both portals before it builds anything. Each
cell must be a straight tile of the portal network that leads to the portal.
The DLL places them with `cSC4NetworkTool::InsertNetworkOccupant`
(`0x006278a0`), which looks up the exemplar in the network group. Then it
marks each new tile usable, as it does for the portals. Without that step
the tiles stay hidden: traffic uses them, but T21 props such as the FLUP
ramp texture do not show.

Rotation Offset is for models whose tunnel does not run north at rotation 0.
The native piece rotation is `(rotation adjustment + direction) & 3`, where
the direction points into the tunnel. The offset is added to the rotation
adjustment for the call. It turns the model and its paths together.

`InsertTunnelPiece` looks up the portal exemplar only in the network's own
exemplar group (Road `0x2821ED93`). It does not fall back to the puzzle-piece
group `0xA8434037`. A RUL0 puzzle-piece tile can only be a portal through a
clone in the network group.

For both schema versions the replacement portal exemplars must preserve the
native portal path topology. Authors should clone the corresponding base
network portal exemplars and change only façade/model resources. The DLL
substitutes these exemplar IDs inside the native tunnel-piece insertion call;
rotation, height, path initialization, endpoint pairing, and traffic
notification remain native to the selected network.

For two-tile styles, the two exemplar properties currently retain the source
portal pair's canonical north/south order. Style authors should preserve that
source order rather than sorting the exemplars by ID.

The runtime transform uses direct property order for north/south mouths and
swapped property order for east/west mouths. A full Avenue direction-pair
matrix rendered all straight and perpendicular combinations correctly with
that rule, for both Maxis and Rivit examples. Highway and Ground Highway styles
still need equivalent validation before assuming their native sequence arrays
behave identically.

The replacement exemplar is also associated with a same-instance SC4Path
resource in the example package. Swapping the two properties can therefore
swap both the facade model and the Avenue occupant's one-way path set. The DLL
still keeps SC4's native sequence index for its tool-owned rotation and height
arrays, but style authors must treat the two replacement exemplars as complete
model/path halves.

Packages with malformed properties or a network/tile-count mismatch are
ignored and logged. An omitted icon is valid; the selector uses the style
name as its button caption.

Icons use the native SC4 toggle-button bitmap layout: four equal-width
horizontal frames, each 89x58 pixels, so one 356x58 PNG. The native bridge
buttons (`856DDBAC-6A386D26-*` in `SimCity_1.dat`) give the order: disabled
(grey), normal (dark blue border), pressed (picture 1 px lower and to the
right, 2 px white border) and highlighted (1 px white border).

`tools/tunnel-style-icons/make_icons.py` makes the icons of all styles in
this folder in that layout. The picture is a render of the style's models
with the game camera, and a band at the bottom gives the name, because a
style with an icon shows no caption. The border, the corners and the shadow
come from the native bridge buttons. The generators of the FLUP and tram
DATs pack their icons. `make_icons.py --pack` puts the icons into the three
DATs that have no generator in this repo (Examples, RivitExtra, Rivit45).

## Proof-of-concept styles

`resources/tunnel-portal-styles/NAM_TunnelPortalStyleExamples.dat` contains
isolated Maxis and Rivit Concrete styles for Avenue, Road, and Rail, plus two
Maxis highway-facade options for Avenue. It is deployed beside the selector
UI DAT for local testing.

The examples do not reference the shared Maxis model IDs at runtime. Each
model's complete zoom/rotation S3D and FSH set is copied to NAM-owned IDs,
and the S3D material IDs are re-keyed with the textures. This is required to
keep the Maxis style visually Maxis when an override mod such as Rivit's
Tunnel Mod is installed.

The Road and Rail styles use cloned native one-tile paths. All four Avenue
styles use cloned native two-tile Avenue paths, including the styles whose
facade geometry originated from a highway portal.

`resources/tunnel-portal-styles/NAM_TunnelPortalStyleRivitExtra.dat` extends
Rivit Concrete coverage to OneWayRoad (network 10), Ground Highway (network 12),
Raised Highway (network 2), and single-track Rail (network 1). It is generated
by `tools/tunnel-style-gen` directly from Rivit's Tunnel Mod: the tool copies
each portal's S3D/FSH/path to NAM-owned instances, rekeys the S3D material ids
to the copied textures, and clones each network's native portal exemplar with
`ResourceKeyType1` repointed at the copied model. The single-track Rail style
wears Rivit's STR concrete face on the rail portal exemplar with a custom
centered path derived from the STR path's class-1 (single-track) strokes.
The Highway and Ground Highway styles ship but still need the in-game
placement/orientation validation noted above.

## FLUP styles

`resources/tunnel-portal-styles/NAM_TunnelPortalStyleFlup.dat` holds four
one-tile styles with schema 2, for Road, Street, One-Way Road and RHW. All
need the NAM for models, paths and T21s. `tools/flup-style-gen/generate.py`
builds the DAT.

The NAM has four FLUP portal pieces: the FLEX URoad (`0x5620`), UOneWayRoad
(`0x5621`) and URHW (`0x5600`) portals, and "Street tunnel into FLUPs"
(`0x7A07`). Each has a style.

`FLUP Road Ramp` (`6534284A-4A7B6E40-4A7B7021`) is the FLEX URoad ramp
(RUL0 `0x5620`). Its tiles go from 0 m to -3, -7 and -10 m.

- Portal: `6534284A-2821ED93-4A7B7030`, a copy of the NAM exemplar
  `6534284A-2821ED93-53E70000` with the same RKT3 models. The DAT also has
  a copy of its path at `296678F7-A966883F-4A7B7030`. A new instance keeps
  the NAM's own ramp tile unchanged.
- Mouth Height `0`. Approach Exemplars `0x53E70010`, `0x53E70020`. These are
  the NAM exemplars, placed as plain Road pieces.
- NAM RUL2 (`Sec7o_SubRHW.txt`) joins the three tiles with one rotation, and
  the deeper tile lies in the tunnel direction. So the approach tiles take the
  portal's rotation, and no offset is needed.

`FLUP Street Hillside Portal` (`6534284A-4A7B6E40-4A7B7020`) uses the NAM
piece "Street tunnel into FLUPs" (RUL0 `0x7A07`, tile `0x53E63900`). It is a
hillside portal, not a ramp.

- Network: Street. The Street tunnel needs the NAM DLL Street tunnel patch
  and `NAM_Tunnels_Street.dat`.
- Portal: `6534284A-A92A02EA-53E63900`, a copy of the NAM exemplar
  `6534284A-A8434037-53E63900` in the Street group. It keeps the instance, so
  the NAM path and the RKT3 models apply without copies.
- The tunnel structure is prop `0x9874C32C` ("NAM_FLUP Street OST Tunnel
  Portal", 10.1 m high), which the NAM T21 places 5 m below the tile. The prop
  is a billboard: a flat top face with the trench painted on it, and two
  vertical faces toward the camera. Mouth Height `7.5` is the NAM L1 height.
  With `5`, the prop stood above the flat ground in game.
- At rotation 0 the tile's road runs down to the south. Native portals run
  into the tunnel to the north at rotation 0, so the offset is 2.

`InsertTunnelPiece` does not give the occupant a piece ID. The T21 manager
matches on that ID, so the DLL stores the portal exemplar ID at occupant
`+0xFC` after the insert. `PieceId` (`0x00459960`) reads that field. In the
game, only `SetQuadDraw` (`0x0061b490`) writes it, and only
`InsertNetworkOccupant` calls that. The field is at `+0xF8` on the Mac.

A portal copy needs Exemplar Type `6` and a BoundingBox of -8..8, like the
native Road portal. The NAM tiles have type `0x0B` and no BoundingBox. A
portal copy without these values did not carry traffic in a game test.

`FLUP One-Way Road Ramp` (`6534284A-4A7B6E40-4A7B7022`) is the FLEX
UOneWayRoad ramp (RUL0 `0x5621`, tiles `0x53E71000`, `0x53E71010`,
`0x53E71020`).

- The NAM paths of these tiles go into the tunnel only (side 3 to 1). The
  native OWR portal `0x0C950000` has paths in both directions, and the OWR
  tiles next to it decide which one is used. So one portal fits both ends of
  a tunnel and both drag directions.
- The style uses copies with paths in both directions: portal `0x4A7B7031`
  (Exemplar Type 6), approaches `0x4A7B7032` and `0x4A7B7033`, all in the OWR
  group `0xCBE084CB` with the NAM models. On the way out, the lanes are
  mirrored, so that class 1 stays the right-hand lane.
- The T21 `89AC5643-4A7B7032` is a copy of the NAM T21 of `0x53E71010`. It
  places the NAM ramp prop `0x69E3B59C` on the first approach.

`FLUP RHW Ramp` (`6534284A-4A7B6E40-4A7B7023`) is the URHW ramp (RUL0
`0x5600`, tiles `0x53E63700`, `0x53E63710`, `0x53E63720`, `0x53E63730`).

- Network: Dirt Road (`11`). RHW-2 is a two-way Dirt Road, and the NAM paths
  go both ways. The style uses the three NAM approach pieces and their T21.
- Portal: `6534284A-6BE08658-4A7B7034`, a copy of `0x53E63700` with Exemplar
  Type 6, and a copy of its path.
- The game has no Dirt Road portal piece: `SimCity_1.dat` has no exemplar in
  the Dirt Road group `0x6BE08658`, although the Dirt Road placement
  exemplar names the Road portal `0x0AD00000`. Not tested: whether the tool
  and the game accept a Dirt Road tunnel.

## Tram in Avenue style

`resources/tunnel-portal-styles/NAM_TunnelPortalStyleTramAvenue.dat` holds one
two-tile Avenue style with schema 2: `Tram in Avenue`
(`6534284A-4A7B6E40-4A7E1000`). `tools/tram-avenue-portal-gen` builds it.

- Halves: `0x4A7E1100` (Left) and `0x4A7E1200` (Right), in the Avenue group
  `0xCB730FAC`. Each has an RKT1 family of 20 models (`+0x100` per zoom, `+0x10` per
  rotation) with the same geometry, turned a quarter turn per rotation. All
  use texture `7AB50E44-1ABE787D-4A7E1A00`. Right is Left mirrored. With one
  RKT0 model the portals were placed and stitched, but nothing was drawn.
- Frame at rotation 0, as the Avenue portals `0x4A710000` and `0x4A720000` of
  the example pack: the mouth faces east, Left is the north tile, the median
  is between the tiles.
- Paths per half: car classes 1 and 2 at 1.2 m and 3.2 m from the tile centre,
  and path types 6 and 3 for the tram at 6.0 m on the median side. Left goes
  into the tunnel (side 2 to 0), Right comes out. There are no sim paths.
- Cars and trams use the same tunnel. The game loads and stitches the paths
  per path type.
- Mouth Height `8.4`, the height of the model at the hill side.
- It is a hillside portal. For level ground, see the ramp styles below.
- Not made: a left-hand drive variant, night textures.

## Tram ramp styles

`tools/tram-avenue-portal-gen/generate_ramp.py` builds three ramp styles
with schema 2, after the NAM FLUP Road ramp. The ramp goes down from 0 m to
-10 m over the portal tile and two approach tiles (`ramp_profile.py`).
Mouth Height is `0`.

| Style | Network, tiles | IDs | DAT |
| --- | --- | --- | --- |
| `Tram in Avenue Ramp` | Avenue, 2 | `0x4A7E2000`-`0x4A7E3FFF` | `NAM_TunnelPortalStyleTramAvenueRamp.dat` |
| `Tram in Road Ramp` | Road, 1 | `0x4A7E4000`-`0x4A7E5FFF` | `NAM_TunnelPortalStyleTramRoadRamp.dat` |
| `Wide Tram in Road Ramp` | Avenue, 2 | `0x4A7E8000`-`0x4A7E9FFF` | `NAM_TunnelPortalStyleWideTramRoadRamp.dat` |

Each style also has a `_DarkNite.dat` with the night slices for Dark Nite.

- IDs from the first ID of the block: style `+0x000`, prop `+0x001`, portal
  tiles `+0x100` (Left) and `+0x200` (Right), the approach pieces `+0x10`
  and `+0x20` after their portal tile, BAT group `+0xA00`, T21 lot object
  `+0xE01`, transparent quad `+0xF00` to `+0x1330`.
- The portal and approach tiles draw a transparent quad. One prop draws the
  whole ramp: 2 x 3 tiles, or 1 x 3 for Tram in Road. A T21 on the first
  approach piece of portal tile 0 places it.
- The approach pieces are in the network group and in `0xA8434037`, as for
  tiles with two networks. The cells keep Light Rail: trams need it.
- Tram in Road uses the Road frame: the tunnel runs north at rotation 0, as
  the native Road portal. The portal copy has Exemplar Type 6, as the FLUP
  Road copy. Paths as NAM `0x58480000`: trams at 2.0 m and cars at 5.5 m
  from the centre line, both ways.
- Wide Tram in Road is the network of nam-mbcw-extension: two Streets with
  Light Rail (`0x5C570000`, `0x5C570100`). The tool sees a Street as a
  one-tile network, and each half carries one direction, so a Street style
  cannot work. The style is an Avenue style instead. The portal and approach
  cells must be Avenue with Light Rail when the tool runs, such as three rows
  of NAM Tram in Avenue straights (`0xB420`) after the last Wide Tram in Road
  row. Its paths have the Wide Tram in Road offsets (tram 2.0 m, car 5.5 m
  from the centre line, path class 0), so they meet its straights.
- Under the BAT4Blender sky, a neutral grey floor rendered magenta, and the
  road of the ramp looked pink next to the network tiles. The day pass of
  `build_ramp.py` uses the Standard view with a white balance
  (`DAY_WHITE_POINT`). The night passes keep AgX.
