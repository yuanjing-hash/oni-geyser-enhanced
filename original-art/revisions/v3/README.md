# V3 polished geysers: full-set authoring, not installed

The user approved the polished steel style and authorized the complete 25-set
revision. Keep the accepted `molten_steel` PNG and its visual controls unchanged;
add the other 24 sets using the approved material/detail direction and their
individual silhouettes. The 26 native references and all 51 save IDs, Chinese
menus, simulation footprints, output and timing stay unchanged.

All 25 sets are authored, compiled and independently reviewed in the isolated
build tree. Main accepted the complete views and authorized canonical source
promotion plus a fresh full build on this development branch. Partial batches
deliberately reported `incomplete`; the complete revision reports `passed`.
The resulting 1.0.36.4 candidate is prepared for review, but installation still
requires the user's later choice. Do not modify the running game or installed files.

The work lives on `art/v3-steel-study`; the playable V2 baseline remains
`main` at `182088c`. Canonical art and authored sources are now promoted within
this branch, with freshly rebuilt runtime files and validation. Existing V2
payloads remain intact; candidate version metadata is prepared separately by the
release reviewer. The optional marker size feature changed the authoring-code
hash on this experiment branch; the old canonical validation was left untouched
until the authorized full rebuild. Existing built/installed V2 output is unaffected.

## Source and controls

`generated/molten_steel.png` is the user-accepted style sample, with SHA-256
`ff1986fa7eb1eb0b163122359de188d8dfa1fae032a1ad8d8f557bdf918cecb4`.
The provenance entry retains the V2 original prompt, the exact V3 edit prompt,
and the stable V2 parent sheet under `revisions/v2/generated/`. The native iron
volcano was an observational style reference only. Its images remain in private,
ignored evidence and are not source/build inputs or distributable content.

The water and oxygen family studies use their own V2 shape plus the accepted V3
steel style. Their optional ordered `reference_sources` entries record both
actual files, hashes and roles. The shared verifier reads and validates every
reference before calculating freshness; changed, missing or escaping secondary
inputs are rejected. Entries without this field retain the exact legacy digest.
Subsequent material variants use their accepted V3 family sheet as the single
edit parent, as recorded with each prompt chain.

The body preserves its aspect ratio and the V2 fit box/baseline, giving visible
dimensions of approximately 3.108 x 3.615 cells. The reviewed mouth pixel
`(518,382)` maps to visual outlet `(0.393,2.5487)`; simulation output stays `(0,1)`.
The study-device locator is `(1.02,0.85)`, placing the bracket's left mounting
plate on the rock while its sensor and meter project to the right.

Optional `visual_marker.max_size` is measured in cells. The accepted steel uses
`[1.4,1.2]`, resulting in a 1.4 x 1.193-cell device. Absent the option, the
original `[0.46,0.62]` default remains. Validation measures the compiled tracker
size; it does not stretch or paint the source image. All 117 frames, 370 elements
and the required `inactive`, `shake`, `erupt`, `tracker`, `ui` and
`geotracker_target` contract remain intact.

## Reproduce the review

Run from the repository root after setting up the pinned authoring tools:

```powershell
python original-art/build_animations.py build --manifest revisions/v3/manifest.json --work-dir build/prototypes/v3 --ids molten_steel
python original-art/build_animations.py build --manifest revisions/v3/manifest.json --work-dir build/prototypes/v3 --require-complete
python original-art/build_animations.py validate --manifest revisions/v3/manifest.json --work-dir build/prototypes/v3 --require-complete
python original-art/revisions/v3/render_sample.py --reference-dir evidence/native-visual-reference
python original-art/revisions/v3/render_sample.py --compact-only
python original-art/revisions/v3/render_sample.py --lifecycles-only --ids room_temp_water_spring oxygen_vent
python original-art/revisions/v3/render_sample.py --overview-only
python -m unittest discover -s original-art -p test_pipeline.py -v
```

During partial batches, select the received IDs and omit `--require-complete`.
After all 25 are reviewed, run a full build and independent validation with
`--require-complete` using the same revision manifest and isolated work directory.
The original steel comparison
command needs a private, locally extracted native reference; no native reference
is shipped with the source repository. Compilation and ordinary state previews
do not need it. The V2 comparison reads the retained 1.0.36.3 payload under
`build/release-1.0.36.3/payload/local/CustomizeGeyserComplete/anim/assets`.
Use `--v2-assets` to supply the equivalent assets directory from another retained
V2 package. It never treats mutable canonical output as the old version, and
does not rebuild the old payload or change its validation report.
`--lifecycles-only` reuses the same actual compiled-clip sequence for the supplied
IDs; without `--ids`, it renders all currently compiled V3 sets. This mode needs
no native reference images and writes only the isolated V3 preview tree.

All revision output is under `original-art/build/prototypes/v3/`; the same
per-ID source, runtime, state and lifecycle paths apply to every compiled set:

- `sources/molten_steel/`: extracted original parts, editable SCML and source metadata.
- `build/runtime/anim/assets/oni_original_molten_steel/`: actual compiled triplet.
- `build/validation.json`: current batch coverage, reviewed provenance, measured size and hashes.
- `previews/molten_steel/states.png`: four actual-runtime states at 64 pixels per cell.
- `previews/molten_steel/native-v2-v3-comparison.png`: private same-scale inactive/studied comparison.
- `previews/molten_steel/compact-comparison.png`: tighter 960x652 comparison with Chinese
  headings when a local Chinese font is available, still exactly 64 pixels per cell.
- `previews/molten_steel/compact-comparison.json`: visible bounds over every inactive
  and studied frame, checked against the shared x[-2.5,2.5], y[-1,3.4] viewport.
- `previews/molten_steel/detail.png`: enlarged runtime renders at 106.67 pixels per cell.
- `previews/molten_steel/lifecycle.gif`: 512x552, 64 pixels per cell, 11.6-second review sequence.
- `previews/molten_steel/review-sequence.json`: clip order, review durations and pending status.
- `previews/compact-overview.png`: 1600x1976 Chinese overview of all 25 studied
  sets at exactly 64 pixels per cell; names come from the existing menu mapping.
- `previews/compact-overview.json`: fit checks over all 1,400 inactive/studied
  frames against the shared x[-2.5,2.5], y[-1.1,4.2] viewport. No per-set auto-fit.

The GIF shows idle, pre-eruption, eruption, post-eruption, idle and studied device
using actual parsed clips at 20 fps. These are review timings, not modifications
to simulation timing. The GIF stores 170 frames after identical-frame merging;
its complete duration is checked as 11,600 ms. Native locators are hidden in the
comparison, matching Studyable's separate tracker meter.
The compact view only removes excess empty space; it preserves the full-size
comparison, shared entity root and pixel scale. `--compact-only` regenerates
only that layout and its fit-check receipt without recompiling or changing the
existing comparison, detail and lifecycle files. Font files are read locally
and never copied into the repository or deliverables.

## Isolation and regression evidence

The initial steel study's before/after hashes in the ignored `build/prototypes/v3/isolation-before.json`
and `isolation-after.json` cover 787 existing repository files: canonical art,
prompts, source SCML, runtime, previews, validation, patch/version files, existing
package and release 1.0.36.3 output, plus the payload builder. None were changed
or added within those protected trees. Installed-host isolation is checked
separately by the main session; this worker made no host or game actions.

`default-compatibility.json` records a real V2 steel rebuild in the isolated
`control-v2/` directory. All three runtime files are byte-identical to the
canonical V2 files. Twelve pipeline tests pass, including multi-reference
provenance freshness and invalid marker-control
rejection and a compiled fixture proving that an explicit larger marker changes
the tracker while preserving the main body clips, atlas and study locator.
Independent checking and user visual acceptance are separate from these offline
checks. No installation or publication is performed by this study.

The expansion baseline is `5362795`. `fullset-baseline.json` additionally
captures the accepted steel spec/source and the current protected repository
files plus installed static mod/config hashes. Saves, player logs, game UI and
process control are excluded. Canonical changes are permitted only after the
parent's explicit promotion instruction; installed static files remain unchanged
throughout candidate preparation.

## Complete candidate evidence

After main's promotion authorization, all 25 canonical sets were freshly
compiled and independently validated. The resulting 75 runtime files match
the approved isolated output byte for byte. Each set contains 117 frames and
370 elements, giving 2,925 frames and 9,250 elements. All 25 atlases are
2048x2048; their uncompressed RGBA texel storage totals 419,430,400 bytes
(400 MiB). This is an asset-size calculation, not a measured GPU allocation.
The complete runtime triplets occupy 34,498,041 bytes on disk.

`build/prototypes/v3/fullset-before-promotion.json` confirms the canonical art
remained unchanged until authorization; the only changed protected repository
file at that point was the release reviewer's package instructions.
`fullset-final-stats.json` records source/control preservation for the accepted
steel, unchanged ID/geometry mappings, config content matching `5362795`
(Git line endings normalized), and all 90 installed static mod/config files
still matching the expansion baseline. No installed update was performed.

Canonical validation is `original-art/build/validation.json`, SHA-256
`5b1918491f7e3decac46d2f8223200fa3e47e6dcf8cdf61028b2b3fe1f821407`.
The authoring-code SHA-256 is
`7bee9f0c23b727cfd3796e5308aeb4eeb6ecd9399c44496f0830327b8d11f9a7`.
Source/spec/runtime resources are frozen for candidate packaging. Independent
offline review passed; whole-set in-game acceptance and installation remain
pending with the user.
