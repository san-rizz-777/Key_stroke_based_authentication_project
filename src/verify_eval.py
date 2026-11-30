# verify_eval.py
import numpy as np
from auth_metrics import eer, frr_at_far

def evaluate_verifier(verifier_cls, X, y, n_train=50, n_impostor=200, seed=0):
    """
    Per-user: fit on n_train genuine samples, score held-out genuine vs random impostors.
    Returns mean/std EER across users.
    """
    rng = np.random.default_rng(seed)
    eers, frrs = [], []
    for u in np.unique(y):
        idx = np.where(y == u)[0]
        rng.shuffle(idx)
        tr, te = idx[:n_train], idx[n_train:]
        if len(te) < 5:
            continue
        v = verifier_cls().fit(X[tr])
        gen = v.score_many(X[te])
        imp_idx = rng.choice(np.where(y != u)[0], size=n_impostor, replace=False)
        imp = v.score_many(X[imp_idx])
        # auth_metrics.eer expects "higher = genuine", which our wrappers now satisfy
        eers.append(eer(gen, imp)[0])
        frrs.append(frr_at_far(gen, imp, 0.01))
    return {"eer_mean": float(np.mean(eers)), "eer_std": float(np.std(eers)),
            "frr_at_far1_mean": float(np.mean(frrs)), "n_users": len(eers)}