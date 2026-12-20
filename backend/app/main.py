import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Base, SessionLocal, engine, get_db
from .models import ActivationCode, AdminUser, AuditLog, Customer, Device, utcnow
from .security import decode_token, hash_code, hash_password, issue_token, verify_password

bearer = HTTPBearer(auto_error=False)


def aware_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    username = os.getenv("SHARD_ADMIN_USERNAME", "").strip()
    password = os.getenv("SHARD_ADMIN_PASSWORD", "")
    if username and password:
        if len(password) < 14:
            raise RuntimeError("SHARD_ADMIN_PASSWORD must be at least 14 characters")
        with SessionLocal() as db:
            existing = db.scalar(select(AdminUser).where(AdminUser.username == username))
            if existing is None:
                db.add(AdminUser(username=username, password_hash=hash_password(password)))
                db.commit()
    yield


app = FastAPI(
    title="Shard API",
    version="0.2.0",
    description="Account, activation and entitlement API for authorised Shard content sources.",
    lifespan=lifespan,
)


class AdminLogin(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class CustomerCreate(BaseModel):
    username: str = Field(min_length=3, max_length=80, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: str | None = Field(default=None, max_length=254)
    duration_days: int = Field(ge=1, le=730)
    device_limit: int = Field(default=1, ge=1, le=10)


class CustomerUpdate(BaseModel):
    status: str | None = Field(default=None, pattern=r"^(active|suspended)$")
    expires_at: datetime | None = None
    device_limit: int | None = Field(default=None, ge=1, le=10)


class ActivationRedeem(BaseModel):
    activation_code: str = Field(min_length=12, max_length=64)
    device_id: str = Field(min_length=8, max_length=128)
    device_label: str | None = Field(default=None, max_length=120)


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None
    status: str
    expires_at: datetime
    device_limit: int
    created_at: datetime


def admin_from_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminUser:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    try:
        claims = decode_token(credentials.credentials)
        admin_id = int(claims["sub"])
    except (jwt.InvalidTokenError, RuntimeError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    if claims.get("scope") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    admin = db.get(AdminUser, admin_id)
    if admin is None or not admin.active:
        raise HTTPException(status_code=401, detail="Admin account unavailable")
    return admin


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "shard-api"}


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {"service": "Shard API", "admin": "/admin/", "docs": "/docs", "health": "/health"}


@app.post("/v1/admin/login", tags=["admin"])
def admin_login(payload: AdminLogin, db: Annotated[Session, Depends(get_db)]) -> dict:
    admin = db.scalar(select(AdminUser).where(AdminUser.username == payload.username))
    if admin is None or not admin.active or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = issue_token(str(admin.id), "admin", 30)
    return {"access_token": token, "token_type": "bearer", "expires_in": 1800}


@app.post("/v1/admin/customers", status_code=201, tags=["admin"])
def create_customer(
    payload: CustomerCreate,
    admin: Annotated[AdminUser, Depends(admin_from_token)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    if db.scalar(select(Customer).where(Customer.username == payload.username)):
        raise HTTPException(status_code=409, detail="Customer username already exists")
    now = utcnow()
    customer = Customer(
        username=payload.username,
        email=payload.email,
        status="active",
        expires_at=now + timedelta(days=payload.duration_days),
        device_limit=payload.device_limit,
    )
    code = secrets.token_urlsafe(24)
    db.add(customer)
    db.flush()
    db.add(ActivationCode(
        code_hash=hash_code(code),
        customer_id=customer.id,
        expires_at=now + timedelta(minutes=30),
    ))
    db.add(AuditLog(actor=admin.username, action="customer.created", subject=payload.username))
    db.commit()
    db.refresh(customer)
    return {
        "customer": CustomerOut.model_validate(customer).model_dump(mode="json"),
        "activation_code": code,
        "activation_expires_at": (now + timedelta(minutes=30)).isoformat(),
    }


@app.get("/v1/admin/customers", response_model=list[CustomerOut], tags=["admin"])
def list_customers(
    admin: Annotated[AdminUser, Depends(admin_from_token)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Customer]:
    return list(db.scalars(select(Customer).order_by(Customer.created_at.desc())).all())


@app.patch("/v1/admin/customers/{customer_id}", response_model=CustomerOut, tags=["admin"])
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    admin: Annotated[AdminUser, Depends(admin_from_token)],
    db: Annotated[Session, Depends(get_db)],
) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    changes = {key: value for key, value in payload.model_dump(exclude_unset=True).items() if value is not None}
    if "expires_at" in changes and changes["expires_at"].tzinfo is None:
        raise HTTPException(status_code=422, detail="expires_at must include a timezone")
    for key, value in changes.items():
        setattr(customer, key, value)
    db.add(AuditLog(actor=admin.username, action="customer.updated", subject=customer.username, detail=",".join(changes)))
    db.commit()
    db.refresh(customer)
    return customer


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: str
    label: str | None
    revoked: bool
    created_at: datetime
    last_seen_at: datetime


@app.post("/v1/admin/customers/{customer_id}/activation-codes", status_code=201, tags=["admin"])
def issue_customer_activation_code(
    customer_id: int,
    admin: Annotated[AdminUser, Depends(admin_from_token)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    if customer.status != "active" or aware_utc(customer.expires_at) <= utcnow():
        raise HTTPException(status_code=403, detail="Customer subscription is not active")
    now = utcnow()
    code = secrets.token_urlsafe(24)
    db.add(ActivationCode(
        code_hash=hash_code(code),
        customer_id=customer.id,
        expires_at=now + timedelta(minutes=30),
    ))
    db.add(AuditLog(
        actor=admin.username,
        action="activation_code.issued",
        subject=customer.username,
    ))
    db.commit()
    return {
        "activation_code": code,
        "activation_expires_at": (now + timedelta(minutes=30)).isoformat(),
    }


@app.get("/v1/admin/customers/{customer_id}/devices", response_model=list[DeviceOut], tags=["admin"])
def list_customer_devices(
    customer_id: int,
    admin: Annotated[AdminUser, Depends(admin_from_token)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Device]:
    if db.get(Customer, customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return list(db.scalars(
        select(Device).where(Device.customer_id == customer_id).order_by(Device.created_at.desc())
    ).all())


@app.post("/v1/admin/devices/{device_id}/revoke", response_model=DeviceOut, tags=["admin"])
def revoke_device(
    device_id: int,
    admin: Annotated[AdminUser, Depends(admin_from_token)],
    db: Annotated[Session, Depends(get_db)],
) -> Device:
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    if not device.revoked:
        device.revoked = True
        customer = db.get(Customer, device.customer_id)
        db.add(AuditLog(
            actor=admin.username,
            action="device.revoked",
            subject=customer.username if customer else str(device.customer_id),
            detail=device.device_id,
        ))
        db.commit()
        db.refresh(device)
    return device


@app.get("/v1/player/entitlement", tags=["player"])
def player_entitlement(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Re-check subscription and device status for every protected player request."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="Player authentication required")
    try:
        claims = decode_token(credentials.credentials)
        customer_id = int(claims["sub"])
    except (jwt.InvalidTokenError, RuntimeError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired player token")
    if claims.get("scope") != "player" or not claims.get("device_id"):
        raise HTTPException(status_code=403, detail="Player access required")

    customer = db.get(Customer, customer_id)
    if customer is None or customer.status != "active" or aware_utc(customer.expires_at) <= utcnow():
        raise HTTPException(status_code=403, detail="Subscription is not active")

    device = db.scalar(select(Device).where(
        Device.customer_id == customer.id,
        Device.device_id == claims["device_id"],
    ))
    if device is None or device.revoked:
        raise HTTPException(status_code=403, detail="This device is not authorised")

    device.last_seen_at = utcnow()
    db.commit()
    return {
        "status": "active",
        "customer": customer.username,
        "device_id": device.device_id,
        "subscription_expires_at": customer.expires_at.isoformat(),
    }


@app.post("/v1/activation/redeem", tags=["activation"])
def redeem_activation(
    payload: ActivationRedeem,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    activation = db.scalar(select(ActivationCode).where(ActivationCode.code_hash == hash_code(payload.activation_code)).with_for_update())
    now = utcnow()
    if activation is None or activation.redeemed_at is not None or aware_utc(activation.expires_at) <= now:
        raise HTTPException(status_code=400, detail="Activation code is invalid, expired or already used")
    customer = db.scalar(select(Customer).where(Customer.id == activation.customer_id).with_for_update())
    if customer is None or customer.status != "active" or aware_utc(customer.expires_at) <= now:
        raise HTTPException(status_code=403, detail="Subscription is not active")
    device = db.scalar(select(Device).where(
        Device.customer_id == customer.id,
        Device.device_id == payload.device_id,
    ))
    active_devices = list(db.scalars(select(Device).where(
        Device.customer_id == customer.id,
        Device.revoked.is_(False),
    )).all())
    if device is None and len(active_devices) >= customer.device_limit:
        raise HTTPException(status_code=403, detail="Device limit reached")
    if device is None:
        device = Device(customer_id=customer.id, device_id=payload.device_id, label=payload.device_label)
        db.add(device)
    elif device.revoked:
        raise HTTPException(status_code=403, detail="This device has been revoked")
    device.last_seen_at = now
    activation.redeemed_at = now
    db.add(AuditLog(actor="activation", action="device.activated", subject=customer.username, detail=payload.device_id))
    db.commit()
    token = issue_token(str(customer.id), "player", 60 * 24 * 7, device_id=payload.device_id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": 604800,
        "customer": customer.username,
        "subscription_expires_at": customer.expires_at.isoformat(),
    }


app.mount(
    "/admin",
    StaticFiles(directory=Path(__file__).resolve().parent.parent / "admin", html=True),
    name="admin",
)
