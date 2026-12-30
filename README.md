# Keystroke Dynamics: Who Is Typing?

Identifying and verifying people from the **rhythm of how they type a password**, and measuring how that rhythm **drifts across days**.

**Live demo:** https://key-stroke-based-authentication-pro.vercel.app/ · **Dataset:** CMU Keystroke Dynamics Benchmark (Killourhy & Maxion, 2009)

---

## Key findings

1. **Identification (126 users):** the best models reach about **80% accuracy** on sessions the models never saw, versus under 1% by chance. Tuned kNN (80.7%) and SVM (80.3%) are the strongest, ahead of the tree ensembles (76-79%) and the untuned GRU (about 76-78%).
2. **Typing drift is the main limit, not model choice.** Every model loses **12 to 17 points of accuracy** between session 6 and session 8, and verification EER roughly doubles over the same span.
3. **Closed-set verification looks good (EER about 3-4%) but is optimistic.** When a detector sees only the genuine user's enrolment samples, as a real system would, the EER is about **10%**, and that estimate itself uses a random split that ignores drift (see section 3).
4. **Simple beats complex here.** Distance-based methods match or beat the neural models. For per-user verification, scaled Manhattan distance beats both a One-Class SVM and a Mahalanobis detector at the small enrolment sizes a real system can collect (10-20 samples). Mahalanobis only catches up at 50.
5. **Simulating speed drift in training data helps the GRU** (see the augmentation ablation), but does not remove the drift problem.

## Motivation

A password can be stolen or guessed, but typing rhythm is harder to copy. The question: can timing alone tell people apart, and does that signal stay stable from one day to the next? The second part matters most, because a system enrolled on Monday has to recognise you on Friday.

## Dataset

- **Source:** CMU Keystroke Dynamics Benchmark. Every subject typed the same password (`.tie5Roanl` + Enter) 400 times, in 8 sessions of 50 repetitions, on different days.
- **Version used:** the file as downloaded contains **126 subjects** (50,400 attempts). The authors' page describes 100 subjects, and I could not explain the difference. The original 51-subject benchmark is an exact subset of this file (verified value by value).
- **Features (31 per attempt):** 11 hold times (`H.*`), 10 down-down gaps (`DD.*`) and 10 up-down gaps (`UD.*`), all in seconds. `DD = H + UD`, so the DD columns are redundant. UD can be negative when the next key is pressed before the previous one is released.
- **Excluded to avoid leakage:** `session` (a timestamp), `time`, `errors`, `psr`, `totaltime` and the repetition counter `rep`.
- **Not included in this repo.** The data is licensed CC BY-ND, so download it from the authors' site and cite them.

## Evaluation protocol

| Stage | Sessions | Purpose |
|---|---|---|
| Hyperparameter search | validate on 4 (train 1-3) and 5 (train 1-4) | choose settings without touching the test data |
| Final fit | 1-5 | train on all available "past" sessions |
| **Test (used once)** | **6, 7, 8** | report results, per session |

Every split is temporal: models are always trained on earlier days and tested on later ones. A random split would reward memorising neighbouring attempts. Yeo-Johnson and standard scaling are fitted on training sessions only.

## What the exploratory analysis showed

- Hold time separates users well and is roughly normal. DD and UD are strongly right-skewed with long pause tails, and Yeo-Johnson fixes the skew.
- H and UD carry different information: **H alone about 53%, UD alone about 58%, H + UD about 80%** (untuned models, preliminary run). Adding DD gains almost nothing.
- About 21 of the 31 dimensions are independent, and 14 principal components hold 90% of the variance.
- Within-person correlation structure is shared across users but its strength varies about tenfold, and it is **not stable across sessions** (half-vs-half r = 0.33), so I did not build features on it. Much of it disappears when each session's mean is removed, which points to day-to-day speed changes.

## Models

- **Classical, tuned by random search:** kNN (Manhattan, k = 7, distance-weighted), RBF SVM, Random Forest, XGBoost, LightGBM. kNN and SVM use a Yeo-Johnson transform.
- **Neural:** GRU and LSTM over the 11 keystrokes as a sequence (hold, DD, UD per step), with mean or attention pooling, trained with optional speed-drift augmentation.
- **Per-user verification detectors:** scaled Manhattan distance and One-Class SVM, trained on the genuine user's enrolment samples only.

## Results

### 1. Identification: which of the 126 users typed this?

Test accuracy (%) on later sessions. Random Forest, XGBoost and LightGBM are averaged over 3 seeds. kNN and SVM are deterministic.

| Model | Overall | Session 6 | Session 7 | Session 8 | Macro-F1 |
|---|---|---|---|---|---|
| kNN | **80.7** | 86.4 | 81.0 | **74.8** | 80.2 |
| SVM | 80.3 | **86.9** | 81.0 | 73.0 | 80.1 |
| Random Forest | 79.4 | 86.7 | 79.8 | 71.8 | 79.0 |
| XGBoost | 77.8 | 84.4 | 78.2 | 70.7 | 77.6 |
| LightGBM | 76.1 | 83.8 | 76.6 | 68.0 | 76.0 |
| GRU (untuned, best of the ablation) | about 78.0 | | | about 71.1 | |
| GRU (tuned) | `TODO` | | | | |

Seed-to-seed spread is about 0.1 to 0.3 points for the ensembles, so gaps under roughly one point should not be read as a ranking.

**GRU ablation (3 seeds, untuned):** 2 layers with attention pooling reached the best score (about 78.0%). Mean pooling with 10% augmentation gave about 76.2%, with no augmentation 74.5%, with 20% augmentation 76.8%, one layer 72.4%, four layers 75.9%. Per-feature and static augmentation landed at 75.9 to 76.4%, without a clear gain.

### 2. Authentication, closed-set (impostors are other enrolled users)

Each model's score for a claimed identity is thresholded. A genuine attempt is a sample claiming its true identity, and an impostor attempt is a sample claiming any of the other 125.

| Model | EER | AUC | FRR at 1% FAR | EER S6 → S8 | Median user EER | Worst user EER |
|---|---|---|---|---|---|---|
| kNN | 4.2% | 0.962 | **7.5%** | 2.7% → 6.0% | 2.8% | 26.7% |
| SVM | 4.5% | 0.989 | 12.1% | 3.2% → 5.8% | 2.8% | 21.3% |
| Random Forest | 3.5% | 0.994 | 9.2% | 2.4% → 4.7% | 2.0% | 21.1% |
| XGBoost | **3.2%** | 0.995 | 8.2% | 1.9% → 4.6% | 2.0% | 18.4% |
| LightGBM | 3.6% | 0.993 | 9.2% | 2.1% → 5.1% | 2.5% | 22.2% |

![DET curves](results/det_curves_baselines.png)

*DET curves: closer to the bottom-left is better, and the dotted diagonal marks FAR = FRR. kNN's curve is short because its scores take few distinct values (7 neighbours), so it offers few thresholds, but it is strongest at strict settings.*

The ranking differs from identification: kNN and SVM name the user most often, while XGBoost and Random Forest rank genuine versus impostor scores best. A threshold fixed on session 5 and applied to sessions 6+ gave FAR 1.2-4.2% and FRR 6.4-11.8%, higher than the EER, which is another effect of drift.

### 3. Authentication, realistic enrol-and-verify

Per-user detectors that see **only the genuine user's enrolment samples**, evaluated over all 126 users:

| Detector | 10 enrolment samples | 20 | 50 |
|---|---|---|---|
| Scaled Manhattan | **10.7%** EER | **10.1%** | 9.8% |
| One-Class SVM | 12.6% | 12.0% | 11.2% |
| Mahalanobis | 12.9% | 11.5% | 9.8% |

FRR at 1% FAR is about 26-37% depending on detector and enrolment size, and the spread across users is large (standard deviation about 5-6 points). This is closer to what a deployed system would see than the closed-set figure, but see the protocol note below.

With few samples, scaled Manhattan is clearly best. Mahalanobis improves the most with more data (12.9% to 9.8%) and ties scaled Manhattan at 50 samples, with a lower FRR at 1% FAR (26.0% vs 30.1%). A plausible reason, which I did not test, is that Mahalanobis needs a covariance estimate across 31 features, which is unreliable from only 10-20 samples. This is why the demo uses scaled Manhattan with 20 enrolment samples.

**Protocol (as implemented in `src/verify_eval.py`).** For each user, the user's attempts are shuffled and the first *n* become the enrolment set. The remaining attempts are the genuine test attempts, and 200 random attempts from other users are the impostor attempts. EER and FRR at 1% FAR are computed per user and averaged. Because the shuffle ignores sessions, enrolment and test attempts come from the same days, so there is no drift between them. That flatters the result: a deployed system enrols once and verifies days later.

`src/verify_eval_temporal.py` repeats the evaluation with a temporal split (enrol on session 1, test on sessions 6-8, impostors also from sessions 6-8, raw-second features like the live app) next to the random split. `TODO: run it and add both columns here; this is the number to quote.`

## Live demo

**https://key-stroke-based-authentication-pro.vercel.app/** (prototype: Next.js frontend on Vercel, FastAPI backend, Neon Postgres)

The app implements the enrol-and-verify setting from section 3, not the 126-way classifier, because a visitor is not one of the dataset's users and browser timings differ from the lab keyboard.

| Page | What it does |
|---|---|
| **Verification** (`/verify`) | Enrol with **20 typing attempts** of the fixed phrase `.tie5Roanl`, then verify a new attempt. The backend computes a **scaled Manhattan distance** to the enrolled profile and accepts it if the distance is at most a fixed **threshold of 68.08**. |
| **Attack lab** (`/impostor`) | Sends a **fixed, synthetic** 31-feature vector through the same verification endpoint. It demonstrates the rejection path and is **not** evidence of resistance to real attackers. |
| **Admin** (`/admin`, demo login) | A **placeholder**: the classification endpoint returns a fixed, hard-coded example response. The trained 126-class models are evaluated offline in `src/` and the notebooks. They are not served by the app. |

**Architecture**

```
browser (Next.js pages)  ->  same-origin Next.js route handlers (/api/enroll, /api/verify, /api/classify)
                         ->  FastAPI backend (server-to-server, URL in the server-only KEYSTROKE_API_URL)
                         ->  Neon Postgres
```

- The browser never talks to FastAPI directly. The Next.js App Router route handlers proxy `/api/enroll` and `/api/verify` to the backend.
- `/api/classify` first requires a valid NextAuth admin session, then forwards a short-lived backend bearer token. This keeps the backend JWT out of browser code.
- FastAPI allows local CORS origins for direct development only. `vercel.json` is intentionally `{}`, because the route handlers do the proxying.

**How it works**
1. The verification page records `keydown` and `keyup` times with `performance.now()` for the fixed phrase `.tie5Roanl` plus Enter. `lib/keystroke.ts` converts them to the same 31 features as the dataset, in seconds: 11 hold times, 10 down-down gaps and 10 up-down gaps.
2. Only the 31-number vector is sent. The phrase text and raw key events are not persisted.
3. `/api/enroll` takes exactly 20 samples and stores, per feature, the **mean** and the **median absolute deviation** (floored at 0.001 s).
4. `/api/verify` returns the distance, the threshold and the accept/reject decision. The distance is the sum over the 31 features of `|x - mean| / max(MAD, 0.001)`, accepted when it is at most **68.08**.

**What the database stores** (Neon Postgres, three SQLAlchemy models): `KeystrokeProfile` holds the lower-cased username, the 31 means and 31 MADs as JSONB, the sample count and timestamps (the raw enrolment samples are not kept). `VerificationAttempt` logs the username, distance and decision. `GuestApiRateLimit` holds a salted hash of the client IP with a daily request counter (100 requests per IP per UTC day). There is no user-facing way to delete a profile. Resets are done by an administrator.


## Limitations

- **Closed-set numbers are optimistic.** Impostors in section 2 were seen during training. The realistic EER is about 10% (section 3).
- **Drift is unsolved.** Accuracy falls from about 86-87% on session 6 to about 68-75% on session 8. I hypothesise practice effects but did not test that.
- **Lab data versus browsers.** The benchmark was collected on a single external keyboard setup. Browser timestamps and other keyboards add noise, so dataset-derived numbers (such as the 10% EER) may not carry over to the live app.
- **Some users are much harder than others.** The worst user EER is 18-27%.
- **Dataset size discrepancy.** The file has 126 subjects while the authors' page lists 100, and the extra subjects' collection conditions are unknown.
- **GRU results.** `TODO: add the final tuned GRU result.` kNN and SVM have a single deterministic run, so they have no seed variance.
- **The demo threshold is untuned.** 68.08 was chosen by trial and error and was not validated on held-out data.
- **No accounts.** Anyone can enrol an unused username and anyone can attempt to verify against any username, which is intentional for a public demo but not a real access-control design.
- **The attack lab is synthetic.** It replays one fixed vector, so it shows the rejection path and nothing more. No real impostor study was run on the live app.
- **The admin page is a placeholder** that returns a fixed response, not a model prediction.
- **Prototype only.** The app is a demonstration, not a security product.

## Repository layout

```
├── backend/        # FastAPI app (main.py, models.py, database.py, requirements.txt)
├── frontend/       # Next.js app: pages, route handlers (API proxy), lib/keystroke.ts (feature extraction)
├── notebooks/      # verification project notebooks and the RNN-family notebook
├── src/            # experiment scripts (see below)
├── results/        # CSVs and plots
├── log/            # run logs
├── vercel.json     # intentionally {} (the Next.js route handlers do the proxying)
└── README.md
```

`src/` contains:

| Files | Purpose |
|---|---|
| `eda.py`, `person_corr.py` | exploratory analysis |
| `baseline.py`, `cpu_baseline.py`, `classical_experiment.py`, `experiments.py` | classical models |
| `tune.py`, `tune_model_threshold.py` | hyperparameter and threshold tuning |
| `augument.py` | speed-drift augmentation experiments |
| `gru_experiments.py`, `rnn_fam.py` | GRU and LSTM experiments |
| `auth_metrics.py` | EER, AUC, FRR at fixed FAR, operating point and DET plots |
| `run_verify.py`, `verify_eval.py`, `verify_models.py` | per-user verification (scaled Manhattan, One-Class SVM, Mahalanobis) |
| `verify_eval_temporal.py` | the same verification with a temporal enrol/test split |

The dataset is not committed (see Dataset).

## Reproduce

```bash
pip install numpy pandas scikit-learn scipy xgboost lightgbm torch matplotlib
python src/tune.py data/lab_dataset.csv          # hyperparameter search
python src/cpu_baseline.py data/lab_dataset.csv  # final classical results and EER
```

Backend (local): `cd backend && pip install -r requirements.txt`, copy `.env.example` to `.env`, fill in the values (for example `ADMIN_JWT_SECRET`, at least 32 characters, and `CORS_ORIGINS`), then run the app with uvicorn. The frontend reads the backend address from the server-only `KEYSTROKE_API_URL`. 
## References

Killourhy, K. S. and Maxion, R. A. "Comparing Anomaly-Detection Algorithms for Keystroke Dynamics." *IEEE/IFIP International Conference on Dependable Systems and Networks (DSN)*, 2009.

## License

`MIT licence for the code. The dataset keeps its own CC BY-ND licence.`
