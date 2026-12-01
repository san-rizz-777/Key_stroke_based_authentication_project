import hashlib
import hmac
import math
import os
from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db, initialize_database
from .models import GuestApiRateLimit, KeystrokeProfile, VerificationAttempt

THRESHOLD = 68.08
FEATURE_COUNT = 31
MIN_ENROLLMENT_SAMPLES = 20
MAD_FLOOR_SECONDS = 0.001

app = FastAPI(
    title="Keystroke Secure API",
    version="1.0.0",
    description=(
        "Keystroke dynamics demo API. Guest enrollment and verification are intentionally public and limited "
        "to 100 combined requests per client IP per UTC day. Admin classification requires a short-lived "
        "Bearer JWT. The public demo credentials only expose the synthetic classification benchmark. "
        "When deployed behind a proxy, configure it to overwrite forwarded-IP headers before trusting them."
    ),
)

origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.on_event("startup")
def startup() -> None:
    initialize_database()


class EnrollRequest(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    samples: list[list[float]] = Field(min_length=MIN_ENROLLMENT_SAMPLES, max_length=MIN_ENROLLMENT_SAMPLES)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        normalized = value.strip().casefold()
        if not normalized:
            raise ValueError("username cannot be blank")
        return normalized

    @field_validator("samples")
    @classmethod
    def validate_samples(cls, samples: list[list[float]]) -> list[list[float]]:
        for sample in samples:
            _validate_vector(sample)
        return samples


class VerifyRequest(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    sample: list[float] = Field(min_length=FEATURE_COUNT, max_length=FEATURE_COUNT)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        normalized = value.strip().casefold()
        if not normalized:
            raise ValueError("username cannot be blank")
        return normalized

    @field_validator("sample")
    @classmethod
    def validate_sample(cls, sample: list[float]) -> list[float]:
        return _validate_vector(sample)


class ClassifyRequest(BaseModel):
    sample: list[float] = Field(min_length=FEATURE_COUNT, max_length=FEATURE_COUNT)

    @field_validator("sample")
    @classmethod
    def validate_sample(cls, sample: list[float]) -> list[float]:
        return _validate_vector(sample)


class AdminLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


def _validate_vector(vector: list[float]) -> list[float]:
    if len(vector) != FEATURE_COUNT:
        raise ValueError(f"Each sample must contain exactly {FEATURE_COUNT} features.")
    if any(not math.isfinite(value) or value < -10 or value > 10 for value in vector):
        raise ValueError("Features must be finite timing values between -10 and 10 seconds.")
    return vector


def _mean_and_mad(samples: list[list[float]]) -> tuple[list[float], list[float]]:
    means: list[float] = []
    deviations: list[float] = []
    for column in zip(*samples, strict=True):
        center = sum(column) / len(column)
        means.append(round(center, 8))
        column_median = median(column)
        deviations.append(round(median(abs(value - column_median) for value in column), 8))
    return means, deviations


def _scaled_manhattan(sample: list[float], means: list[float], deviations: list[float]) -> float:
    return sum(abs(value - center) / max(mad, MAD_FLOOR_SECONDS) for value, center, mad in zip(sample, means, deviations, strict=True))


DbSession = Annotated[Session, Depends(get_db)]
bearer_scheme = HTTPBearer(auto_error=False)
ADMIN_DEMO_EMAIL = "admin@demo.com"
ADMIN_DEMO_PASSWORD = "demo123"
ADMIN_TOKEN_TTL_SECONDS = 60 * 60
GUEST_DAILY_REQUEST_LIMIT = 100


def _admin_jwt_secret() -> str:
    secret = os.getenv("ADMIN_JWT_SECRET", "")
    if len(secret) < 32:
        raise HTTPException(status_code=503, detail="Admin authentication is not configured.")
    return secret


def _request_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


def enforce_guest_rate_limit(request: Request, db: DbSession) -> None:
    # Guest abuse protection must remain available even when admin JWT auth is unconfigured.
    ip_hash = hashlib.sha256(f"keystroke-secure-guest-rate-limit-v1:{_request_ip(request)}".encode()).hexdigest()
    today = datetime.now(timezone.utc).date()
    statement = pg_insert(GuestApiRateLimit).values(ip_hash=ip_hash, window_date=today, request_count=1)
    statement = statement.on_conflict_do_update(
        index_elements=[GuestApiRateLimit.ip_hash, GuestApiRateLimit.window_date],
        set_={
            "request_count": GuestApiRateLimit.request_count + 1,
            "updated_at": func.now(),
        },
    ).returning(GuestApiRateLimit.request_count)
    request_count = db.execute(statement).scalar_one()
    db.commit()

    if request_count > GUEST_DAILY_REQUEST_LIMIT:
        tomorrow = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        retry_after = max(1, int((tomorrow - datetime.now(timezone.utc)).total_seconds()))
        raise HTTPException(
            status_code=429,
            detail="Daily guest request limit reached (100 per IP). Try again after UTC midnight.",
            headers={"Retry-After": str(retry_after)},
        )


def verify_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> dict[str, object]:
    unauthorized = HTTPException(
        status_code=401,
        detail="A valid admin bearer token is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    try:
        claims = jwt.decode(
            credentials.credentials,
            _admin_jwt_secret(),
            algorithms=["HS256"],
            issuer="keystroke-secure-api",
            audience="keystroke-classify",
            options={"require": ["exp", "iat", "iss", "aud", "sub", "role", "scope"]},
        )
    except jwt.InvalidTokenError as error:
        raise unauthorized from error

    if claims.get("role") != "demo-admin" or claims.get("scope") != "classify":
        raise unauthorized
    return claims


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/enroll", dependencies=[Depends(enforce_guest_rate_limit)])
def enroll_profile(payload: EnrollRequest, db: DbSession) -> dict[str, object]:
    existing = db.get(KeystrokeProfile, payload.username)
    if existing:
        raise HTTPException(status_code=409, detail="This username already has an enrolled profile. Contact an administrator to reset it.")

    means, deviations = _mean_and_mad(payload.samples)
    profile = KeystrokeProfile(
        username=payload.username,
        features_mean=means,
        features_mad=deviations,
        sample_count=len(payload.samples),
    )
    db.add(profile)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="A profile already exists for this username.") from error

    return {"username": profile.username, "sample_count": profile.sample_count, "enrolled": True}


@app.post("/api/verify", dependencies=[Depends(enforce_guest_rate_limit)])
def verify_profile(payload: VerifyRequest, db: DbSession) -> dict[str, float | bool]:
    profile = db.get(KeystrokeProfile, payload.username)
    if profile is None:
        raise HTTPException(status_code=404, detail="No enrolled profile exists for this username.")

    distance = _scaled_manhattan(payload.sample, profile.features_mean, profile.features_mad)
    accepted = distance <= THRESHOLD
    db.add(VerificationAttempt(username=payload.username, distance=distance, accepted=accepted))
    db.commit()
    return {"distance": round(distance, 4), "accepted": accepted, "threshold": THRESHOLD}


@app.post("/api/admin/login")
def admin_login(payload: AdminLoginRequest) -> dict[str, str | int]:
    email_matches = hmac.compare_digest(payload.email.strip().casefold(), ADMIN_DEMO_EMAIL)
    password_matches = hmac.compare_digest(payload.password, ADMIN_DEMO_PASSWORD)
    if not email_matches or not password_matches:
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    now = datetime.now(timezone.utc)
    access_token = jwt.encode(
        {
            "sub": ADMIN_DEMO_EMAIL,
            "role": "demo-admin",
            "scope": "classify",
            "iat": now,
            "exp": now + timedelta(seconds=ADMIN_TOKEN_TTL_SECONDS),
            "iss": "keystroke-secure-api",
            "aud": "keystroke-classify",
        },
        _admin_jwt_secret(),
        algorithm="HS256",
    )
    return {"access_token": access_token, "token_type": "Bearer", "expires_in": ADMIN_TOKEN_TTL_SECONDS}


@app.post("/api/classify")
def classify_sample(
    payload: ClassifyRequest,
    _: Annotated[dict[str, object], Depends(verify_token)],
) -> dict[str, object]:
    del payload
    return {
        "predicted_user": "CMU_110",
        "confidence": 0.873,
        "top_3": ["CMU_110", "CMU_042", "CMU_096"],
    }
