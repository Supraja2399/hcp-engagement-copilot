"""Shared fixtures for the HCP Engagement Copilot tests."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from copilot.app import app
from copilot.retrieval import default_retriever
from copilot.store import Store


@pytest.fixture()
def retriever():
    return default_retriever()


@pytest.fixture()
def store():
    return Store()


@pytest.fixture()
def client():
    return TestClient(app)
