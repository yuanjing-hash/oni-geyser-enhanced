# V3 steel study: user review candidate, not installed

This revision contains one polished `molten_steel` sample. The other 24 source
paths in its manifest intentionally do not exist. Its aggregate validation must
therefore remain `incomplete: 1/25`; it is not a complete release or a candidate
for the portable installer. User style approval and installation choice remain
pending. Do not promote these sources or change the running game.

The work lives on `art/v3-steel-study`; the playable V2 baseline remains
`main` at `182088c`. Canonical art, authored sources, runtime files, validation,
version metadata and existing payloads remain unchanged. The optional marker
size feature changes the authoring-code hash on this experiment branch, so the
old canonical validation is intentionally stale for a future new build. It is
not rewritten to imply a fresh release. Existing built/installed V2 output is
unaffected.

## Source and controls

`generated/molten_steel.png` is the accepted review-candidate sheet, with SHA-256
`ff1986fa7eb1eb0b163122359de188d8dfa1fae032a1ad8d8f557bdf918cecb4`.
The provenance entry retains the V2 original prompt, the exact V3 edit prompt,
and the stable V2 parent sheet under `revisions/v2/generated/`. The native iron
volcano was an observational style reference only. Its images remain in private,
ignored evidence and are not source/build inputs or distributable content.

The body preserves its aspect ratio and the V2 fit box/baseline, giving visible
dimensions of approximately 3.108 x 3.615 cells. The reviewed mouth pixel
`(518,382)` maps to visual outlet `(0.393,2.5487)`; simulation output stays `(0,1)`.
The study-device locator is `(1.02,0.85)`, placing the bracket's left mounting
plate on the rock while its sensor and meter project to the right.

Optional `visual_marker.max_size` is measured in cells. This sample uses
`[1.4,1.2]`, resulting in a 1.4 x 1.193-cell device. Absent the option, the
original `[0.46,0.62]` default remains. Validation measures the compiled tracker
size; it does not stretch or paint the source image. All 117 frames, 370 elements
and the required `inactive`, `shake`, `erupt`, `tracker`, `ui` and
`geotracker_target` contract remain intact.

## Reproduce the review

Run from the repository root after setting up the pinned authoring tools:

```powershell
python original-art/build_animations.py build --manifest revisions/v3/manifest.json --work-dir build/prototypes/v3 --ids molten_steel
python original-art/build_animations.py validate --manifest revisions/v3/manifest.json --work-dir build/prototypes/v3
python original-art/revisions/v3/render_sample.py --reference-dir evidence/native-visual-reference
python original-art/revisions/v3/render_sample.py --compact-only
python -m unittest discover -s original-art -p test_pipeline.py -v
```

Do not pass `--require-complete` for this single-source study. The comparison
command needs a private, locally extracted native reference; no native reference
is shipped with the source repository. Compilation and ordinary state previews
do not need it. The V2 comparison reads the existing canonical compiled output;
it does not rebuild that output or change its validation report.

All sample output is under `original-art/build/prototypes/v3/`:

- `sources/molten_steel/`: extracted original parts, editable SCML and source metadata.
- `build/runtime/anim/assets/oni_original_molten_steel/`: actual compiled triplet.
- `build/validation.json`: one validated set, reviewed provenance, measured size and hashes.
- `previews/molten_steel/states.png`: four actual-runtime states at 64 pixels per cell.
- `previews/molten_steel/native-v2-v3-comparison.png`: private same-scale inactive/studied comparison.
- `previews/molten_steel/compact-comparison.png`: tighter 960x652 comparison with Chinese
  headings when a local Chinese font is available, still exactly 64 pixels per cell.
- `previews/molten_steel/compact-comparison.json`: visible bounds over every inactive
  and studied frame, checked against the shared x[-2.5,2.5], y[-1,3.4] viewport.
- `previews/molten_steel/detail.png`: enlarged runtime renders at 106.67 pixels per cell.
- `previews/molten_steel/lifecycle.gif`: 512x552, 64 pixels per cell, 11.6-second review sequence.
- `previews/molten_steel/review-sequence.json`: clip order, review durations and pending status.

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

Before/after hashes in the ignored `build/prototypes/v3/isolation-before.json`
and `isolation-after.json` cover 787 existing repository files: canonical art,
prompts, source SCML, runtime, previews, validation, patch/version files, existing
package and release 1.0.36.3 output, plus the payload builder. None were changed
or added within those protected trees. Installed-host isolation is checked
separately by the main session; this worker made no host or game actions.

`default-compatibility.json` records a real V2 steel rebuild in the isolated
`control-v2/` directory. All three runtime files are byte-identical to the
canonical V2 files. Eleven pipeline tests pass, including invalid marker-control
rejection and a compiled fixture proving that an explicit larger marker changes
the tracker while preserving the main body clips, atlas and study locator.
Independent checking and user visual acceptance are separate from these offline
checks. No installation or publication is performed by this study.
