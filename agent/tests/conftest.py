import pytest
from fastapi.testclient import TestClient

import agent.__main__ as cli
from agent import main
from backend.main import app


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "test.db"))
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    monkeypatch.setattr(cli, "backend", lambda: TestClient(app))
    with TestClient(app) as client:
        yield client
