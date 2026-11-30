# verify_models.py
"""
Verification models for the live demo (enroll-and-verify).
Each .score_one() returns a score where HIGHER = more genuine,
matching auth_metrics.py's convention (accept if score >= threshold).
"""
import numpy as np
from sklearn.svm import OneClassSVM


class ScaledManhattanVerifier:
    """Killourhy & Maxion's standard detector. Distance-based: lower distance = more genuine,
    so we return -distance to match auth_metrics' 'higher = genuine' convention."""
    def fit(self, X_genuine):                       # (n, 31)
        self.mean = np.mean(X_genuine, axis=0)
        med = np.median(X_genuine, axis=0)
        self.mad = np.median(np.abs(X_genuine - med), axis=0)
        self.mad = np.where(self.mad < 1e-6, 1e-6, self.mad)
        return self

    def score_one(self, x):
        d = np.sum(np.abs(x - self.mean) / self.mad)
        return -float(d)                            # higher = more genuine

    def score_many(self, X):
        return -np.sum(np.abs(X - self.mean) / self.mad, axis=1)


class OneClassSVMVerifier:
    def __init__(self, gamma="scale", nu=0.1):
        self.gamma, self.nu = gamma, nu
    def fit(self, X_genuine):
        self.clf = OneClassSVM(kernel="rbf", gamma=self.gamma, nu=self.nu).fit(X_genuine)
        return self
    def score_one(self, x):
        return float(self.clf.decision_function([x])[0])   # higher = more genuine
    def score_many(self, X):
        return self.clf.decision_function(X)

class MahalanobisVerifier:
    """
    Mahalanobis distance verifier.
    Covariance is shrunk toward a scaled identity to make it invertible when
    n_samples < n_features (which will be the case for n_train=10 or 20).
    """
    def __init__(self, shrinkage=0.1):
        self.shrinkage = shrinkage

    def fit(self, X_genuine):                     # (n, 31)
        self.mean = np.mean(X_genuine, axis=0)
        n, d = X_genuine.shape

        # Shrinkage estimator (Ledoit-Wolf style, fixed lambda):
        # Sigma_shrunk = (1 - lam) * S + lam * (trace(S)/d) * I
        # This guarantees invertibility as long as lam > 0.
        S = np.cov(X_genuine, rowvar=False)        # (31, 31)
        mu_trace = np.trace(S) / d
        self.cov = (1 - self.shrinkage) * S + self.shrinkage * mu_trace * np.eye(d)

        # Use pinv for numerical stability even after shrinkage
        self.inv_cov = np.linalg.pinv(self.cov)
        return self

    def score_one(self, x):
        diff = x - self.mean
        d = float(np.sqrt(diff @ self.inv_cov @ diff))
        return -d                                  # higher = more genuine, matches auth_metrics

    def score_many(self, X):
        diff = X - self.mean
        d = np.sqrt(np.einsum("ij,jk,ik->i", diff, self.inv_cov, diff))
        return -d