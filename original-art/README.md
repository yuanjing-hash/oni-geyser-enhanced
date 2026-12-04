# Original geyser animation authoring

This directory owns the original art and animation pipeline for 25 geyser types.
The other 26 configured types reference the installed game's native resources.
`manifest.json` is the canonical ID-to-animation-key map. Save-facing prefab IDs,
elements, footprints and balance settings are not changed by this pipeline.

## Inputs and provenance

- `generated/<id>.png`: original imagegen sheet, retained unchanged.
- `prompts/<id>.txt`: the exact generation prompt.
- `generated/provenance.json`: `schema_version: 1`, `sets` entries containing
  `id`, `generator: "image_gen"`, `source_sha256`, `prompt_file`, and `reviewed: true`.
- `sources/<id>/`: extracted sprites, editable SCML and extraction/source metadata.

Every square transparent sheet has a body on its left, and plume, particle and
research flag in three vertically stacked regions on its right. The requested
division is 62.5% horizontally and 50% / 75% vertically. Extraction finds nearby
fully alpha-zero separators instead of cutting through an imperfectly placed
sprite. When rectangular component bounds overlap, a continuous seam can wind
between them through alpha < 16 pixels; it never cuts visible connected artwork.
Binary ownership masks retain every nonzero-alpha source pixel on exactly one side, including
faint speckles. Touching or ambiguous components fail extraction for review.
It verifies that every original nonzero-alpha pixel survived. Fully transparent RGB
outside cropped regions is not retained. Near-transparent
background specks are retained, while the alpha>=16 content bounds define scale
and pivot. Scaling happens through animation transforms and preserves aspect.

The art and motion are newly authored. No MoreGeysers texture pieces, recolors,
traces or timelines are inputs to the build. Diagnostic geometry is used only in
isolated tests under ignored `tools/`, never in runtime assets.

## Tool setup

Tested on Windows with Python 3.13. The pinned converter is kanimal-SE 1.3.31
(self-contained Windows archive, 30,800,386 bytes). Pillow 11.3.0 is installed
into the local ignored tools directory, not globally. Allow roughly 150 MB for
downloaded and expanded tools, plus original images and generated previews.

```powershell
powershell -ExecutionPolicy Bypass -File .\original-art\setup-tools.ps1
```

Converter archive SHA-256:
`563147e3fc5b781059e4bca3514f90ed4e028c56baddcece08603bb71cee2cd1`

## Reproducible commands

Run from the repository root:

```powershell
# Complete production build; all 25 reviewed sheets must exist.
python .\original-art\build_animations.py build --require-complete

# During authoring, compile the available sheets or a particular family sample.
python .\original-art\build_animations.py build --available
python .\original-art\build_animations.py build --ids glass_volcano liquid_ethanol oxygen_vent

# Re-read all compiled bytes, hashes and provenance without recompiling.
python .\original-art\build_animations.py validate --require-complete

# Regenerate previews from actual Kanim bytes.
python .\original-art\build_animations.py preview --ids glass_volcano

# Meaningful crop, corrupt-resource and converter integration regression tests.
python -m unittest discover -s original-art -p test_pipeline.py -v
```

## Output contract

Each asset is named `oni_original_<id>` and referenced in configuration as
`oni_original_<id>_kanim`. The runtime triplet is located at
`build/runtime/anim/assets/<asset_name>/`:

- `<asset_name>.png`
- `<asset_name>_build.bytes`
- `<asset_name>_anim.bytes`

`build/validation.json` contains `schema_version: 1`, `diagnostic: false`, a
`status` of `passed` only when all 25 sets compile and all provenance matches,
and a `sets` array with ID, key, source/spec/authoring-code hashes, output hashes,
clips, symbols and computed geometry. Incomplete authoring batches deliberately report `incomplete`.
The parent portable-package builder must refuse incomplete or changed assets.

## Runtime and geometry contracts

The game requires `inactive`, `shake`, `erupt`, `tracker` and the
`geotracker_target` symbol. Its post-eruption state reuses the `shake` loop.
An additional `ui` clip supplies a stable preview. All motion is authored in
SCML at uniform 50 ms intervals, with independent plume pulses, particle paths
and a gently moving studied flag. `geotracker_target` is an invisible locator;
the visible flag lives in the standalone `tracker` animation.

SCML uses 100 pixels per game cell; Kanim doubles these coordinates and the game
parser scales by 0.005. Artwork preserves aspect ratio. The simulation outlet
remains `(0, 1)`. A per-type `visual_outlet` in the manifest aligns the visible jet
to the painted crater/pool/mouth; it is checked to be finite and within the
unchanged footprint and never changes `Geyser.outputOffset`. Molten, liquid and
gas footprints stay 3x3, 4x2 and 2x4 respectively.

kanimal-SE 1.3.31 writes aggregate element/frame counts as zero and calculates
frame bounds from untransformed SCML corner copies. The build normalizes only
those metadata fields using the actual emitted BILD symbol geometry and ANIM
matrices. It does not change artwork or motion. Independent validation checks
finite transforms, UV bounds, symbol references, all required clips, non-static
active loops and culling bounds enclosing visible geometry.

`previews/<id>/states.png` and GIFs render the parsed Kanim output, not a separate
approximation of the SCML. The studied preview overlays the flag at the actual
locator. PNG state panels render at512px; review GIFs use384px and subsample slow
loops to10fps, while shake remains20fps to avoid temporal aliasing. Game clips
retain the authored20fps. `previews/overview.png` shows every built type's eruption.
Offline parsing and previews do not replace in-game checks of load,
research, overpressure, dormancy, state transitions and old-save compatibility.

## Third-party tool notice

kanimal-SE is MIT licensed; see `licenses/kanimal-SE-MIT.txt`. Build tools are
not copied into the gameplay payload. Its pinned source was consulted only to
understand the file format; this project's small Python parser/renderer is an
independent implementation. The converter and Pillow remain under ignored tools.

- https://github.com/skairunner/kanimal-SE/releases/tag/1.3.31
- https://github.com/skairunner/kanimal-SE/blob/1.3.31/README.md
