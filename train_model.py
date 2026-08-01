"""
SignSense - Gesture Model Trainer (v3 - diagnostics + augmentation)
=====================================================================
Run this AFTER collect_data.py has saved gesture_data.csv with your
recorded samples. This will:
  1. Print a sanity check on your raw data (catches loose-wire /
     barely-moved recordings)
  2. Augment your data (noise, scaling, time-shift) to multiply your
     dataset size using your REAL recordings as the base - not fake data
  3. Train and cross-validate RandomForest and KNN, keep the better one
  4. Save gesture_model.pkl for use in signsense_ai.py

INSTALL (once):
    pip install scikit-learn pandas numpy
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.model_selection import cross_val_score, StratifiedKFold
from sklearn.preprocessing import StandardScaler
import pickle

CSV_FILE = "gesture_data.csv"
MODEL_FILE = "gesture_model.pkl"
WINDOW_SIZE = 20  # must match collect_data.py


# ---------------------------------------------------------------------
# Step 1: Data augmentation (built from YOUR real recordings)
# ---------------------------------------------------------------------
def augment_row(row, n_variants=5):
    """
    Takes one real (x,y,z) window and generates n_variants slightly
    modified copies: small random noise, small amplitude scaling, and
    a small time-shift. This simulates natural variation a real user
    would have between repetitions, without inventing fake motion.
    """
    row = np.array(row, dtype=float)
    variants = [row]  # include the original

    for _ in range(n_variants):
        v = row.copy()

        # small random noise (sensor jitter simulation)
        v += np.random.normal(0, row.std() * 0.05 + 1, size=v.shape)

        # small amplitude scaling (slightly bigger/smaller gesture)
        scale = np.random.uniform(0.9, 1.1)
        v = v * scale

        # small time shift (roll the window slightly)
        shift = np.random.randint(-1, 2)
        xs = np.roll(v[0::3], shift)
        ys = np.roll(v[1::3], shift)
        zs = np.roll(v[2::3], shift)
        v = np.empty_like(v)
        v[0::3], v[1::3], v[2::3] = xs, ys, zs

        variants.append(v)

    return variants


def extract_features(row):
    xs = np.array(row[0::3], dtype=float)
    ys = np.array(row[1::3], dtype=float)
    zs = np.array(row[2::3], dtype=float)
    mag = np.sqrt(xs**2 + ys**2 + zs**2)

    features = list(row)
    for axis in [xs, ys, zs, mag]:
        features += [axis.mean(), axis.std(), axis.max() - axis.min()]
    return features


def main():
    print("Loading data...")
    df = pd.read_csv(CSV_FILE)
    labels = df["label"].values
    raw_values = df.drop(columns=["label"]).values

    print(f"Loaded {len(df)} REAL samples across {df['label'].nunique()} gestures:")
    print(df["label"].value_counts())

    # ---- Sanity check ----
    print("\n--- Data sanity check (avg std-dev of raw signal per gesture) ---")
    weak_gestures = []
    for label in df["label"].unique():
        subset = df[df["label"] == label].drop(columns=["label"]).values.astype(float)
        stds = np.std(subset, axis=0)
        avg_std = stds.mean()
        flag = "  <-- LOW: sensor may have barely moved" if avg_std < 15 else ""
        print(f"  {label}: avg std = {avg_std:.1f}{flag}")
        if avg_std < 15:
            weak_gestures.append(label)

    # ---- Augmentation ----
    print(f"\nAugmenting data (5 variants per real sample)...")
    aug_rows, aug_labels = [], []
    for row, label in zip(raw_values, labels):
        for variant in augment_row(row, n_variants=5):
            aug_rows.append(variant)
            aug_labels.append(label)

    print(f"Dataset expanded: {len(df)} real -> {len(aug_rows)} total samples (real + augmented)")

    print("\nExtracting features...")
    X = np.array([extract_features(row) for row in aug_rows])
    y = np.array(aug_labels)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    print("\nEvaluating RandomForest (5-fold cross-validation)...")
    rf = RandomForestClassifier(n_estimators=300, max_depth=12, random_state=42)
    rf_scores = cross_val_score(rf, X, y, cv=cv)
    print(f"  RandomForest accuracy: {rf_scores.mean()*100:.1f}% (+/- {rf_scores.std()*100:.1f}%)")

    print("Evaluating KNN (5-fold cross-validation)...")
    knn = KNeighborsClassifier(n_neighbors=5)
    knn_scores = cross_val_score(knn, X_scaled, y, cv=cv)
    print(f"  KNN accuracy: {knn_scores.mean()*100:.1f}% (+/- {knn_scores.std()*100:.1f}%)")

    if rf_scores.mean() >= knn_scores.mean():
        print("\n-> RandomForest performed better. Training final model on all data...")
        final_model = RandomForestClassifier(n_estimators=300, max_depth=12, random_state=42)
        final_model.fit(X, y)
        use_scaler = False
    else:
        print("\n-> KNN performed better. Training final model on all data...")
        final_model = KNeighborsClassifier(n_neighbors=5)
        final_model.fit(X_scaled, y)
        use_scaler = True

    with open(MODEL_FILE, "wb") as f:
        pickle.dump({"model": final_model, "scaler": scaler if use_scaler else None}, f)
    print(f"\nModel saved to {MODEL_FILE}")

    best_acc = max(rf_scores.mean(), knn_scores.mean())
    print("\n" + "=" * 60)
    if weak_gestures:
        print(f"NOTE: These gestures showed LOW sensor movement: {weak_gestures}")
        print("Consider re-recording those with bigger, more deliberate motion.")
    if best_acc < 0.7:
        print("NOTE: Accuracy is still moderate. If possible, re-record the")
        print("weakest gestures above with bigger and more DISTINCT motions")
        print("(e.g. wide swing vs quick shake vs slow tilt).")
    else:
        print(f"Good result! {best_acc*100:.1f}% cross-validated accuracy.")
    print("=" * 60)


if __name__ == "__main__":
    main()
