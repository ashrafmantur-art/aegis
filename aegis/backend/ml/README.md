# AI Based Malware Detection — ML Detection Pipeline

Static-analysis feature extraction + multi-class malware family classifier
(Random Forest vs. XGBoost, best-of-two saved for serving).

## Files

| File | Role |
|---|---|
| `feature_extractor.py` | File → `StaticFeatures` (hashes, entropy, PE structure, imports, strings, suspicious APIs) → numeric vector. **Shared by training and serving.** |
| `preprocessing.py` | Batch vectorization, NaN/inf cleaning, train/test split. |
| `dataset_loader.py` | Directory-per-class raw corpus → cached feature CSV → `(X, y)`. |
| `model_loader.py` | Lazy-loads the saved model artifact; returns `None` gracefully if nothing is trained yet. |
| `predict.py` | Serving-time inference used by `app/api/v1/scan.py`. Falls back to a labeled heuristic scorer if no model is trained. |
| `labels.py` | Canonical family list, risk mapping, MITRE ATT&CK mapping, recommended actions. |
| `metrics.py` | Accuracy / precision / recall / F1 / ROC AUC / confusion matrix, shared by train + test scripts. |
| `training/train.py` | Trains RF + XGBoost, compares by macro F1, saves the winner. |
| `training/test.py` | Re-evaluates the saved model against a (possibly different) dataset. |
| `datasets/generate_demo_dataset.py` | Synthetic **numeric feature** generator for a zero-setup pipeline smoke test. |

## Quick start (no real dataset required)

```bash
cd backend
python ml/datasets/generate_demo_dataset.py --samples-per-class 60
python -m ml.training.train --cache-path ml/datasets/processed/features.csv
```

This trains against synthetic data and writes `ml/models/best_model.joblib`,
`label_classes.json`, and `model_metadata.json`. The API (`/api/v1/scan/upload`)
will pick it up automatically on next request. **This is for validating the
pipeline works end-to-end (correct shapes, training runs, model
serializes, serving loads it) — the resulting metrics are meaningless as a
real detector.** Delete `ml/models/*.joblib` to go back to the built-in
heuristic fallback.

## Using a real dataset

Two important, easy-to-miss facts:

1. **EMBER only has binary labels.** The EMBER dataset (elastic/ember on
   GitHub) ships ~1.1M PE files labeled `0` (benign) or `1` (malicious) —
   it does **not** include family labels like "ransomware" or "keylogger".
   It's excellent for training a first-stage *"is this malicious at all"*
   filter, but not directly for the 12-family classifier this project
   defines. To use it for that: either (a) treat it as a binary
   pre-filter ahead of the family model, or (b) cross-reference each
   sample's hash against a source that has family tags (see below).
2. **This container has no internet access**, so no dataset download or
   training against real malware happened here. `ml/training/train.py` and
   the rest of the pipeline are written to work against real data the
   moment you point them at it — that part just has to run in your own
   environment.

To train on real, family-labeled data:

1. Get labeled samples. Options, roughly in order of effort:
   - **MalwareBazaar** (abuse.ch) — samples are tagged with a signature/family
     name you can bucket into this project's 12 families.
   - **SOREL-20M** — larger, partially tagged corpus.
   - Your own curated set (e.g. from an internal sandbox/EDR with confirmed
     family labels).
   - A benign set: a clean Windows install's `System32`, plus popular
     legitimate installers, for the `benign` class.
2. Arrange them as `ml/datasets/raw/<family>/*.exe` where `<family>` is one
   of the names in `ml/labels.py::MALWARE_FAMILIES` (must include `benign`).
3. Delete `ml/datasets/processed/features.csv` if it exists (stale synthetic
   cache).
4. Run:
   ```bash
   python -m ml.training.train --raw-dir ml/datasets/raw --rebuild-cache
   ```
5. Check `ml/models/reports/*_metrics.json` and the confusion matrix PNGs.

**Safety note:** never download or store real malware samples on a machine
or network you're not prepared to isolate. Use an air-gapped VM or a
dedicated malware-analysis environment, and follow your organization's
handling policy for live samples.

## Adding/changing features

`FEATURE_VECTOR_VERSION` and `FEATURE_NAMES` in `feature_extractor.py` define
the model's input contract. If you change either, the on-disk feature cache
and any previously trained model become incompatible — delete
`ml/datasets/processed/*.csv` and retrain.
