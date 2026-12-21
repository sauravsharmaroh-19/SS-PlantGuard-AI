import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from plantguard import create_app

def photo(size=(500, 300), fmt="JPEG", color=(65,120,60)):
    buf=io.BytesIO()
    Image.new("RGB",size,color).save(buf,fmt)
    buf.seek(0)
    return buf

class AppTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.app=create_app({"TESTING":True,"MODEL_DIR":self.temp.name})
        self.client=self.app.test_client()
    def tearDown(self):
        self.temp.cleanup()
    def send(self, image, name="leaf.jpg"):
        return self.client.post("/api/scan",data={"image":(image,name)},content_type="multipart/form-data")
    def test_pages(self):
        for path in ["/","/scan","/library","/history","/analytics","/about"]:
            self.assertEqual(self.client.get(path).status_code,200)
    def test_404(self):
        self.assertEqual(self.client.get("/nope").status_code,404)
    def test_health(self):
        self.assertEqual(self.client.get("/health").json,{"status":"ok","model_ready":False})
    def test_catalog(self):
        catalog=self.client.get("/api/catalog").json["catalog"]
        self.assertEqual(len(catalog),38)
        self.assertEqual(len({c["plant"] for c in catalog}),14)
        self.assertEqual(len({c["id"] for c in catalog}),38)
    def test_status(self):
        self.assertFalse(self.client.get("/api/status").json["model_ready"])
    def test_valid_jpeg_no_prediction(self):
        res=self.send(photo())
        self.assertEqual(res.status_code,200)
        self.assertIsNone(res.json["prediction"])
        self.assertEqual(res.json["status"],"validated")
        self.assertEqual(res.json["quality"]["width"],500)
    def test_png(self):
        self.assertEqual(self.send(photo(fmt="PNG"),"leaf.png").status_code,200)
    def test_webp(self):
        self.assertEqual(self.send(photo(fmt="WEBP"),"leaf.webp").status_code,200)
    def test_invalid_contents(self):
        self.assertEqual(self.send(io.BytesIO(b"not an image")).status_code,400)
    def test_empty(self):
        self.assertEqual(self.send(io.BytesIO(b"")).status_code,400)
    def test_missing(self):
        self.assertEqual(self.client.post("/api/scan").status_code,400)
    def test_tiny(self):
        self.assertEqual(self.send(photo((80,80))).status_code,400)
    def test_unsupported_format(self):
        self.assertEqual(self.send(photo(fmt="BMP"),"bad.bmp").status_code,400)
    def test_oversized(self):
        self.assertEqual(self.send(io.BytesIO(b"x"*(10*1024*1024))).status_code,413)
    def test_quality_warning(self):
        res=self.send(photo(color=(0,0,0)))
        self.assertGreater(len(res.json["quality"]["warnings"]),0)
    def test_required_model(self):
        with self.assertRaises(RuntimeError):
            create_app({"MODEL_REQUIRED":True,"MODEL_DIR":self.temp.name})
    def test_headers(self):
        res=self.client.get("/api/status")
        self.assertEqual(res.headers["Cache-Control"],"no-store")
        self.assertEqual(res.headers["X-Content-Type-Options"],"nosniff")
        self.assertIn("script-src 'self'",res.headers["Content-Security-Policy"])

if __name__=="__main__":
    unittest.main()
