# SS PlantGuard AI — Professional Edition
**Day 5 | v0.5.0 | Developed by Saurav Kumar**

A responsive, local-first Flask workspace for classified leaf images across 14 PlantVillage plant types and 38 labeled health categories. Train MobileNetV3Small using the Day 3 pipeline and deploy a small TFLite model with LiteRT. The source archive does not contain your trained weights; preserve your Colab artifact bundle.

## Upgrade / Windows
See [Day 5 upgrade](docs/DAY_5.md). Extract over the existing project source without deleting `models/`, `datasets/` or `.venv/`. To run after the current model is installed:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-model.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000. For fresh setup use `start.bat` (Python 3.11 recommended), then install an actual evaluated model. In the scanner, users can choose a JPEG, PNG or WEBP image under 8 MB, capture via camera, see the best accepted model score plus alternatives, general reference guidance, focus/brightness data, and download an offline HTML report or print/Save as PDF. Light and dark appearance and scan history persist locally. History metadata is not synchronized or sent back to the server.

## Model performance
The application loads the real local evaluation bundle when compatible with the installed model; no numbers are fabricated. Dataset benchmark accuracy does not establish field accuracy. Image quality checks are heuristics, not plant presence detection. Uncertain predictions are separate from confirmed-looking results. A confidence score is not the severity of a condition. Reference links in the condition catalog provide general guidance. Consult local plant health specialists before taking treatment actions.

## Verify
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe check_model.py
node tests/test_theme.js
```
The last command requires Node.js and is optional. `check_model.py` uses the existing test manifest and actual installed model. Test fixtures use synthetic images and a mock model, not artificial accuracy claims about your trained model.

## Layout
- `plantguard/` Flask app factory, evaluation loader, image validation, TFLite inference
- `data/classes.json` 38 labels and general class-specific care references
- `templates/`, `static/` interface, reports and themes
- `models/` your installed model bundle (source archive excludes weights)
- `training/` dataset scripts, training pipeline, Colab notebook
- `tests/` automated test suite
- `render.yaml`, `requirements-render.txt` free-demo deployment settings

Dataset/training: [Day 2](docs/DAY_2.md), [Day 3](docs/DAY_3.md). Deployment: [Render](docs/DEPLOY_RENDER.md). Dataset source: https://github.com/spMohanty/PlantVillage-Dataset.

## Privacy
The app intentionally does not retain uploaded images; upload parsing may use temporary files, closed after request processing. Browser IndexedDB stores scan metadata and filenames; remove records or clear browser data. Use only appropriate photos.
