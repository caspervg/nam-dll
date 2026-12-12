# Tram-in-Avenue tunnel portal generator

Builds `resources/tunnel-portal-styles/NAM_TunnelPortalStyleTramAvenue.dat`,
a two-tile Avenue portal style with a tram track in the median.

    python -I tools/tram-avenue-portal-gen/generate.py [output.dat]

Requires Pillow. The script reads `model.json` and `atlas.png` and reuses the
writers of `tools/diagonal-portal-gen/generate.py`.

`build_model.py` makes `model.json` and `atlas.png`. Run it in Blender (5.2
was used) only after a change to the model:

    exec(compile(open(path).read(), path, 'exec'), {'__file__': path, '__name__': '__main__'})

It builds the left half in a new scene `TramAvenuePortal`, bakes colour and
light with Cycles into one atlas, and exports the triangles. The floor uses
`surface_58400F04.png`, the zoom 5 texture of NAM piece `0x58400000`.

`build_ramp.py` builds the ramp portal for level ground (FLUP style, 3 tiles
long, 0 to -10 m) and renders it as a BAT with the BAT4Blender add-on and
ImageMagick. It writes one LOD OBJ per view and the PNG slices to `bat/<style>/`,
which git ignores. Usage is at the top of the script. Work in progress: the
packer for the DAT, the TiR variant and night renders are not done yet.

IDs, frames and paths are documented at the top of both scripts and in
`docs/tunnel-portal-styles.md` ("Tram in Avenue style").
