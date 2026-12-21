import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
import random
from PIL import Image
from training.prepare_data import (catalog_labels, fingerprints, leaf_group,
                                  prepare, source_directory)

def image(path,seed):
    rng=random.Random(seed)
    pixels=bytes(rng.randrange(256) for _ in range(80*80*3))
    Image.frombytes("RGB",(80,80),pixels).save(path)

class DataTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.source=self.root/"color"
        self.source.mkdir()
        self.labels=["A___healthy","B___disease"]
        self.lookup={}
        for n,label in enumerate(self.labels):
            folder=self.source/label
            folder.mkdir()
            for i in range(8):
                name=f"{n}sample{i}"
                image(folder/(name+".png"),100*n+i)
                self.lookup[name]=[f"{label}-leaf-{i}"]
            image(folder/"same-leaf.png",1000+n)
            # Name differs but metadata groups it with another image.
            # Scope filenames by class to avoid accidental metadata ambiguity.
            (folder/"same-leaf.png").rename(folder/f"{n}same-leaf.png")
            self.lookup[f"{n}same-leaf"]=[f"{label}-leaf-0"]
        # Exact identical pixel file within one label.
        (self.source/self.labels[0]/"duplicate.png").write_bytes((self.source/self.labels[0]/"0sample1.png").read_bytes())
        # Cross-label exact conflict (both copies must be rejected).
        image(self.source/self.labels[0]/"conflict.png",3000)
        (self.source/self.labels[1]/"conflict.png").write_bytes((self.source/self.labels[0]/"conflict.png").read_bytes())
        (self.source/self.labels[0]/"corrupt.png").write_bytes(b"bad")
    def tearDown(self):
        self.temp.cleanup()
    def process(self,target):
        with contextlib.redirect_stdout(io.StringIO()):
            return prepare(self.source,target,self.labels,self.lookup,42,1,"synthetic map")
    def test_grouped_pipeline(self):
        out=self.root/"output"
        report=self.process(out)
        self.assertEqual(report["retained_images"],18)
        self.assertEqual(report["rejection_reasons"],{"invalid_image":1,"conflicting_exact_duplicate":2,"duplicate":1})
        self.assertFalse(report["known_group_leakage"])
        with (out/"manifest.csv").open(newline="",encoding="utf-8") as f: rows=list(csv.DictReader(f))
        for key in ["group_id","leaf_id","sha256_pixels"]:
            groups={}
            for row in rows:
                self.assertEqual(groups.setdefault(row[key],row["split"]),row["split"])
        for label in self.labels:
            self.assertEqual({row["split"] for row in rows if row["class_id"]==label},{"train","val","test"})
        self.assertEqual(sum(report["split_counts"].values()),18)
        self.assertEqual(json.loads((out/"labels.json").read_text()),self.labels)
    def test_reproducibility(self):
        self.process(self.root/"one")
        self.process(self.root/"two")
        self.assertEqual((self.root/"one"/"manifest.csv").read_bytes(),(self.root/"two"/"manifest.csv").read_bytes())
    def test_existing_output_protected(self):
        target=self.root/"exists"
        target.mkdir()
        with self.assertRaisesRegex(ValueError,"Output exists"): self.process(target)
    def test_unknown_class(self):
        (self.source/"random").mkdir()
        with self.assertRaisesRegex(ValueError,"Class directories"): self.process(self.root/"out")
    def test_missing_class(self):
        (self.source/self.labels[0]).rename(self.source/"bad")
        with self.assertRaisesRegex(ValueError,"Class directories"): self.process(self.root/"out")
    def test_fingerprints_are_exact_pixel(self):
        a,b=self.source/self.labels[0]/"0sample1.png",self.source/self.labels[0]/"duplicate.png"
        self.assertEqual(fingerprints(a),fingerprints(b))
    def test_map_match(self):
        leaf,mapped=leaf_group(Path("uuid___SAMPLE copy2.JPG"),"A___healthy",{"sample":["A___healthy-leaf"]})
        self.assertTrue(mapped)
        self.assertEqual(leaf,"map:A___healthy-leaf")
    def test_map_fallback(self):
        group,mapped=leaf_group(Path("unknown.jpg"),"A___healthy",{})
        self.assertFalse(mapped)
        self.assertTrue(group.startswith("fallback:A___healthy:"))
    def test_catalog(self):
        labels=catalog_labels()
        self.assertEqual(len(labels),38)
        self.assertEqual(labels,sorted(set(labels)))
    def test_color_directory(self):
        self.assertEqual(source_directory(self.root),self.source)

if __name__=="__main__":
    unittest.main()
