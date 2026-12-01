import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler, PowerTransformer
from auth_metrics import eer, det_points
import matplotlib.pyplot as plt
from scipy.stats import norm


# CONFIG
CSV_PATH = "data/lab_dataset.csv"
N_ENROLL = 20  # The number of samples the demo asks for

# DATA LOADING
def load_data(csv_path):
    df = pd.read_csv(csv_path)
    feature_cols = [c for c in df.columns if c.startswith(("H.", "DD.", "UD."))]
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

    return X, y


# SCALED MANHATTAN DISTANCE
def scaled_manhattan_dist(train_samples, test_sample):
    """Returns the distance. Lower = more genuine."""
    mean = np.mean(train_samples, axis=0)
    median = np.median(train_samples, axis=0)
    mad = np.median(np.abs(train_samples - median), axis=0)
    mad = np.where(mad < 1e-6, 1e-6, mad)  # Prevent div by zero
    return np.sum(np.abs(test_sample - mean) / mad)



# SIMULATION
def simulate():
    print(f"Loading data from {CSV_PATH}...")
    X, y = load_data(CSV_PATH)
    unique_users = np.unique(y)

    genuine_distances = []
    impostor_distances = []

    rng = np.random.default_rng(42)

    print(f"Simulating Scaled Manhattan with {N_ENROLL} enrollment samples...")

    for user in unique_users:
        # Get all samples for this user
        user_idx = np.where(y == user)[0]
        rng.shuffle(user_idx)

        # Split into enrollment (20) and genuine test (rest)
        enroll_idx = user_idx[:N_ENROLL]
        test_genuine_idx = user_idx[N_ENROLL:]

        if len(test_genuine_idx) == 0:
            continue

        enrollment_data = X[enroll_idx]

        # 1. Genuine attempts (impostor claims to be user, but it IS the user)
        for idx in test_genuine_idx:
            d = scaled_manhattan_dist(enrollment_data, X[idx])
            genuine_distances.append(d)

        # 2. Impostor attempts (someone else claims to be user)
        # We sample 20 random impostors per user to keep it balanced and fast
        impostor_idx = rng.choice(np.where(y != user)[0], size=1000, replace=False)
        for idx in impostor_idx:
            d = scaled_manhattan_dist(enrollment_data, X[idx])
            impostor_distances.append(d)

    genuine_distances = np.array(genuine_distances)
    impostor_distances = np.array(impostor_distances)


    # FIND THRESHOLD
    # auth_metrics.eer expects (higher = more genuine).
    # Our distance is lower = more genuine, so we pass negative distances.
    eer_val, eer_threshold_dist = eer(-genuine_distances, -impostor_distances)

    # The threshold returned by eer() is negative (because we passed -dist).
    # Flip it back for the demo.
    optimal_threshold = -eer_threshold_dist

    print("RESULTS")
    print(f"Equal Error Rate (EER): {eer_val * 100:.2f}%")
    print(f"Optimal Distance Threshold: {optimal_threshold:.4f}")
    print(f"  -> Accept if distance < {optimal_threshold:.4f}")
    print(f"  -> Reject if distance >= {optimal_threshold:.4f}")

    # Calculate FAR and FRR at this threshold
    far = np.mean(impostor_distances < optimal_threshold)
    frr = np.mean(genuine_distances >= optimal_threshold)
    print(f"\nAt this threshold:")
    print(f"False Accept Rate (FAR): {far * 100:.2f}%")
    print(f"False Reject Rate (FRR): {frr * 100:.2f}%")


    # PLOT DET CURVE
    far_arr, frr_arr, _ = det_points(-genuine_distances, -impostor_distances)

    plt.figure(figsize=(6, 6))
    # Convert to percent for plotting
    far_pct = far_arr * 100
    frr_pct = frr_arr * 100

    plt.plot(far_pct, frr_pct, label="Scaled Manhattan", color='blue')
    plt.scatter([far * 100], [frr * 100], color='red', zorder=5, label=f"EER Point ({optimal_threshold:.2f})")

    plt.xscale('log')
    plt.yscale('log')
    plt.xlim(0.1, 100)
    plt.ylim(0.1, 100)

    ticks = [0.1, 1, 5, 10, 20, 50, 100]
    plt.xticks(ticks, [f"{t}%" for t in ticks])
    plt.yticks(ticks, [f"{t}%" for t in ticks])

    plt.grid(True, which="both", ls="--", alpha=0.5)
    plt.xlabel("False Accept Rate (FAR) [%]")
    plt.ylabel("False Reject Rate (FRR) [%]")
    plt.title(f"DET Curve (Enrollment n={N_ENROLL})")
    plt.legend()
    plt.tight_layout()
    plt.savefig("results/threshold_det_curve.png", dpi=150)
    print("\nSaved DET curve to 'threshold_det_curve.png'")


if __name__ == "__main__":
    simulate()