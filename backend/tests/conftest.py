import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Configure isolated test environment before importing app modules
TEST_DIR = Path(__file__).parent / "_tmp_test_data"
TEST_DIR.mkdir(parents=True, exist_ok=True)
os.environ["DATABASE_URL"] = (
    os.environ.get("AGRIVOICE_TEST_DATABASE_URL")
    or f"sqlite:///{(TEST_DIR / 'test_agrivoice.db').as_posix()}"
)
os.environ["UPLOAD_DIR"] = str(TEST_DIR / "uploads")
os.environ["AI_PROVIDER"] = "rule_based"
os.environ["DATA_GOV_API_KEY"] = ""
os.environ["SECRET_KEY"] = "test-secret-key-for-agrivoice-ai-suite-123456"

from app.core.config import get_settings  # noqa: E402
from app.db.database import Base, SessionLocal, engine  # noqa: E402
from app.db.seed import seed_initial_data  # noqa: E402
from app.main import app, reset_rate_limiter  # noqa: E402
from app.providers.weather_provider import reset_weather_circuit_breaker  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(autouse=True)
def clean_database():
    reset_rate_limiter()
    reset_weather_circuit_breaker()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_initial_data(db)
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "phone_number": "9876543210",
            "pin": "1234",
            "full_name": "Ramesh Reddy",
            "preferred_language": "te",
            "district": "Guntur",
            "state": "Andhra Pradesh",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
