# Synthetic Multi-Class Classification Dataset + PyTorch Baseline

Companion to `../binary_classification/`. Same structure and conventions, but
four classes instead of two.

## Files
| File | Purpose |
|---|---|
| `generate_data.py` | Builds the dataset (stdlib only, seed 7) |
| `network_traffic.csv` | 1000 rows, 15 feature fields + 1 response field |
| `train.py` | PyTorch MLP multi-class classifier |
| `traffic_model.pt` | Saved weights + class names after training |

## Schema

| Field | Type | Notes |
|---|---|---|
| `session_id` | string | identifier, dropped before training |
| `duration_sec` | float | 1–14400, log-normal |
| `total_bytes` | int | derived: throughput × duration |
| `throughput_mbps` | float | log-normal, spans ~4 orders of magnitude |
| `avg_packet_size` | float | 64–1500 bytes |
| `packets_per_sec` | float | derived from bytes / packet size |
| `upload_ratio` | float | 0–1, upload share of traffic |
| `jitter_ms` | float | 0.2–120 |
| `latency_ms` | float | 2–400 |
| `packet_loss_pct` | float | 0–12, exponential |
| `tcp_retransmits` | int | correlated with packet loss |
| `num_connections` | int | concurrent connections |
| `burst_count` | int | traffic bursts observed |
| `protocol` | categorical | tcp / udp / quic |
| `time_of_day` | categorical | morning / afternoon / evening / night |
| `device_type` | categorical | mobile / desktop / console / tv |
| **`traffic_class`** | **categorical** | **response field — 4 classes** |

## How the label is made

Note the contrast with the binary dataset, which drew its label *from* the
features via a logistic model. Here the generative direction is reversed: the
class is sampled first, then every feature is drawn from that class's own
distribution. That is the natural story for multi-class data and it creates
realistic partial overlap — gaming and browsing are both low-bandwidth, while
streaming and file_transfer are both high-bandwidth, so no single feature
separates all four.

6% of labels are then replaced with a different random class, which caps
achievable accuracy below 100%.

Class balance is deliberately uneven, so macro-averaged metrics tell a
different story from plain accuracy:

| Class | Rows | Share |
|---|---|---|
| browsing | 368 | 36.8% |
| streaming | 275 | 27.5% |
| gaming | 216 | 21.6% |
| file_transfer | 141 | 14.1% |

## What changes going from binary to multi-class

| | Binary | Multi-class |
|---|---|---|
| Output layer | 1 logit | K logits |
| Loss | `BCEWithLogitsLoss` | `CrossEntropyLoss` |
| Target dtype | float32 (0.0/1.0) | int64 class index |
| Final activation | sigmoid (in loss) | log-softmax (in loss) |
| Headline metric | accuracy + ROC AUC | accuracy + macro F1 + confusion matrix |

`CrossEntropyLoss` applies log-softmax internally, so the model must **not** end
in a softmax — doing both is a common bug that flattens the gradients. Softmax
is applied only at inference, to turn logits into probabilities.

Two further additions over the binary script: heavy-tailed columns
(`duration_sec`, `total_bytes`, `throughput_mbps`, `packets_per_sec`) are
log1p-transformed before standardization, and the loss uses inverse-frequency
class weights so the smallest class isn't ignored.

## Run

```bash
python generate_data.py   # regenerate the CSV (deterministic)
python train.py           # train + evaluate
```

## Results (seed 0)

| Metric | Value |
|---|---|
| Best epoch | 16 of 150 (early stopped at 41) |
| Test accuracy | 0.925 |
| Majority-class baseline | 0.370 |
| Test macro F1 | 0.908 |
| Test macro AUC (OvR) | 0.936 |

Confusion matrix (rows = true, cols = predicted):

|  | browsing | file_transfer | gaming | streaming |
|---|---|---|---|---|
| **browsing** | 73 | 0 | 0 | 1 |
| **file_transfer** | 3 | 21 | 1 | 3 |
| **gaming** | 1 | 2 | 39 | 1 |
| **streaming** | 1 | 0 | 2 | 52 |

Worth reading the gap between the two headline numbers: accuracy is 0.925 but
macro F1 is 0.908, and the reason is visible in the matrix. `file_transfer` —
the rarest class, 28 test rows — has 0.750 recall, well below every other
class, while the largest class reaches 0.986. Accuracy is dominated by the
common classes and hides that; macro F1 weights all four equally and doesn't.
This is the main lesson the imbalanced class design is here to teach.

With 6% label noise the achievable ceiling is roughly 0.94, so the model is
close to optimal on this data. Note that it scores far higher than the binary
churn model (0.68) — not because four classes are easier than two, but because
the generative processes differ: class-conditional features separate much more
cleanly than a label sampled from a noisy logistic function of its features.

## Environment

```bash
python3 -m venv .venv
.venv/bin/pip install torch pandas scikit-learn "numpy<2"
```

`numpy<2` is required on Python 3.9: that's the last Python torch 2.2.2
supports, and it is compiled against the NumPy 1.x ABI. On Python 3.10+ you can
drop the pin.
