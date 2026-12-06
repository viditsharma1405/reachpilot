import os
import tempfile

# Configure BEFORE the app is imported.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://localhost:5432/reachpilot_test")
os.environ["LLM_ENABLED"] = "false"  # deterministic: template + TF-IDF paths
os.environ["GEMINI_API_KEY"] = ""     # never use a developer's real keys in tests
os.environ["GROQ_API_KEY"] = ""
os.environ["RATE_LIMIT_ENABLED"] = "false"  # enabled explicitly in test_hardening.py
os.environ["EMAIL_BACKEND"] = "file"
os.environ["TEST_RECIPIENT"] = "me.tester@example.org"
os.environ["OUTBOX_DIR"] = tempfile.mkdtemp(prefix="rp-outbox-")
os.environ["JWT_SECRET"] = "test-secret-0123456789-0123456789-abcdef"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from seed import seed  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(scope="session", autouse=True)
def database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed.run(check_mx=False)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture()
def client():
    return TestClient(app)


_counter = {"n": 0}


@pytest.fixture()
def auth(client):
    _counter["n"] += 1
    r = client.post("/api/auth/register", json={
        "email": f"user{_counter['n']}@example.org", "password": "supersecret1", "full_name": "Aarav Sharma"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
