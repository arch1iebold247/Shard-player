# Shard — product and technical specification

## 1. Brand direction

- Product name: **Shard**
- Visual direction: premium, restrained, modern.
- Base: deep charcoal / near-black surfaces.
- Accent: electric blue, used selectively for focus, selection and active states.
- Typography: high-legibility sans serif; strong hierarchy for TV viewing distance.
- Interaction: TV-first, predictable focus order, visible focus ring, short transitions and low-memory rendering.
- Brand assets: create original logo, app icon, splash screen and artwork. Do not copy another IPTV app's artwork, layout measurements or visual identity.

## 2. Client scope

### Android TV and Fire TV
Base the first client on a maintained Tiviate codebase after importing it into this repository. Preserve playback stability, playlist parsing, EPG handling, accessibility and remote navigation while introducing Shard branding and the Shard account flow.

### Android phones and tablets
Retain responsive touch layouts where practical. Avoid breaking the TV experience to optimise mobile screens.

### iPhone
A separate iOS implementation is required. Tiviate is an Android application; it cannot simply be recompiled for iOS. The iOS client should consume the same documented Shard API.

## 3. Initial user journey

1. Customer opens Shard.
2. Customer enters an activation code supplied by the operator.
3. Client exchanges the code for a scoped session with the Shard API.
4. API checks account status, expiry and device allowance.
5. Client displays available authorised sources/catalogue.
6. Client periodically refreshes entitlement; expired or suspended accounts lose access to protected Shard features.

Do not embed a permanent shared secret in the app. Use short-lived access tokens, revocable refresh credentials, TLS, rate limits and server-side entitlement checks.

## 4. Backend responsibilities

Initial API domains:

- Activation and session lifecycle.
- Customer account status: active, suspended, expired.
- Subscription start/end timestamps and manual renewal.
- Registered devices and configurable device limit.
- Minimal audit trail for administrator actions.
- Health endpoint and operational logging without storing playlist passwords or unnecessary viewing history.

Suggested initial stack: a small REST API (FastAPI or equivalent), PostgreSQL, and a lightweight web admin. Deploy behind HTTPS on the existing VPS. Final stack depends on the VPS operating system and available resources.

## 5. Admin panel

Minimum screens:
- Dashboard: active, expiring soon, expired and suspended accounts.
- Customers: create, edit, suspend and search.
- Subscription: set expiry, renew and record a manual payment reference if required.
- Devices: view and revoke registered devices.
- Audit log: record administrative changes.

Use administrator authentication, role checks, CSRF protection for browser sessions, secure password hashing and backups.

## 6. Data model (initial)

- Customer: id, display name, contact reference, status, created_at.
- Subscription: id, customer_id, starts_at, expires_at, status, plan_label.
- ActivationCode: id, code_hash, customer_id, expires_at, redeemed_at, revoked_at.
- Device: id, customer_id, device_fingerprint_hash, device_label, created_at, last_seen_at, revoked_at.
- AdminUser: id, username, password_hash, role, created_at.
- AuditEvent: id, admin_user_id, action, target_type, target_id, created_at, metadata_redacted.

Store activation codes as hashes where feasible. Do not store raw payment card data.

## 7. Security and privacy

- HTTPS only; secrets supplied through environment variables or a secrets manager.
- Hash passwords with Argon2id or another modern password hashing scheme.
- Hash activation codes and device identifiers; do not rely on a hardware identifier as the sole security control.
- Rate-limit activation and login attempts.
- Revoke sessions on suspension, expiry or device removal.
- Minimise personal data and retention; document privacy practices and comply with applicable UK data-protection obligations.
- Never commit credentials, signing keys, customer information or real playlist URLs.

## 8. Content and legal boundary

Shard is not a source of channels or video content. Do not bundle, host, sell or redistribute streams, playlists, EPG data, logos, films or series without the necessary rights. Integrations must be limited to content and provider systems the operator is authorised to use.

The Tiviate project is GPL-3.0. Keep required copyright and licence notices, identify modifications, and provide corresponding source under the GPL when distributing covered binaries. Obtain legal advice if the intended business model or distribution arrangement is unclear.

## 9. Delivery milestones

1. **Repository and build baseline:** import a compliant Tiviate source snapshot, verify Gradle build and tests.
2. **Shard visual identity:** app name, icon, splash, colours, typography and original navigation refinements.
3. **Backend prototype:** activation, entitlement checks, device registration and expiry.
4. **Admin panel:** manual account creation, renewals, suspensions and device revocation.
5. **Android integration:** activation and entitlement UI with graceful offline/error states.
6. **QA and release:** Fire TV / Android TV remote tests, phone tests, security review and signed builds.
7. **iOS client:** separate native client using the same API.

## 10. Open deployment inputs

Before VPS deployment, confirm OS/version, CPU/RAM/storage, reverse-proxy setup, domain/subdomain and whether Docker is installed. Never share root passwords or private keys in chat.
