# Shard VPS deployment (Debian 13)

## Current target

- OS: Debian GNU/Linux 13 (Trixie)
- Kernel: 6.12.121-amd64
- CPU: 4 cores
- RAM: 16 GB

This is a sensible starting point for the API, PostgreSQL and admin web application for a small initial service. Storage, bandwidth, existing workloads and provider limits still need checking.

## Current deployment scaffold

The root `docker-compose.yml` defines:
- FastAPI service, built from `backend/Dockerfile`.
- PostgreSQL 17 with a persistent Docker volume.
- PostgreSQL is not published on a public host port.
- API is bound to loopback only (`127.0.0.1:8000`) so a reverse proxy can expose it after TLS is configured.

The API currently has only a process health endpoint. This compose file is a deployment scaffold, not a production-ready subscription service. Do not accept paying customers or real credentials yet.

## Before deployment

1. Confirm available disk space and VPS provider bandwidth/transfer limits.
2. Confirm the domain/subdomain that will point to the API and admin portal.
3. Check whether Docker Engine and the Compose plugin are already installed.
4. Check existing firewall rules and services listening on ports 80 and 443.
5. Configure DNS A/AAAA records to the VPS as appropriate.
6. Choose and configure a reverse proxy with automatic HTTPS (Caddy is a suitable option).
7. Copy `.env.example` to `.env`, generate a strong unique database password, and restrict file permissions (`chmod 600 .env`).

Do not paste root passwords, SSH private keys, API tokens or production secrets into chat or GitHub.

## Initial commands (after reviewing existing services)

From a trusted SSH session on the VPS, after installing Docker Engine and the Compose plugin from the official Docker Debian instructions if they are not already installed:

```bash
git clone https://github.com/arch1iebold247/Shard-player.git
cd Shard-player
cp .env.example .env
nano .env
chmod 600 .env
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 api
curl --fail http://127.0.0.1:8000/health
```

Do not run these until the VPS has been checked for existing workloads and a backup plan is in place. Avoid exposing port 8000 directly to the public internet.

## Production readiness checklist

Before real customer use:
- Implement persistent customer, subscription, activation-code and device models.
- Add administrator authentication, role checks, CSRF protection and audit events.
- Add transactional activation and server-side expiry enforcement.
- Add rate limiting, secure token rotation and revocation.
- Configure TLS reverse proxy and firewall.
- Configure automated encrypted off-server backups and test restoration.
- Add monitoring, log retention and incident procedures.
- Review UK data protection and privacy obligations.
- Confirm all media/content integrations are properly authorised.
- Complete security testing and GPL-3.0 compliance review for any Tiviate-derived distributed client.

## Operational caution

Do not store or proxy video streams on this VPS by default. The planned Shard API handles customer accounts and entitlements; video delivery and content-provider infrastructure are separate concerns.
