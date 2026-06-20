"""CI smoke check: validate that the FastAPI app imports and registers routes.

This runs without a live MongoDB. Importing ``app.main`` builds the FastAPI
instance (the Mongo client is only opened on the startup lifespan event, which
we do not trigger here), so a successful import plus the expected routes proves
that imports, wiring, and route registration are correct.
"""

from __future__ import annotations

import sys

from app.main import app

# Routes that must be registered for the API contract to hold.
REQUIRED_ROUTES = {
    "/api/health",
    "/api/distribution/simulate",
    "/api/analytics/overview",
    "/api/search/index",
    "/api/search/query",
    "/api/failure/cluster",
    "/api/failure/simulate",
    "/api/failure/recover",
    "/api/capacity/forecast",
    "/api/capacity/recommend",
    "/api/capacity/history",
}


def main() -> int:
    registered = {getattr(r, "path", None) for r in app.routes}
    missing = REQUIRED_ROUTES - registered
    if missing:
        print(f"FAIL: missing routes: {sorted(missing)}")
        print(f"Registered routes: {sorted(p for p in registered if p)}")
        return 1
    print(f"OK: FastAPI app built with {len(REQUIRED_ROUTES)} required routes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
