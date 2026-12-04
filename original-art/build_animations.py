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

CONVERTER = ROOT / "tools/kanimal-SE-1.3.31/kanimal-cli.exe"
ASSETS = ROOT / "build/runtime/anim/assets"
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


def manifest() -> dict:
    result = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    sets = result["sets"]
    if result["schema_version"] != 1 or len(sets) != 25 or len({x["id"] for x in sets}) != 25:
        raise ValueError("Expected the reviewed 25-type manifest")
    if len({x["asset_name"] for x in sets}) != 25:
        raise ValueError("Duplicate output animation names")
    for spec in sets:
        outlet=spec.get("visual_outlet",[0,1])
        if (len(outlet)!=2 or not all(math.isfinite(v) for v in outlet) or
            not (-spec["width"]/2 <= outlet[0] <= spec["width"]/2 and 0 <= outlet[1] <= spec["height"])):
            raise ValueError(f"Invalid visual mouth anchor for {spec['id']}")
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


def pose(name: str, clip: str, frame: int, count: int, parts: dict, shape: str, instance=0, outlet=(0,1)) -> dict:
    """Newly authored motion; all dimensions here are SCML pixels, 100 per cell."""
    profile = PROFILES[shape]
    phase = 2 * math.pi * frame / count
    outlet_x,outlet_y=outlet[0]*100,outlet[1]*100
    body_scale = fit(parts["body"], profile["body_width"], profile["body_height"])
    if name == "body":
        shake = (1.4 * math.sin(phase * 5) + 0.4 * math.sin(phase * 3)) if clip == "shake" else 0.0
        if clip == "erupt":
            shake = 0.55 * math.sin(phase * 5)
        return {"x": shake, "y": -5.0, "scale_x": body_scale, "scale_y": body_scale,
                "angle": 0.18 * math.sin(phase * 5) if clip == "shake" else 0.0, "a": 1.0}
    if name == "geotracker_target":
        return {"x": profile["body_width"] * 0.22, "y": 48.0, "scale_x": 1, "scale_y": 1, "angle": 0, "a": 0}
    if name == "marker":
        scale = fit(parts[name], 46.0, 62.0)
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
        pivot_x=(x0+x1)/2/image.width
        pivot_y=1-y1/image.height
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
                state = pose(name, clip, frame, frame_count, parts, spec["shape"], instance,spec.get("visual_outlet",[0,1]))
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
    folder = ROOT / "sources" / spec["id"]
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
    path = ROOT / "generated/provenance.json"
    if not path.is_file():
        return False
    data = json.loads(path.read_text(encoding="utf-8"))
    matches = [entry for entry in data.get("sets",[]) if entry.get("id") == spec["id"]]
    if len(matches) != 1:
        return False
    entry = matches[0]
    prompt = ROOT / entry.get("prompt_file", "missing-prompt")
    return (data.get("schema_version") == 1 and entry.get("generator") == "image_gen" and entry.get("reviewed") is True
            and entry.get("source_sha256","").lower() == sha256(ROOT / spec["source"])
            and prompt.is_file() and bool(prompt.read_text(encoding="utf-8").strip()))


def validate_set(spec: dict) -> dict:
    name = spec["asset_name"]
    folder = ASSETS / name
    build = kanim.read_build(folder / f"{name}_build.bytes")
    anim = kanim.read_anim(folder / f"{name}_anim.bytes")
    atlas = Image.open(folder / f"{name}.png").convert("RGBA")
    source_info = json.loads((ROOT / "sources" / spec["id"] / "source.json").read_text(encoding="utf-8"))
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
    return {"id":spec["id"], "asset_name":name, "source_sha256":source_hash,
            "diagnostic":False, "provenance_verified":provenance_verified(spec), "authoring_sha256":authoring_sha256(),
            "spec_sha256":spec_sha256(spec),"visual_outlet":spec.get("visual_outlet",[0,1]),"simulation_outlet":[0,1],
            "files":{p.name:sha256(p) for p in (folder/f"{name}.png",folder/f"{name}_build.bytes",folder/f"{name}_anim.bytes")}, **report}


def make_preview(spec: dict):
    name = spec["asset_name"]
    folder = ASSETS / name
    build = kanim.read_build(folder / f"{name}_build.bytes")
    anim = kanim.read_anim(folder / f"{name}_anim.bytes")
    atlas = Image.open(folder / f"{name}.png").convert("RGBA")
    # Shared camera for whole lifecycle, retaining a visible floor reference.
    kanim.validate(build, anim, atlas.size)
    # Camera uses visible artwork, while game culling bounds conservatively retain
    # every packed pixel, including generated near-transparent background specks.
    points=[]
    sprite_boxes={}
    for clip in anim["clips"].values():
        for frame in clip["frames"]:
            for element in frame["elements"]:
                if element["color"][3] < 0.05: continue
                sf=kanim.symbol_frame(build,element)
                symbol_key=(element["symbol"],element["index"])
                if symbol_key not in sprite_boxes:
                    x1,y1,x2,y2=sf["uv"]
                    sprite=atlas.crop((round(x1*atlas.width),round(y1*atlas.height),round(x2*atlas.width),round(y2*atlas.height)))
                    sprite_boxes[symbol_key]=sprite.getchannel("A").point(lambda a:255 if a>=16 else 0).getbbox()
                bbox=sprite_boxes[symbol_key]
                if bbox is None: continue
                px,py=sf["pivot"]; w,h=sf["size"]
                a,b,c,d,tx,ty=element["matrix"]
                for xx,yy in ((bbox[0],bbox[1]),(bbox[2],bbox[1]),(bbox[2],bbox[3]),(bbox[0],bbox[3])):
                    x,y=px-w/2+xx*2,py-h/2+yy*2
                    points.append((a*x+c*y+tx,b*x+d*y+ty))
    extent=(min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points))
    viewport = (min(extent[0],-spec["width"]*100)-35,min(extent[1],-spec["height"]*200)-35,
                max(extent[2],spec["width"]*100)+35,max(extent[3],20)+35)
    previews = ROOT / "previews" / spec["id"]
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
        rgba=kanim.render_frame(build,frame,atlas,viewport,size=size)
        image=Image.new("RGBA",size,(28,36,45,255)); image.alpha_composite(rgba)
        return image.convert("RGB")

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


def overview(specs: list[dict]):
    """Contact sheet of actual rendered eruption frames for every completed set."""
    available=[s for s in specs if (ROOT/"previews"/s["id"]/"states.png").is_file()]
    if not available: return
    width,height=400,430
    image=Image.new("RGB",(width*5,height*math.ceil(len(available)/5)),(28,36,45))
    draw=ImageDraw.Draw(image)
    for index,spec in enumerate(available):
        with Image.open(ROOT/"previews"/spec["id"]/"states.png") as states:
            view=states.crop((1024,40,1536,552)).resize((400,400),Image.Resampling.LANCZOS)
        x,y=(index%5)*width,(index//5)*height
        image.paste(view,(x,y+30)); draw.text((x+8,y+8),spec["id"],fill=(235,240,244))
    image.save(ROOT/"previews/overview.png")


def validation_report(specs: list[dict], require_complete=False) -> dict:
    records, errors = [],[]
    for spec in specs:
        try:
            records.append(validate_set(spec))
        except (ValueError,FileNotFoundError,KeyError) as error:
            errors.append({"id":spec["id"],"error":str(error)})
    complete = len(records)==25 and not errors and all(x["provenance_verified"] for x in records)
    report={"schema_version":1,"status":"passed" if complete else "incomplete","diagnostic":False,
            "toolchain":"kanimal-SE 1.3.31; independent parser; normalized frame bounds", "sets":records,"errors":errors}
    dump_json(ROOT/"build/validation.json",report)
    if require_complete and not complete:
        raise ValueError(f"Original animation validation incomplete: {len(records)}/25, {len(errors)} errors, "
                         f"{sum(x['provenance_verified'] for x in records)} reviewed sources")
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("build","validate","preview"))
    parser.add_argument("--ids",nargs="*")
    parser.add_argument("--available",action="store_true",help="Build available source sheets while the batch is being authored")
    parser.add_argument("--no-preview",action="store_true")
    parser.add_argument("--require-complete",action="store_true")
    args=parser.parse_args()
    specs=manifest()["sets"]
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
    if not args.no_preview:
        overview(specs)
    report=validation_report(specs,args.require_complete)
    print(f"Validation {report['status']}: {len(report['sets'])}/25 compiled sets")


if __name__ == "__main__":
    main()
