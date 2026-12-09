# Synthetic Binary Classification Dataset + PyTorch Baseline

## Files
| File | Purpose |
|---|---|
| `generate_data.py` | Builds the dataset (stdlib only, seed 42) |
| `customer_churn.csv` | 1000 rows, 15 feature fields + 1 response field |
| `train.py` | PyTorch MLP binary classifier |
| `churn_model.pt` | Saved weights after training |

## Schema

| Field | Type | Notes |
|---|---|---|
| `customer_id` | string | identifier, dropped before training |
| `age` | int | 18–85 |
| `tenure_months` | int | 1–84 |
| `monthly_charges` | float | 15–135 |
| `total_charges` | float | ≈ monthly × tenure, with noise |
| `data_usage_gb` | float | correlated with plan tier |
| `support_calls` | int | 0–12, exponential |
| `late_payments` | int | 0–10, exponential |
| `satisfaction_score` | int | 1–10 |
| `num_services` | int | 1–7 |
| `autopay` | binary | 0/1 |
| `plan_type` | categorical | basic / standard / premium |
| `contract_type` | categorical | monthly / one_year / two_year |
| `region` | categorical | north / south / east / west |
| `device_type` | categorical | android / ios / desktop |
| **`churned`** | **binary** | **response field (1 = churned)** |

## How the label is made
`churned` is sampled from a logistic model over the features (monthly contracts,
support calls, late payments and low satisfaction push churn up; long tenure,
autopay and more services push it down), plus Gaussian noise on the log-odds.
So the signal is real but not separable — a good model lands well short of 100%,
which is what you want from a benchmark dataset.

Class balance: ~44% positive / ~56% negative.

## Run
```bash
python generate_data.py   # regenerate the CSV (deterministic)
python train.py           # train + evaluate
```

`train.py` does a 64/16/20 stratified train/val/test split, standardizes
numeric columns and one-hot encodes categoricals (both fit on the training
split only, so there's no leakage), then trains a 23→64→32→1 MLP with dropout,
`BCEWithLogitsLoss` and AdamW.

Early stopping selects the best epoch on **validation loss**, not AUC: AUC
scores only the ranking, so on a small validation split an early,
badly-calibrated epoch can top the AUC chart while classifying nearly every row
as the majority class at a 0.5 threshold. BCE loss penalizes that. The test
split is touched once, at the end.

Note the environment constraint: Python 3.9 caps torch at 2.2.2, which is built
against NumPy 1.x, so `numpy<2` is required.

## Results (seed 0)

| Metric | Value |
|---|---|
| Best epoch | 16 of 100 (early stopped at 41) |
| Test accuracy | 0.680 |
| Majority-class baseline | 0.560 |
| Test ROC AUC | 0.769 |
| F1 (churned) | 0.619 |
| F1 (stayed) | 0.724 |

Comfortably above the majority-class baseline, and short of perfect — as
intended for a noisy synthetic label.

## Environment

```bash
python3 -m venv .venv
.venv/bin/pip install torch pandas scikit-learn "numpy<2"
```

`numpy<2` is required on Python 3.9: that's the last Python torch 2.2.2 supports,
and it is compiled against the NumPy 1.x ABI. On Python 3.10+ you can drop the pin.
