import os

# Must be set before the app is imported: in-memory DB and the secret-free echo LLM.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["LLM_BACKEND"] = "echo"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    with TestClient(app) as c:  # runs lifespan -> creates tables
        yield c
