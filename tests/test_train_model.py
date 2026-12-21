import csv
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
from PIL import Image
from training.prepare_data import catalog_labels
from training.train_model import class_weights, load_manifest, decode_rgb, quality_summary, choose_thresholds

class TrainingChecks(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.source=self.root/"color"; self.source.mkdir()
        self.prepared=self.root/"prepared"; self.prepared.mkdir()
        self.labels=catalog_labels()
        (self.prepared/"labels.json").write_text(json.dumps(self.labels))
        self.rows=[]
        for i,label in enumerate(self.labels):
            folder=self.source/label;folder.mkdir()
            for s,split in enumerate(("train","val","test")):
                path=folder/f"{split}.png"
                Image.new("RGB",(80,90),(i*4,s*60,100)).save(path)
                self.rows.append({"split":split,"path":f"{label}/{split}.png","class_id":label,"class_index":i,"group_id":f"group-{i}-{s}","leaf_id":f"leaf-{i}-{s}","sha256_pixels":f"hash-{i}-{s}"})
        self.save()
        (self.prepared/"dataset_report.json").write_text(json.dumps({"known_group_leakage":False,"split_counts":{"train":38,"val":38,"test":38}}))
    def tearDown(self):
        self.temp.cleanup()
    def save(self):
        with (self.prepared/"manifest.csv").open("w",newline="",encoding="utf-8") as file:
            writer=csv.DictWriter(file,fieldnames=self.rows[0].keys());writer.writeheader();writer.writerows(self.rows)
    def test_manifest(self):
        labels,data=load_manifest(self.source,self.prepared,self.labels)
        self.assertEqual(labels,self.labels)
        self.assertEqual({s:len(rows) for s,rows in data.items()},{"train":38,"val":38,"test":38})
    def test_leakage_rejected(self):
        self.rows[1]["group_id"]=self.rows[0]["group_id"]
        self.save()
        with self.assertRaisesRegex(ValueError,"leakage"): load_manifest(self.source,self.prepared,self.labels)
    def test_path_escape_rejected(self):
        self.rows[0]["path"]="../outside.png"
        self.save()
        with self.assertRaisesRegex(ValueError,"Unsafe"): load_manifest(self.source,self.prepared,self.labels)
    def test_class_mapping(self):
        self.rows[0]["class_index"]=1; self.save()
        with self.assertRaisesRegex(ValueError,"Invalid manifest class"): load_manifest(self.source,self.prepared,self.labels)
    def test_decode(self):
        picture=decode_rgb(str(self.source/self.rows[0]["path"]))
        self.assertEqual(picture.shape,(224,224,3))
        self.assertEqual(picture.dtype,np.float32)
    def test_class_weight(self):
        weights=class_weights([("a",0)]*100+[("b",1)]*10,2)
        self.assertGreater(weights[1],weights[0])
    def test_thresholds(self):
        scores=np.array([[.97,.03],[.02,.98],[.55,.45],[.5,.5]])
        actual=np.array([0,1,1,1])
        threshold,margin,reached,summary=choose_thresholds(scores,actual,target=.95)
        self.assertTrue(reached)
        self.assertEqual(summary["accepted_accuracy"],1.)
        self.assertEqual(summary["coverage"],.5)
        self.assertEqual(quality_summary(scores,actual,threshold,margin),summary)
    def test_threshold_fallback(self):
        scores=np.array([[.99,.01],[.01,.99]])
        actual=np.array([1,0])
        self.assertFalse(choose_thresholds(scores,actual)[2])

if __name__=="__main__":
    unittest.main()
