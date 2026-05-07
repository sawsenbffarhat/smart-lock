"""
AI Evaluation Script — Smart Safe Face Recognition
====================================================
DETAILED VERSION — explains the classification decision for every single image.

Test-set layout expected:
  test_set/
    sawsen ben farhat/   ← 3 images  (enrolled person)
    rami ben farhat/     ← 2 images  (enrolled person)
    unknown/             ← 3 images  (strangers — should be REJECTED)

Sections produced:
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
    pip install psutil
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
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from PIL import Image

# Import helpers from app.py (must run in the same virtualenv)
from app import load_face_models, extract_embedding, cosine_similarity

# ─── Configuration ─────────────────────────────────────────────────────────────
TEST_DIR         = "test_set"
ENROLL_DIR       = "dataset"
COSINE_THRESHOLD = 0.60        # must match app.py COSINE_THRESHOLD
OUTPUT_DIR       = "eval_results"
UNKNOWN_LABEL    = "unknown"   # subfolder name for strangers
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
#  CONSOLE FORMATTING HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _sep(char="─", width=70):
    return char * width

def _section(title):
    print()
    print(_sep("═"))
    print(f"  {title}")
    print(_sep("═"))

def _verdict_icon(correct):
    return "✅ CORRECT" if correct else "❌ WRONG"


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
    Compute mean embedding across all enrollment images for every person.
    Returns dict { person_name: np.ndarray | None }.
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
            print(f"  {person}: {len(embs)} enrollment image(s) used → mean embedding stored")
        else:
            enrolled[person] = None
            print(f"  {person}: WARNING — no face detected in any enrollment image")
    return enrolled


def measure_ram_mb():
    proc = psutil.Process(os.getpid())
    return proc.memory_info().rss / (1024 ** 2)


def get_model_size_mb():
    import torch
    from facenet_pytorch import InceptionResnetV1
    model = InceptionResnetV1(pretrained="vggface2")
    n_params = sum(p.numel() for p in model.parameters())
    return round(n_params * 4 / (1024 ** 2), 2)


# ══════════════════════════════════════════════════════════════════════════════
#  PER-IMAGE DETAILED REASONING
# ══════════════════════════════════════════════════════════════════════════════

def explain_decision(img_path, true_label, face_found, best_person,
                     best_sim, all_sims, prediction, enrolled_names):
    """
    Print a human-readable explanation of WHY the model made its decision
    for a single image.

    Parameters
    ----------
    img_path     : path of the test image
    true_label   : ground-truth folder name (person name or 'unknown')
    face_found   : bool — did MTCNN detect a face?
    best_person  : name of the closest enrolled person (or None if no face)
    best_sim     : cosine similarity to the best match
    all_sims     : dict { person_name: similarity } for ALL enrolled persons
    prediction   : final decision (person name | 'unknown' | None)
    enrolled_names: list of enrolled person names
    """
    filename = os.path.basename(img_path)
    is_unknown_true = (true_label == UNKNOWN_LABEL)

    print(f"\n  📷  Image : {filename}")
    print(f"      Folder : {true_label}  →  ground truth = "
          f"{'STRANGER (not enrolled)' if is_unknown_true else 'ENROLLED PERSON'}")

    # ── Step A: face detection ────────────────────────────────────────────────
    if not face_found:
        print("      [Step 1] Face Detection   : NO FACE FOUND by MTCNN")
        print("               Reason           : The image may be blurry, too dark,")
        print("                                  too far away, or the face is occluded.")
        print("      [Step 2] Decision          : REJECTED (no embedding possible)")
        if is_unknown_true:
            print(f"      {_verdict_icon(True)}  — stranger correctly rejected (no face = no access)")
        else:
            print(f"      {_verdict_icon(False)}  — enrolled person wrongly rejected (face not detected)")
        return

    print("      [Step 1] Face Detection   : ✓ Face detected by MTCNN")

    # ── Step B: similarity against every enrolled person ─────────────────────
    print("      [Step 2] Cosine Similarity against enrolled persons:")
    for name in sorted(all_sims.keys()):
        sim = all_sims[name]
        bar_len = int(sim * 30)
        bar = "█" * bar_len + "░" * (30 - bar_len)
        marker = " ← BEST MATCH" if name == best_person else ""
        print(f"               {name:<25} {sim:.4f}  [{bar}]{marker}")

    print(f"      [Step 3] Threshold Check  : best_sim={best_sim:.4f}  vs  θ={COSINE_THRESHOLD}")

    # ── Step C: threshold decision ────────────────────────────────────────────
    if best_sim >= COSINE_THRESHOLD:
        print(f"               Result         : {best_sim:.4f} ≥ {COSINE_THRESHOLD}  → ACCESS GRANTED")
        print(f"               Predicted as   : {best_person}")

        # What does this mean?
        if not is_unknown_true:
            # Should be granted — check if right person
            if best_person == true_label:
                print(f"      [Reason]  The embedding of this image is close (sim={best_sim:.4f}) "
                      f"to the reference embedding of '{best_person}' stored during enrollment.")
                print(f"               This means the face geometry / features match the enrolled photos.")
                correct = True
            else:
                print(f"      [Reason]  The model matched this image to '{best_person}' instead of "
                      f"'{true_label}'.")
                print(f"               This is a FALSE POSITIVE — wrong person granted access.")
                print(f"               Possible causes: similar facial features between the two persons,")
                print(f"               or too few enrollment images for '{true_label}'.")
                correct = False
        else:
            # Stranger — should have been rejected
            print(f"      [Reason]  This image belongs to an UNKNOWN person, but the model gave a")
            print(f"               similarity of {best_sim:.4f} to '{best_person}' — above the threshold.")
            print(f"               This is a FALSE POSITIVE — a stranger was let in.")
            print(f"               Possible causes: the stranger looks similar to an enrolled person,")
            print(f"               or the threshold θ={COSINE_THRESHOLD} is too low.")
            correct = False

    else:
        print(f"               Result         : {best_sim:.4f} < {COSINE_THRESHOLD}  → ACCESS DENIED")
        print(f"               Predicted as   : unknown / rejected")

        if is_unknown_true:
            print(f"      [Reason]  This image belongs to a stranger. The best similarity found was")
            print(f"               {best_sim:.4f} to '{best_person}', which is below the threshold.")
            print(f"               The model correctly refused to recognise the face as anyone enrolled.")
            correct = True
        else:
            print(f"      [Reason]  This is '{true_label}' (enrolled), but their similarity score")
            print(f"               {best_sim:.4f} fell below θ={COSINE_THRESHOLD}.")
            print(f"               Possible causes: bad lighting, angle, glasses, or the test photo")
            print(f"               looks very different from the enrollment photos.")
            correct = False

    print(f"      {_verdict_icon(correct)}")


# ══════════════════════════════════════════════════════════════════════════════
#  PLOTTING FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def plot_confusion_matrix(y_true, y_pred, output_dir):
    """Figure 9.1 — Confusion matrix (Section 9.2.2)."""
    # Include 'unknown' in labels so rejected strangers show correctly
    labels = sorted(set(y_true + y_pred))
    cm = confusion_matrix(y_true, y_pred, labels=labels)

    fig, ax = plt.subplots(figsize=(max(6, len(labels) * 1.5), max(5, len(labels) * 1.2)))
    sns.heatmap(
        cm, annot=True, fmt="d",
        xticklabels=labels, yticklabels=labels,
        cmap="Blues", linewidths=0.5, ax=ax,
        annot_kws={"size": 12}
    )
    ax.set_title("Confusion Matrix\n(rows = ground truth, cols = predicted)", fontsize=14, pad=12)
    ax.set_xlabel("Predicted Label", fontsize=12)
    ax.set_ylabel("True Label", fontsize=12)
    plt.xticks(rotation=45, ha="right", fontsize=10)
    plt.yticks(rotation=0, fontsize=10)
    plt.tight_layout()
    path = os.path.join(output_dir, "confusion_matrix.png")
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"[Plot] Saved {path}")


def plot_pr_curve(y_pred_raw, y_true, confidences, output_dir):
    """Figure 9.4 — Precision-Recall curve (Section 9.3.3)."""
    scores      = []
    true_binary = []
    for i, (p, conf) in enumerate(zip(y_pred_raw, confidences)):
        if p is not None:
            scores.append(conf)
            # binary: 1 if correct match, 0 otherwise
            true_binary.append(1 if p == y_true[i] else 0)

    if not scores:
        print("[Plot] PR curve skipped — no valid predictions found.")
        return

    p_curve, r_curve, _ = precision_recall_curve(true_binary, scores)

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(r_curve, p_curve, color="#2563eb", linewidth=2, label="PR curve")
    ax.axvline(x=0.9, color="gray", linestyle=":", linewidth=1, alpha=0.6, label="Recall = 0.9")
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
    """Figure 9.3 — Accuracy vs threshold (Section 9.3.2).
    Rejected unknowns count as CORRECT. Rejected enrolled persons count as WRONG.
    """
    thresholds = np.arange(0.0, 1.01, 0.01)
    acc_values = []

    for th in thresholds:
        preds_th = []
        for i in range(len(y_true)):
            p    = y_pred_raw[i]
            conf = confidences[i]
            if p is not None and conf >= th:
                preds_th.append(p)
            else:
                preds_th.append(UNKNOWN_LABEL)
        correct = sum(
            1 for pred, true in zip(preds_th, y_true)
            if pred == true
        )
        acc_values.append(correct / len(y_true))

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(thresholds, acc_values, color="#2563eb", linewidth=2)
    ax.axvline(x=COSINE_THRESHOLD, color="#dc2626", linestyle="--",
               linewidth=1.5, label=f"θ = {COSINE_THRESHOLD} (production)")
    best_idx = int(np.argmax(acc_values))
    ax.axvline(x=thresholds[best_idx], color="#16a34a", linestyle=":",
               linewidth=1.5, label=f"Best θ = {thresholds[best_idx]:.2f} "
                                    f"(acc={acc_values[best_idx]:.3f})")
    ax.set_xlabel("Cosine Similarity Threshold θ", fontsize=12)
    ax.set_ylabel("Accuracy (including unknowns)", fontsize=12)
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


def plot_score_distribution(y_pred_raw, y_true, confidences, output_dir):
    """Figure 9.5 — Genuine vs Impostor score distributions (Section 9.3.4)."""
    genuine_scores  = []
    impostor_scores = []

    for i, (p, conf) in enumerate(zip(y_pred_raw, confidences)):
        if p is None:
            continue
        # For enrolled persons: genuine = matched correctly
        # For unknowns: any match = impostor (they shouldn't match anyone)
        if y_true[i] != UNKNOWN_LABEL and p == y_true[i]:
            genuine_scores.append(conf)
        else:
            impostor_scores.append(conf)

    if not genuine_scores and not impostor_scores:
        print("[Plot] Score distribution skipped — no valid predictions found.")
        return

    fig, ax = plt.subplots(figsize=(8, 5))
    bins = np.linspace(0, 1, 30)

    if genuine_scores:
        ax.hist(genuine_scores, bins=bins, alpha=0.75,
                label=f"Genuine — enrolled person correctly matched ({len(genuine_scores)} samples)",
                color="#2563eb", edgecolor="white", linewidth=0.4)
    if impostor_scores:
        ax.hist(impostor_scores, bins=bins, alpha=0.75,
                label=f"Impostor — stranger or wrong match ({len(impostor_scores)} samples)",
                color="#dc2626", edgecolor="white", linewidth=0.4)

    ax.axvline(x=COSINE_THRESHOLD, color="black", linestyle="--", linewidth=2,
               label=f"Threshold θ = {COSINE_THRESHOLD}")
    ax.set_xlabel("Cosine Similarity Score", fontsize=12)
    ax.set_ylabel("Number of Samples", fontsize=12)
    ax.set_title("Score Distribution: Genuine vs. Impostor", fontsize=14)
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    path = os.path.join(output_dir, "score_distribution.png")
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"[Plot] Saved {path}")


def plot_latency_histogram(latencies, output_dir):
    """Latency distribution across all inference calls."""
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
#  SUMMARY TABLE
# ══════════════════════════════════════════════════════════════════════════════

def print_summary_table(results):
    """
    Print a compact per-image summary table after the detailed per-image logs.

    results : list of dicts with keys:
        filename, true_label, face_found, best_person, best_sim,
        prediction, correct, latency_ms
    """
    _section("PER-IMAGE SUMMARY TABLE")
    col_w = [28, 22, 22, 8, 10, 10]
    header = (
        f"  {'Image':<{col_w[0]}} {'True Label':<{col_w[1]}} "
        f"{'Predicted':<{col_w[2]}} {'Sim':>{col_w[3]}} "
        f"{'Latency':>{col_w[4]}} {'Result':>{col_w[5]}}"
    )
    print(header)
    print("  " + _sep("-", sum(col_w) + 10))

    for r in results:
        sim_str  = f"{r['best_sim']:.4f}" if r['face_found'] else "N/A"
        pred_str = r['prediction'] if r['prediction'] else "rejected"
        result   = "✅ OK" if r['correct'] else "❌ FAIL"
        print(
            f"  {r['filename']:<{col_w[0]}} {r['true_label']:<{col_w[1]}} "
            f"{pred_str:<{col_w[2]}} {sim_str:>{col_w[3]}} "
            f"{r['latency_ms']:>{col_w[4]-2}.1f} ms "
            f"{result:>{col_w[5]}}"
        )

    total   = len(results)
    correct = sum(1 for r in results if r['correct'])
    print("  " + _sep("-", sum(col_w) + 10))
    print(f"  Overall: {correct}/{total} correct  ({correct/total*100:.1f}%)\n")


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN EVALUATION
# ══════════════════════════════════════════════════════════════════════════════

def evaluate():
    ram_before = measure_ram_mb()

    # ── Step 1: Load models ───────────────────────────────────────────────────
    _section("Smart Safe — Detailed AI Evaluation")
    print("\n[1/6] Loading MTCNN + FaceNet models...")
    models = load_face_models()
    if not models.get("ready"):
        print("ERROR: AI models could not be loaded. Check your environment.")
        return

    ram_after = measure_ram_mb()
    ram_used  = ram_after - ram_before
    print(f"      RAM before : {ram_before:.1f} MB")
    print(f"      RAM after  : {ram_after:.1f} MB   (+{ram_used:.1f} MB for models)")
    print(f"      Device     : {models.get('device', 'cpu').upper()}")

    # ── Step 2: Enrollment embeddings ─────────────────────────────────────────
    print(f"\n[2/6] Computing enrollment embeddings from '{ENROLL_DIR}/'...")
    enrolled = get_enrolled_embeddings(ENROLL_DIR, models)
    valid_enrolled = {k: v for k, v in enrolled.items() if v is not None}
    enrolled_names = list(valid_enrolled.keys())
    print(f"      Enrolled persons ready: {enrolled_names}")

    # ── Step 3: Load test images ──────────────────────────────────────────────
    print(f"\n[3/6] Loading test images from '{TEST_DIR}/'...")
    test_data = load_images_from_folder(TEST_DIR)
    print(f"      Total test images: {len(test_data)}")

    # Show breakdown per label
    from collections import Counter
    label_counts = Counter(label for _, label in test_data)
    for label, count in sorted(label_counts.items()):
        tag = "(enrolled)" if label in enrolled_names else "(unknown/stranger)"
        print(f"        {label:<30} {count} image(s)  {tag}")

    # ── Step 4: Inference with per-image explanation ──────────────────────────
    _section(f"[4/6] Detailed Per-Image Classification  (θ = {COSINE_THRESHOLD})")
    print("  Each image below shows the full reasoning chain:\n")

    y_true        = []
    y_pred_all    = []   # final label used for metrics (unknown for rejected)
    y_pred_raw    = []   # best-match name regardless of threshold
    confidences   = []
    latencies     = []
    no_face_count = 0
    per_image_results = []

    for img_path, true_label in tqdm(test_data, unit="img", leave=False):
        img   = Image.open(img_path).convert("RGB")
        start = time.perf_counter()
        emb, face_found = extract_embedding(img)
        latency = (time.perf_counter() - start) * 1000

        all_sims    = {}
        best_person = None
        best_sim    = 0.0
        prediction  = None

        if face_found:
            for person, ref_emb in valid_enrolled.items():
                sim = cosine_similarity(emb, ref_emb)
                all_sims[person] = sim
                if sim > best_sim:
                    best_sim    = sim
                    best_person = person

            if best_sim >= COSINE_THRESHOLD:
                prediction = best_person          # access granted
            else:
                prediction = UNKNOWN_LABEL        # below threshold → rejected as unknown
        else:
            no_face_count += 1
            prediction = None                     # no face found

        # Ground truth for metrics:
        # unknowns should predict UNKNOWN_LABEL; enrolled should predict their name
        y_true.append(true_label)
        y_pred_raw.append(best_person)

        # For the metrics label: treat no-face-detected as unknown
        metric_pred = prediction if prediction is not None else UNKNOWN_LABEL
        y_pred_all.append(metric_pred)

        confidences.append(best_sim)
        latencies.append(latency)

        # Is this prediction correct?
        if true_label == UNKNOWN_LABEL:
            correct = (metric_pred == UNKNOWN_LABEL)   # stranger correctly rejected
        else:
            correct = (metric_pred == true_label)      # enrolled person correctly identified

        per_image_results.append({
            "filename"   : os.path.basename(img_path),
            "true_label" : true_label,
            "face_found" : face_found,
            "best_person": best_person,
            "best_sim"   : best_sim,
            "all_sims"   : all_sims,
            "prediction" : prediction,
            "correct"    : correct,
            "latency_ms" : latency,
        })

        explain_decision(
            img_path, true_label, face_found,
            best_person, best_sim, all_sims,
            prediction, enrolled_names
        )
        print("  " + _sep("─", 68))

    # ── Step 5: Metrics ───────────────────────────────────────────────────────
    _section("[5/6] Computing Metrics")

    # ALL 8 images are now included — no silent exclusions
    accuracy  = accuracy_score(y_true, y_pred_all)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred_all,
        average="weighted",
        zero_division=0
    )

    face_detection_rate = (len(test_data) - no_face_count) / len(test_data) * 100
    avg_latency = float(np.mean(latencies))
    fps         = 1000.0 / avg_latency
    model_size  = get_model_size_mb()

    # ── Confusion matrix explanation ──────────────────────────────────────────
    print()
    print("  How to read the results:")
    print(f"    • Enrolled persons  : {enrolled_names}")
    print(f"    • Strangers folder  : '{UNKNOWN_LABEL}' — model should predict '{UNKNOWN_LABEL}'")
    print(f"    • Threshold θ       : {COSINE_THRESHOLD}  (cosine similarity cutoff)")
    print(f"    • Below threshold   : image is labelled as '{UNKNOWN_LABEL}' (access denied)")
    print()
    print(f"  Metric definitions:")
    print(f"    • Accuracy    = (correct enrolled + correct rejections) / total")
    print(f"    • Precision   = of all granted accesses, how many were the right person?")
    print(f"    • Recall      = of all enrolled persons, how many were correctly identified?")
    print(f"    • F1          = harmonic mean of precision and recall")
    print()

    print("═" * 60)
    print("  EVALUATION RESULTS")
    print("═" * 60)
    print(f"  Samples total         : {len(test_data)}")
    print(f"    ↳ Enrolled persons  : {sum(1 for _,l in test_data if l != UNKNOWN_LABEL)}")
    print(f"    ↳ Unknowns          : {sum(1 for _,l in test_data if l == UNKNOWN_LABEL)}")
    print(f"  Faces detected        : {len(test_data) - no_face_count}  "
          f"(detection rate: {face_detection_rate:.1f}%)")
    print(f"  No face detected      : {no_face_count}")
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
    print("═" * 60)

    # ── Per-image summary table ───────────────────────────────────────────────
    print_summary_table(per_image_results)

    # ── Step 6: Plots ─────────────────────────────────────────────────────────
    print(f"[6/6] Generating plots → {OUTPUT_DIR}/\n")

    plot_confusion_matrix(y_true, y_pred_all, OUTPUT_DIR)
    plot_pr_curve(y_pred_raw, y_true, confidences, OUTPUT_DIR)
    plot_accuracy_vs_threshold(y_pred_raw, y_true, confidences, OUTPUT_DIR)
    plot_score_distribution(y_pred_raw, y_true, confidences, OUTPUT_DIR)
    plot_latency_histogram(latencies, OUTPUT_DIR)

    # ── Save metrics.json ─────────────────────────────────────────────────────
    metrics = {
        "accuracy"               : round(accuracy, 4),
        "precision"              : round(precision, 4),
        "recall"                 : round(recall, 4),
        "f1"                     : round(f1, 4),
        "avg_latency_ms"         : round(avg_latency, 2),
        "min_latency_ms"         : round(float(np.min(latencies)), 2),
        "max_latency_ms"         : round(float(np.max(latencies)), 2),
        "std_latency_ms"         : round(float(np.std(latencies)), 2),
        "fps"                    : round(fps, 2),
        "face_detection_rate_pct": round(face_detection_rate, 2),
        "total_samples"          : len(test_data),
        "enrolled_samples"       : sum(1 for _,l in test_data if l != UNKNOWN_LABEL),
        "unknown_samples"        : sum(1 for _,l in test_data if l == UNKNOWN_LABEL),
        "no_face_detected"       : no_face_count,
        "model_size_mb"          : model_size,
        "ram_model_usage_mb"     : round(ram_used, 1),
        "ram_total_process_mb"   : round(ram_after, 1),
        "device"                 : models.get("device", "cpu"),
        "threshold_used"         : COSINE_THRESHOLD,
        "enrolled_persons"       : enrolled_names,
        "per_image"              : [
            {
                "filename"   : r["filename"],
                "true_label" : r["true_label"],
                "prediction" : r["prediction"] if r["prediction"] else "unknown",
                "similarity" : round(r["best_sim"], 4),
                "correct"    : r["correct"],
                "latency_ms" : round(r["latency_ms"], 2),
                "face_found" : r["face_found"],
            }
            for r in per_image_results
        ],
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
        print(f"  {fname:<40} {size / 1024:.1f} KB")


# ══════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    evaluate()