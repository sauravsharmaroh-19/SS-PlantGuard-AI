# Day 2 — Dataset preparation (Windows)

## 1. Update
Extract this Day 2 ZIP into the existing project location. Replace project
source files, not the existing .venv folder. Keep your browser history and
local data. Open the SS_PlantGuard_AI folder in VS Code.

## 2. Verify Git and Pillow
In PowerShell, from the project folder:

```powershell
git --version
.\.venv\Scripts\python.exe -c "from PIL import Image; print('Pillow available')"
```

If you did not install Day 1 dependencies yet:
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

No TensorFlow installation or GPU is necessary on Day 2.

## 3. Download public dataset
```powershell
.\.venv\Scripts\python.exe training/download_dataset.py
```
This runs a shallow Git sparse checkout of the official repo, selecting
original RGB images and leaf metadata, not grayscale or segmented variants.
Allow several GB of free storage for images, Git data and metadata.
Download size and time vary with the service and connection. If interrupted,
rerun the same command; if Git created a corrupt incomplete checkout, choose
a fresh destination with --destination and pass that path to preparation.
No external account or API key is part of this script.

Official sources:
- https://github.com/spMohanty/PlantVillage-Dataset
- https://huggingface.co/datasets/mohanty/PlantVillage (official metadata)
- https://arxiv.org/abs/1604.03169 (study)

Review the dataset license before redistribution; the official HF card
lists CC BY-SA 3.0. Attribute the authors (Mohanty, Hughes and Salathé).
This archive does not redistribute their images.

Manual option: download and extract the original repository using GitHub.
Use the color folder and the leaf grouping JSON when running preparation:
```powershell
.\.venv\Scripts\python.exe training/prepare_data.py --source "C:\path\to\color" --leaf-map "C:\path\to\leaf-map.json"
```
Metadata can be obtained from the official Hugging Face dataset repository's
leaf_grouping/leaf-map.json if your local copy lacks it. Avoid using
augmented, grayscale, segmented, or mixed variants.

## 4. Prepare
```powershell
.\.venv\Scripts\python.exe training/prepare_data.py
```
This checks exactly the 38 category directories, validates image integrity,
rejects tiny/corrupt photos, drops exact same-label pixel duplicates, excludes
exact conflicting-label duplicates, groups known leaf IDs and similar
within-class perceptual hashes, and makes deterministic approximately
70/15/15 splits (whole groups are kept together).

The split uses metadata rather than assuming independent photos. Some
metadata lookups may use a normalized filename fallback; the actual
coverage is recorded. dHash is a heuristic and cannot guarantee all
near-duplicates or physical leaves are grouped. A separate field-photo
test set is still necessary. No accuracy is calculated on Day 2.

If metadata is not available, using --allow-filename-groups explicitly
permits a weaker alternative. Prefer the mapped official dataset.
If a class cannot provide three distinct groups, the script fails instead of
fabricating samples or allowing leakage.

## 5. Outputs
```
datasets/
  PlantVillage-Dataset/
    raw/color/<class>/<image>
    leaf_grouping/leaf-map.json
  prepared/
    manifest.csv
    labels.json
    class_counts.csv
    rejected.csv
    dataset_report.json
```
- manifest.csv: relative path, canonical label, numeric class index, split,
  group ID, metadata mapping flag and image hashes.
- labels.json: exact model output label order. Keep it when exporting weights.
- dataset_report.json: actual input/retained/rejected, class counts, mapped
  metadata coverage, split sizes, target and actual ratios.
- rejected.csv: paths and reasons only; original files remain untouched.
- class_counts.csv: per-class counts for imbalance assessment.

If output folder already exists, the script refuses to overwrite it. To
rerun, use `--output datasets/prepared_v2` and explicitly choose the new
report/manifest for training.

View the report:
```powershell
Get-Content .\datasets\prepared\dataset_report.json
```
Send the terminal's final summary or this report to proceed to Day 3.
No raw photos or entire dataset need to be sent.

## 6. Verification
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Synthetic data tests check cross-class conflict exclusion, exact dedupe,
grouped splits and reproducibility. Download and the final full benchmark
split have not yet been executed in the development environment; the real
dataset summary must be reviewed on the user's machine.
