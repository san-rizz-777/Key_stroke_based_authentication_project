from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List
import numpy as np
import uuid

app = FastAPI(title="Keystroke Dynamics Demo")

# In-memory store for demo purposes (resets on restart)
# In production, use a database or Redis
enrollment_store = {}

# Threshold for Scaled Manhattan (tune this based on your validation EER)
# Lower = stricter (more false rejects), Higher = looser (more false accepts)
THRESHOLD = 3.5


class EnrollRequest(BaseModel):
    user_id: str
    samples: List[List[float]]  # List of 20 attempts, each with 31 features


class VerifyRequest(BaseModel):
    user_id: str
    sample: List[float]  # 1 attempt with 31 features


def compute_scaled_manhattan(enrollment: np.ndarray, test_sample: np.ndarray):
    """
    Computes the Scaled Manhattan distance between a test sample and the enrollment template.
    Lower distance = more genuine.
    """
    # 1. Calculate mean and MAD (Median Absolute Deviation) of enrollment
    mean = np.mean(enrollment, axis=0)
    median = np.median(enrollment, axis=0)
    mad = np.median(np.abs(enrollment - median), axis=0)

    # Prevent division by zero
    mad = np.where(mad < 1e-6, 1e-6, mad)

    # 2. Compute Scaled Manhattan Distance
    distance = np.sum(np.abs(test_sample - mean) / mad)
    return float(distance)


@app.post("/api/enroll")
async def enroll(request: EnrollRequest):
    if len(request.samples) < 10:
        raise HTTPException(status_code=400, detail="Need at least 10 samples for enrollment.")

    # Convert to numpy array (20 samples x 31 features)
    enrollment_array = np.array(request.samples)

    # Store the raw enrollment data (we compute mean/MAD on the fly for simplicity)
    enrollment_store[request.user_id] = enrollment_array

    return {"status": "success", "message": f"Enrolled {len(request.samples)} samples."}


@app.post("/api/verify")
async def verify(request: VerifyRequest):
    if request.user_id not in enrollment_store:
        raise HTTPException(status_code=404, detail="User not enrolled.")

    enrollment = enrollment_store[request.user_id]
    test_sample = np.array(request.sample)

    if test_sample.shape[0] != 31:
        raise HTTPException(status_code=400, detail="Expected 31 features.")

    # Compute distance
    distance = compute_scaled_manhattan(enrollment, test_sample)

    # Accept if distance is BELOW threshold
    accepted = distance < THRESHOLD

    return {
        "distance": round(distance, 4),
        "threshold": THRESHOLD,
        "accepted": bool(accepted),
        "message": "Genuine user" if accepted else "Impostor detected"
    }


# Serve the frontend static files
app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=7860)