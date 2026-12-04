"""Private V3 review views rendered only from actual compiled Kanim frames.

Run from the repository root. Native reference textures are read in place and
every output stays beneath ignored build/prototypes/v3/previews.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ART_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ART_ROOT))
import build_animations as pipeline
import kanim
from PIL import Image, ImageDraw, ImageFont


def read_set(folder, name, atlas_name):
    build = kanim.read_build(folder / f"{name}_build.bytes")
    anim = kanim.read_anim(folder / f"{name}_anim.bytes")
    with Image.open(folder / atlas_name) as image:
        atlas = image.convert("RGBA")
    return build, anim, atlas


def scene_frame(build, anim, clip, index=0):
    """Match Studyable's hidden locator and separate attached tracker meter."""
    frame = anim["clips"][clip]["frames"][index % len(anim["clips"][clip]["frames"])]
    if clip != "tracker":
        return {**frame, "elements": [e for e in frame["elements"]
                if build["symbols"][e["symbol"]]["name"] != "geotracker_target"]}
    body = anim["clips"]["inactive"]["frames"][0]
    locator = next(e for e in body["elements"]
                   if build["symbols"][e["symbol"]]["name"] == "geotracker_target")
    attached = []
    for element in frame["elements"]:
        matrix = list(element["matrix"])
        matrix[4] += locator["matrix"][4]
        matrix[5] += locator["matrix"][5]
        attached.append({**element, "matrix": matrix})
    return {"elements": attached + scene_frame(build, anim, "inactive")["elements"]}


def compact_comparison(resources, destination):
    """Keep 64 px/cell while removing unused sky, with full-loop fit checks."""
    viewport = (-500, -680, 500, 200)  # world x [-2.5,2.5], y [-1,3.4]
    cell_bounds = [-2.5, -1, 2.5, 3.4]
    panel_size, header, row_height = (320, 282), 44, 326
    image = Image.new("RGB", (960, row_height*2), (28, 36, 45))
    font_path = next((p for p in (Path("C:/Windows/Fonts/msyh.ttc"),
                                 Path("C:/Windows/Fonts/simhei.ttf")) if p.is_file()), None)
    title_font = ImageFont.truetype(str(font_path), 19) if font_path else ImageFont.load_default(size=19)
    note_font = ImageFont.truetype(str(font_path), 13) if font_path else ImageFont.load_default(size=13)
    titles = ["原版", "上一版", "精修样板"] if font_path else ["Native", "Previous", "Polished sample"]
    labels = ["静止 · 64 像素/格", "研究完成 · 64 像素/格"] if font_path else ["Inactive / 64 px per cell", "Studied / 64 px per cell"]
    draw = ImageDraw.Draw(image)
    checked = []
    for column, (name, resource) in enumerate(resources):
        build, anim, atlas = resource
        cache = {}
        for row, clip in enumerate(("inactive", "tracker")):
            points = []
            for index in range(len(anim["clips"][clip]["frames"])):
                points.extend(kanim.visible_points(build, scene_frame(build, anim, clip, index), atlas, cache=cache))
            bounds = kanim.world_bounds(points)
            if not (bounds[0] >= cell_bounds[0] and bounds[1] >= cell_bounds[1]
                    and bounds[2] <= cell_bounds[2] and bounds[3] <= cell_bounds[3]):
                raise ValueError(f"Compact comparison would crop {name} {clip}: {bounds}")
            checked.append({"variant":name,"clip":clip,"all_frame_visible_bounds":bounds,
                            "frames_checked":len(anim["clips"][clip]["frames"])})
            frame = scene_frame(build, anim, clip, len(anim["clips"][clip]["frames"])//4)
            panel = Image.new("RGBA", panel_size, (28,36,45,255))
            grid = ImageDraw.Draw(panel)
            # The 880-raw-unit viewport leaves 0.4 px vertical letterboxing.
            root_x, root_y = 160, 217.8
            for cell in range(-2,3):
                x = root_x + cell*64
                grid.line((x,0,x,panel_size[1]),fill=(44,53,63,255))
            for cell in range(-1,4):
                y = root_y - cell*64
                grid.line((0,y,panel_size[0],y),fill=(44,53,63,255))
            grid.line((0,root_y,panel_size[0],root_y),fill=(138,149,157,255))
            panel.alpha_composite(kanim.render_frame(build, frame, atlas, viewport, size=panel_size))
            image.paste(panel.convert("RGB"),(column*320,row*row_height+header))
            draw.text((column*320+12,row*row_height+2),titles[column],font=title_font,fill=(235,240,244))
            draw.text((column*320+12,row*row_height+26),labels[row],font=note_font,fill=(180,190,200))
    image.save(destination / "compact-comparison.png")
    pipeline.dump_json(destination / "compact-comparison.json", {
        "size":[960,652],"pixels_per_cell":64,"viewport_cells":cell_bounds,
        "visible_alpha_threshold":16,"fit_checks":checked,
        "same_root_frame":True,"native_reference_private":True,"style_approval":"approved","installation":"pending"})


def render_lifecycle(spec, resource, destination):
    """Use the same compiled-clip sequence for every accepted family."""
    build, anim, atlas = resource
    title = "V3 steel" if spec["id"] == "molten_steel" else f"V3 {spec['id']}"
    destination.mkdir(parents=True, exist_ok=True)
    palette_source = Image.new("RGBA", atlas.size, (28, 36, 45, 255))
    palette_source.alpha_composite(atlas)
    palette = palette_source.convert("RGB").quantize(colors=255, method=Image.Quantize.FASTOCTREE)
    stages = [("Dormant / idle", "inactive", 32), ("Pre-eruption", "shake", 20),
              ("Eruption", "erupt", 80), ("Post-eruption", "shake", 20),
              ("Idle", "inactive", 32), ("Studied device", "tracker", 48)]
    frames, cache = [], {}
    for label, clip, count in stages:
        for index in range(count):
            frame = scene_frame(build, anim, clip, index)
            key = label + json.dumps(frame["elements"], sort_keys=True)
            if key not in cache:
                panel = Image.new("RGB", (512, 552), (28, 36, 45))
                panel.paste(pipeline.render_at_game_scale(build, frame, atlas, spec), (0, 40))
                ImageDraw.Draw(panel).text((12, 12), f"{title} / {label} / 64 px per cell",
                                          fill=(235, 240, 244))
                cache[key] = panel.quantize(palette=palette, dither=Image.Dither.NONE)
            frames.append(cache[key])
    frames[0].save(destination / "lifecycle.gif", save_all=True, append_images=frames[1:],
                   duration=50, loop=0, disposal=2, optimize=False)
    pipeline.dump_json(destination / "review-sequence.json", {
        "id": spec["id"], "style_approval": "approved", "installation": "pending", "pixels_per_cell": 64,
        "rate": 20, "total_duration_ms": len(frames) * 50,
        "stages": [{"label": label, "clip": clip, "frames": count} for label, clip, count in stages],
        "note": "Illustrative ordered lifecycle using actual compiled clips; in-game durations remain simulation-controlled."})


def compact_overview(specs):
    """One equal-scale, studied view of all 25 sets without unused sky."""
    if len(specs) != 25:
        raise ValueError("The complete review overview requires all 25 sets")
    labels = dict(re.findall(r'\{\s*"([^"]+)",\s*"([^"]+)"\s*\}',
                  (ART_ROOT.parent / "patch/MorphLabels.cs").read_text(encoding="utf-8")))
    font_path = next((p for p in (Path("C:/Windows/Fonts/msyh.ttc"),
                                 Path("C:/Windows/Fonts/simhei.ttf")) if p.is_file()), None)
    title_font = ImageFont.truetype(str(font_path), 19) if font_path else ImageFont.load_default(size=19)
    small_font = ImageFont.load_default(size=11)
    viewport, limits = (-500, -840, 500, 220), [-2.5, -1.1, 2.5, 4.2]
    panel_size, row_height, top = (320, 340), 384, 56
    image = Image.new("RGB", (1600, top+5*row_height), (28,36,45))
    draw = ImageDraw.Draw(image)
    heading = "25 套原创间歇泉 · 精修候选 · 尚未安装" if font_path else "25 polished original geysers / candidate / not installed"
    draw.text((14,5),heading,font=title_font,fill=(235,240,244))
    note = "研究完成状态 · 全部统一 64 像素/格 · 同一实体基准" if font_path else "Studied / all at 64 px per cell / shared entity root"
    draw.text((14,29),note,font=title_font,fill=(170,185,196))
    checked = []
    for index, spec in enumerate(sorted(specs,key=lambda s:({"Molten":0,"Liquid":1,"Gas":2}[s["shape"]],s["id"]))):
        pipeline.validate_set(spec)
        name = spec["asset_name"]
        build, anim, atlas = read_set(pipeline.ASSETS/name,name,f"{name}.png")
        cache, checks = {}, []
        for clip in ("inactive","tracker"):
            points = []
            for frame_index in range(len(anim["clips"][clip]["frames"])):
                points.extend(kanim.visible_points(build,scene_frame(build,anim,clip,frame_index),atlas,cache=cache))
            bounds = kanim.world_bounds(points)
            if not (bounds[0]>=limits[0] and bounds[1]>=limits[1] and bounds[2]<=limits[2] and bounds[3]<=limits[3]):
                raise ValueError(f"Compact overview would crop {spec['id']} {clip}: {bounds}")
            checks.append({"clip":clip,"bounds":bounds,"frames":len(anim["clips"][clip]["frames"])})
        panel = Image.new("RGBA",panel_size,(28,36,45,255))
        grid = ImageDraw.Draw(panel)
        root_x,root_y = 160,269.2
        for cell in range(-2,3):
            x=root_x+cell*64;grid.line((x,0,x,panel_size[1]),fill=(44,53,63,255))
        for cell in range(-1,5):
            y=root_y-cell*64;grid.line((0,y,panel_size[0],y),fill=(44,53,63,255))
        grid.line((0,root_y,panel_size[0],root_y),fill=(138,149,157,255))
        panel.alpha_composite(kanim.render_frame(build,scene_frame(build,anim,"tracker",6),atlas,viewport,size=panel_size))
        x,y=(index%5)*320,top+(index//5)*row_height
        image.paste(panel.convert("RGB"),(x,y+44))
        draw.text((x+10,y+1),labels[spec["id"]] if font_path else spec["id"],font=title_font,fill=(235,240,244))
        draw.text((x+10,y+27),spec["id"],font=small_font,fill=(165,180,193))
        checked.append({"id":spec["id"],"fit_checks":checks})
    destination=pipeline.WORK_DIR/"previews"
    image.save(destination/"compact-overview.png")
    pipeline.dump_json(destination/"compact-overview.json",{
        "size":list(image.size),"pixels_per_cell":64,"viewport_cells":limits,
        "clip":"studied/tracker","sets":checked,"installation":"pending"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-dir", type=Path,
                        default=ART_ROOT.parent / "evidence/native-visual-reference")
    parser.add_argument("--v2-assets", type=Path,
                        default=ART_ROOT.parent / "build/release-1.0.36.3/payload/local/CustomizeGeyserComplete/anim/assets",
                        help="Retained V2 runtime assets, never the mutable canonical art output")
    parser.add_argument("--compact-only", action="store_true",
                        help="Only update the compact layout; keep other review artifacts unchanged")
    parser.add_argument("--lifecycles-only", action="store_true", help="Render available compiled sets without native references")
    parser.add_argument("--overview-only", action="store_true", help="Render the complete equal-scale Chinese overview")
    parser.add_argument("--ids", nargs="*", help="Select IDs for --lifecycles-only")
    args = parser.parse_args()
    pipeline.WORK_DIR = ART_ROOT / "build/prototypes/v3"
    pipeline.ASSETS = pipeline.WORK_DIR / "build/runtime/anim/assets"
    specs = pipeline.manifest(ART_ROOT / "revisions/v3/manifest.json")["sets"]
    if sum((args.compact_only,args.lifecycles_only,args.overview_only))>1:
        parser.error("Select only one review-only mode")
    if args.ids and not args.lifecycles_only:
        parser.error("--ids requires --lifecycles-only")
    if args.overview_only:
        compact_overview(specs)
        print(f"V3 compact overview: {pipeline.WORK_DIR/'previews/compact-overview.png'}")
        return
    if args.lifecycles_only:
        if args.compact_only:
            parser.error("--compact-only and --lifecycles-only are separate review modes")
        if args.ids and set(args.ids) - {s["id"] for s in specs}:
            parser.error("Unknown geyser IDs")
        selected = [s for s in specs if (s["id"] in args.ids if args.ids else
                    (pipeline.ASSETS / s["asset_name"]).is_dir())]
        for spec in selected:
            pipeline.validate_set(spec)
            name = spec["asset_name"]
            resource = read_set(pipeline.ASSETS / name, name, f"{name}.png")
            destination = pipeline.WORK_DIR / "previews" / spec["id"]
            render_lifecycle(spec, resource, destination)
            print(f"V3 lifecycle: {spec['id']}")
        return
    spec = next(s for s in specs if s["id"] == "molten_steel")
    pipeline.validate_set(spec)
    name = spec["asset_name"]
    native_name = spec["native_body_reference"]["animation"]
    v3 = read_set(pipeline.ASSETS / name, name, f"{name}.png")
    v2 = read_set(args.v2_assets / name, name, f"{name}.png")
    native = read_set(args.reference_dir, native_name, f"{native_name}_0.png")
    destination = pipeline.WORK_DIR / "previews/molten_steel"
    destination.mkdir(parents=True, exist_ok=True)
    compact_comparison((("native", native), ("v2", v2), ("v3", v3)), destination)
    if args.compact_only:
        print(f"V3 compact comparison: {destination / 'compact-comparison.png'}")
        return

    comparison = Image.new("RGB", (1536, 1120), (28, 36, 45))
    draw = ImageDraw.Draw(comparison)
    for column, (title, resource) in enumerate((("Native iron reference", native),
                                               ("V2 installed baseline", v2),
                                               ("V3 approved steel style", v3))):
        build, anim, atlas = resource
        for row, clip in enumerate(("inactive", "tracker")):
            frame = scene_frame(build, anim, clip, len(anim["clips"][clip]["frames"]) // 4)
            comparison.paste(pipeline.render_at_game_scale(build, frame, atlas, spec),
                             (column * 512, row * 560 + 40))
            draw.text((column * 512 + 12, row * 560 + 8), title, fill=(235, 240, 244))
            draw.text((column * 512 + 12, row * 560 + 23),
                      f"{clip} / 64 px per cell / same root frame", fill=(180, 190, 200))
    comparison.save(destination / "native-v2-v3-comparison.png")

    build, anim, atlas = v3
    details = Image.new("RGB", (2400, 744), (28, 36, 45))
    detail_draw = ImageDraw.Draw(details)
    for index, clip in enumerate(("inactive", "erupt", "tracker")):
        frame = scene_frame(build, anim, clip, len(anim["clips"][clip]["frames"]) // 4)
        rgba = kanim.render_frame(build, frame, atlas, (-480, -1160, 520, 160), size=(800, 704))
        # 5 x 6.6 cells fit this detail canvas at a uniform 106.67 px/cell.
        panel = Image.new("RGBA", (800, 704), (28, 36, 45, 255))
        panel.alpha_composite(rgba)
        details.paste(panel.convert("RGB"), (index * 800, 40))
        detail_draw.text((index * 800 + 12, 12),
                         f"V3 {clip} / enlarged detail, 106.67 px per cell", fill=(235, 240, 244))
    details.save(destination / "detail.png")

    render_lifecycle(spec, v3, destination)
    print(f"V3 review artifacts: {destination}")


if __name__ == "__main__":
    main()
