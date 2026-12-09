"""Binary classification on customer_churn.csv with a PyTorch MLP.

Three-way split: train / validation / test. The validation split picks the best
epoch (early stopping) so the reported test numbers are not tuned on the test
set -- with only ~640 training rows the net starts overfitting within ~20
epochs, so this matters.

Selection uses validation *loss*, not AUC. AUC only scores the ranking, so on a
small validation split an early, badly-calibrated epoch can win on AUC while
predicting nearly every row as the majority class at a 0.5 threshold. BCE loss
penalizes that miscalibration.
"""
import copy

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import accuracy_score, classification_report, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from torch.utils.data import DataLoader, TensorDataset

SEED = 0
CSV = "customer_churn.csv"
TARGET = "churned"
DROP = ["customer_id"]
CATEGORICAL = ["plan_type", "contract_type", "region", "device_type"]
EPOCHS = 100
PATIENCE = 25

torch.manual_seed(SEED)
np.random.seed(SEED)

# ---------- data ----------
df = pd.read_csv(CSV).drop(columns=DROP)
y = df.pop(TARGET).to_numpy(dtype=np.float32)
numeric = [c for c in df.columns if c not in CATEGORICAL]

# 64 / 16 / 20 train / val / test, stratified on the label.
X_fit, X_te_df, y_fit, y_te = train_test_split(
    df, y, test_size=0.2, random_state=SEED, stratify=y
)
X_tr_df, X_va_df, y_tr, y_va = train_test_split(
    X_fit, y_fit, test_size=0.2, random_state=SEED, stratify=y_fit
)

# Preprocessors are fit on the training split only -- no leakage.
scaler = StandardScaler().fit(X_tr_df[numeric])
encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False).fit(X_tr_df[CATEGORICAL])


def transform(frame):
    return np.hstack(
        [scaler.transform(frame[numeric]), encoder.transform(frame[CATEGORICAL])]
    ).astype(np.float32)


X_tr, X_va, X_te = transform(X_tr_df), transform(X_va_df), transform(X_te_df)
print(f"train {X_tr.shape}  val {X_va.shape}  test {X_te.shape}  positive rate {y.mean():.3f}")

train_loader = DataLoader(
    TensorDataset(torch.from_numpy(X_tr), torch.from_numpy(y_tr)),
    batch_size=32,
    shuffle=True,
)
X_va_t, X_te_t = torch.from_numpy(X_va), torch.from_numpy(X_te)


# ---------- model ----------
class Net(nn.Module):
    def __init__(self, n_features):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_features, 64),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(32, 1),  # single logit; sigmoid lives in the loss
        )

    def forward(self, x):
        return self.net(x).squeeze(-1)


model = Net(X_tr.shape[1])
criterion = nn.BCEWithLogitsLoss()
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)


def predict(x):
    model.eval()
    with torch.no_grad():
        return torch.sigmoid(model(x)).numpy()


# ---------- train with early stopping on validation loss ----------
y_va_t = torch.from_numpy(y_va)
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
    val_auc = roc_auc_score(y_va, torch.sigmoid(val_logits).numpy())

    if val_loss < best_loss:
        best_loss, best_epoch, stale = val_loss, epoch, 0
        best_state = copy.deepcopy(model.state_dict())
    else:
        stale += 1

    if epoch % 10 == 0 or epoch == 1:
        print(
            f"epoch {epoch:3d}  train_loss {running / len(X_tr):.4f}  "
            f"val_loss {val_loss:.4f}  val_auc {val_auc:.4f}"
        )

    if stale >= PATIENCE:
        print(f"early stop at epoch {epoch} (no val improvement for {PATIENCE} epochs)")
        break

model.load_state_dict(best_state)
print(f"\nrestored best epoch {best_epoch} (val loss {best_loss:.4f})")

# ---------- evaluate on the held-out test split ----------
probs = predict(X_te_t)
preds = (probs >= 0.5).astype(int)
majority = max(y_te.mean(), 1 - y_te.mean())

print(f"test accuracy {accuracy_score(y_te, preds):.4f}  (majority-class baseline {majority:.4f})")
print(f"test ROC AUC  {roc_auc_score(y_te, probs):.4f}")
print("\n" + classification_report(y_te, preds, target_names=["stayed", "churned"], digits=3))

torch.save(model.state_dict(), "churn_model.pt")
print("saved churn_model.pt")
