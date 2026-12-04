"""Small independent Kanim reader and renderer for generated-resource validation.

Field layout checked against kanimal-SE 1.3.31's MIT-licensed format writer.
No third-party animation timelines or artwork are used by this module.
"""
from __future__ import annotations

import math
import struct
from pathlib import Path


class Reader:
    def __init__(self, path: Path, magic: bytes):
        self.data = path.read_bytes()
        self.offset = 0
        if self.take(4) != magic:
            raise ValueError(f"{path}: expected {magic!r}")

    def take(self, size: int) -> bytes:
        value = self.data[self.offset:self.offset + size]
        if len(value) != size:
            raise ValueError("Truncated Kanim record")
        self.offset += size
        return value

    def unpack(self, fmt: str):
        return struct.unpack("<" + fmt, self.take(struct.calcsize("<" + fmt)))

    def integer(self) -> int:
        return self.unpack("i")[0]

    def string(self) -> str:
        size = self.integer()
        if not 0 <= size <= 100000:
            raise ValueError("Invalid Kanim string length")
        return self.take(size).decode("utf-8")

    def table(self) -> dict[int, str]:
        result = {}
        count = self.integer()
        if not 0 <= count <= 100000:
            raise ValueError("Invalid Kanim table size")
        for _ in range(count):
            key = self.integer()
            result[key] = self.string()
        return result

    def complete(self):
        if self.offset != len(self.data):
            raise ValueError(f"Trailing Kanim data: {len(self.data)-self.offset} bytes")


def read_build(path: Path) -> dict:
    r = Reader(path, b"BILD")
    version, symbol_count, frame_count = r.unpack("iii")
    if version not in (9, 10):
        raise ValueError(f"Unsupported build version {version}")
    result = {"version": version, "frame_count": frame_count, "name": r.string(), "symbols": {}}
    for _ in range(symbol_count):
        symbol = {"hash": r.integer()}
        if version > 9:
            symbol["path"] = r.integer()
        symbol["color"], symbol["flags"], count = r.unpack("iii")
        symbol["frames"] = []
        for _ in range(count):
            index, duration, atlas = r.unpack("iii")
            px, py, w, h, x1, y1, x2, y2 = r.unpack("8f")
            symbol["frames"].append({"index": index, "duration": duration, "atlas": atlas,
                "pivot": (px, py), "size": (w, h), "uv": (x1, y1, x2, y2)})
        result["symbols"][symbol["hash"]] = symbol
    names = r.table()
    for key, symbol in result["symbols"].items():
        symbol["name"] = names[key]
    result["names"] = names
    r.complete()
    return result


def read_anim(path: Path) -> dict:
    r = Reader(path, b"ANIM")
    version, elements, frames, count = r.unpack("iiii")
    if version != 5:
        raise ValueError(f"Unsupported animation version {version}")
    result = {"version": version, "element_count": elements, "frame_count": frames, "clips": {}}
    for _ in range(count):
        name = r.string()
        key, rate, frame_count = r.unpack("ifi")
        clip = {"name": name, "hash": key, "rate": rate, "frames": []}
        for _ in range(frame_count):
            offset = r.offset
            x, y, w, h, element_count = r.unpack("4fi")
            frame = {"bounds": (x, y, w, h), "offset": offset, "elements": []}
            for _ in range(element_count):
                symbol_hash, index, layer, flags = r.unpack("4i")
                a, b, g, red, m1, m2, m3, m4, m5, m6, order = r.unpack("11f")
                frame["elements"].append({"symbol": symbol_hash, "index": index, "layer": layer,
                    "flags": flags, "color": (red, g, b, a), "matrix": (m1,m2,m3,m4,m5,m6), "order": order})
            clip["frames"].append(frame)
        result["clips"][name] = clip
    result["max_visible"] = r.integer()
    result["names"] = r.table()
    r.complete()
    return result


def symbol_frame(build: dict, element: dict) -> dict:
    frames = build["symbols"][element["symbol"]]["frames"]
    for frame in frames:
        if frame["index"] <= element["index"] < frame["index"] + frame["duration"]:
            return frame
    raise ValueError("Animation references a nonexistent symbol frame")


def corners(build: dict, element: dict) -> list[tuple[float, float]]:
    frame = symbol_frame(build, element)
    px, py = frame["pivot"]
    w, h = frame["size"]
    a,b,c,d,tx,ty = element["matrix"]
    return [(a*x+c*y+tx,b*x+d*y+ty) for x,y in
            ((px-w/2,py-h/2),(px+w/2,py-h/2),(px+w/2,py+h/2),(px-w/2,py+h/2))]


def visible_points(build: dict, anim_frame: dict, atlas, *, symbols=None, cache=None) -> list[tuple[float, float]]:
    """Bounds of visible packed content in raw Kanim units (200 per cell).

    Alpha=1 margin noise remains in culling geometry but does not count towards
    a silhouette's measured game scale. This is the same alpha>=16 definition
    used for source pivots and uniform fitting.
    """
    if cache is None:
        cache = {}
    points = []
    for element in anim_frame["elements"]:
        if element["color"][3] < 0.05:
            continue
        name = build["names"][element["symbol"]]
        if symbols is not None and name not in symbols:
            continue
        sf = symbol_frame(build, element)
        key = (element["symbol"], element["index"])
        if key not in cache:
            x1, y1, x2, y2 = sf["uv"]
            sprite = atlas.crop((round(x1*atlas.width), round(y1*atlas.height),
                                round(x2*atlas.width), round(y2*atlas.height)))
            cache[key] = sprite.getchannel("A").point(lambda a: 255 if a >= 16 else 0).getbbox()
        box = cache[key]
        if box is None:
            continue
        px, py = sf["pivot"]
        w, h = sf["size"]
        a, b, c, d, tx, ty = element["matrix"]
        for xx, yy in ((box[0],box[1]),(box[2],box[1]),(box[2],box[3]),(box[0],box[3])):
            x, y = px-w/2+xx*2, py-h/2+yy*2
            points.append((a*x+c*y+tx, b*x+d*y+ty))
    return points


def world_bounds(points: list[tuple[float, float]]) -> list[float]:
    if not points:
        raise ValueError("No visible content to measure")
    return [min(x for x,y in points)/200, -max(y for x,y in points)/200,
            max(x for x,y in points)/200, -min(y for x,y in points)/200]


def validate(build: dict, anim: dict, atlas_size: tuple[int,int]) -> dict:
    names = {symbol["name"] for symbol in build["symbols"].values()}
    required = {"inactive", "shake", "erupt", "tracker"}
    if not required <= anim["clips"].keys():
        raise ValueError(f"Missing required clips {required - anim['clips'].keys()}")
    if "geotracker_target" not in names:
        raise ValueError("Missing research target symbol")
    symbol_frames = sum(len(s["frames"]) for s in build["symbols"].values())
    if symbol_frames != build["frame_count"]:
        raise ValueError("Build frame count mismatch")
    for symbol in build["symbols"].values():
        for frame in symbol["frames"]:
            if frame["atlas"] != 0 or frame["duration"] <= 0:
                raise ValueError("Invalid build atlas/duration")
            if any(not math.isfinite(v) for v in (*frame["pivot"],*frame["size"],*frame["uv"])):
                raise ValueError("Nonfinite build data")
            x1,y1,x2,y2 = frame["uv"]
            if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
                raise ValueError("Invalid atlas UVs")
            w,h = frame["size"]
            if min(w,h) <= 0:
                raise ValueError("Zero-size symbol")
            if abs((x2-x1)*atlas_size[0]-w/2)>0.1 or abs((y2-y1)*atlas_size[1]-h/2)>0.1:
                raise ValueError("Atlas geometry does not match symbol dimensions")
    all_bounds=[]
    frame_count=element_count=maximum=0
    for name,clip in anim["clips"].items():
        if not (math.isfinite(clip["rate"]) and 0 < clip["rate"] <= 120 and clip["frames"]):
            raise ValueError("Invalid animation rate/frame count")
        for frame in clip["frames"]:
            frame_count += 1
            element_count += len(frame["elements"])
            maximum=max(maximum,len(frame["elements"]))
            if not frame["elements"]:
                raise ValueError("Empty animation frame")
            for element in frame["elements"]:
                if any(not math.isfinite(v) for v in (*element["color"],*element["matrix"])):
                    raise ValueError("Nonfinite animation transform")
                if not all(0 <= v <= 1 for v in element["color"]):
                    raise ValueError("Invalid color/alpha")
                points=corners(build,element)
                all_bounds.extend(points)
                if any(abs(v)>4000 for p in points for v in p):
                    raise ValueError("Animation unexpectedly far outside game footprint")
    if frame_count != anim["frame_count"] or element_count != anim["element_count"]:
        raise ValueError("Animation totals mismatch")
    if maximum > anim["max_visible"]:
        raise ValueError("Maximum visible symbol count too small")
    return {"clips":sorted(anim["clips"]),"symbols":sorted(names),"frames":frame_count,
            "elements":element_count,"bounds":[min(x for x,y in all_bounds),min(y for x,y in all_bounds),
            max(x for x,y in all_bounds),max(y for x,y in all_bounds)]}


def render_frame(build: dict, anim_frame: dict, atlas, viewport: tuple[float,float,float,float], size=(512,512)):
    """Render actual parsed Kanim matrices; output is for review, not gameplay."""
    from PIL import Image
    xmin,ymin,xmax,ymax=viewport
    scale=min(size[0]/(xmax-xmin),size[1]/(ymax-ymin))
    origin_x=(size[0]-(xmax-xmin)*scale)/2-xmin*scale
    origin_y=(size[1]-(ymax-ymin)*scale)/2-ymin*scale
    output=Image.new("RGBA",size,(0,0,0,0))
    # Kanim stores elements front-to-back (higher SCML z index first).
    for element in reversed(anim_frame["elements"]):
        frame=symbol_frame(build,element)
        x1,y1,x2,y2=frame["uv"]
        crop=(round(x1*atlas.width),round(y1*atlas.height),round(x2*atlas.width),round(y2*atlas.height))
        sprite=atlas.crop(crop).convert("RGBA")
        red,green,blue,alpha=element["color"]
        if alpha <= 0: continue
        if alpha < 1:
            sprite.putalpha(sprite.getchannel("A").point(lambda value:round(value*alpha)))
        px,py=frame["pivot"]
        w,h=frame["size"]
        a,b,c,d,tx,ty=element["matrix"]
        # Source pixel -> Kanim coordinate -> preview coordinate.
        aa,bb,cc,dd=2*a*scale,2*b*scale,2*c*scale,2*d*scale
        ox=(a*(px-w/2)+c*(py-h/2)+tx)*scale+origin_x
        oy=(b*(px-w/2)+d*(py-h/2)+ty)*scale+origin_y
        det=aa*dd-bb*cc
        if abs(det)<1e-10: continue
        coeff=(dd/det,-cc/det,(cc*oy-dd*ox)/det,-bb/det,aa/det,(bb*ox-aa*oy)/det)
        transformed=sprite.transform(size,Image.Transform.AFFINE,coeff,resample=Image.Resampling.BICUBIC)
        output.alpha_composite(transformed)
    return output
