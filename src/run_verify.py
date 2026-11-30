# run_verify.py  (after cpu_baselines.py finishes; reuse its preprocessing)
from cpu_baseline import load_and_preprocess
from verify_models import ScaledManhattanVerifier, OneClassSVMVerifier,  MahalanobisVerifier
from verify_eval import evaluate_verifier
import pandas as pd

X, y, sessions = load_and_preprocess("data/lab_dataset.csv")
# verification should use the same Yeo-Johnson+standardized features as identification
results = []
for n_train in (10, 20, 50):
    for name, cls, kwargs in [
        ("ScaledManhattan", ScaledManhattanVerifier, {}),
        ("OneClassSVM",     OneClassSVMVerifier,     {}),
        ("Mahalanobis",     MahalanobisVerifier,     {"shrinkage": 0.1}),
    ]:
        r = evaluate_verifier(lambda: cls(**kwargs), X, y, n_train=n_train)
        r.update({"model": name, "n_train": n_train})
        results.append(r)
pd.DataFrame(results).to_csv("results/verification_eer.csv", index=False)
print(pd.DataFrame(results).to_string())