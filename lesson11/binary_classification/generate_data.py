"""Generate a synthetic 1000-row binary-classification dataset.

Domain: telecom customer churn. 12 feature fields + 1 binary response (`churned`).
The label is drawn from a logistic model over the features, so the signal is
genuinely learnable but noisy (no leakage, no separable shortcut).
"""
import csv
import math
import random

random.seed(42)

N_ROWS = 1000
OUT = "customer_churn.csv"

PLANS = ["basic", "standard", "premium"]
PLAN_W = [0.45, 0.35, 0.20]
CONTRACTS = ["monthly", "one_year", "two_year"]
CONTRACT_W = [0.55, 0.28, 0.17]
REGIONS = ["north", "south", "east", "west"]
DEVICES = ["android", "ios", "desktop"]

# Effect of each categorical level on the churn log-odds.
PLAN_EFFECT = {"basic": 0.45, "standard": 0.0, "premium": -0.40}
CONTRACT_EFFECT = {"monthly": 0.95, "one_year": -0.35, "two_year": -0.90}
DEVICE_EFFECT = {"android": 0.10, "ios": -0.05, "desktop": 0.0}


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


rows = []
for i in range(1, N_ROWS + 1):
    plan = random.choices(PLANS, weights=PLAN_W)[0]
    contract = random.choices(CONTRACTS, weights=CONTRACT_W)[0]
    region = random.choice(REGIONS)
    device = random.choice(DEVICES)

    age = int(clamp(random.gauss(41, 13), 18, 85))
    # Long-contract customers have been around longer.
    tenure_base = {"monthly": 11, "one_year": 24, "two_year": 40}[contract]
    tenure_months = int(clamp(random.gauss(tenure_base, 12), 1, 84))

    plan_base = {"basic": 32.0, "standard": 58.0, "premium": 92.0}[plan]
    monthly_charges = round(clamp(random.gauss(plan_base, 9.0), 15.0, 135.0), 2)
    total_charges = round(monthly_charges * tenure_months * random.uniform(0.93, 1.07), 2)

    data_usage_gb = round(clamp(random.gauss(28 + 14 * PLANS.index(plan), 12), 0.5, 140), 2)
    support_calls = min(12, int(random.expovariate(1 / 1.6)))
    late_payments = min(10, int(random.expovariate(1 / 0.9)))
    satisfaction_score = int(clamp(round(random.gauss(7.1 - 0.45 * support_calls, 1.6)), 1, 10))
    num_services = random.randint(1, 7)
    autopay = 1 if random.random() < (0.72 if contract != "monthly" else 0.38) else 0

    logit = (
        -1.15
        + PLAN_EFFECT[plan]
        + CONTRACT_EFFECT[contract]
        + DEVICE_EFFECT[device]
        + 0.26 * support_calls
        + 0.21 * late_payments
        - 0.34 * (satisfaction_score - 7)
        - 0.030 * (tenure_months - 24)
        + 0.016 * (monthly_charges - 58)
        - 0.012 * (data_usage_gb - 35)
        - 0.13 * (num_services - 4)
        - 0.55 * autopay
        - 0.010 * (age - 41)
    )
    # Noise keeps the Bayes-optimal accuracy well below 100%.
    logit += random.gauss(0, 0.8)
    churned = 1 if random.random() < sigmoid(logit) else 0

    rows.append(
        {
            "customer_id": f"CUST{i:05d}",
            "age": age,
            "tenure_months": tenure_months,
            "monthly_charges": monthly_charges,
            "total_charges": total_charges,
            "data_usage_gb": data_usage_gb,
            "support_calls": support_calls,
            "late_payments": late_payments,
            "satisfaction_score": satisfaction_score,
            "num_services": num_services,
            "autopay": autopay,
            "plan_type": plan,
            "contract_type": contract,
            "region": region,
            "device_type": device,
            "churned": churned,
        }
    )

with open(OUT, "w", newline="") as fh:
    writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

pos = sum(r["churned"] for r in rows)
print(f"wrote {OUT}: {len(rows)} rows, {len(rows[0])} columns")
print(f"churned=1: {pos} ({pos / len(rows):.1%})  churned=0: {len(rows) - pos}")
