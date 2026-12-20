# Shard API

Shard API v0.2 is the first account-management milestone. It includes SQLAlchemy persistence, admin login, customer creation/listing/updating, one-time activation codes, device-limit enforcement, operator device listing/revocation, live player entitlement checks and audit records. A responsive operator dashboard is served by the API at `/admin/`.

## Local development

Requires Python 3.12+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SHARD_JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export SHARD_ADMIN_USERNAME="operator"
export SHARD_ADMIN_PASSWORD="use-a-unique-password-of-at-least-14-characters"
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/admin/` and sign in with the bootstrap admin credentials. The first startup creates database tables and bootstraps the initial admin if both admin environment variables are set. Do not reuse the example password. The default local database is SQLite; set `DATABASE_URL` to a PostgreSQL SQLAlchemy URL for deployment.

## Operator dashboard

- Sign in using the configured admin account.
- Create a customer with a subscription duration and device limit.
- Copy the one-time activation code when it is displayed; it expires after 30 minutes and is not stored in plaintext.
- View customers, suspend/reactivate accounts and extend expiry by 30 days.
- Open a customer's device list and revoke a device; revoked devices are denied on their next entitlement check.

The dashboard uses the same authenticated admin API as the future player/admin integrations. The bearer token is kept in session storage and expires after 30 minutes. Serve it only over HTTPS outside local development.

## API

- `POST /v1/admin/login` — issue a short-lived admin bearer token.
- `POST /v1/admin/customers` — create a customer and one-time activation code (valid for 30 minutes).
- `GET /v1/admin/customers` — list customers.
- `PATCH /v1/admin/customers/{id}` — suspend/reactivate, change expiry or device limit.
- `POST /v1/activation/redeem` — redeem an activation code on a device.
- `GET /v1/player/entitlement` — re-check subscription and device authorisation using the player's bearer token.
- `POST /v1/admin/customers/{id}/activation-codes` — issue a replacement one-time activation code.
- `GET /v1/admin/customers/{id}/devices` — list a customer's registered devices.
- `POST /v1/admin/devices/{id}/revoke` — revoke a device.

Interactive API docs are available at `/docs` in development.

## Security status

This is an early development milestone, **not production-ready**. Before public deployment, add rate limiting and lockout controls, player-token refresh/rotation, transactional protection against simultaneous activation races, pagination, admin account management and MFA, stricter audit coverage, Alembic migrations, backup/restore testing and a security review. Keep the API behind TLS and never expose PostgreSQL publicly.

Only manage access to content the operator is authorised to distribute.
