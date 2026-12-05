# Original geyser animation authoring

This directory owns the original art and animation pipeline for 31 geyser types.
The other 26 configured types reference the installed game's native resources.
`manifest.json` is the canonical ID-to-animation-key map. Save-facing prefab IDs,
elements, footprints and balance settings are not changed by this pipeline.

## Inputs and provenance

- `generated/<id>.png`: original imagegen sheet, retained unchanged.
- `prompts/<id>.txt`: the exact final accepted generation/edit prompt for the
  current sheet. The complete ordered prompt chain is recorded in provenance.
- `generated/provenance.json`: `schema_version: 1`, `sets` entries containing
  `id`, `generator: "image_gen"`, `source_sha256`, `prompt_file`, and `reviewed: true`.
- `sources/<id>/`: extracted sprites, editable SCML and extraction/source metadata.

Refined originals record an ordered `prompt_files` chain beginning with the
legacy `prompt_file`, plus `parent_source` and `parent_source_sha256` identifying
the accepted refinement input. Rejected attempts are not part of that chain.
The shared, dependency-free `provenance.py` checks these files and fingerprints
the selected entry plus actual source, prompt and parent hashes. Validation
records `provenance_sha256`; release preflight recomputes it, so later edits to
an accepted prompt or parent cannot silently reuse an old validation report.
Multi-image edits may additionally record ordered `reference_sources` entries
with `path`, `sha256` and `role`. Every actual reference is boundary-checked and
hashed, including secondary style inputs. Omitting this optional field preserves
the legacy provenance digest exactly.

The canonical sheets contain the reviewed V3 polished art, promoted after all
25 sets passed offline review. Accepted prompts, refinement inputs and family
references remain under `revisions/v2/` and `revisions/v3/`, as addressed by the
provenance entries. V1 art remains recoverable from Git history and V2 sources
remain under their revision. This prepares a candidate; installation and live
game acceptance remain separate user decisions.

Every square transparent sheet has a body on its left, and plume, particle and
study indicator in three vertically stacked regions on its right. The requested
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

The refined petroleum reservoir reuses the original amber seep sheet drawn while
designing the oil family. Its source prompt retains the material wording from
generation. The manifest uses the final petroleum type and animation identifiers.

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
# Complete production build; all reviewed sheets in the canonical manifest must exist.
python .\original-art\build_animations.py build --require-complete

# During authoring, compile the available sheets or a particular family sample.
python .\original-art\build_animations.py build --available
python .\original-art\build_animations.py build --ids glass_volcano liquid_ethanol oxygen_vent

# Re-read all compiled bytes, hashes and provenance without recompiling.
python .\original-art\build_animations.py validate --require-complete

# Regenerate previews from actual Kanim bytes.
python .\original-art\build_animations.py preview --ids glass_volcano

# Isolated visual prototypes; canonical sources and runtime assets stay intact.
python .\original-art\build_animations.py build --manifest revisions/v2/manifest.json --work-dir build/prototypes/v2 --ids molten_steel

# Private side-by-side native comparison. Reference files are never packaged.
python .\original-art\build_animations.py compare --manifest revisions/v2/manifest.json --work-dir build/prototypes/v2 --ids molten_steel --reference-dir evidence/native-visual-reference

# Read-only source bounds and an outlet derived from a visually reviewed pixel.
python .\original-art\measure_sheets.py --manifest revisions/v2/manifest.json --ids molten_steel --mouth-pixel 510 368

# Meaningful crop, corrupt-resource and converter integration regression tests.
python -m unittest discover -s original-art -p test_pipeline.py -v
```

## Output contract

Alternate manifests require an isolated `--work-dir` beneath `original-art/build`.
Their output cannot replace canonical sources or runtime assets. Provenance is
read alongside each source sheet, allowing revision sources to remain separate
until the full reviewed batch is promoted and rebuilt.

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
and a gently moving study indicator. `geotracker_target` is an invisible locator;
the visible indicator lives in the standalone `tracker` animation.

SCML uses 100 pixels per game cell; Kanim doubles these coordinates and the game
parser scales by 0.005. Artwork preserves aspect ratio. The simulation outlet
remains `(0, 1)`. A per-type `visual_outlet` in the manifest aligns the visible jet
to the painted crater/pool/mouth; it is checked to be finite and within the
unchanged footprint and never changes `Geyser.outputOffset`. Molten, liquid and
gas footprints stay 3x3, 4x2 and 2x4 respectively.

Optional per-set `visual_body` controls use game cells: `max_size` is the uniform
fit box, `min_size` rejects a source silhouette that becomes too short or narrow,
`pivot` is a fraction of visible content measured from its lower-left corner,
and `offset` places that pivot relative to the entity root. These controls never
stretch artwork or change the occupied footprint. In particular, native bodies
extend below root zero; fitting everything at an arbitrary bottom of -0.05 made
the first revision float above native footings. An explicit `visual_tracker`
places the study-probe locator independently of the body size.
An optional `visual_marker.max_size` controls the study device's uniform fit in
cells. Its default `[0.46,0.62]` preserves earlier assets; the larger V3
devices must also pass the compiled `marker_visible_size` check. See
`revisions/v3/README.md` for the approved polished style, full-set authoring and
separate pending installation choice.
Root zero is not a universal cell-center or floor convention: the inspected
game's sandbox non-building placement uses `Grid.CellToPosCBC` (cell Y + 0.01).
The previews label the entity root and compare the same root frame for both
native and original art, without assuming a floor at Y = -0.5.

Validation measures visible body bounds from the actual compiled atlas and
transforms, compares them against the source fit/pivot, and records
`body_visible_bounds`, `body_visible_size` and `study_anchor`. Source aspect
ratios that cannot satisfy a minimum silhouette must be regenerated rather than
stretched. `native_body_reference` stores only measured bounds and an animation
name for review, never native texture or timeline data.
`measure_sheets.py` reports the source's visible bounding box, aspect ratio,
uniformly fitted dimensions and root-relative bounds. Its optional mouth pixel
is a point in the unchanged source PNG and is converted through the same body
scale, pivot and offset. It does not write artwork or approve a visual result.

kanimal-SE 1.3.31 writes aggregate element/frame counts as zero and calculates
frame bounds from untransformed SCML corner copies. The build normalizes only
those metadata fields using the actual emitted BILD symbol geometry and ANIM
matrices. It does not change artwork or motion. Independent validation checks
finite transforms, UV bounds, symbol references, all required clips, non-static
active loops and culling bounds enclosing visible geometry.

`previews/<id>/states.png` and GIFs render the parsed Kanim output, not a separate
approximation of the SCML. The studied preview overlays the indicator at the actual
locator. PNG state panels render at512px; review GIFs use384px and subsample slow
loops to10fps, while shake remains20fps to avoid temporal aliasing. Game clips
retain the authored20fps. `previews/overview.png` shows every built type's eruption,
and `previews/inactive-overview.png` shows their resting silhouettes.
These engineering previews use a fixed 8-by-8-cell camera, including one cell below the root.
PNG state panels therefore have 64 pixels per cell; different assets are not
automatically enlarged to fill their panels. `scale.json` records measured body
bounds and the unchanged simulation footprint. An amber rectangle marks the
native reference bounds when provided. Native comparison PNGs are private
review artifacts in ignored previews, and are excluded from gameplay payloads.
The native inactive comparison hides `geotracker_target`, matching the game's
`Studyable`/`MeterController` behavior; studied devices are rendered separately.
The V3 review script also produces a compact Chinese 25-set overview with a
shared 5-by-5.3-cell camera, still 64 pixels per cell. It verifies every inactive
and studied frame fits before rendering; see `revisions/v3/README.md`.
Offline parsing and previews do not replace in-game checks of load,
research, overpressure, dormancy, state transitions and old-save compatibility.

## Third-party tool notice

kanimal-SE is MIT licensed; see `licenses/kanimal-SE-MIT.txt`. Build tools are
not copied into the gameplay payload. Its pinned source was consulted only to
understand the file format; this project's small Python parser/renderer is an
independent implementation. The converter and Pillow remain under ignored tools.

- https://github.com/skairunner/kanimal-SE/releases/tag/1.3.31
- https://github.com/skairunner/kanimal-SE/blob/1.3.31/README.md
