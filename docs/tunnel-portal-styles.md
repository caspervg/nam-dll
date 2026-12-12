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
horizontal frames for the normal, pressed, selected, and disabled states.
Each frame should be 89x58 pixels, producing a 356x58 PNG. Frames may be
identical when a style does not need state-specific artwork.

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

`resources/tunnel-portal-styles/NAM_TunnelPortalStyleFlup.dat` holds two
one-tile styles with schema 2: one for Road and one for Street. Both need the
NAM for models, paths and T21s.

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
- It is a hillside portal. A ramp into level ground needs approach tiles,
  which the DLL accepts only for one-tile styles.
- Not made: a left-hand drive variant, a selector icon, night textures.
