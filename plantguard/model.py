"""Optional TFLite inference. No weights are bundled in Day 1."""
import json
import logging
import threading
import numpy as np
from PIL import Image

class ModelService:
    def __init__(self, path, catalog):
        self.ready = False
        self.status = "Awaiting trained model"
        self.catalog = {c["id"]: c for c in catalog}
        self.lock = threading.Lock()
        model_file = path / "plantguard.tflite"
        manifest_file = path / "manifest.json"
        if not (model_file.is_file() and manifest_file.is_file()):
            return
        try:
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            self.labels = manifest["labels"]
            if len(self.labels) != len(self.catalog) or set(self.labels) != set(self.catalog):
                raise ValueError("Manifest labels do not match the catalog")
            if manifest.get("input") != "rgb_float_0_255" or manifest.get("output") != "probabilities":
                raise ValueError("Unsupported preprocessing or output contract")
            self.threshold = float(manifest["confidence_threshold"])
            self.margin = float(manifest.get("minimum_margin", .12))
            if not (0 < self.threshold <= 1 and 0 <= self.margin <= 1):
                raise ValueError("Invalid uncertainty thresholds")
            try:
                from ai_edge_litert.interpreter import Interpreter
            except ImportError:
                from tensorflow.lite import Interpreter
            self.interpreter = Interpreter(model_path=str(model_file), num_threads=1)
            self.interpreter.allocate_tensors()
            self.input = self.interpreter.get_input_details()[0]
            self.output = self.interpreter.get_output_details()[0]
            if tuple(self.input["shape"]) != (1, 224, 224, 3) or self.input["dtype"] != np.float32:
                raise ValueError("Expected float32 RGB input [1,224,224,3]")
            if tuple(self.output["shape"]) != (1, len(self.labels)) or self.output["dtype"] != np.float32:
                raise ValueError("Expected float32 probability output [1,38]")
            self.status = "Model ready"
            self.ready = True
        except Exception:
            logging.getLogger(__name__).exception("Invalid or unavailable model")
            self.status = "Model could not be loaded"

    def predict(self, image):
        if not self.ready:
            raise RuntimeError("Model not ready")
        x = np.asarray(image.resize((224, 224), Image.Resampling.BILINEAR), dtype=np.float32)[None, ...]
        with self.lock:
            self.interpreter.set_tensor(self.input["index"], x)
            self.interpreter.invoke()
            p = self.interpreter.get_tensor(self.output["index"])[0].copy()
        if not np.isfinite(p).all() or np.any(p < 0) or not np.isclose(p.sum(), 1, atol=.02):
            raise ValueError("Invalid model probability output")
        ranks = np.argsort(p)[::-1][:3]
        top = [{**self.catalog[self.labels[int(i)]], "confidence": round(float(p[i]), 4)} for i in ranks]
        if p[ranks[0]] < self.threshold or p[ranks[0]] - p[ranks[1]] < self.margin:
            return dict(status="uncertain", prediction=None, alternatives=top,
                        message="Model is uncertain. Try a clearer image or seek expert identification.")
        return dict(status="classified", prediction=top[0], alternatives=top,
                    message="AI prediction, not a confirmed diagnosis. Unsupported plants may be misclassified.")
