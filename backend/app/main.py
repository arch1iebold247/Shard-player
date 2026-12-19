from fastapi import FastAPI

app = FastAPI(
    title="Shard API",
    version="0.1.0",
    description="Account and entitlement API for the Shard streaming player.",
)


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    """Basic process health check; does not imply database readiness."""
    return {"status": "ok", "service": "shard-api"}


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {"service": "Shard API", "docs": "/docs", "health": "/health"}
