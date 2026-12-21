# Day 5 upgrade — preserve your trained model
Developed by Saurav Kumar · v0.5.0

1. Stop the running server with Ctrl+C. Back up `models/plantguard.tflite`, `models/manifest.json` and `models/evaluation.json` to a separate directory. Keep `datasets/` and `.venv/` intact.
2. Extract the upgrade ZIP into `C:\PROJECTS`, merging the `SS_PlantGuard_AI` folder and replacing matching source files only. **Do not delete your existing folder.** The ZIP has source code, never trained weights or raw datasets. It does not replace the three installed artifacts.
3. In PowerShell from the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -c "from app import app; print(app.test_client().get('/health').get_json()); print(app.test_client().get('/api/evaluation').get_json())"
.\.venv\Scripts\python.exe check_model.py
.\.venv\Scripts\python.exe app.py
```

The optional `check_model.py` requires the prepared dataset that was already used locally. It sends one known-label held-out image per category through the Flask upload API; a retake or uncertain result is not silently counted as a correct classification. It does not train or alter the model or dataset. `MODEL_REQUIRED=1` is only set for the Render service; local testing can still exercise no-model mode.

Open http://127.0.0.1:5000. Check the scanner with healthy and diseased leaves, print/Save as PDF or download an offline HTML report, verify analytics, history and theme switching. Previous browser history stays on the same origin and keeps its original scan metadata. Previous scans may not have the new guidance field, but remain readable. New scan guidance is reference material, not symptoms detected by the model or individualized treatment. No chemical prescriptions are supplied. Unknown plants, non-leaf photos and field images can still be misclassified; more real-world testing is required.

Model metrics are read from evaluation.json, not hard-coded. The app shows them only when a loaded model has a matching file size, class count, threshold and margin. This is a basic consistency check, not a cryptographic binding of metrics to weights. The user must keep the three files from the **same** evaluated artifact bundle. If no valid evaluation is installed, the UI shows unavailable rather than invented accuracy.

For Render see DEPLOY_RENDER.md. Do not upload training checkpoints, raw datasets or the virtual environment. The trained TFLite and its two JSON metadata files are needed for a functioning cloud deployment.
