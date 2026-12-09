"""Generate a synthetic 1000-row multi-class classification dataset.

Domain: network traffic classification. 14 feature fields + 1 response field
(`traffic_class`) with four classes: streaming / gaming / browsing /
file_transfer.

Where the binary churn dataset drew its label from a logistic model over the
features, this one is built the other way round -- the class is drawn first,
then each feature is sampled from that class's own distribution. That is the
natural generative story for multi-class data, and it produces exactly the kind
of partial overlap a classifier has to resolve (gaming and browsing are both
low-bandwidth; streaming and file_transfer are both high-bandwidth).
"""
import csv
import math
import random

random.seed(7)

N_ROWS = 1000
OUT = "network_traffic.csv"

# Deliberately imbalanced, so macro-averaged metrics differ from accuracy.
CLASSES = ["browsing", "streaming", "gaming", "file_transfer"]
CLASS_W = [0.34, 0.28, 0.22, 0.16]

# Fraction of rows whose label is replaced with a different random class.
# Keeps the ceiling below 100% so the problem stays honest.
LABEL_NOISE = 0.06

PROTOCOLS = ["tcp", "udp", "quic"]
# Protocol mix per class: gaming leans UDP, browsing leans QUIC/TCP.
PROTOCOL_W = {
    "browsing": [0.45, 0.05, 0.50],
    "streaming": [0.35, 0.20, 0.45],
    "gaming": [0.15, 0.75, 0.10],
    "file_transfer": [0.85, 0.05, 0.10],
}
TIMES = ["morning", "afternoon", "evening", "night"]
TIME_W = {
    "browsing": [0.30, 0.30, 0.25, 0.15],
    "streaming": [0.10, 0.20, 0.50, 0.20],
    "gaming": [0.10, 0.20, 0.45, 0.25],
    "file_transfer": [0.30, 0.35, 0.20, 0.15],
}
DEVICES = ["mobile", "desktop", "console", "tv"]
DEVICE_W = {
    "browsing": [0.50, 0.42, 0.04, 0.04],
    "streaming": [0.25, 0.20, 0.15, 0.40],
    "gaming": [0.15, 0.40, 0.43, 0.02],
    "file_transfer": [0.08, 0.86, 0.04, 0.02],
}


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def lognormal(median, sigma, lo, hi):
    """Heavy-tailed positive draw -- realistic for byte counts and durations."""
    return clamp(math.exp(random.gauss(math.log(median), sigma)), lo, hi)


def sample_features(cls):
    """Draw one row's features from the given class's distributions."""
    if cls == "browsing":
        duration = lognormal(45, 0.9, 1, 3600)
        throughput = lognormal(0.35, 0.8, 0.01, 50)       # Mbps
        avg_packet_size = clamp(random.gauss(780, 190), 64, 1500)
        upload_ratio = clamp(random.gauss(0.22, 0.09), 0.01, 0.95)
        jitter = clamp(random.gauss(14, 7), 0.2, 120)
        latency = clamp(random.gauss(58, 24), 2, 400)
        loss = clamp(random.expovariate(1 / 0.35), 0, 12)
        num_connections = max(1, int(random.gauss(22, 11)))
        burst_count = max(0, int(random.gauss(14, 7)))
    elif cls == "streaming":
        duration = lognormal(1500, 0.7, 10, 14400)
        throughput = lognormal(7.5, 0.55, 0.05, 90)
        avg_packet_size = clamp(random.gauss(1320, 140), 64, 1500)
        upload_ratio = clamp(random.gauss(0.05, 0.03), 0.005, 0.5)
        jitter = clamp(random.gauss(7, 4), 0.2, 120)
        latency = clamp(random.gauss(42, 18), 2, 400)
        loss = clamp(random.expovariate(1 / 0.25), 0, 12)
        num_connections = max(1, int(random.gauss(5, 3)))
        burst_count = max(0, int(random.gauss(5, 3)))
    elif cls == "gaming":
        duration = lognormal(1100, 0.8, 10, 14400)
        throughput = lognormal(0.9, 0.6, 0.01, 50)
        avg_packet_size = clamp(random.gauss(220, 80), 64, 1500)
        upload_ratio = clamp(random.gauss(0.46, 0.11), 0.01, 0.95)
        jitter = clamp(random.gauss(5, 3), 0.2, 120)
        latency = clamp(random.gauss(31, 14), 2, 400)
        loss = clamp(random.expovariate(1 / 0.45), 0, 12)
        num_connections = max(1, int(random.gauss(4, 2)))
        burst_count = max(0, int(random.gauss(40, 16)))
    else:  # file_transfer
        duration = lognormal(420, 1.0, 5, 14400)
        throughput = lognormal(28, 0.7, 0.1, 140)
        avg_packet_size = clamp(random.gauss(1440, 70), 64, 1500)
        upload_ratio = clamp(random.gauss(0.38, 0.28), 0.01, 0.99)
        jitter = clamp(random.gauss(11, 6), 0.2, 120)
        latency = clamp(random.gauss(50, 22), 2, 400)
        loss = clamp(random.expovariate(1 / 0.30), 0, 12)
        num_connections = max(1, int(random.gauss(3, 2)))
        burst_count = max(0, int(random.gauss(3, 2)))

    # Derived fields -- consistent with the primitives above, as in real telemetry.
    total_bytes = throughput * 1e6 / 8 * duration
    packets_per_sec = (total_bytes / avg_packet_size) / duration
    retransmits = int(max(0, random.gauss(loss * 9, 5)))

    return {
        "duration_sec": round(duration, 2),
        "total_bytes": int(total_bytes),
        "throughput_mbps": round(throughput, 4),
        "avg_packet_size": round(avg_packet_size, 1),
        "packets_per_sec": round(packets_per_sec, 2),
        "upload_ratio": round(upload_ratio, 4),
        "jitter_ms": round(jitter, 2),
        "latency_ms": round(latency, 2),
        "packet_loss_pct": round(loss, 3),
        "tcp_retransmits": retransmits,
        "num_connections": num_connections,
        "burst_count": burst_count,
        "protocol": random.choices(PROTOCOLS, weights=PROTOCOL_W[cls])[0],
        "time_of_day": random.choices(TIMES, weights=TIME_W[cls])[0],
        "device_type": random.choices(DEVICES, weights=DEVICE_W[cls])[0],
    }


rows = []
noisy = 0
for i in range(1, N_ROWS + 1):
    true_cls = random.choices(CLASSES, weights=CLASS_W)[0]
    feats = sample_features(true_cls)

    label = true_cls
    if random.random() < LABEL_NOISE:
        label = random.choice([c for c in CLASSES if c != true_cls])
        noisy += 1

    rows.append({"session_id": f"SESS{i:05d}", **feats, "traffic_class": label})

with open(OUT, "w", newline="") as fh:
    writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

print(f"wrote {OUT}: {len(rows)} rows, {len(rows[0])} columns")
print(f"label noise applied to {noisy} rows ({noisy / len(rows):.1%})")
for c in CLASSES:
    n = sum(r["traffic_class"] == c for r in rows)
    print(f"  {c:<14} {n:>4}  ({n / len(rows):.1%})")
