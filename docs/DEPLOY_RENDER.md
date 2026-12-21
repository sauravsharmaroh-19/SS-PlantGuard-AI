# Render deployment — Day 5
The blueprint is configured for a lightweight trained-model demo. A free instance has resource and idle limits; it is not always-on production hosting. Deploy only after the model works locally.

## Before GitHub
Keep these three actual artifacts inside `models/`:
- `plantguard.tflite`
- `manifest.json`
- `evaluation.json`

Run `check_model.py` and verify `/health` returns `model_ready: true`. Review `git status` before committing. `.gitignore` excludes the virtual environments, datasets, training outputs, Keras checkpoints and generated ZIPs. Avoid committing any private photos. The trained model is about 3.85 MB for the user’s Colab run, so does not require Git LFS.

## Render settings
Connect the GitHub repository with a Blueprint (`render.yaml`) or create a Web Service manually:
- Instance: Free
- Runtime: Python 3.11 (root `.python-version`)
- Build: `pip install -r requirements-render.txt`
- Start: `gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 1 --timeout 120 app:app`
- Health check: `/health`
- Environment: `MODEL_REQUIRED=1`, `PYTHONUNBUFFERED=1`

A 3.11 Linux x86_64 wheel for the pinned LiteRT runtime was located. The runtime import was tested on Linux Python 3.12; actual cloud startup with the user's weights has not been tested. The application fails startup when the required model cannot be loaded, rather than silently falling back. No TensorFlow training installation is needed on Render. One worker and one request thread keep concurrency conservative; measure RAM and latency on the deployed instance. Cold starts and free usage quotas may interrupt availability.

Check the Render logs and HTTPS site `/health`, `/api/evaluation`, then scan a known-label test photo. Check desktop and mobile views. Local browser history is origin-specific and does not transfer to a Render URL.

Official docs:
- https://render.com/docs/deploy-flask
- https://render.com/docs/free
- https://render.com/docs/python-version
