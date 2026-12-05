"""Regression tests use geometric fixtures only, never as deliverable artwork."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build_animations as pipeline
import kanim
import provenance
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

    def test_squat_source_cannot_silently_fill_tall_body_contract(self):
        spec={"id":"diagnostic_fit","shape":"Molten","visual_body":{
            "max_size":[3.47,3.615],"min_size":[3.0,3.3],"offset":[0,-.568]}}
        with self.assertRaisesRegex(ValueError,"Source aspect ratio cannot meet"):
            pipeline.body_geometry(spec,(0,0,846,458))
        fitted=pipeline.body_geometry(spec,(0,0,740,800))
        self.assertAlmostEqual(fitted["size"][1],3.615)
        self.assertAlmostEqual(fitted["size"][0]/fitted["size"][1],740/800)
        self.assertAlmostEqual(fitted["bounds"][1],-.568)

    def test_invalid_visual_pivot_and_size_are_rejected(self):
        for controls in ({"pivot":[1.1,0]},{"offset":[float("nan"),0]},
                         {"max_size":[0,3]},{"min_size":[5,0]}):
            with self.subTest(controls=controls),self.assertRaises(ValueError):
                pipeline.visual_body({"id":"diagnostic_controls","shape":"Molten","visual_body":controls})

    def test_alternate_manifest_requires_isolated_output(self):
        with patch.object(sys,"argv",["build_animations.py","build","--manifest","alternate.json"]):
            with self.assertRaisesRegex(ValueError,"require --work-dir"):
                pipeline.main()
        with patch.object(sys,"argv",["build_animations.py","build","--manifest","alternate.json","--work-dir","."]):
            with self.assertRaisesRegex(ValueError,"must be under"):
                pipeline.main()

    def test_expanded_catalog_preserves_legacy_count_and_rejects_missing_sets(self):
        canonical = pipeline.manifest()
        expected_count = canonical["authoring_contract"]["original_animation_count"]
        historical_manifest = copy.deepcopy(canonical)
        historical_manifest["authoring_contract"].pop("original_animation_count")
        historical_manifest["sets"] = historical_manifest["sets"][:25]
        path = self.root / "manifest.json"
        pipeline.dump_json(path, historical_manifest)
        self.assertEqual(len(pipeline.manifest(path)["sets"]), 25)

        incomplete = copy.deepcopy(canonical)
        incomplete["sets"].pop()
        pipeline.dump_json(path, incomplete)
        with self.assertRaisesRegex(ValueError, f"Expected the reviewed {expected_count}-type manifest"):
            pipeline.manifest(path)

    def test_marker_size_defaults_and_invalid_controls(self):
        self.assertEqual(pipeline.visual_marker({"id":"default"})["max_size"],[.46,.62])
        for controls in ({"max_size":[0,1.2]}, {"max_size":[1,float("nan")]},
                         {"max_size":[1]}, {"height":1.2}):
            with self.subTest(controls=controls),self.assertRaises(ValueError):
                pipeline.visual_marker({"id":"diagnostic_marker","visual_marker":controls})

    def test_refinement_provenance_guards_actual_chain_inputs(self):
        source=self.root/"source.png"; self.sheet().save(source)
        parent=self.root/"draft.png"; parent.write_bytes(source.read_bytes())
        (self.root/"initial.txt").write_text("Initial diagnostic generation.",encoding="utf-8")
        (self.root/"refine.txt").write_text("Refinement diagnostic generation.",encoding="utf-8")
        spec={"id":"diagnostic_provenance","source":"source.png"}
        entry={"id":spec["id"],"generator":"image_gen","reviewed":True,
               "source_sha256":pipeline.sha256(source),"prompt_file":"initial.txt"}
        path=self.root/"provenance.json"
        def save():
            path.write_text(json.dumps({"schema_version":1,"sets":[entry]}),encoding="utf-8")
        save()
        self.assertTrue(provenance.inspect(self.root,spec)["verified"])  # V1 single-prompt compatibility
        entry.update(prompt_files=["initial.txt","refine.txt"],parent_source="draft.png",parent_source_sha256=pipeline.sha256(parent))
        save()
        baseline=provenance.inspect(self.root,spec)
        self.assertTrue(baseline["verified"])
        (self.root/"refine.txt").write_text("Changed refinement.",encoding="utf-8")
        self.assertNotEqual(provenance.inspect(self.root,spec)["sha256"],baseline["sha256"])
        parent.write_bytes(b"changed parent")
        self.assertFalse(provenance.inspect(self.root,spec)["verified"])
        parent.write_bytes(source.read_bytes())
        (self.root/"refine.txt").unlink()
        self.assertFalse(provenance.inspect(self.root,spec)["verified"])
        entry["prompt_files"]=["initial.txt","../outside.txt"]; save()
        self.assertIn("escapes",provenance.inspect(self.root,spec)["error"])

    @unittest.skipUnless(pipeline.CONVERTER.is_file(),"Run setup-tools.ps1 for converter integration test")
    def test_compiler_roundtrip_requires_states_and_truthful_bounds(self):
        source=self.root/"fixture.png"; self.sheet().save(source)
        spec={"id":"diagnostic_fixture","asset_name":"diagnostic_fixture","source":"fixture.png",
              "shape":"Molten","width":3,"height":3,
              "visual_body":{"max_size":[2.6,3.2],"min_size":[2.5,2.8],"pivot":[.4,0],"offset":[.15,-.55]},
              "visual_tracker":[.9,1.05]}
        isolated=self.root/"isolated"
        with (patch.object(pipeline,"ROOT",self.root),patch.object(pipeline,"WORK_DIR",isolated),
              patch.object(pipeline,"ASSETS",isolated/"runtime")):
            result=pipeline.compile_set(spec,preview=False)
            self.assertFalse(result["provenance_verified"])
            self.assertIn("geotracker_target",result["symbols"])
            self.assertGreater(result["frames"],80)
            self.assertAlmostEqual(result["body_visible_bounds"][0],-.89,places=3)
            self.assertAlmostEqual(result["body_visible_bounds"][1],-.55,places=3)
            self.assertAlmostEqual(result["body_visible_bounds"][2],1.71,places=3)
            self.assertAlmostEqual(result["study_anchor"][1],1.05,places=3)
            self.assertTrue((isolated/"sources/diagnostic_fixture/source.json").is_file())
            self.assertFalse((self.root/"sources").exists())
            with self.assertRaisesRegex(ValueError,"specification changed"):
                pipeline.validate_set({**spec,"visual_outlet":[0,1.1]})
            folder=isolated/"runtime/diagnostic_fixture"
            build=kanim.read_build(folder/"diagnostic_fixture_build.bytes")
            anim=kanim.read_anim(folder/"diagnostic_fixture_anim.bytes")
            with Image.open(folder/"diagnostic_fixture.png") as atlas:
                atlas_size=atlas.size
                rendered=pipeline.render_at_game_scale(build,anim["clips"]["inactive"]["frames"][0],atlas.convert("RGBA"),spec)
            # A 2.6-cell body must occupy ~166 pixels at the shared 64 px/cell
            # review scale, irrespective of how much empty space surrounds it.
            body_mask=Image.new("L",rendered.size)
            body_mask.putdata([255 if color==(160,80,20) else 0 for color in rendered.getdata()])
            body_box=body_mask.getbbox()
            self.assertAlmostEqual(body_box[2]-body_box[0],2.6*64,delta=3)
            self.assertAlmostEqual(body_box[3],448+.55*64,delta=3)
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
            # A larger device changes only the tracker transforms. The main
            # body's clips, source atlas and simulated geometry stay identical.
            enlarged={**spec,"visual_marker":{"max_size":[1.25,1.3]}}
            bigger=pipeline.compile_set(enlarged,preview=False)
            self.assertAlmostEqual(bigger["marker_visible_size"][0],1.25,places=3)
            self.assertGreater(bigger["marker_visible_size"][1],result["marker_visible_size"][1]*2)
            changed=kanim.read_anim(folder/"diagnostic_fixture_anim.bytes")
            for clip in ("inactive","shake","erupt","ui"):
                self.assertEqual(anim["clips"][clip],changed["clips"][clip])
            self.assertEqual(result["files"]["diagnostic_fixture.png"],bigger["files"]["diagnostic_fixture.png"])
            self.assertEqual(result["study_anchor"],bigger["study_anchor"])

    def test_all_generation_references_are_verified_in_order(self):
        source=self.root/"source.png"; self.sheet().save(source)
        shape=self.root/"shape.png"; shape.write_bytes(source.read_bytes())
        style=self.root/"style.png"; style.write_bytes(b"distinct diagnostic style input")
        (self.root/"prompt.txt").write_text("Use the shape and style references.",encoding="utf-8")
        entry={"id":"diagnostic_references","generator":"image_gen","reviewed":True,
               "source_sha256":pipeline.sha256(source),"prompt_file":"prompt.txt",
               "parent_source":"shape.png","parent_source_sha256":pipeline.sha256(shape)}
        spec={"id":entry["id"],"source":"source.png"}
        path=self.root/"provenance.json"
        def inspect():
            path.write_text(json.dumps({"schema_version":1,"sets":[entry]}),encoding="utf-8")
            return provenance.inspect(self.root,spec)
        legacy=inspect()
        self.assertTrue(legacy["verified"])
        references=[{"path":"shape.png","sha256":pipeline.sha256(shape),"role":"shape edit"},
                    {"path":"style.png","sha256":pipeline.sha256(style),"role":"approved style"}]
        entry["reference_sources"]=references
        original=inspect()
        self.assertTrue(original["verified"])
        entry["reference_sources"]=list(reversed(references))
        self.assertNotEqual(inspect()["sha256"],original["sha256"])
        entry["reference_sources"]=references
        style.write_bytes(b"changed second input")
        self.assertIn("Reference input source hash changed",inspect()["error"])
        style.unlink()
        self.assertIn("Missing provenance dependency",inspect()["error"])
        references[1]["path"]="../outside.png"
        self.assertIn("escapes original-art",inspect()["error"])
        del entry["reference_sources"]
        self.assertEqual(inspect(),legacy)


if __name__ == "__main__":
    unittest.main()
