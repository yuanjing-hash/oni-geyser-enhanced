"""Measure source silhouettes and translate a reviewed mouth pixel to game cells.

This is read-only for source art and manifests. Temporary extraction is removed
after measurement; use the reported outlet to update the reviewed manifest.
"""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

import build_animations as pipeline


def measure(spec: dict, mouth_pixel=None) -> dict:
    with tempfile.TemporaryDirectory(prefix="measure-", dir=pipeline.ROOT / "tools") as folder:
        _, metadata = pipeline.extract_parts(pipeline.ROOT / spec["source"], Path(folder))
    body = metadata["parts"]["body"]
    crop, content = body["crop"], body["content_bbox"]
    visible = [crop[0]+content[0], crop[1]+content[1], crop[0]+content[2], crop[1]+content[3]]
    geometry = pipeline.body_geometry(spec, content)
    report = {"id": spec["id"], "source_visible_body_bbox": visible,
              "source_aspect_ratio": (visible[2]-visible[0])/(visible[3]-visible[1]),
              "body_size_cells": geometry["size"], "body_bounds_cells": geometry["bounds"],
              "current_visual_outlet": spec.get("visual_outlet", [0,1])}
    if mouth_pixel is not None:
        x, y = mouth_pixel
        x0, y0, x1, y1 = visible
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            raise ValueError("Reviewed mouth pixel is outside the visible body's bounds")
        px, py = geometry["pivot"]
        ox, oy = geometry["offset"]
        scale = geometry["scale"] / 100
        report["visual_outlet_from_mouth_pixel"] = [
            round(ox+(x-(x0+(x1-x0)*px))*scale, 4),
            round(oy+((y1-(y1-y0)*py)-y)*scale, 4)]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("manifest.json"))
    parser.add_argument("--ids", nargs="*")
    parser.add_argument("--mouth-pixel", type=float, nargs=2, metavar=("X","Y"))
    args = parser.parse_args()
    path = (pipeline.ROOT/args.manifest).resolve()
    if not path.is_relative_to(pipeline.ROOT):
        raise ValueError("Measurement manifests must stay inside original-art")
    selected = [s for s in pipeline.manifest(path)["sets"] if not args.ids or s["id"] in args.ids]
    if args.ids and set(args.ids) != {s["id"] for s in selected}:
        raise ValueError("Unknown source IDs")
    if args.mouth_pixel and len(selected) != 1:
        raise ValueError("Mouth-pixel measurement requires exactly one selected source")
    for spec in selected:
        if not (pipeline.ROOT/spec["source"]).is_file():
            continue
        try:
            print(json.dumps(measure(spec,args.mouth_pixel),ensure_ascii=False))
        except ValueError as error:
            print(json.dumps({"id":spec["id"],"error":str(error)},ensure_ascii=False))


if __name__ == "__main__":
    main()
