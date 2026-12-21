import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image
import numpy as np
from plantguard import create_app, ROOT
from plantguard.catalog import load_catalog
from plantguard.evaluation import load_evaluation

# A synthetic bundle is used only for displaying test metrics, never as an actual model.
def fixture(directory):
    (directory/'plantguard.tflite').write_bytes(b'test-only')
    sample = dict(model_file='plantguard.tflite', model='Test fixture', num_classes=38, model_bytes=9,
        confidence_threshold=.5, minimum_margin=.05, split_counts=dict(train=80,val=10,test=10),
        test_accuracy=.8, validation_accuracy=.9, test_macro_f1=.7,test_weighted_f1=.8,
        test_selective=dict(accepted=8,coverage=.8,accepted_accuracy=.875),local_ms_per_image_including_decode=4.0)
    (directory/'evaluation.json').write_text(json.dumps(sample))
    return sample

class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.dir=Path(self.temp.name)
        self.model=SimpleNamespace(ready=True,labels=list(range(38)),threshold=.5,margin=.05)
        self.report=fixture(self.dir)
    def tearDown(self): self.temp.cleanup()
    def save(self): (self.dir/'evaluation.json').write_text(json.dumps(self.report))
    def test_valid_report(self): self.assertEqual(load_evaluation(self.dir,self.model)['test_accuracy'],.8)
    def test_not_ready(self): self.model.ready=False; self.assertIsNone(load_evaluation(self.dir,self.model))
    def test_missing_report(self): (self.dir/'evaluation.json').unlink();self.assertIsNone(load_evaluation(self.dir,self.model))
    def test_mismatched_model_bytes(self): self.report['model_bytes']=500;self.save();self.assertIsNone(load_evaluation(self.dir,self.model))
    def test_mismatched_threshold(self): self.report['minimum_margin']=.7;self.save();self.assertIsNone(load_evaluation(self.dir,self.model))
    def test_invalid_accuracy(self): self.report['test_accuracy']=1.5;self.save();self.assertIsNone(load_evaluation(self.dir,self.model))
    def test_inconsistent_coverage(self): self.report['test_selective']['coverage']=.4;self.save();self.assertIsNone(load_evaluation(self.dir,self.model))
    def test_render_metrics_and_guidance(self):
        self.model.status='Model ready'
        catalog=load_catalog(ROOT/'data/classes.json');self.assertEqual(len(catalog),38)
        self.assertTrue(all(c['guidance']['symptoms'] and c['guidance']['care'] for c in catalog))
        for c in catalog:
            if not c['healthy']: self.assertTrue(c['guidance']['source'].startswith('https://'))
        with patch('plantguard.ModelService',return_value=self.model):
            client=create_app({'TESTING':True,'MODEL_DIR':str(self.dir)}).test_client()
            self.assertIn(b'80.00%',client.get('/analytics').data)
            self.assertIn(b'80.00%',client.get('/').data)
            self.assertIn(b'Condition guide',client.get('/library').data)
            self.assertEqual(client.get('/api/evaluation').json['evaluation']['test_accuracy'],.8)
    def test_missing_evaluation_does_not_invent_metrics(self):
        with tempfile.TemporaryDirectory() as empty:
            client=create_app({'TESTING':True,'MODEL_DIR':empty}).test_client()
            self.assertFalse(client.get('/api/evaluation').json['available'])
            self.assertIn(b'Evaluation unavailable',client.get('/analytics').data)
    def test_disease_scan_guidance(self):
        cat=load_catalog(ROOT/'data/classes.json');p={**next(c for c in cat if c['id']=='Tomato___Early_blight'),'confidence':.91}
        self.model.status='Model ready'; self.model.predict=lambda _:dict(status='classified',prediction=p,alternatives=[p],message='Fixture only')
        with patch('plantguard.ModelService',return_value=self.model):
            client=create_app({'TESTING':True,'MODEL_DIR':str(self.dir)}).test_client()
            arr=np.random.default_rng(1).integers(50,200,(256,256,3),dtype=np.uint8)
            buf=io.BytesIO();Image.fromarray(arr).save(buf,'PNG');buf.seek(0)
            response=client.post('/api/scan',data={'image':(buf,'test.png')})
            self.assertEqual(response.status_code,200);self.assertEqual(response.json['prediction']['id'],p['id'])
            self.assertIn('care',response.json['prediction']['guidance'])

if __name__=='__main__': unittest.main()
