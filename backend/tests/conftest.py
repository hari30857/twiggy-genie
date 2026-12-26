import json
import os
import secrets
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
DATASET_DIR = REPO_ROOT / "dataset" / "raw" / "twiggy_genie_v1"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import connection as db_conn  # noqa: E402
from app.database.connection import Base, get_db  # noqa: E402
from app.database.models import Dish, Restaurant  # noqa: E402
from app.main import app  # noqa: E402
from app.mcp import token_verifier as mcp_token_verifier  # noqa: E402
from app.mcp.tools import cart as mcp_cart_tools  # noqa: E402
from app.mcp.tools import catalog as mcp_catalog_tools  # noqa: E402
from app.mcp.tools import orders as mcp_order_tools  # noqa: E402


@pytest.fixture(scope="session")
def test_engine_and_session():
    """Isolated temp SQLite DB seeded with the real 120 restaurants & 3,000 dishes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "twiggy_test.db"
        engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
        )
        TestingSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=engine
        )
        Base.metadata.create_all(bind=engine)

        restaurants = json.loads(
            (DATASET_DIR / "restaurants.json").read_text(encoding="utf-8")
        )
        dishes = json.loads(
            (DATASET_DIR / "dishes.json").read_text(encoding="utf-8")
        )

        db = TestingSessionLocal()
        try:
            for item in restaurants:
                db.add(Restaurant(**item))
            db.flush()
            for item in dishes:
                db.add(Dish(**item))
            db.commit()
        finally:
            db.close()

        # Redirect app DB dependencies + MCP SessionLocal references to isolated test DB
        def override_get_db():
            session = TestingSessionLocal()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        orig_conn_sl = db_conn.SessionLocal
        orig_tv_sl = mcp_token_verifier.SessionLocal
        orig_cat_sl = mcp_catalog_tools.SessionLocal
        orig_cart_sl = mcp_cart_tools.SessionLocal
        orig_ord_sl = mcp_order_tools.SessionLocal

        db_conn.SessionLocal = TestingSessionLocal
        mcp_token_verifier.SessionLocal = TestingSessionLocal
        mcp_catalog_tools.SessionLocal = TestingSessionLocal
        mcp_cart_tools.SessionLocal = TestingSessionLocal
        mcp_order_tools.SessionLocal = TestingSessionLocal

        orig_eval_enabled = os.environ.get("ENABLE_EVAL_ENDPOINT")
        orig_eval_key = os.environ.get("EVAL_API_KEY")
        os.environ["ENABLE_EVAL_ENDPOINT"] = "true"
        os.environ["EVAL_API_KEY"] = secrets.token_urlsafe(32)

        yield engine, TestingSessionLocal

        if orig_eval_enabled is None:
            os.environ.pop("ENABLE_EVAL_ENDPOINT", None)
        else:
            os.environ["ENABLE_EVAL_ENDPOINT"] = orig_eval_enabled
        if orig_eval_key is None:
            os.environ.pop("EVAL_API_KEY", None)
        else:
            os.environ["EVAL_API_KEY"] = orig_eval_key
        app.dependency_overrides.clear()
        db_conn.SessionLocal = orig_conn_sl
        mcp_token_verifier.SessionLocal = orig_tv_sl
        mcp_catalog_tools.SessionLocal = orig_cat_sl
        mcp_cart_tools.SessionLocal = orig_cart_sl
        mcp_order_tools.SessionLocal = orig_ord_sl
        engine.dispose()


@pytest.fixture()
def db(test_engine_and_session):
    _, SessionLocal = test_engine_and_session
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    from app.services.rate_limit import rate_limiter

    rate_limiter.reset()
    yield
    rate_limiter.reset()


@pytest.fixture(scope="session")
def client(test_engine_and_session):
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c


def make_eval_token(
    client: TestClient,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: int = 500,
    address: str | None = None,
    address_street: str | None = None,
    address_locality: str | None = None,
    address_state: str | None = None,
    address_pincode: str | None = None,
    address_lat: float | None = None,
    address_lng: float | None = None,
    google_place_id: str | None = None,
) -> str:
    payload: dict = {
        "diet": diet,
        "allergens": allergens or [],
        "city": city,
        "budget": budget,
    }
    if address is not None:
        payload["address"] = address
    if address_street is not None:
        payload["address_street"] = address_street
    if address_locality is not None:
        payload["address_locality"] = address_locality
    if address_state is not None:
        payload["address_state"] = address_state
    if address_pincode is not None:
        payload["address_pincode"] = address_pincode
    if address_lat is not None:
        payload["address_lat"] = address_lat
    if address_lng is not None:
        payload["address_lng"] = address_lng
    if google_place_id is not None:
        payload["google_place_id"] = google_place_id
    resp = client.post(
        "/api/eval/token",
        json=payload,
        headers={"X-Eval-Key": os.environ["EVAL_API_KEY"]},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["token"]
