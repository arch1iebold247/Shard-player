import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import AdminUser, Device
from app.security import hash_password
import app.security as security

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(security, "JWT_SECRET", "test-secret-that-is-at-least-32-characters-long")
    Base.metadata.create_all(bind=engine)
    with TestingSession() as db:
        db.add(AdminUser(username="testadmin", password_hash=hash_password("correct-horse-battery-staple")))
        db.commit()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def admin_token(client):
    response = client.post("/v1/admin/login", json={
        "username": "testadmin",
        "password": "correct-horse-battery-staple",
    })
    assert response.status_code == 200
    return response.json()["access_token"]


def test_admin_can_create_customer_and_redeem_activation(client):
    token = admin_token(client)
    created = client.post("/v1/admin/customers", headers={"Authorization": f"Bearer {token}"}, json={
        "username": "customer01", "duration_days": 30, "device_limit": 2,
    })
    assert created.status_code == 201
    data = created.json()
    assert data["customer"]["username"] == "customer01"
    redeemed = client.post("/v1/activation/redeem", json={
        "activation_code": data["activation_code"], "device_id": "device-12345678",
    })
    assert redeemed.status_code == 200
    assert redeemed.json()["customer"] == "customer01"
    second_use = client.post("/v1/activation/redeem", json={
        "activation_code": data["activation_code"], "device_id": "device-12345678",
    })
    assert second_use.status_code == 400


def test_admin_can_suspend_customer(client):
    token = admin_token(client)
    created = client.post("/v1/admin/customers", headers={"Authorization": f"Bearer {token}"}, json={
        "username": "customer02", "duration_days": 30, "device_limit": 1,
    })
    customer_id = created.json()["customer"]["id"]
    updated = client.patch(f"/v1/admin/customers/{customer_id}", headers={"Authorization": f"Bearer {token}"}, json={
        "status": "suspended",
    })
    assert updated.status_code == 200
    assert updated.json()["status"] == "suspended"


def test_admin_dashboard_is_served(client):
    response = client.get("/admin/")
    assert response.status_code == 200
    assert "Shard Admin" in response.text
    assert "Create customer" in response.text


def test_player_entitlement_rechecks_suspension(client):
    token = admin_token(client)
    created = client.post("/v1/admin/customers", headers={"Authorization": f"Bearer {token}"}, json={
        "username": "customer03", "duration_days": 30, "device_limit": 1,
    })
    activation = created.json()["activation_code"]
    redeemed = client.post("/v1/activation/redeem", json={
        "activation_code": activation, "device_id": "device-entitle-01",
    })
    assert redeemed.status_code == 200
    player_token = redeemed.json()["access_token"]
    headers = {"Authorization": f"Bearer {player_token}"}

    allowed = client.get("/v1/player/entitlement", headers=headers)
    assert allowed.status_code == 200
    assert allowed.json()["status"] == "active"

    customer_id = created.json()["customer"]["id"]
    suspended = client.patch(
        f"/v1/admin/customers/{customer_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"status": "suspended"},
    )
    assert suspended.status_code == 200
    denied = client.get("/v1/player/entitlement", headers=headers)
    assert denied.status_code == 403


def test_player_entitlement_rejects_revoked_device(client):
    token = admin_token(client)
    created = client.post("/v1/admin/customers", headers={"Authorization": f"Bearer {token}"}, json={
        "username": "customer04", "duration_days": 30, "device_limit": 1,
    })
    redeemed = client.post("/v1/activation/redeem", json={
        "activation_code": created.json()["activation_code"],
        "device_id": "device-revoked-01",
    })
    assert redeemed.status_code == 200
    player_token = redeemed.json()["access_token"]

    with TestingSession() as db:
        device = db.query(Device).filter_by(device_id="device-revoked-01").one()
        device.revoked = True
        db.commit()

    denied = client.get(
        "/v1/player/entitlement",
        headers={"Authorization": f"Bearer {player_token}"},
    )
    assert denied.status_code == 403


def test_admin_can_list_and_revoke_customer_device(client):
    token = admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post("/v1/admin/customers", headers=headers, json={
        "username": "customer05", "duration_days": 30, "device_limit": 2,
    })
    redeemed = client.post("/v1/activation/redeem", json={
        "activation_code": created.json()["activation_code"],
        "device_id": "device-admin-revoke-01",
        "device_label": "Living room TV",
    })
    assert redeemed.status_code == 200

    customer_id = created.json()["customer"]["id"]
    devices = client.get(f"/v1/admin/customers/{customer_id}/devices", headers=headers)
    assert devices.status_code == 200
    assert len(devices.json()) == 1
    device_id = devices.json()[0]["id"]
    assert devices.json()[0]["label"] == "Living room TV"

    revoked = client.post(f"/v1/admin/devices/{device_id}/revoke", headers=headers)
    assert revoked.status_code == 200
    assert revoked.json()["revoked"] is True

    player_denied = client.get(
        "/v1/player/entitlement",
        headers={"Authorization": f"Bearer {redeemed.json()['access_token']}"},
    )
    assert player_denied.status_code == 403


def test_activation_enforces_device_limit(client):
    from datetime import timedelta
    from app.models import ActivationCode, Customer, utcnow
    from app.security import hash_code
    import secrets

    token = admin_token(client)
    created = client.post("/v1/admin/customers", headers={"Authorization": f"Bearer {token}"}, json={
        "username": "customer06", "duration_days": 30, "device_limit": 1,
    })
    first_code = created.json()["activation_code"]
    first = client.post("/v1/activation/redeem", json={
        "activation_code": first_code,
        "device_id": "device-limit-first",
    })
    assert first.status_code == 200

    second_code = secrets.token_urlsafe(24)
    with TestingSession() as db:
        customer = db.get(Customer, created.json()["customer"]["id"])
        db.add(ActivationCode(
            code_hash=hash_code(second_code),
            customer_id=customer.id,
            expires_at=utcnow() + timedelta(minutes=30),
        ))
        db.commit()

    second = client.post("/v1/activation/redeem", json={
        "activation_code": second_code,
        "device_id": "device-limit-second",
    })
    assert second.status_code == 403
    assert second.json()["detail"] == "Device limit reached"

def test_expired_subscription_is_denied_entitlement(client):
    from datetime import timedelta
    from app.models import Customer, utcnow

    token = admin_token(client)
    created = client.post("/v1/admin/customers", headers={"Authorization": f"Bearer {token}"}, json={
        "username": "customer07", "duration_days": 30, "device_limit": 1,
    })
    redeemed = client.post("/v1/activation/redeem", json={
        "activation_code": created.json()["activation_code"],
        "device_id": "device-expired-sub-01",
    })
    assert redeemed.status_code == 200

    with TestingSession() as db:
        customer = db.get(Customer, created.json()["customer"]["id"])
        customer.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()

    denied = client.get(
        "/v1/player/entitlement",
        headers={"Authorization": f"Bearer {redeemed.json()['access_token']}"},
    )
    assert denied.status_code == 403


def test_admin_can_issue_replacement_activation_code(client):
    token = admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post("/v1/admin/customers", headers=headers, json={
        "username": "customer08", "duration_days": 30, "device_limit": 2,
    })
    customer_id = created.json()["customer"]["id"]

    issued = client.post(
        f"/v1/admin/customers/{customer_id}/activation-codes",
        headers=headers,
    )
    assert issued.status_code == 201
    assert issued.json()["activation_code"]
    assert issued.json()["activation_code"] != created.json()["activation_code"]

    redeemed = client.post("/v1/activation/redeem", json={
        "activation_code": issued.json()["activation_code"],
        "device_id": "device-replacement-code-01",
    })
    assert redeemed.status_code == 200
