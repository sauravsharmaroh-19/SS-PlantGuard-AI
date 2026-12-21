# Day 3 — Train MobileNetV3Small

The Day 2 run supplied by Saurav Kumar successfully prepared 54,284 images:
37,990 training, 8,153 validation, 8,141 test, 38 classes. Known group leakage
was false, but 13,180 retained images used fallback grouping. Keep the
existing manifest and splits; do not make a new randomly split test set.

**This release contains a training pipeline, not trained weights.**
Actual training, TFLite conversion and final model metrics have to run
on the user's machine or Google Colab. No fabricated metrics are included.

## 1. Update
Extract the Day 3 archive over the existing project source folder. Do not
delete or replace datasets/, .venv/, or your prepared manifest. Day 1 UI,
theme, Day 2 preparation and Render settings remain.

## 2. Verify local manifest
From the existing project root in PowerShell:
```powershell
.\.venv\Scripts\python.exe training/train_model.py --check-only
```
Expected count based on the verified Day 2 report:
train 37990, val 8153, test 8141. This verifies file paths, exact label order,
known-group separation and report counts without importing TensorFlow.
It does not train a model.

## 3A. Local training
Use a separate training environment so the web application's dependency
versions are unchanged. Python 3.11 is recommended.
```powershell
py -3.11 -m venv .trainvenv
.\.trainvenv\Scripts\python.exe -m pip install -r requirements-training.txt
.\.trainvenv\Scripts\python.exe training/train_model.py --batch-size 16 --threads 2
```
The initial ImageNet weights download requires internet. A CPU-only i3 with
8 GB RAM may take many hours (or longer) for 10 training epochs, so the GPU
option is preferred. Reduce --batch-size to 8 if memory is constrained.
Do not start a second training run while one is already running. A new run
must use a fresh --output directory to avoid overwriting checkpoints.

## 3B. Google Colab (recommended)
Colab Free can provide a GPU subject to availability; it is not guaranteed.
The notebook uses the same prepared splits rather than creating new ones.

In PowerShell, create a small prepared-metadata ZIP:
```powershell
Compress-Archive -Path .\datasets\prepared\* -DestinationPath .\PlantGuard_Prepared.zip
```
Open https://colab.research.google.com/ and upload the notebook
`training/PlantGuard_Day_3_Colab.ipynb` (Runtime > Change runtime type > GPU).
Run cells in order. When uploading, select the downloaded Day 3 project ZIP
and PlantGuard_Prepared.zip. The notebook downloads the public color images
using the exact Git revision in the supplied report, checks the manifest,
then trains and evaluates.

The notebook preinstalled TensorFlow version must be compatible with the
script's Keras and TFLite APIs. It does not replace Colab's GPU stack with a
Windows dependency list. If the TensorFlow or conversion step fails, send
the error. Colab sessions may disconnect, so copy trained checkpoints and
final results out of the temporary runtime when available.

## Model design
- MobileNetV3Small pretrained on ImageNet, with built-in pixel normalization
- RGB 224 × 224 image input, same EXIF and resize policy as runtime adapter
- train-only augmentation; moderated class weighting
- 6 head-training epochs, then up to 4 fine-tuning epochs
- validation-loss checkpointing and early stopping
- select best checkpoint using validation loss, not test accuracy
- export a float32-input/output dynamically optimized TFLite artifact
- select score and top-two margin thresholds on validation predictions only
- report real TFLite test accuracy, macro/weighted F1, log loss, confusion
  matrix, and accepted-prediction accuracy/coverage (uncertainty handling)

## Outputs
```
training/results/run_01/
  head_best.keras
  head_history.csv
  fine_best.keras
  fine_history.csv
  run_config.json
  evaluation.json
  classification_report.json
  confusion_matrix.csv
  confusion_matrix.png
  deploy/
    plantguard.tflite
    manifest.json
    evaluation.json
```
Evaluation is held-out PlantVillage test data only. It is not proof of
real-world accuracy. An unsupported image can be confidently misclassified.
The model manifest is only written after successful export and evaluation.

To share progress, send the end of the terminal log or the evaluation JSON.
Day 4 will install the actual exported model in the web app, benchmark it
and test predictions before Render deployment. Do not set MODEL_REQUIRED=1
before both artifacts are validated and installed.

## API references
- https://keras.io/api/applications/mobilenet/mobilenet_models/
- https://www.tensorflow.org/api_docs/python/tf/lite/TFLiteConverter
- https://research.google.com/colaboratory/faq.html
