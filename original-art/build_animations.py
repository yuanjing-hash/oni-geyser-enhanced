"""Build and independently inspect original geyser animation resources.

Run `python original-art/build_animations.py --help` from the repository root.
The program crops/repacks supplied sprites; animation transforms preserve aspect.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools/python-packages"))
from PIL import Image, ImageDraw

import kanim
import provenance as art_provenance

CONVERTER = ROOT / "tools/kanimal-SE-1.3.31/kanimal-cli.exe"
ASSETS = ROOT / "build/runtime/anim/assets"
WORK_DIR: Path | None = None
PROFILES = {
    "Molten": {"body_width": 320, "body_height": 255, "plume_width": 115, "plume_height": 215,
               "particle_height": 23, "flight_height": 170, "spread": 65},
    "Liquid": {"body_width": 395, "body_height": 170, "plume_width": 150, "plume_height": 145,
               "particle_height": 18, "flight_height": 100, "spread": 90},
    "Gas": {"body_width": 195, "body_height": 300, "plume_width": 170, "plume_height": 250,
            "particle_height": 31, "flight_height": 230, "spread": 30},
}
CLIPS = {"inactive": 32, "shake": 20, "erupt": 40, "tracker": 24, "ui": 1}
FRAME_MS = 50  # integer, uniform 20fps; the game loops the three main clips
# A fixed camera exposes actual in-game scale. All state panels share this
# 8-cell square including native footings below root zero, rather than enlarging
# each asset to fill its own frame. State panels use 64 pixels per game cell.
PREVIEW_VIEWPORT = (-800.0, -1400.0, 800.0, 200.0)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def authoring_sha256() -> str:
    digest=hashlib.sha256()
    for path in (Path(__file__),Path(kanim.__file__)):
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


RUN_AUTHORING_SHA256 = authoring_sha256()


def spec_sha256(spec: dict) -> str:
    return hashlib.sha256(json.dumps(spec,sort_keys=True).encode("utf-8")).hexdigest()


def dump_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def artifact_path(relative: str) -> Path:
    return (WORK_DIR or ROOT) / relative


def visual_body(spec: dict) -> dict:
    """Visual rig controls in game cells, separate from occupied dimensions."""
    profile = PROFILES[spec["shape"]]
    controls = {
        "max_size": [profile["body_width"] / 100, profile["body_height"] / 100],
        "min_size": [0.0, 0.0],
        "pivot": [0.5, 0.0],
        "offset": [0.0, -0.05],
    }
    supplied = spec.get("visual_body", {})
    if not isinstance(supplied, dict) or set(supplied) - controls.keys():
        raise ValueError(f"Unknown visual body controls for {spec['id']}")
    controls.update(supplied)
    for name, pair in controls.items():
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2 or
                not all(isinstance(v, (int, float)) and math.isfinite(v) for v in pair)):
            raise ValueError(f"Invalid visual body {name} for {spec['id']}")
    if any(v <= 0 for v in controls["max_size"]):
        raise ValueError("Visual body maximum size must be positive")
    if any(lo < 0 or lo > hi for lo, hi in zip(controls["min_size"], controls["max_size"])):
        raise ValueError("Visual body minimum size exceeds its maximum")
    if any(not 0 <= v <= 1 for v in controls["pivot"]):
        raise ValueError("Visual body pivot must be inside visible content")
    return controls


def body_geometry(spec: dict, content_bbox) -> dict:
    controls = visual_body(spec)
    x0, y0, x1, y1 = content_bbox
    scale = min(controls["max_size"][0] * 100 / (x1 - x0),
                controls["max_size"][1] * 100 / (y1 - y0))
    width, height = (x1 - x0) * scale / 100, (y1 - y0) * scale / 100
    if any(actual + 0.01 < minimum for actual, minimum in zip((width, height), controls["min_size"])):
        raise ValueError(f"Source aspect ratio cannot meet visual body minimum for {spec['id']}: "
                         f"{width:.3f} x {height:.3f} cells; regenerate the silhouette, do not stretch it")
    px, py = controls["pivot"]
    ox, oy = controls["offset"]
    return {"scale": scale, "size": [width, height],
            "bounds": [ox - px * width, oy - py * height, ox + (1-px)*width, oy + (1-py)*height],
            **controls}


def visual_marker(spec: dict) -> dict:
    """Optional study-device fit box in cells; preserve the V1/V2 default."""
    supplied = spec.get("visual_marker", {})
    if not isinstance(supplied, dict) or set(supplied) - {"max_size"}:
        raise ValueError(f"Unknown visual marker controls for {spec['id']}")
    size = supplied.get("max_size", [0.46, 0.62])
    if (not isinstance(size, (list, tuple)) or len(size) != 2 or
            not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in size)):
        raise ValueError(f"Invalid visual marker maximum size for {spec['id']}")
    return {"max_size": list(size)}


def manifest(path: Path | None = None) -> dict:
    result = json.loads((path or ROOT / "manifest.json").read_text(encoding="utf-8"))
    sets = result["sets"]
    expected_count = result["authoring_contract"].get("original_animation_count", 25)
    if (result["schema_version"] != 1 or type(expected_count) is not int or expected_count <= 0 or
            len(sets) != expected_count or len({x["id"] for x in sets}) != expected_count):
        raise ValueError(f"Expected the reviewed {expected_count}-type manifest")
    if len({x["asset_name"] for x in sets}) != expected_count:
        raise ValueError("Duplicate output animation names")
    for spec in sets:
        visual_body(spec)
        visual_marker(spec)
        outlet=spec.get("visual_outlet",[0,1])
        if (len(outlet)!=2 or not all(math.isfinite(v) for v in outlet) or
            not (-spec["width"]/2 <= outlet[0] <= spec["width"]/2 and 0 <= outlet[1] <= spec["height"])):
            raise ValueError(f"Invalid visual mouth anchor for {spec['id']}")
        tracker = spec.get("visual_tracker", [PROFILES[spec["shape"]]["body_width"]*.0022, .48])
        if len(tracker) != 2 or not all(math.isfinite(v) for v in tracker):
            raise ValueError(f"Invalid study-probe anchor for {spec['id']}")
        reference = spec.get("native_body_reference")
        if reference:
            bounds = reference.get("bounds", [])
            if (len(bounds) != 4 or not all(math.isfinite(v) for v in bounds)
                    or bounds[2] <= bounds[0] or bounds[3] <= bounds[1]):
                raise ValueError(f"Invalid native reference bounds for {spec['id']}")
    return result


def separator(alpha, axis: int, low: float, high: float, preferred: float) -> int:
    """Choose a completely transparent strip, never cut a sprite's alpha."""
    size = alpha.width if axis == 0 else alpha.height
    start, end = int(low * size), int(high * size)
    empty = []
    for coordinate in range(start, end):
        box = (coordinate, 0, coordinate + 1, alpha.height) if axis == 0 else (0, coordinate, alpha.width, coordinate + 1)
        if alpha.crop(box).getbbox() is None:
            empty.append(coordinate)
    runs = []
    for coordinate in empty:
        if runs and coordinate == runs[-1][1]:
            runs[-1][1] += 1
        else:
            runs.append([coordinate, coordinate + 1])
    # Generated transparency may contain isolated alpha=1 specks in an otherwise
    # empty gap. A single entirely alpha-zero row/column is still a safe cut and
    # preserves even those faint pixels on their original side of the separator.
    runs = [run for run in runs if run[1] > run[0]]
    if not runs:
        raise ValueError(f"No safe transparent separator on axis {axis} between {low:.0%} and {high:.0%}; regenerate sheet")
    # Prefer a sufficiently wide band near the requested boundary, not blank outer margin.
    run = min(runs, key=lambda r: abs((r[0] + r[1]) / 2 - preferred * size))
    return (run[0] + run[1]) // 2


def split_on_seam(image, axis: int, low: float, high: float, preferred: float):
    """Partition sprites without deleting, repainting or duplicating source pixels.

    A continuous seam may wind between disconnected components whose rectangular
    bounds overlap. Pixels with alpha < 16 remain intact on exactly one side;
    the seam never crosses an alpha >= 16 pixel or its immediate neighbour.
    """
    alpha = image.getchannel("A")
    try:
        coordinate = separator(alpha, axis, low, high, preferred)
        path = [coordinate] * (image.height if axis == 0 else image.width)
        description = coordinate
    except ValueError:
        visible = alpha.point(lambda a: 255 if a >= 16 else 0)
        try:
            coordinate = separator(visible, axis, low, high, preferred)
            path = [coordinate] * (image.height if axis == 0 else image.width)
            description = {"kind": "faint-alpha-seam", "coordinate": coordinate}
        except ValueError:
            oriented = visible if axis == 0 else visible.transpose(Image.Transpose.TRANSPOSE)
            width, height = oriented.size
            start, end = int(width * low), int(width * high)
            count = end - start
            pixels = oriented.tobytes()
            costs = [0.0] * count
            parents = []
            for y in range(height):
                row = pixels[y*width:(y+1)*width]
                next_costs = [math.inf] * count
                previous = bytearray(count)
                for i in range(count):
                    x = start + i
                    if row[x-1] or row[x]:
                        continue
                    candidates = [(costs[j] + 0.25*abs(j-i), j) for j in range(max(0,i-1),min(count,i+2))]
                    best, parent = min(candidates)
                    next_costs[i] = best + abs(x-preferred*width)
                    previous[i] = parent-i+1
                if not any(math.isfinite(value) for value in next_costs):
                    raise ValueError(f"No safe transparent separator on axis {axis}; visible components touch or separation is ambiguous")
                costs = next_costs
                parents.append(previous)
            index = min(range(count), key=costs.__getitem__)
            path = [0] * height
            for y in range(height-1,-1,-1):
                path[y] = start + index
                index += parents[y][index]-1
            description = {"kind": "continuous-alpha-seam", "coordinates": path}
    # Binary ownership masks preserve original RGBA values, including all faint
    # transparency. Extraction is a partition, never a background-removal pass.
    mask = Image.new("L",image.size,0)
    draw = ImageDraw.Draw(mask)
    for coordinate, cut in enumerate(path):
        if axis == 0:
            draw.line((0,coordinate,cut-1,coordinate),fill=255)
        else:
            draw.line((coordinate,0,coordinate,cut-1),fill=255)
    empty = Image.new("RGBA",image.size,(0,0,0,0))
    return Image.composite(image,empty,mask), Image.composite(empty,image,mask), description


def extract_parts(sheet_path: Path, destination: Path) -> tuple[dict, dict]:
    image = Image.open(sheet_path).convert("RGBA")
    if image.width != image.height or min(image.size) < 512:
        raise ValueError(f"Expected a square sheet at least 512px: {sheet_path}")
    alpha = image.getchannel("A")
    if alpha.getextrema() != (0, 255):
        raise ValueError(f"Sheet must contain fully transparent background and opaque artwork: {sheet_path}")
    visible_box=alpha.point(lambda a:255 if a>=16 else 0).getbbox()
    if visible_box is None or min(visible_box[0],visible_box[1],image.width-visible_box[2],image.height-visible_box[3])<4:
        raise ValueError(f"Visible artwork touches the sheet edge; inspect/regenerate {sheet_path.name}")
    body, right, xsplit = split_on_seam(image, 0, 0.52, 0.80, 0.625)
    plume, lower, ysplit1 = split_on_seam(right, 1, 0.38, 0.62, 0.50)
    particle, marker, ysplit2 = split_on_seam(lower, 1, 0.65, 0.87, 0.75)
    regions = {"body":body,"plume":plume,"particle":particle,"marker":marker}
    destination.mkdir(parents=True, exist_ok=True)
    parts, metadata = {}, {"sheet_size": list(image.size), "separators": [xsplit, ysplit1, ysplit2], "parts": {}}
    source_alpha_sum = sum(alpha.getdata())
    cropped_alpha_sum = 0
    for name, region in regions.items():
        bbox = region.getchannel("A").getbbox()
        if bbox is None:
            raise ValueError(f"Missing {name} sprite in {sheet_path.name}")
        sprite = region.crop(bbox)
        if min(sprite.size) < 12:
            raise ValueError(f"Unexpectedly tiny {name} sprite")
        # Every original visible pixel must survive extraction, including faint edges.
        cropped_alpha_sum += sum(sprite.getchannel("A").getdata())
        path = destination / f"{name}_0.png"
        sprite.save(path)
        # Alpha=1 background specks are retained in the exported image, but must
        # not shift its physical pivot or shrink the visible body to fit margins.
        content_bbox = sprite.getchannel("A").point(lambda a: 255 if a >= 16 else 0).getbbox()
        if content_bbox is None:
            raise ValueError(f"No visible {name} artwork")
        sprite.info["content_bbox"] = content_bbox
        parts[name] = sprite
        metadata["parts"][name] = {"crop": list(bbox),
                                  "size": list(sprite.size), "content_bbox": list(content_bbox), "sha256": sha256(path)}
    if cropped_alpha_sum != source_alpha_sum:
        raise ValueError("Sprite extraction lost visible alpha pixels")
    # The game requests this invisible locator symbol through Studyable/MeterController.
    anchor = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    anchor.save(destination / "geotracker_target_0.png")
    parts["geotracker_target"] = anchor
    metadata["visible_alpha_preserved"] = True
    return parts, metadata


def fit(image, width: float, height: float) -> float:
    x0,y0,x1,y1=image.info.get("content_bbox",(0,0,image.width,image.height))
    return min(width / (x1-x0), height / (y1-y0))


def pose(name: str, clip: str, frame: int, count: int, parts: dict, spec: dict, instance=0) -> dict:
    """Newly authored motion; all dimensions here are SCML pixels, 100 per cell."""
    shape = spec["shape"]
    profile = PROFILES[shape]
    phase = 2 * math.pi * frame / count
    outlet = spec.get("visual_outlet", [0, 1])
    outlet_x,outlet_y=outlet[0]*100,outlet[1]*100
    body = body_geometry(spec, parts["body"].info.get("content_bbox", (0, 0, *parts["body"].size)))
    if name == "body":
        shake = (1.4 * math.sin(phase * 5) + 0.4 * math.sin(phase * 3)) if clip == "shake" else 0.0
        if clip == "erupt":
            shake = 0.55 * math.sin(phase * 5)
        return {"x": body["offset"][0]*100 + shake, "y": body["offset"][1]*100,
                "scale_x": body["scale"], "scale_y": body["scale"],
                "angle": 0.18 * math.sin(phase * 5) if clip == "shake" else 0.0, "a": 1.0}
    if name == "geotracker_target":
        tracker = spec.get("visual_tracker", [profile["body_width"]*.0022, .48])
        return {"x": tracker[0]*100, "y": tracker[1]*100, "scale_x": 1, "scale_y": 1, "angle": 0, "a": 0}
    if name == "marker":
        max_size = visual_marker(spec)["max_size"]
        scale = fit(parts[name], max_size[0]*100, max_size[1]*100)
        return {"x": 0, "y": 0, "scale_x": scale, "scale_y": scale,
                "angle": 1.6 * math.sin(phase), "a": 1}
    if name == "plume":
        scale = fit(parts[name], profile["plume_width"], profile["plume_height"])
        pulse = 1.0 + 0.065 * math.sin(phase * 3) + 0.025 * math.sin(phase * 7)
        return {"x": outlet_x + 3.0 * math.sin(phase * 2), "y": outlet_y, "scale_x": scale * pulse,
                "scale_y": scale * pulse, "angle": 2.0 * math.sin(phase * 2), "a": 0.94 + 0.06 * math.sin(phase * 3)}
    if name == "particle":
        t = (frame / count + instance / 3.0) % 1.0
        bounds = parts[name].info.get("content_bbox", (0,0,*parts[name].size))
        scale = profile["particle_height"] / (bounds[3]-bounds[1])
        fade = math.sin(math.pi * t) ** 0.65
        if shape == "Gas":
            x = profile["spread"] * math.sin(2 * math.pi * t + instance * 2)
            y = outlet_y + profile["flight_height"] * t
            grow = 0.7 + 0.65 * t
        else:
            direction = -1 if instance % 2 == 0 else 1
            x = direction * profile["spread"] * math.sin(math.pi * t) * (0.7 + instance * 0.15)
            y = outlet_y + profile["flight_height"] * 4 * t * (1 - t)
            grow = 0.8 + 0.25 * math.sin(math.pi * t)
        return {"x": outlet_x + x, "y": y, "scale_x": scale * grow, "scale_y": scale * grow,
                "angle": (t - 0.5) * (25 if shape == "Gas" else 80), "a": fade}
    raise ValueError(name)


def write_scml(spec: dict, parts: dict, destination: Path) -> Path:
    root = ET.Element("spriter_data", scml_version="1.0", generator="OriginalGeyserAuthor", generator_version="1")
    folder = ET.SubElement(root, "folder", id="0")
    names = list(parts)
    file_ids = {name: index for index, name in enumerate(names)}
    for name, index in file_ids.items():
        image = parts[name]
        x0,y0,x1,y1=image.info.get("content_bbox",(0,0,image.width,image.height))
        local_pivot = visual_body(spec)["pivot"] if name == "body" else [0.5, 0.0]
        pivot_x=(x0+(x1-x0)*local_pivot[0])/image.width
        pivot_y=1-(y1-(y1-y0)*local_pivot[1])/image.height
        ET.SubElement(folder, "file", id=str(index), name=f"{name}_0.png", width=str(image.width), height=str(image.height),
                      pivot_x=f"{pivot_x:.8f}", pivot_y=f"{pivot_y:.8f}")
    entity = ET.SubElement(root, "entity", id="0", name=spec["asset_name"])
    for animation_id, (clip, frame_count) in enumerate(CLIPS.items()):
        animation = ET.SubElement(entity, "animation", id=str(animation_id), name=clip,
                                  length=str(frame_count * FRAME_MS), interval=str(FRAME_MS), looping="true")
        if clip == "tracker":
            objects = [("marker", 0, 1)]
        else:
            objects = [("body", 0, 2), ("geotracker_target", 0, 9)]
            if clip == "erupt":
                # Whole body sprites include both front and rear rim. Drawing the
                # jet behind that opaque sprite incorrectly moves the apparent
                # outlet to the rear ridge. Place its base at the audited visual
                # mouth; this does not alter Geyser.outputOffset or simulation.
                objects += [("plume", 0, 3)] + [("particle", i, 4+i) for i in range(3)]
        mainline = ET.SubElement(animation, "mainline")
        timelines = [ET.SubElement(animation, "timeline", id=str(i), name=f"{name}_{instance}", object_type="sprite")
                     for i, (name, instance, zindex) in enumerate(objects)]
        for frame in range(frame_count):
            key = ET.SubElement(mainline, "key", id=str(frame), time=str(frame * FRAME_MS))
            for i, (name, instance, zindex) in enumerate(objects):
                state = pose(name, clip, frame, frame_count, parts, spec, instance)
                ET.SubElement(key, "object_ref", id=str(i), timeline=str(i), key=str(frame), z_index=str(zindex), a=f"{state.pop('a'):.8f}")
                timeline_key = ET.SubElement(timelines[i], "key", id=str(frame), time=str(frame * FRAME_MS), spin="1")
                ET.SubElement(timeline_key, "object", folder="0", file=str(file_ids[name]),
                              **{key:f"{value:.8f}" for key,value in state.items()})
    ET.indent(root, space="  ")
    path = destination / f"{spec['asset_name']}.scml"
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
    return path


def normalize_bounds(build: dict, path: Path) -> None:
    """Correct converter frame bounds from actual geometry, without altering motion.

    Game KGlobalAnimParser consumes raw centers/extents at 0.005 units per pixel.
    Converter 1.3.31 computes its SCML bounds from untransformed corner copies.
    """
    anim = kanim.read_anim(path)
    data = bytearray(path.read_bytes())
    # Upstream writes these ignored-by-game aggregate counters as zero. Populate
    # truthful totals so independent tools can verify every record without guessing.
    all_frames = [f for c in anim["clips"].values() for f in c["frames"]]
    struct.pack_into("<ii", data, 8, sum(len(f["elements"]) for f in all_frames), len(all_frames))
    for clip in anim["clips"].values():
        for frame in clip["frames"]:
            points = [p for e in frame["elements"] if e["color"][3] > 0 for p in kanim.corners(build, e)]
            if not points:
                raise ValueError("Frame has no visible geometry")
            x0,y0 = min(x for x,y in points),min(y for x,y in points)
            x1,y1 = max(x for x,y in points),max(y for x,y in points)
            struct.pack_into("<4f", data, frame["offset"], (x0+x1)/2,(y0+y1)/2,x1-x0,y1-y0)
    path.write_bytes(data)


def compile_set(spec: dict, preview=True) -> dict:
    source = ROOT / spec["source"]
    if not source.is_file():
        raise FileNotFoundError(source)
    folder = artifact_path("sources") / spec["id"]
    parts, extraction = extract_parts(source, folder)
    scml = write_scml(spec, parts, folder)
    dump_json(folder / "source.json", {"id": spec["id"], "source": spec["source"], "source_sha256": sha256(source),
              "authoring_sha256": RUN_AUTHORING_SHA256, "spec_sha256":spec_sha256(spec),
              "authoring": "independent original motion; transparent sprite extraction only", **extraction})
    output = ASSETS / spec["asset_name"]
    output.mkdir(parents=True, exist_ok=True)
    command = [str(CONVERTER), "kanim", str(scml), "--output", str(output), "--strict"]
    result = subprocess.run(command, cwd=folder, capture_output=True, text=True)
    (folder / "compiler-output.txt").write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"Converter failed for {spec['id']}: {result.stdout}\n{result.stderr}")
    build = kanim.read_build(output / f"{spec['asset_name']}_build.bytes")
    normalize_bounds(build, output / f"{spec['asset_name']}_anim.bytes")
    record = validate_set(spec)
    if preview:
        make_preview(spec)
    return record


def provenance_verified(spec: dict) -> bool:
    return art_provenance.inspect(ROOT, spec)["verified"]


def validate_set(spec: dict) -> dict:
    name = spec["asset_name"]
    folder = ASSETS / name
    build = kanim.read_build(folder / f"{name}_build.bytes")
    anim = kanim.read_anim(folder / f"{name}_anim.bytes")
    atlas = Image.open(folder / f"{name}.png").convert("RGBA")
    source_info = json.loads((artifact_path("sources") / spec["id"] / "source.json").read_text(encoding="utf-8"))
    source_hash = sha256(ROOT / spec["source"])
    if source_info["source_sha256"] != source_hash:
        raise ValueError(f"Source changed after compilation: {spec['id']}")
    if source_info.get("authoring_sha256") != authoring_sha256():
        raise ValueError(f"Authoring code changed after compilation; rebuild {spec['id']}")
    if source_info.get("spec_sha256") != spec_sha256(spec):
        raise ValueError(f"Animation specification changed after compilation; rebuild {spec['id']}")
    report = kanim.validate(build, anim, atlas.size)
    if build["name"] != name:
        raise ValueError("Build animation name does not match manifest")
    expected_body = body_geometry(spec, source_info["parts"]["body"]["content_bbox"])
    actual_body = kanim.world_bounds(kanim.visible_points(
        build, anim["clips"]["inactive"]["frames"][0], atlas, symbols={"body"}))
    if any(abs(actual-expected) > 0.015 for actual, expected in zip(actual_body, expected_body["bounds"])):
        raise ValueError(f"Compiled body scale/pivot differs from source controls: {spec['id']}")
    locator = next(element for element in anim["clips"]["inactive"]["frames"][0]["elements"]
                   if build["names"][element["symbol"]] == "geotracker_target")
    study_anchor = [locator["matrix"][4]/200, -locator["matrix"][5]/200]
    expected_tracker = spec.get("visual_tracker", [PROFILES[spec["shape"]]["body_width"]*.0022, .48])
    if any(abs(actual-expected) > .001 for actual,expected in zip(study_anchor,expected_tracker)):
        raise ValueError("Compiled study probe anchor differs from authoring controls")
    marker_bounds = kanim.world_bounds(kanim.visible_points(
        build, anim["clips"]["tracker"]["frames"][0], atlas, symbols={"marker"}))
    marker_size = [marker_bounds[2]-marker_bounds[0], marker_bounds[3]-marker_bounds[1]]
    mx0,my0,mx1,my1 = source_info["parts"]["marker"]["content_bbox"]
    maximum = visual_marker(spec)["max_size"]
    marker_scale = min(maximum[0]/(mx1-mx0), maximum[1]/(my1-my0))
    expected_marker = [(mx1-mx0)*marker_scale, (my1-my0)*marker_scale]
    if any(abs(actual-expected) > .015 for actual,expected in zip(marker_size,expected_marker)):
        raise ValueError("Compiled study device size differs from authoring controls")
    # Full active loops must animate. An all-static payload is not a completed animation.
    for clip_name in ("shake", "erupt", "tracker"):
        frames = anim["clips"][clip_name]["frames"]
        if len(frames) < 8 or frames[0]["elements"] == frames[len(frames)//4]["elements"]:
            raise ValueError(f"Static-only {clip_name} clip")
    for clip in anim["clips"].values():
        for frame in clip["frames"]:
            x,y,w,h = frame["bounds"]
            if not all(math.isfinite(v) for v in (x,y,w,h)) or min(w,h) <= 0:
                raise ValueError("Invalid frame bounds")
            for e in frame["elements"]:
                if e["color"][3] <= 0: continue
                for px,py in kanim.corners(build,e):
                    if not (x-w/2-0.01 <= px <= x+w/2+0.01 and y-h/2-0.01 <= py <= y+h/2+0.01):
                        raise ValueError("Frame culling bounds clip visible geometry")
    provenance = art_provenance.inspect(ROOT, spec)
    return {"id":spec["id"], "asset_name":name, "source_sha256":source_hash,
            "diagnostic":False, "provenance_verified":provenance["verified"],
            "provenance_sha256":provenance["sha256"],"provenance_error":provenance["error"],
            "authoring_sha256":authoring_sha256(),
            "spec_sha256":spec_sha256(spec),"visual_outlet":spec.get("visual_outlet",[0,1]),"simulation_outlet":[0,1],
            "body_visible_bounds":actual_body,"body_visible_size":expected_body["size"],
            "visual_body":visual_body(spec),"study_anchor":study_anchor,
            "visual_marker":visual_marker(spec),"marker_visible_size":marker_size,
            "files":{p.name:sha256(p) for p in (folder/f"{name}.png",folder/f"{name}_build.bytes",folder/f"{name}_anim.bytes")}, **report}


def render_at_game_scale(build: dict, frame: dict, atlas, spec: dict, size=(512,512)):
    rgba=kanim.render_frame(build,frame,atlas,PREVIEW_VIEWPORT,size=size)
    image=Image.new("RGBA",size,(28,36,45,255))
    draw=ImageDraw.Draw(image)
    pixels_per_cell=size[0]/8
    origin_x=size[0]/2
    origin_y=size[1]*7/8
    for cell in range(-4,5):
        x=origin_x+cell*pixels_per_cell
        draw.line((x,0,x,size[1]),fill=(44,53,63,255))
    for cell in range(-1,8):
        y=origin_y-cell*pixels_per_cell
        draw.line((0,y,size[0],y),fill=(44,53,63,255))
    draw.line((0,origin_y,size[0],origin_y),fill=(138,149,157,255),width=2)
    draw.text((5,origin_y-15),"root y=0",fill=(159,171,181,255))
    half_width=spec["width"]*pixels_per_cell/2
    draw.rectangle((origin_x-half_width,origin_y-spec["height"]*pixels_per_cell,
                    origin_x+half_width,origin_y),outline=(82,100,119,255))
    reference=spec.get("native_body_reference")
    if reference:
        x0,y0,x1,y1=reference["bounds"]
        draw.rectangle((origin_x+x0*pixels_per_cell,origin_y-y1*pixels_per_cell,
                        origin_x+x1*pixels_per_cell,origin_y-y0*pixels_per_cell),outline=(154,121,77,255),width=2)
    image.alpha_composite(rgba)
    return image.convert("RGB")


def make_preview(spec: dict):
    name = spec["asset_name"]
    folder = ASSETS / name
    build = kanim.read_build(folder / f"{name}_build.bytes")
    anim = kanim.read_anim(folder / f"{name}_anim.bytes")
    atlas = Image.open(folder / f"{name}.png").convert("RGBA")
    kanim.validate(build, anim, atlas.size)
    body_bounds = kanim.world_bounds(kanim.visible_points(
        build, anim["clips"]["inactive"]["frames"][0], atlas, symbols={"body"}))
    previews = artifact_path("previews") / spec["id"]
    previews.mkdir(parents=True, exist_ok=True)
    poster = Image.new("RGB",(512*4,560),(28,36,45))
    poster_draw = ImageDraw.Draw(poster)
    palette_source=Image.new("RGBA",atlas.size,(28,36,45,255))
    palette_source.alpha_composite(atlas)
    gif_palette=palette_source.convert("RGB").quantize(colors=255,method=Image.Quantize.FASTOCTREE)

    def attached_frame(clip_name,frame):
        if clip_name != "tracker": return frame
        # Match Studyable's meter attachment instead of drawing the flag at origin.
        body_frame=anim["clips"]["inactive"]["frames"][0]
        target=next(e for e in body_frame["elements"] if build["names"][e["symbol"]]=="geotracker_target")
        shifted=[]
        for element in frame["elements"]:
            element=dict(element); matrix=list(element["matrix"])
            matrix[4]+=target["matrix"][4]; matrix[5]+=target["matrix"][5]
            element["matrix"]=matrix; shifted.append(element)
        return {"elements":shifted+body_frame["elements"]}

    def render_preview(frame,size):
        return render_at_game_scale(build,frame,atlas,spec,size)

    for index, clip_name in enumerate(("inactive","shake","erupt","tracker")):
        clip=anim["clips"][clip_name]
        rendered=[]
        frame_cache={}
        stride=1 if clip_name=="shake" else 2
        indices=range(0,len(clip["frames"]),stride) if clip_name!="inactive" else [0]
        for frame_index in indices:
            frame=attached_frame(clip_name,clip["frames"][frame_index])
            frame_key=json.dumps(frame["elements"],sort_keys=True)
            if frame_key not in frame_cache:
                image=render_preview(frame,(384,384))
                frame_cache[frame_key]=image.quantize(palette=gif_palette,dither=Image.Dither.NONE)
            rendered.append(frame_cache[frame_key])
        duration=round(1000/clip["rate"]*(len(clip["frames"]) if clip_name=="inactive" else stride))
        rendered[0].save(previews/f"{clip_name}.gif",save_all=True,append_images=rendered[1:],duration=duration,loop=0,disposal=2,optimize=False)
        still=render_preview(attached_frame(clip_name,clip["frames"][len(clip["frames"])//4]),(512,512))
        poster.paste(still,(index*512,40))
        poster_draw.text((index*512+20,15),"studied / tracker" if clip_name=="tracker" else clip_name,fill=(235,240,244))
    poster.save(previews/"states.png")
    dump_json(previews/"scale.json", {"viewport_cells":[-4,-1,4,7],
              "state_panel_pixels_per_cell":64,"body_visible_bounds":body_bounds,
              "body_visible_size":[body_bounds[2]-body_bounds[0],body_bounds[3]-body_bounds[1]],
              "footprint":[spec["width"],spec["height"]],"visual_outlet":spec.get("visual_outlet",[0,1]),
              "native_body_reference":spec.get("native_body_reference")})


def make_native_comparison(spec: dict, reference_dir: Path):
    """Private review only: render installed native art beside the new output.

    Reference textures are read in place and never copied to runtime assets.
    The resulting comparison stays in the ignored authoring preview directory.
    """
    native_name=spec["native_body_reference"]["animation"]
    name=spec["asset_name"]
    output=Image.new("RGB",(1024,560),(28,36,45))
    draw=ImageDraw.Draw(output)
    for index,(key,folder,atlas_name,label) in enumerate((
            (native_name,reference_dir,f"{native_name}_0.png",f"Native: {native_name}"),
            (name,ASSETS/name,f"{name}.png",f"Original: {spec['id']}"))):
        build=kanim.read_build(folder/f"{key}_build.bytes")
        anim=kanim.read_anim(folder/f"{key}_anim.bytes")
        with Image.open(folder/atlas_name) as image:
            atlas=image.convert("RGBA")
        frame=anim["clips"]["inactive"]["frames"][0]
        # Studyable hides the target symbol on the main anim controller. The
        # studied device is a separate tracker meter, not part of inactive art.
        frame={**frame,"elements":[element for element in frame["elements"]
               if build["symbols"][element["symbol"]]["name"] != "geotracker_target"]}
        output.paste(render_at_game_scale(build,frame,atlas,spec),(index*512,40))
        draw.text((index*512+12,10),label,fill=(235,240,244))
        draw.text((index*512+12,25),"64 px/cell; amber = measured native body bounds",fill=(180,190,200))
    destination=artifact_path("previews")/spec["id"]
    destination.mkdir(parents=True,exist_ok=True)
    output.save(destination/"native-comparison.png")


def overview(specs: list[dict]):
    """Same-scale contact sheets of actual inactive and eruption frames."""
    available=[s for s in specs if (artifact_path("previews")/s["id"]/"states.png").is_file()]
    if not available: return
    width,height=400,430
    for clip_index,filename in ((0,"inactive-overview.png"),(2,"overview.png")):
        image=Image.new("RGB",(width*5,height*math.ceil(len(available)/5)),(28,36,45))
        draw=ImageDraw.Draw(image)
        for index,spec in enumerate(available):
            with Image.open(artifact_path("previews")/spec["id"]/"states.png") as states:
                view=states.crop((clip_index*512,40,(clip_index+1)*512,552)).resize((400,400),Image.Resampling.LANCZOS)
            x,y=(index%5)*width,(index//5)*height
            image.paste(view,(x,y+30)); draw.text((x+8,y+8),spec["id"],fill=(235,240,244))
        image.save(artifact_path(f"previews/{filename}"))


def validation_report(specs: list[dict], require_complete=False) -> dict:
    records, errors = [],[]
    for spec in specs:
        try:
            records.append(validate_set(spec))
        except (ValueError,FileNotFoundError,KeyError) as error:
            errors.append({"id":spec["id"],"error":str(error)})
    complete = len(records) == len(specs) and not errors and all(x["provenance_verified"] for x in records)
    report={"schema_version":1,"status":"passed" if complete else "incomplete","diagnostic":False,
            "toolchain":"kanimal-SE 1.3.31; independent parser; normalized frame bounds", "sets":records,"errors":errors}
    dump_json(artifact_path("build/validation.json"),report)
    if require_complete and not complete:
        raise ValueError(f"Original animation validation incomplete: {len(records)}/{len(specs)}, {len(errors)} errors, "
                         f"{sum(x['provenance_verified'] for x in records)} reviewed sources")
    return report


def main():
    global WORK_DIR, ASSETS
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("build","validate","preview","compare"))
    parser.add_argument("--ids",nargs="*")
    parser.add_argument("--available",action="store_true",help="Build available source sheets while the batch is being authored")
    parser.add_argument("--no-preview",action="store_true")
    parser.add_argument("--require-complete",action="store_true")
    parser.add_argument("--manifest",type=Path,help="Alternate manifest, relative to original-art")
    parser.add_argument("--work-dir",type=Path,help="Isolate sources/build/previews under this original-art directory")
    parser.add_argument("--reference-dir",type=Path,help="Private native Kanim directory for compare; never packaged")
    args=parser.parse_args()
    def local_path(path):
        resolved=(ROOT/path).resolve()
        if not resolved.is_relative_to(ROOT):
            raise ValueError("Alternate authoring paths must stay inside original-art")
        return resolved
    manifest_path=local_path(args.manifest) if args.manifest else ROOT/"manifest.json"
    if manifest_path != ROOT/"manifest.json" and not args.work_dir:
        raise ValueError("Alternate manifests require --work-dir so prototype writes cannot replace canonical output")
    if args.work_dir:
        isolated=local_path(args.work_dir)
        if not isolated.is_relative_to(ROOT/"build"):
            raise ValueError("Isolated --work-dir must be under original-art/build")
        WORK_DIR=isolated
        ASSETS=artifact_path("build/runtime/anim/assets")
    specs=manifest(manifest_path)["sets"]
    selected=[s for s in specs if not args.ids or s["id"] in args.ids]
    if args.ids and set(args.ids)!={s["id"] for s in selected}:
        raise ValueError("Unknown requested IDs")
    if args.command=="build":
        if not CONVERTER.is_file():
            raise FileNotFoundError("Run setup-tools.ps1 before compiling animations")
        for spec in selected:
            if args.available and not (ROOT/spec["source"]).is_file():
                continue
            record=compile_set(spec,not args.no_preview)
            print(f"BUILT {spec['id']}: {record['frames']} frames, {record['elements']} elements",flush=True)
    elif args.command=="preview":
        for spec in selected:
            make_preview(spec)
    elif args.command=="compare":
        if not args.reference_dir:
            raise ValueError("Native comparison requires --reference-dir")
        for spec in selected:
            make_native_comparison(spec,args.reference_dir)
    if not args.no_preview:
        overview(specs)
    report=validation_report(specs,args.require_complete)
    print(f"Validation {report['status']}: {len(report['sets'])}/{len(specs)} compiled sets")


if __name__ == "__main__":
    main()
