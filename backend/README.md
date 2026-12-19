# Shard API

Initial backend scaffold for Shard. The first endpoint is a health check; authentication, activation, subscriptions and device registration will be added as separately tested milestones.

## Local development

Requires Python 3.12+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `/docs` for the development API schema and `/health` for the health check.

## Deployment

Do not expose this scaffold publicly as a customer service yet. Before deployment, add persistent storage, administrator authentication, rate limiting, TLS/reverse-proxy configuration, backups, monitoring and security tests. Production secrets must be supplied through environment variables and never committed.

The API must only manage access to content the operator is authorised to distribute.
