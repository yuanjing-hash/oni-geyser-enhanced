"""Regression tests use geometric fixtures only, never as deliverable artwork."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build_animations as pipeline
import kanim
from PIL import Image, ImageDraw


class SheetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="diagnostic-", dir=pipeline.ROOT / "tools")
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def sheet(self):
        image=Image.new("RGBA",(1024,1024),(0,0,0,0))
        draw=ImageDraw.Draw(image)
        for box,color in [((30,280,610,920),(160,80,20,255)),((730,30,940,450),(245,110,20,255)),
                          ((760,570,850,690),(255,210,30,255)),((740,820,900,940),(30,200,170,255))]:
            draw.rectangle(box,fill=color)
        return image

    def test_extraction_preserves_visible_pixels_and_nonstandard_separator(self):
        image=self.sheet()
        # A body wider than the nominal 62.5% split must remain intact.
        ImageDraw.Draw(image).rectangle((600,600,690,700),fill=(160,80,20,255))
        image.putpixel((24,2),(20,40,70,1))  # faint generated speck must survive
        source=self.root/"sheet.png"; image.save(source)
        parts,metadata=pipeline.extract_parts(source,self.root/"parts")
        self.assertGreater(metadata["separators"][0],690)
        self.assertTrue(metadata["visible_alpha_preserved"])
        self.assertEqual(sum(sum(p.getchannel("A").getdata()) for p in parts.values()),sum(image.getchannel("A").getdata()))
        # Invisible margins cannot move the visible body's pivot/scale.
        self.assertGreater(parts["body"].info["content_bbox"][1],200)

    def test_no_safe_separator_is_rejected(self):
        image=self.sheet()
        ImageDraw.Draw(image).line((10,200,1013,200),fill=(255,255,255,255),width=3)
        source=self.root/"sheet.png"; image.save(source)
        with self.assertRaisesRegex(ValueError,"No safe transparent separator"):
            pipeline.extract_parts(source,self.root/"parts")

    def test_overlapping_bounds_use_lossless_continuous_seam(self):
        image=Image.new("RGBA",(1024,1024),(0,0,0,0))
        draw=ImageDraw.Draw(image)
        draw.rectangle((30,300,610,900),fill=(160,80,20,255))
        draw.rectangle((600,640,790,700),fill=(160,80,20,255))
        draw.rectangle((650,30,940,350),fill=(245,110,20,255))
        draw.rectangle((850,540,940,620),fill=(255,210,30,255))
        draw.rectangle((850,820,940,940),fill=(30,200,170,255))
        # Every possible straight cut is blocked by one of two separate sprites.
        for y in range(1024):
            if image.getpixel((635,y))[3]==0:
                image.putpixel((635,y),(30,50,70,1))
        source=self.root/"overlap.png"; image.save(source)
        parts,metadata=pipeline.extract_parts(source,self.root/"parts")
        self.assertEqual(metadata["separators"][0]["kind"],"continuous-alpha-seam")
        reconstructed=Image.new("RGBA",image.size,(0,0,0,0))
        for name,part in parts.items():
            if name=="geotracker_target": continue
            box=metadata["parts"][name]["crop"]
            reconstructed.alpha_composite(part,(box[0],box[1]))
        self.assertEqual(reconstructed.tobytes(),image.tobytes())
        self.assertEqual({p for p in parts["body"].getdata() if p[3]>=16},{(160,80,20,255)})
        self.assertEqual({p for p in parts["plume"].getdata() if p[3]>=16},{(245,110,20,255)})

    def test_opaque_background_is_rejected(self):
        source=self.root/"opaque.png"
        Image.new("RGBA",(1024,1024),(40,50,60,255)).save(source)
        with self.assertRaisesRegex(ValueError,"transparent background"):
            pipeline.extract_parts(source,self.root/"parts")

    def test_clipped_art_is_rejected(self):
        image=self.sheet()
        ImageDraw.Draw(image).rectangle((0,400,30,500),fill=(255,255,255,255))
        source=self.root/"clipped.png"; image.save(source)
        with self.assertRaisesRegex(ValueError,"touches the sheet edge"):
            pipeline.extract_parts(source,self.root/"parts")

    @unittest.skipUnless(pipeline.CONVERTER.is_file(),"Run setup-tools.ps1 for converter integration test")
    def test_compiler_roundtrip_requires_states_and_truthful_bounds(self):
        source=self.root/"fixture.png"; self.sheet().save(source)
        spec={"id":"diagnostic_fixture","asset_name":"diagnostic_fixture","source":"fixture.png",
              "shape":"Molten","width":3,"height":3}
        with patch.object(pipeline,"ROOT",self.root),patch.object(pipeline,"ASSETS",self.root/"runtime"):
            result=pipeline.compile_set(spec,preview=False)
            self.assertFalse(result["provenance_verified"])
            self.assertIn("geotracker_target",result["symbols"])
            self.assertGreater(result["frames"],80)
            folder=self.root/"runtime/diagnostic_fixture"
            build=kanim.read_build(folder/"diagnostic_fixture_build.bytes")
            anim=kanim.read_anim(folder/"diagnostic_fixture_anim.bytes")
            with Image.open(folder/"diagnostic_fixture.png") as atlas:
                atlas_size=atlas.size
            missing=copy.deepcopy(anim); del missing["clips"]["tracker"]
            with self.assertRaisesRegex(ValueError,"Missing required clips"):
                kanim.validate(build,missing,atlas_size)
            bad=copy.deepcopy(anim)
            bad["clips"]["erupt"]["frames"][0]["elements"][0]["matrix"]=(float("nan"),1,0,1,0,0)
            with self.assertRaisesRegex(ValueError,"Nonfinite"):
                kanim.validate(build,bad,atlas_size)
            data=(folder/"diagnostic_fixture_anim.bytes").read_bytes()
            (self.root/"truncated.bytes").write_bytes(data[:-7])
            with self.assertRaisesRegex(ValueError,"Truncated"):
                kanim.read_anim(self.root/"truncated.bytes")


if __name__ == "__main__":
    unittest.main()
