"""The agent's way to claims and instructions: the backend's API."""

from typing import Any

import httpx

BACKEND_URL = "http://localhost:8000"


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=10)


def get(client: httpx.Client, path: str) -> Any:
    """Read from the backend."""
    response = client.get(path)
    response.raise_for_status()
    return response.json()


def post(client: httpx.Client, path: str, body: dict[str, Any]) -> Any:
    """Send to the backend."""
    response = client.post(path, json=body)
    response.raise_for_status()
    return response.json()
