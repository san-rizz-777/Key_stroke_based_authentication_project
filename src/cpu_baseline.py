"""
cpu_baselines.py — classical baselines for keystroke dynamics, same protocol as the GRU suite,
now with authentication metrics (EER etc.) from auth_metrics.py.

Protocol:
  1. Train on sessions 1-4, validate on session 5   -> val_acc, and the calibration scores
  2. Refit a fresh model on sessions 1-5            -> final model
  3. Test on sessions 6+ (overall + per-session S6/S7/S8)

Authentication (see auth_metrics.py):
  * auth_* columns : EER, AUC, FRR at fixed FAR, per-session and per-user EER, from the FINAL model
  * op_* columns   : threshold chosen on session 5 with the sessions-1-4 model, then FAR/FRR on
                     sessions 6+ with that fixed threshold (the deployment-realistic number)

Run:  python cpu_baselines.py path/to/lab_dataset.csv     (auth_metrics.py must be in the same folder)
"""
import os
import sys
import time
import logging
import warnings
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler, PowerTransformer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from sklearn.ensemble import RandomForestClassifier

from auth_metrics import auth_report, operating_point, make_trials, plot_det

warnings.filterwarnings("ignore")
os.makedirs("results", exist_ok=True)               # the original script crashed here if the folder was missing
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s", force=True,
                    handlers=[logging.FileHandler("baselines.log", mode="a"),
                              logging.StreamHandler()])
log = logging.info

# CONFIG
CSV_PATH = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].endswith(".csv") else "data/lab_dataset.csv"
SEEDS = [0, 1, 2]          # only used by randomized models (RF / XGBoost / LightGBM)
N_JOBS = -1

# Tuned hyperparameters (from best_params.json; the "model__" prefix is removed).
BEST_PARAMS = {
    "kNN": {"n_neighbors": 7, "weights": "distance", "p": 1},                       # p=1 -> Manhattan
    "SVM": {"C": 1.4936568554617629, "gamma": 0.0396760507705299, "kernel": "rbf"},
    "Random Forest": {"n_estimators": 400, "max_depth": 20, "min_samples_leaf": 1, "max_features": "sqrt"},
    "XGBoost": {"n_estimators": 300, "max_depth": 3, "learning_rate": 0.06049716507542575,
                "min_child_weight": 3, "subsample": 0.8439986631130484,
                "colsample_bytree": 0.9233589392465844, "reg_lambda": 3.8718305057994216},
    # subsample has no effect in LightGBM unless subsample_freq > 0; it was not set during tuning
    "LightGBM": {"n_estimators": 200, "num_leaves": 15, "learning_rate": 0.22044355215811345,
                 "min_child_samples": 40, "subsample": 0.9329770563201687,
                 "colsample_bytree": 0.6232334448672797, "reg_lambda": 8.706020878304859},
}
DETERMINISTIC = {"kNN", "SVM"}      # same result for every seed, so run once

# DATA
def load_and_preprocess(csv_path):
    df = pd.read_csv(csv_path)
    # Features = ONLY the timing columns. (The original script kept every column except five,
    # which let the bookkeeping column `rep` in as a 32nd feature.)
    feature_cols = [c for c in df.columns if c.startswith(("H.", "DD.", "UD."))]
    assert len(feature_cols) == 31, f"expected 31 timing features, found {len(feature_cols)}"
    X = df[feature_cols].values.astype(np.float32, copy=True)
    y = df["subject"].values
    sessions = df["sessionIndex"].values

    # Fit scalers on sessions 1-5 only (no test leakage)
    train_mask = sessions <= 5
    pt = PowerTransformer(method="yeo-johnson")
    X[train_mask] = pt.fit_transform(X[train_mask]).astype(np.float32)
    X[~train_mask] = pt.transform(X[~train_mask]).astype(np.float32)
    scaler = StandardScaler()
    X[train_mask] = scaler.fit_transform(X[train_mask]).astype(np.float32)
    X[~train_mask] = scaler.transform(X[~train_mask]).astype(np.float32)

    label_map = {s: i for i, s in enumerate(np.unique(y))}
    y_enc = np.array([label_map[s] for s in y], dtype=np.int64)
    return X, y_enc, sessions

# MODELS
def make_model(name, seed):
    p = dict(BEST_PARAMS[name])
    if name == "kNN":
        return KNeighborsClassifier(n_jobs=N_JOBS, **p)
    if name == "SVM":
        return SVC(**p)
    if name == "Random Forest":
        return RandomForestClassifier(random_state=seed, n_jobs=N_JOBS, **p)
    if name == "XGBoost":
        from xgboost import XGBClassifier
        return XGBClassifier(tree_method="hist", device="cpu", n_jobs=N_JOBS,
                             random_state=seed, verbosity=0, **p)
    if name == "LightGBM":
        from lightgbm import LGBMClassifier
        return LGBMClassifier(random_state=seed, n_jobs=N_JOBS, verbose=-1, **p)
    raise ValueError(name)


def get_scores(model, X):
    """(N, C) score matrix: class probabilities, or decision scores for SVM.
    Only the ranking of scores matters for EER, so uncalibrated scores are fine."""
    s = model.predict_proba(X) if hasattr(model, "predict_proba") else model.decision_function(X)
    assert s.shape[1] == len(model.classes_) and (np.asarray(model.classes_) == np.arange(s.shape[1])).all(), \
        "score columns must line up with class labels 0..C-1"
    return s


# ============================================================
# ONE RUN
# ============================================================
def run_one(name, X, y, sessions, seed):
    t0 = time.time()
    tr, va, te = sessions <= 4, sessions == 5, sessions >= 6

    # Step 1: train on S1-4. Validate on S5, and keep scores for the operating point.
    m = make_model(name, seed).fit(X[tr], y[tr])
    val_acc = accuracy_score(y[va], m.predict(X[va]))
    P_val, P_te_phase1 = get_scores(m, X[va]), get_scores(m, X[te])

    # Step 2: refit a fresh model on S1-5 (same as the GRU "phase 2")
    m = make_model(name, seed).fit(X[sessions <= 5], y[sessions <= 5])

    # Step 3: evaluate on held-out sessions (predict once, slice per session)
    pred = m.predict(X[te])
    y_te, s_te = y[te], sessions[te]
    res = {"name": name, "seed": seed, "val_acc": val_acc,
           "test_acc": accuracy_score(y_te, pred),
           "test_f1": f1_score(y_te, pred, average="macro")}
    for s in (6, 7, 8):
        k = s_te == s
        res[f"acc_session{s}"] = accuracy_score(y_te[k], pred[k]) if k.any() else np.nan

    # Authentication metrics
    P_te = get_scores(m, X[te])
    res.update(auth_report(P_te, y_te, s_te))
    res.update(operating_point(P_val, y[va], P_te_phase1, y_te))     # same (sessions 1-4) model for both
    res["minutes"] = (time.time() - t0) / 60
    return res, make_trials(P_te, y_te, max_impostor_trials=500_000)


# ============================================================
# MAIN
# ============================================================
if __name__ == "__main__":
    X, y, sessions = load_and_preprocess(CSV_PATH)
    log(f"data: X={X.shape}, classes={len(np.unique(y))}")      # X should have 31 columns

    results, trials = [], {}
    for name in BEST_PARAMS:
        for seed in ([0] if name in DETERMINISTIC else SEEDS):
            log(f">>> {name} | seed={seed}")
            r, tr_trials = run_one(name, X, y, sessions, seed)
            results.append(r)
            if seed == 0:
                trials[name] = tr_trials
            log(f"    val={r['val_acc']:.4f} test={r['test_acc']:.4f} f1={r['test_f1']:.4f} "
                f"S6/7/8={r['acc_session6']:.3f}/{r['acc_session7']:.3f}/{r['acc_session8']:.3f} "
                f"EER={r['auth_eer']:.4f} time={r['minutes']:.2f}m")
            pd.DataFrame(results).to_csv("results/cpu_baseline_partial.csv", index=False)   # survive crashes

    df = pd.DataFrame(results)
    df.to_csv("results/cpu_baseline_results.csv", index=False)
    plot_det(trials, "results/det_curves_baselines.png")

    cols = {"test_acc": ["mean", "std"], "acc_session8": "mean", "auth_eer": ["mean", "std"],
            "auth_eer_session6": "mean", "auth_eer_session8": "mean", "auth_frr_at_far1pct": "mean",
            "op_far": "mean", "op_frr": "mean", "minutes": "mean"}
    agg = df.groupby("name").agg(cols).round(4)
    print("\n=== BASELINES (mean +/- std over seeds; kNN/SVM are deterministic) ===")
    print(agg.sort_values(("auth_eer", "mean")).to_string())
    print("\nSaved results/cpu_baseline_results.csv and results/det_curves_baselines.png")