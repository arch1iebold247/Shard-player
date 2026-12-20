# Shard API v1 — implementation contract

This contract is the source of truth for the first backend implementation. It is a draft until exercised by automated tests.

## Customer activation

### POST /api/v1/activation

Redeem an operator-issued activation code and register an app installation.

Request:
```json
{
  "activation_code": "SHARD-ONE-TIME-CODE",
  "device": {
    "device_id": "random-installation-uuid",
    "platform": "android_tv",
    "app_version": "0.1.0",
    "device_name": "Living room TV"
  }
}
```

On success, return a short-lived bearer access token, token type, expiry in seconds, and the account's active entitlement expiry. Do not return the raw activation code or another device's details.

Validation:
- Code must exist, be unexpired, unrevoked and unused.
- Customer must be active and subscription must be current.
- Device limit must be checked transactionally to prevent parallel activation races.
- Store only a cryptographic hash of activation codes.
- Rate-limit attempts and avoid revealing whether a particular customer exists.

Suggested error codes: `invalid_activation_code`, `account_inactive`, `subscription_expired`, `device_limit_reached`, `rate_limited`.

## Authenticated customer routes

- `GET /api/v1/me`: account state, expiry and current device summary.
- `POST /api/v1/session/refresh`: rotate refresh credentials, if refresh tokens are adopted.
- `GET /api/v1/content/config`: return only content-source configuration explicitly authorised for the account.
- `DELETE /api/v1/me/devices/{device_id}`: revoke a device owned by the authenticated customer.

The API is authoritative for subscription status. Clients must not make expiry decisions using local clocks alone. The current backend implements `POST /v1/activation/redeem` and `GET /v1/player/entitlement`; the latter revalidates account status, expiry and device authorisation against the database. The player must call it before protected access and periodically during use. A previously issued JWT alone is not proof of an active subscription.

## Operator routes

All routes below require an administrator role and strong authentication.

- `POST /api/v1/admin/customers`: create a customer.
- `GET /api/v1/admin/customers`: search customers.
- `GET /api/v1/admin/customers/{customer_id}`: view account and subscription.
- `PATCH /api/v1/admin/customers/{customer_id}`: update account status.
- `POST /api/v1/admin/customers/{customer_id}/activation-codes`: issue a one-time code.
- `POST /api/v1/admin/customers/{customer_id}/subscription`: set or renew an entitlement.
- `GET /v1/admin/customers/{customer_id}/devices`: list registered devices (implemented).
- `POST /v1/admin/devices/{device_id}/revoke`: revoke a device (implemented).

Every operator mutation must create an audit event containing actor, action, target and timestamp. Never log passwords, raw activation codes, bearer tokens or provider credentials.

## Data and security rules

- Use UTC timestamps and ISO-8601 in JSON.
- Require HTTPS in deployment.
- Hash administrator passwords with Argon2id.
- Use short-lived access tokens and a revocation strategy.
- Rate-limit activation and administrator login.
- Enforce ownership and role checks on every protected route.
- Use database transactions for activation and subscription changes.
- Do not place real secrets, customer data or stream URLs in source control.
- Keep media and provider credentials out of the API unless the operator has a lawful basis and a secure integration requirement.

## Content boundary

Shard is a player and entitlement system, not a content provider. It must not bundle or distribute streams, playlists, films, series or EPG data without the relevant rights. Integrations are limited to sources the operator is authorised to use.
