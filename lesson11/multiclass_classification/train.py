"""Multi-class classification on network_traffic.csv with a PyTorch MLP.

Parallel to ../binary_classification/train.py. The differences that matter when
moving from 2 classes to K classes:

  * the head emits K logits instead of 1
  * CrossEntropyLoss replaces BCEWithLogitsLoss (it applies log-softmax
    internally, so the model must NOT end in a softmax)
  * targets are int64 class indices, not floats
  * accuracy alone is misleading on imbalanced classes, so macro F1 and a
    confusion matrix are reported alongside it

Several features are heavy-tailed (bytes, throughput, duration span orders of
magnitude), so those are log1p-transformed before standardization.
"""
import copy

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, OneHotEncoder, StandardScaler
from torch.utils.data import DataLoader, TensorDataset

SEED = 0
CSV = "network_traffic.csv"
TARGET = "traffic_class"
DROP = ["session_id"]
CATEGORICAL = ["protocol", "time_of_day", "device_type"]
LOG_SCALE = ["duration_sec", "total_bytes", "throughput_mbps", "packets_per_sec"]
EPOCHS = 150
PATIENCE = 25

torch.manual_seed(SEED)
np.random.seed(SEED)

# ---------- data ----------
df = pd.read_csv(CSV).drop(columns=DROP)

label_encoder = LabelEncoder()
y = label_encoder.fit_transform(df.pop(TARGET)).astype(np.int64)
class_names = list(label_encoder.classes_)
n_classes = len(class_names)
print(f"{n_classes} classes: {class_names}")

df[LOG_SCALE] = np.log1p(df[LOG_SCALE])
numeric = [c for c in df.columns if c not in CATEGORICAL]

# 64 / 16 / 20 train / val / test, stratified so every split keeps the class mix.
X_fit, X_te_df, y_fit, y_te = train_test_split(
    df, y, test_size=0.2, random_state=SEED, stratify=y
)
X_tr_df, X_va_df, y_tr, y_va = train_test_split(
    X_fit, y_fit, test_size=0.2, random_state=SEED, stratify=y_fit
)

# Fit preprocessing on the training split only -- no leakage.
scaler = StandardScaler().fit(X_tr_df[numeric])
encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False).fit(X_tr_df[CATEGORICAL])


def transform(frame):
    return np.hstack(
        [scaler.transform(frame[numeric]), encoder.transform(frame[CATEGORICAL])]
    ).astype(np.float32)


X_tr, X_va, X_te = transform(X_tr_df), transform(X_va_df), transform(X_te_df)
print(f"train {X_tr.shape}  val {X_va.shape}  test {X_te.shape}")

train_loader = DataLoader(
    TensorDataset(torch.from_numpy(X_tr), torch.from_numpy(y_tr)),
    batch_size=32,
    shuffle=True,
)
X_va_t, y_va_t = torch.from_numpy(X_va), torch.from_numpy(y_va)
X_te_t = torch.from_numpy(X_te)


# ---------- model ----------
class Net(nn.Module):
    def __init__(self, n_features, n_classes):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_features, 64),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(32, n_classes),  # raw logits -- no softmax here
        )

    def forward(self, x):
        return self.net(x)


model = Net(X_tr.shape[1], n_classes)

# Inverse-frequency class weights, so the rarest class is not ignored.
counts = np.bincount(y_tr, minlength=n_classes)
weights = torch.tensor(len(y_tr) / (n_classes * counts), dtype=torch.float32)
print("class weights:", {c: round(float(w), 3) for c, w in zip(class_names, weights)})

criterion = nn.CrossEntropyLoss(weight=weights)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

# ---------- train with early stopping on validation loss ----------
best_loss, best_epoch, best_state, stale = float("inf"), 0, None, 0
for epoch in range(1, EPOCHS + 1):
    model.train()
    running = 0.0
    for xb, yb in train_loader:
        optimizer.zero_grad()
        loss = criterion(model(xb), yb)
        loss.backward()
        optimizer.step()
        running += loss.item() * len(xb)

    model.eval()
    with torch.no_grad():
        val_logits = model(X_va_t)
        val_loss = criterion(val_logits, y_va_t).item()
    val_acc = accuracy_score(y_va, val_logits.argmax(1).numpy())

    if val_loss < best_loss:
        best_loss, best_epoch, stale = val_loss, epoch, 0
        best_state = copy.deepcopy(model.state_dict())
    else:
        stale += 1

    if epoch % 10 == 0 or epoch == 1:
        print(
            f"epoch {epoch:3d}  train_loss {running / len(X_tr):.4f}  "
            f"val_loss {val_loss:.4f}  val_acc {val_acc:.4f}"
        )

    if stale >= PATIENCE:
        print(f"early stop at epoch {epoch} (no val improvement for {PATIENCE} epochs)")
        break

model.load_state_dict(best_state)
print(f"\nrestored best epoch {best_epoch} (val loss {best_loss:.4f})")

# ---------- evaluate on the held-out test split ----------
model.eval()
with torch.no_grad():
    logits = model(X_te_t)
    probs = torch.softmax(logits, dim=1).numpy()  # softmax only at inference
preds = probs.argmax(1)

majority = np.bincount(y_te).max() / len(y_te)
print(f"test accuracy  {accuracy_score(y_te, preds):.4f}  (majority-class baseline {majority:.4f})")
print(f"test macro F1  {f1_score(y_te, preds, average='macro'):.4f}")
print(f"test macro AUC {roc_auc_score(y_te, probs, multi_class='ovr', average='macro'):.4f}")

print("\n" + classification_report(y_te, preds, target_names=class_names, digits=3))

print("confusion matrix (rows = true, cols = predicted)")
cm = confusion_matrix(y_te, preds)
width = max(len(c) for c in class_names) + 2
print(" " * width + "".join(f"{c[:8]:>10}" for c in class_names))
for name, row in zip(class_names, cm):
    print(f"{name:<{width}}" + "".join(f"{v:>10}" for v in row))

torch.save(
    {"state_dict": model.state_dict(), "classes": class_names},
    "traffic_model.pt",
)
print("\nsaved traffic_model.pt")
