"""Validate docker-compose.yml without a Docker daemon.

Parses the compose file and asserts that the expected services exist and are
wired correctly (build contexts, image, ports, dependencies). This gives the
Docker stage meaningful coverage while running on a standard (non-privileged)
runner.
"""
from __future__ import annotations

import sys

import yaml

COMPOSE_FILE = "docker-compose.yml"


def _fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    sys.exit(1)


def main() -> int:
    with open(COMPOSE_FILE, encoding="utf-8") as fh:
        compose = yaml.safe_load(fh)

    services = compose.get("services", {})

    # All three services must be defined.
    for name in ("mongo", "backend", "frontend"):
        if name not in services:
            _fail(f"missing service '{name}'")

    # mongo must use an image.
    if "image" not in services["mongo"]:
        _fail("mongo service must define an image")

    # backend and frontend must build from their directories.
    if services["backend"].get("build") != "./backend":
        _fail("backend must build from ./backend")
    if services["frontend"].get("build") != "./frontend":
        _fail("frontend must build from ./frontend")

    # Each service must expose ports.
    for name in ("mongo", "backend", "frontend"):
        if not services[name].get("ports"):
            _fail(f"service '{name}' must expose ports")

    # frontend should depend on backend; backend on mongo.
    if "backend" not in (services["frontend"].get("depends_on") or {}):
        _fail("frontend must depend on backend")
    if "mongo" not in (services["backend"].get("depends_on") or {}):
        _fail("backend must depend on mongo")

    print("OK: docker-compose.yml defines mongo, backend, frontend correctly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
