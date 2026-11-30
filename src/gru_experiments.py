"""
rnn_experiments_fixed.py — fully GPU-resident RNN ablation suite for keystroke dynamics.

Crash-hardened version:
  * faulthandler + file logging at the very top (find out WHERE/WHEN the kernel dies)
  * cudnn.benchmark disabled (re-tuning on changing batch shapes can segfault)
  * GPU memory freed after every run (del + gc + empty_cache)
  * partial results saved after every run, and finished runs are skipped on restart

NEW in this version:
  * predict_scores_gpu(): extracts an (N, C) softmax score matrix for auth_metrics
  * run_experiment() now computes authentication metrics (EER, FRR@FAR, per-session EER,
    per-user EER) and the deployment-realistic operating point (threshold from S5 on the
    phase-1 model, applied to S6+ phase-1 scores) — matching cpu_baselines.py exactly.
"""

# ============================================================
# 0. CRASH DIAGNOSTICS — keep this block at the very top
# ============================================================
import os
import sys
import faulthandler
import logging

DEBUG_SYNC = False
if DEBUG_SYNC:
    os.environ["CUDA_LAUNCH_BLOCKING"] = "1"

_fault_file = open("faulthandler.log", "w")
faulthandler.enable(file=_fault_file, all_threads=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(message)s",
    handlers=[logging.FileHandler("run.log", mode="a"),
              logging.StreamHandler(sys.stdout)],
    force=True,
)
log = logging.info

# ============================================================
# IMPORTS
# ============================================================
import gc
import time
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.preprocessing import StandardScaler, PowerTransformer
import warnings
warnings.filterwarnings("ignore")

# NEW: auth metrics (must be in the same folder / on sys.path)
from auth_metrics import auth_report, operating_point

log(f"torch={torch.__version__} | cuda_available={torch.cuda.is_available()}")
if not torch.cuda.is_available():
    raise RuntimeError("CUDA not available — enable the GPU accelerator in Kaggle settings.")

DEVICE = torch.device("cuda")
log(f"GPU={torch.cuda.get_device_name(0)} | capability={torch.cuda.get_device_capability(0)}")

torch.backends.cudnn.benchmark = False
torch.set_float32_matmul_precision("high")

# ============================================================
# CONFIG
# ============================================================
SEEDS        = [0, 1, 2]
BATCH_SIZE   = 1024
EPOCHS       = 100
PATIENCE     = 10
LR           = 1e-3
WEIGHT_DECAY = 1e-4
HIDDEN_SIZE  = 128
DROPOUT      = 0.3
NUM_CLASSES  = 126

PARTIAL_CSV  = "rnn_ablation_results_partial.csv"
FINAL_CSV    = "rnn_ablation_results.csv"


def gpu_mem():
    alloc = torch.cuda.memory_allocated() / 1024**2
    reserved = torch.cuda.memory_reserved() / 1024**2
    return f"alloc={alloc:.0f}MB reserved={reserved:.0f}MB"


# ============================================================
# DATA LOADING (CPU, runs once)
# ============================================================
def load_and_preprocess(csv_path: str):
    df = pd.read_csv(csv_path)

    drop_cols = ["session", "time", "errors", "psr", "totaltime"]
    df = df.drop(columns=[c for c in drop_cols if c in df.columns])

    feature_cols = [c for c in df.columns if c not in ("subject", "sessionIndex")]
    X = df[feature_cols].values.astype(np.float32, copy=True)
    y = df["subject"].values
    sessions = df["sessionIndex"].values

    train_mask = sessions <= 5

    pt = PowerTransformer(method="yeo-johnson")
    X[train_mask]  = pt.fit_transform(X[train_mask]).astype(np.float32)
    X[~train_mask] = pt.transform(X[~train_mask]).astype(np.float32)

    scaler = StandardScaler()
    X[train_mask]  = scaler.fit_transform(X[train_mask]).astype(np.float32)
    X[~train_mask] = scaler.transform(X[~train_mask]).astype(np.float32)

    unique_subjects = np.unique(y)
    label_map = {s: i for i, s in enumerate(unique_subjects)}
    y_encoded = np.array([label_map[s] for s in y], dtype=np.int64)
    return X.astype(np.float32, copy=False), y_encoded, sessions, feature_cols


# ============================================================
# GPU AUGMENTATION
# ============================================================
def augment_global(x, scale=0.10, jitter=0.002):
    factor = torch.empty(x.shape[0], 1, device=x.device).uniform_(1 - scale, 1 + scale)
    return x * factor + torch.randn_like(x) * jitter


def augment_per_feature(x, scale=0.10, jitter=0.002):
    factor = torch.empty_like(x).uniform_(1 - scale, 1 + scale)
    return x * factor + torch.randn_like(x) * jitter


def static_augment(X, y, n_copies=2, scale=0.10):
    Xs, ys = [X], [y]
    for _ in range(n_copies):
        Xs.append(augment_global(X, scale=scale))
        ys.append(y)
    return torch.cat(Xs), torch.cat(ys)


def to_sequence(x):
    h  = x[:, 0:11]
    dd = torch.cat([x[:, 11:21], x[:, 20:21]], dim=1)
    ud = torch.cat([x[:, 21:31], x[:, 30:31]], dim=1)
    return torch.stack([h, dd, ud], dim=2)


# ============================================================
# GPU BATCHING
# ============================================================
def iterate_batches(X, y, batch_size, shuffle):
    n = X.shape[0]
    if shuffle:
        perm = torch.randperm(n, device=X.device)
        for i in range(0, n, batch_size):
            idx = perm[i:i + batch_size]
            yield X[idx], y[idx]
    else:
        for i in range(0, n, batch_size):
            yield X[i:i + batch_size], y[i:i + batch_size]


# ============================================================
# MODEL
# ============================================================
class AttentionPool(nn.Module):
    def __init__(self, hidden_size):
        super().__init__()
        self.attn = nn.Linear(hidden_size, 1)

    def forward(self, x):
        scores  = self.attn(x).squeeze(-1)
        weights = torch.softmax(scores, dim=1).unsqueeze(-1)
        return (x * weights).sum(dim=1)


class RNNModel(nn.Module):
    def __init__(self, input_size=3, hidden_size=128, num_layers=2,
                 num_classes=126, dropout=0.3, pool_type="mean"):
        super().__init__()
        self.rnn = nn.GRU(input_size, hidden_size, num_layers=num_layers,
                          batch_first=True, bidirectional=True,
                          dropout=dropout if num_layers > 1 else 0.0)
        self.pool_type = pool_type
        if pool_type == "attention":
            self.attn_pool = AttentionPool(hidden_size * 2)
        self.fc = nn.Linear(hidden_size * 2, num_classes)
        self.dropout = nn.Dropout(dropout)

    def forward(self, x):
        out, _ = self.rnn(x)
        pooled = self.attn_pool(out) if self.pool_type == "attention" else out.mean(dim=1)
        return self.fc(self.dropout(pooled))


# ============================================================
# GPU METRICS
# ============================================================
@torch.no_grad()
def predict(model, X, batch_size=BATCH_SIZE):
    model.eval()
    return torch.cat([model(to_sequence(X[i:i + batch_size])).argmax(1)
                      for i in range(0, X.shape[0], batch_size)])


@torch.no_grad()
def accuracy_gpu(model, X, y):
    return (predict(model, X) == y).float().mean().item()


@torch.no_grad()
def acc_f1_gpu(model, X, y, num_classes=NUM_CLASSES):
    p = predict(model, X)
    acc = (p == y).float().mean().item()

    tp       = torch.bincount(y[p == y], minlength=num_classes).float()
    pred_cnt = torch.bincount(p, minlength=num_classes).float()
    true_cnt = torch.bincount(y, minlength=num_classes).float()
    denom = pred_cnt + true_cnt
    present = denom > 0
    f1 = (2 * tp[present] / denom[present]).mean().item()
    return acc, f1


# NEW: (N, C) softmax score matrix on CPU, for auth_metrics.
@torch.no_grad()
def predict_scores_gpu(model, X, batch_size=BATCH_SIZE):
    """Return the (N, C) softmax score matrix on CPU. Only ranking matters for EER,
    but softmax keeps the scale consistent with the sklearn baselines."""
    model.eval()
    if X.shape[0] == 0:
        return np.zeros((0, NUM_CLASSES), dtype=np.float32)
    logits = torch.cat([model(to_sequence(X[i:i + batch_size]))
                        for i in range(0, X.shape[0], batch_size)])
    return torch.softmax(logits, dim=1).cpu().numpy()


# ============================================================
# TRAINING
# ============================================================
def train_step(model, optimizer, criterion, xb, yb, aug_fn):
    if aug_fn is not None:
        xb = aug_fn(xb)
    optimizer.zero_grad(set_to_none=True)
    loss = criterion(model(to_sequence(xb)), yb)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
    optimizer.step()


def train_model(model, X_tr, y_tr, X_val, y_val, aug_fn,
                epochs=EPOCHS, patience=PATIENCE):
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=0.5, patience=5)

    best_val_acc, best_state, best_epoch, no_improve = 0.0, None, 0, 0

    for epoch in range(epochs):
        model.train()
        for xb, yb in iterate_batches(X_tr, y_tr, BATCH_SIZE, shuffle=True):
            train_step(model, optimizer, criterion, xb, yb, aug_fn)

        val_acc = accuracy_gpu(model, X_val, y_val)
        scheduler.step(val_acc)

        if epoch % 5 == 0:
            log(f"    epoch {epoch:3d} | val_acc={val_acc:.4f} | {gpu_mem()}")

        if val_acc > best_val_acc:
            best_val_acc, best_epoch, no_improve = val_acc, epoch, 0
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        else:
            no_improve += 1
            if no_improve >= patience:
                break

    model.load_state_dict(best_state)
    del best_state, optimizer, scheduler
    return model, best_val_acc, best_epoch


# ============================================================
# EXPERIMENT RUNNER
# ============================================================
def run_experiment(X_all, y_all, sessions, config, seed):
    torch.manual_seed(seed)
    np.random.seed(seed)
    torch.cuda.manual_seed_all(seed)

    sess = torch.from_numpy(sessions).to(DEVICE)

    X_tr,  y_tr  = X_all[sess <= 4],  y_all[sess <= 4]
    X_val, y_val = X_all[sess == 5],  y_all[sess == 5]
    X_te,  y_te  = X_all[sess >= 6],  y_all[sess >= 6]

    if config["aug_type"] == "static":
        X_tr, y_tr = static_augment(X_tr, y_tr, 2, config["scale"])

    if config["aug_type"] == "online":
        aug_fn = lambda x: augment_global(x, config["scale"], config["jitter"])
    elif config["aug_type"] == "per_feature":
        aug_fn = lambda x: augment_per_feature(x, config["scale"], config["jitter"])
    else:
        aug_fn = None

    def make_model():
        return RNNModel(num_layers=config["num_layers"], pool_type=config["pool_type"],
                        hidden_size=HIDDEN_SIZE, dropout=DROPOUT,
                        num_classes=NUM_CLASSES).to(DEVICE)

    # Phase 1: train on sessions 1-4 with early stopping on session 5
    log("  phase 1: train on S1-4, validate on S5")
    model = make_model()
    model, best_val_acc, best_epoch = train_model(model, X_tr, y_tr, X_val, y_val, aug_fn)

    # NEW: capture phase-1 scores BEFORE deleting the model, for operating_point().
    # Must use the same phase-1 model for both S5 (calibration) and S6+ (test),
    # exactly as cpu_baselines.py does.
    P_val_phase1  = predict_scores_gpu(model, X_val)
    P_test_phase1 = predict_scores_gpu(model, X_te)
    del model

    # Phase 2: retrain a fresh model on sessions 1-5 for best_epoch+1 epochs
    log(f"  phase 2: retrain on S1-5 for {best_epoch + 1} epochs")
    X_full, y_full = X_all[sess <= 5], y_all[sess <= 5]
    if config["aug_type"] == "static":
        X_full, y_full = static_augment(X_full, y_full, 2, config["scale"])

    model_full = make_model()
    optimizer = torch.optim.AdamW(model_full.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
    criterion = nn.CrossEntropyLoss()
    for _ in range(best_epoch + 1):
        model_full.train()
        for xb, yb in iterate_batches(X_full, y_full, BATCH_SIZE, shuffle=True):
            train_step(model_full, optimizer, criterion, xb, yb, aug_fn)

    # Final evaluation
    test_acc, test_f1 = acc_f1_gpu(model_full, X_te, y_te)

    session_accs = {}
    for s in (6, 7, 8):
        m = sess == s
        session_accs[f"acc_session{s}"] = accuracy_gpu(model_full, X_all[m], y_all[m])

    # NEW: authentication metrics from the final (refit S1-5) model
    P_te = predict_scores_gpu(model_full, X_te)
    y_te_np = y_te.cpu().numpy()
    s_te_np = sess[sess >= 6].cpu().numpy()
    auth = auth_report(P_te, y_te_np, s_te_np)

    # NEW: deployment-realistic operating point (threshold from S5 on the phase-1 model)
    auth.update(operating_point(P_val_phase1, y_val.cpu().numpy(),
                                P_test_phase1, y_te_np))

    del model_full, optimizer, X_tr, y_tr, X_val, y_val, X_te, y_te, X_full, y_full, sess
    del P_val_phase1, P_test_phase1, P_te

    return {"seed": seed, "val_acc": best_val_acc, "best_epoch": best_epoch,
            "test_acc": test_acc, "test_f1": test_f1, **session_accs, **auth}


# ============================================================
# MAIN
# ============================================================
if __name__ == "__main__":
    CSV_PATH = "/kaggle/input/datasets/sanskarrgunde/lab-dataset/lab_dataset.csv"
    log("loading data")
    X, y, sessions, feature_cols = load_and_preprocess(CSV_PATH)
    log(f"data loaded: X={X.shape}, classes={len(np.unique(y))}")

    X_gpu = torch.from_numpy(X).to(DEVICE)
    y_gpu = torch.from_numpy(y).to(DEVICE)

    experiments = [
        {"name": "GRU_1L_mean_aug10", "num_layers": 1, "pool_type": "mean",      "aug_type": "online",      "scale": 0.10, "jitter": 0.002},
        {"name": "GRU_2L_mean_aug10", "num_layers": 2, "pool_type": "mean",      "aug_type": "online",      "scale": 0.10, "jitter": 0.002},
        {"name": "GRU_4L_mean_aug10", "num_layers": 4, "pool_type": "mean",      "aug_type": "online",      "scale": 0.10, "jitter": 0.002},
        {"name": "GRU_2L_mean_aug00", "num_layers": 2, "pool_type": "mean",      "aug_type": "none",        "scale": 0.00, "jitter": 0.000},
        {"name": "GRU_2L_mean_aug05", "num_layers": 2, "pool_type": "mean",      "aug_type": "online",      "scale": 0.05, "jitter": 0.002},
        {"name": "GRU_2L_mean_aug15", "num_layers": 2, "pool_type": "mean",      "aug_type": "online",      "scale": 0.15, "jitter": 0.002},
        {"name": "GRU_2L_mean_aug20", "num_layers": 2, "pool_type": "mean",      "aug_type": "online",      "scale": 0.20, "jitter": 0.002},
        {"name": "GRU_2L_mean_perfeat10", "num_layers": 2, "pool_type": "mean",  "aug_type": "per_feature", "scale": 0.10, "jitter": 0.002},
        {"name": "GRU_2L_attn_aug10",     "num_layers": 2, "pool_type": "attention","aug_type": "online",    "scale": 0.10, "jitter": 0.002},
        {"name": "GRU_2L_mean_static10",  "num_layers": 2, "pool_type": "mean",   "aug_type": "static",      "scale": 0.10, "jitter": 0.002},
    ]

    all_results = []
    done = set()
    if os.path.exists(PARTIAL_CSV):
        prev = pd.read_csv(PARTIAL_CSV)
        all_results = prev.to_dict("records")
        done = {(r["name"], int(r["seed"])) for r in all_results}
        log(f"resuming: {len(done)} runs already finished")

    for exp in experiments:
        for seed in SEEDS:
            if (exp["name"], seed) in done:
                continue

            log(f">>> {exp['name']} | seed={seed} | {gpu_mem()}")
            t0 = time.time()
            res = run_experiment(X_gpu, y_gpu, sessions, exp, seed)
            res["name"] = exp["name"]
            res["minutes"] = (time.time() - t0) / 60
            all_results.append(res)

            gc.collect()
            torch.cuda.empty_cache()

            pd.DataFrame(all_results).to_csv(PARTIAL_CSV, index=False)
            log(f"    test_acc={res['test_acc']:.4f}  val_acc={res['val_acc']:.4f}  "
                f"EER={res.get('auth_eer', float('nan')):.4f}  time={res['minutes']:.2f}m | {gpu_mem()}")

    df_results = pd.DataFrame(all_results)
    df_results.to_csv(FINAL_CSV, index=False)
    log(f"Saved -> {FINAL_CSV}")

    agg = df_results.groupby("name").agg({
        "test_acc":      ["mean", "std"],
        "test_f1":       ["mean", "std"],
        "acc_session6":  ["mean", "std"],
        "acc_session7":  ["mean", "std"],
        "acc_session8":  ["mean", "std"],
        "auth_eer":      ["mean", "std"],
        "auth_frr_at_far1pct": "mean",
        "op_far":        "mean",
        "op_frr":        "mean",
        "best_epoch":    "mean",
        "minutes":       "mean",
    }).round(4)
    print("\n=== AGGREGATED (mean ± std over seeds) ===")
    print(agg.to_string())