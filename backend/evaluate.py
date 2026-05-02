"""
AI Evaluation Script — Smart Safe Face Recognition
====================================================
Produces ALL metrics and plots required for Chapter 9 of the report:

  Section 9.2.1  → accuracy, precision, recall, F1  (printed + metrics.json)
  Section 9.2.2  → confusion_matrix.png
  Section 9.3.3  → pr_curve.png
  Section 9.3.2  → accuracy_vs_threshold.png
  Section 9.3.4  → score_distribution.png  (genuine vs impostor)
  Section 9.4.2  → avg_latency_ms          (metrics.json)
  Section 9.4.3  → fps                     (metrics.json)
  Section 9.5.1  → model_size_mb           (metrics.json)
  Section 9.5.2  → ram_usage_mb            (metrics.json)

Usage
-----
    python evaluate.py

Requirements
------------
    pip install psutil       (memory measurement)
    All other packages already in requirements.txt
"""

import os
import time
import json
import numpy as np
import psutil
from tqdm import tqdm
from sklearn.metrics import (
    accuracy_score,
    precision_recall_fscore_support,
    precision_recall_curve,
    confusion_matrix,
)
import matplotlib
matplotlib.use("Agg")          # non-interactive backend — works without a display
import matplotlib.pyplot as plt
import seaborn as sns
from PIL import Image

# Import helpers from app.py (must run in the same virtualenv)
from app import load_face_models, extract_embedding, cosine_similarity

# ─── Configuration ────────────────────────────────────────────────────────────
TEST_DIR        = "test_set"   # subfolders = person names + 'unknown'
ENROLL_DIR      = "dataset"    # enrollment images (mean embeddings computed here)
COSINE_THRESHOLD = 0.60        # must match app.py COSINE_THRESHOLD
OUTPUT_DIR      = "eval_results"
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
#  HELPER FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def load_images_from_folder(folder):
    """Return list of (image_path, label) where label = subfolder name."""
    data = []
    if not os.path.isdir(folder):
        raise FileNotFoundError(
            f"Folder '{folder}' not found.\n"
            f"Create it with one subfolder per person (+ 'unknown') and put test images inside."
        )
    for person in sorted(os.listdir(folder)):
        person_dir = os.path.join(folder, person)
        if not os.path.isdir(person_dir):
            continue
        for fname in sorted(os.listdir(person_dir)):
            if fname.lower().endswith((".jpg", ".jpeg", ".png")):
                data.append((os.path.join(person_dir, fname), person))
    return data


def get_enrolled_embeddings(enroll_dir, models):
    """
    For every person in enroll_dir, compute the mean embedding across all their
    enrollment images.  Returns dict  { person_name: np.ndarray | None }.
    """
    if not os.path.isdir(enroll_dir):
        raise FileNotFoundError(
            f"Enrollment folder '{enroll_dir}' not found.\n"
            f"Enroll at least one person via the web UI before running evaluation."
        )
    enrolled = {}
    persons = [p for p in sorted(os.listdir(enroll_dir))
               if os.path.isdir(os.path.join(enroll_dir, p))]
    print(f"[Enroll] Computing embeddings for {len(persons)} person(s): {persons}")
    for person in persons:
        person_dir = os.path.join(enroll_dir, person)
        embs = []
        for fname in sorted(os.listdir(person_dir)):
            if fname.lower().endswith((".jpg", ".jpeg", ".png")):
                img = Image.open(os.path.join(person_dir, fname)).convert("RGB")
                emb, found = extract_embedding(img)
                if found:
                    embs.append(emb)
        if embs:
            enrolled[person] = np.mean(embs, axis=0)
            print(f"  {person}: {len(embs)} image(s) used")
        else:
            enrolled[person] = None
            print(f"  {person}: WARNING — no face detected in any enrollment image")
    return enrolled


def measure_ram_mb():
    """Return current process RSS memory in MB."""
    proc = psutil.Process(os.getpid())
    return proc.memory_info().rss / (1024 ** 2)


def get_model_size_mb():
    """
    Count FaceNet (InceptionResnetV1) parameters and convert to MB.
    Each parameter is stored as float32 = 4 bytes.
    """
    import torch
    from facenet_pytorch import InceptionResnetV1
    model = InceptionResnetV1(pretrained="vggface2")
    n_params = sum(p.numel() for p in model.parameters())
    size_mb  = n_params * 4 / (1024 ** 2)
    return round(size_mb, 2)


# ══════════════════════════════════════════════════════════════════════════════
#  PLOTTING FUNCTIONS  (one function per figure → easy to re-run individually)
# ══════════════════════════════════════════════════════════════════════════════

def plot_confusion_matrix(y_true, y_pred, output_dir):
    """Figure 9.1 — Confusion matrix (Section 9.2.2)."""
    labels = sorted(set(y_true + y_pred))
    cm = confusion_matrix(y_true, y_pred, labels=labels)

    fig, ax = plt.subplots(figsize=(max(6, len(labels) * 1.2), max(5, len(labels))))
    sns.heatmap(
        cm, annot=True, fmt="d",
        xticklabels=labels, yticklabels=labels,
        cmap="Blues", linewidths=0.5, ax=ax
    )
    ax.set_title("Confusion Matrix", fontsize=14, pad=12)
    ax.set_xlabel("Predicted Label", fontsize=11)
    ax.set_ylabel("True Label", fontsize=11)
    plt.xticks(rotation=45, ha="right", fontsize=9)
    plt.yticks(rotation=0, fontsize=9)
    plt.tight_layout()
    path = os.path.join(output_dir, "confusion_matrix.png")
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"[Plot] Saved {path}")


def plot_pr_curve(y_pred, y_true, confidences, output_dir):
    """
    Figure 9.4 — Precision-Recall curve (Section 9.3.3).

    Binary formulation:
      score  = cosine similarity of the best match
      label  = 1 if the best-match person equals the true person, else 0
    Only samples where a face WAS detected are included (confidence > 0).
    """
    scores      = []
    true_binary = []
    for i, (p, conf) in enumerate(zip(y_pred, confidences)):
        if p is not None:                           # face was detected
            scores.append(conf)
            true_binary.append(1 if p == y_true[i] else 0)

    if not scores:
        print("[Plot] PR curve skipped — no valid predictions found.")
        return

    p_curve, r_curve, thresholds_pr = precision_recall_curve(true_binary, scores)

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(r_curve, p_curve, color="#2563eb", linewidth=2, label="PR curve")
    ax.axvline(x=0.9, color="gray", linestyle=":", linewidth=1, alpha=0.6)
    ax.set_xlabel("Recall", fontsize=12)
    ax.set_ylabel("Precision", fontsize=12)
    ax.set_title("Precision-Recall Curve", fontsize=14)
    ax.set_xlim([0.0, 1.05])
    ax.set_ylim([0.0, 1.05])
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    path = os.path.join(output_dir, "pr_curve.png")
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"[Plot] Saved {path}")


def plot_accuracy_vs_threshold(y_pred_raw, y_true, confidences, output_dir):
    """
    Figure 9.3 — Accuracy as a function of cosine similarity threshold
    (Section 9.3.2).

    For each threshold value θ:
      - A sample is predicted as its best-match person if conf >= θ, else 'rejected'.
      - Accuracy = fraction of all samples predicted correctly
        (rejected counts as wrong for enrolled persons, correct for 'unknown').
    """
    thresholds  = np.arange(0.0, 1.01, 0.01)
    acc_values  = []

    for th in thresholds:
        preds_th = []
        for i in range(len(y_true)):
            p    = y_pred_raw[i]          # best-match person name (regardless of threshold)
            conf = confidences[i]
            if p is not None and conf >= th:
                preds_th.append(p)        # predict this person
            else:
                preds_th.append("rejected")
        # A 'rejected' prediction is correct only if true label is 'unknown'
        correct = sum(
            1 for pred, true in zip(preds_th, y_true)
            if pred == true or (pred == "rejected" and true == "unknown")
        )
        acc_values.append(correct / len(y_true))

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(thresholds, acc_values, color="#2563eb", linewidth=2)
    ax.axvline(x=COSINE_THRESHOLD, color="#dc2626", linestyle="--",
               linewidth=1.5, label=f"θ = {COSINE_THRESHOLD} (production)")
    best_idx = int(np.argmax(acc_values))
    ax.axvline(x=thresholds[best_idx], color="#16a34a", linestyle=":",
               linewidth=1.5, label=f"Best θ = {thresholds[best_idx]:.2f} (acc={acc_values[best_idx]:.3f})")
    ax.set_xlabel("Cosine Similarity Threshold θ", fontsize=12)
    ax.set_ylabel("Accuracy", fontsize=12)
    ax.set_title("Accuracy vs. Cosine Similarity Threshold", fontsize=14)
    ax.set_xlim([0.0, 1.0])
    ax.set_ylim([0.0, 1.05])
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    path = os.path.join(output_dir, "accuracy_vs_threshold.png")
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"[Plot] Saved {path}")


def plot_score_distribution(y_pred, y_true, confidences, output_dir):
    """
    Figure 9.5 — Cosine similarity score distribution: genuine vs. impostor
    (Section 9.3.4 — 'Predicted vs. Real' equivalent for embedding systems).

    Genuine  = the best-match person IS the true person  (correct recognition)
    Impostor = the best-match person IS NOT the true person  (wrong recognition)
    Only samples where a face was detected are included.
    """
    genuine_scores  = []
    impostor_scores = []

    for i, (p, conf) in enumerate(zip(y_pred, confidences)):
        if p is None:
            continue                   # no face detected — skip
        if p == y_true[i]:
            genuine_scores.append(conf)
        else:
            impostor_scores.append(conf)

    if not genuine_scores and not impostor_scores:
        print("[Plot] Score distribution skipped — no valid predictions found.")
        return

    fig, ax = plt.subplots(figsize=(8, 5))
    bins = np.linspace(0, 1, 40)

    if genuine_scores:
        ax.hist(genuine_scores,  bins=bins, alpha=0.75,
                label=f"Genuine ({len(genuine_scores)} samples)",
                color="#2563eb", edgecolor="white", linewidth=0.4)
    if impostor_scores:
        ax.hist(impostor_scores, bins=bins, alpha=0.75,
                label=f"Impostor ({len(impostor_scores)} samples)",
                color="#dc2626", edgecolor="white", linewidth=0.4)

    ax.axvline(x=COSINE_THRESHOLD, color="black", linestyle="--", linewidth=2,
               label=f"Threshold θ = {COSINE_THRESHOLD}")

    ax.set_xlabel("Cosine Similarity Score", fontsize=12)
    ax.set_ylabel("Number of Samples", fontsize=12)
    ax.set_title("Score Distribution: Genuine vs. Impostor Pairs", fontsize=14)
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    path = os.path.join(output_dir, "score_distribution.png")
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"[Plot] Saved {path}")


def plot_latency_histogram(latencies, output_dir):
    """
    Bonus plot — latency distribution across all inference calls.
    Useful to show in the report alongside the average latency number.
    """
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(latencies, bins=30, color="#7c3aed", edgecolor="white",
            linewidth=0.4, alpha=0.85)
    ax.axvline(x=np.mean(latencies), color="#dc2626", linestyle="--",
               linewidth=1.8, label=f"Mean = {np.mean(latencies):.1f} ms")
    ax.axvline(x=np.median(latencies), color="#16a34a", linestyle=":",
               linewidth=1.8, label=f"Median = {np.median(latencies):.1f} ms")
    ax.set_xlabel("Inference Latency (ms)", fontsize=12)
    ax.set_ylabel("Number of Samples", fontsize=12)
    ax.set_title("Per-Sample Inference Latency Distribution", fontsize=14)
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    path = os.path.join(output_dir, "latency_histogram.png")
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"[Plot] Saved {path}")


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN EVALUATION FUNCTION
# ══════════════════════════════════════════════════════════════════════════════

def evaluate():
    # ── Step 1: measure RAM before model load ─────────────────────────────────
    ram_before = measure_ram_mb()

    # ── Step 2: load AI models ────────────────────────────────────────────────
    print("=" * 60)
    print("  Smart Safe — AI Evaluation")
    print("=" * 60)
    print("\n[1/6] Loading MTCNN + FaceNet models...")
    models = load_face_models()
    if not models.get("ready"):
        print("ERROR: AI models could not be loaded. Check your environment.")
        return

    ram_after = measure_ram_mb()
    ram_used  = ram_after - ram_before
    print(f"      RAM before load : {ram_before:.1f} MB")
    print(f"      RAM after  load : {ram_after:.1f} MB")
    print(f"      Model RAM usage : {ram_used:.1f} MB")
    print(f"      Device          : {models.get('device', 'cpu').upper()}")

    # ── Step 3: compute enrolled reference embeddings ─────────────────────────
    print(f"\n[2/6] Computing enrollment embeddings from '{ENROLL_DIR}/'...")
    enrolled = get_enrolled_embeddings(ENROLL_DIR, models)
    valid_enrolled = {k: v for k, v in enrolled.items() if v is not None}
    print(f"      Valid enrolled persons: {list(valid_enrolled.keys())}")

    # ── Step 4: load test images ──────────────────────────────────────────────
    print(f"\n[3/6] Loading test images from '{TEST_DIR}/'...")
    test_data = load_images_from_folder(TEST_DIR)
    print(f"      Total test images: {len(test_data)}")

    # ── Step 5: run inference on every test image ─────────────────────────────
    print(f"\n[4/6] Running inference (threshold θ = {COSINE_THRESHOLD})...")
    y_true        = []   # ground truth label (folder name)
    y_pred_raw    = []   # best-match person name regardless of threshold
    y_pred        = []   # prediction after applying threshold (None = rejected)
    confidences   = []   # cosine similarity of best match
    latencies     = []   # per-image inference time in ms
    no_face_count = 0

    for img_path, true_label in tqdm(test_data, unit="img"):
        img   = Image.open(img_path).convert("RGB")
        start = time.perf_counter()
        emb, face_found = extract_embedding(img)
        latency = (time.perf_counter() - start) * 1000   # convert to ms
        latencies.append(latency)

        if not face_found:
            # No face detected — record as rejection
            no_face_count += 1
            y_true.append(true_label)
            y_pred_raw.append(None)
            y_pred.append(None)
            confidences.append(0.0)
            continue

        # Find best matching enrolled person
        best_sim    = -1.0
        best_person = None
        for person, ref_emb in valid_enrolled.items():
            sim = cosine_similarity(emb, ref_emb)
            if sim > best_sim:
                best_sim    = sim
                best_person = person

        # Apply threshold — reject if below COSINE_THRESHOLD
        prediction = best_person if best_sim >= COSINE_THRESHOLD else None

        y_true.append(true_label)
        y_pred_raw.append(best_person)   # best match (ignoring threshold)
        y_pred.append(prediction)        # actual decision
        confidences.append(best_sim)

    face_detection_rate = (len(test_data) - no_face_count) / len(test_data) * 100

    # ── Step 6: compute classification metrics ────────────────────────────────
    print(f"\n[5/6] Computing metrics...")

    # Use only samples where a face was detected AND a prediction was made
    valid_idx      = [i for i, p in enumerate(y_pred) if p is not None]
    y_true_valid   = [y_true[i]  for i in valid_idx]
    y_pred_valid   = [y_pred[i]  for i in valid_idx]

    if len(y_true_valid) == 0:
        print("ERROR: No valid predictions — check that test_set/ has images with visible faces.")
        return

    accuracy  = accuracy_score(y_true_valid, y_pred_valid)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true_valid, y_pred_valid,
        average="weighted",
        zero_division=0
    )

    avg_latency = float(np.mean(latencies))
    fps         = 1000.0 / avg_latency
    model_size  = get_model_size_mb()

    # ── Print results ──────────────────────────────────────────────────────────
    print()
    print("=" * 60)
    print("  EVALUATION RESULTS")
    print("=" * 60)
    print(f"  Samples total         : {len(test_data)}")
    print(f"  Faces detected        : {len(test_data) - no_face_count}  "
          f"(detection rate: {face_detection_rate:.1f}%)")
    print(f"  Valid predictions     : {len(y_true_valid)}")
    print()
    print(f"  Accuracy              : {accuracy:.4f}  ({accuracy*100:.2f}%)")
    print(f"  Precision (weighted)  : {precision:.4f}  ({precision*100:.2f}%)")
    print(f"  Recall    (weighted)  : {recall:.4f}  ({recall*100:.2f}%)")
    print(f"  F1-score  (weighted)  : {f1:.4f}  ({f1*100:.2f}%)")
    print()
    print(f"  Avg latency           : {avg_latency:.2f} ms")
    print(f"  FPS                   : {fps:.2f}")
    print(f"  Min latency           : {np.min(latencies):.2f} ms")
    print(f"  Max latency           : {np.max(latencies):.2f} ms")
    print(f"  Std latency           : {np.std(latencies):.2f} ms")
    print()
    print(f"  Model size (FP32)     : {model_size:.2f} MB")
    print(f"  RAM used by models    : {ram_used:.1f} MB")
    print(f"  Total process RAM     : {ram_after:.1f} MB")
    print(f"  Device                : {models.get('device', 'cpu').upper()}")
    print(f"  Threshold used        : {COSINE_THRESHOLD}")
    print("=" * 60)

    # ── Step 7: generate all plots ────────────────────────────────────────────
    print(f"\n[6/6] Generating plots → {OUTPUT_DIR}/")

    # Figure 9.1 — Confusion matrix
    plot_confusion_matrix(y_true_valid, y_pred_valid, OUTPUT_DIR)

    # Figure 9.4 — Precision-Recall curve
    plot_pr_curve(y_pred, y_true, confidences, OUTPUT_DIR)

    # Figure 9.3 — Accuracy vs threshold
    plot_accuracy_vs_threshold(y_pred_raw, y_true, confidences, OUTPUT_DIR)

    # Figure 9.5 — Score distribution (genuine vs impostor)
    plot_score_distribution(y_pred_raw, y_true, confidences, OUTPUT_DIR)

    # Bonus — Latency histogram
    plot_latency_histogram(latencies, OUTPUT_DIR)

    # ── Save metrics to JSON ───────────────────────────────────────────────────
    metrics = {
        "accuracy":               round(accuracy, 4),
        "precision":              round(precision, 4),
        "recall":                 round(recall, 4),
        "f1":                     round(f1, 4),
        "avg_latency_ms":         round(avg_latency, 2),
        "min_latency_ms":         round(float(np.min(latencies)), 2),
        "max_latency_ms":         round(float(np.max(latencies)), 2),
        "std_latency_ms":         round(float(np.std(latencies)), 2),
        "fps":                    round(fps, 2),
        "face_detection_rate_pct": round(face_detection_rate, 2),
        "total_samples":          len(test_data),
        "valid_predictions":      len(y_true_valid),
        "no_face_detected":       no_face_count,
        "model_size_mb":          model_size,
        "ram_model_usage_mb":     round(ram_used, 1),
        "ram_total_process_mb":   round(ram_after, 1),
        "device":                 models.get("device", "cpu"),
        "threshold_used":         COSINE_THRESHOLD,
        "enrolled_persons":       list(valid_enrolled.keys()),
    }
    metrics_path = os.path.join(OUTPUT_DIR, "metrics.json")
    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"[JSON] Saved {metrics_path}")

    print(f"\nDone. All outputs saved to {OUTPUT_DIR}/")
    print("Files generated:")
    for fname in sorted(os.listdir(OUTPUT_DIR)):
        fpath = os.path.join(OUTPUT_DIR, fname)
        size  = os.path.getsize(fpath)
        print(f"  {fname:<35} {size / 1024:.1f} KB")


# ══════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    evaluate()